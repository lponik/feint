"""Blinded human adjudication packet generation and verified incorporation (v4).

Never modifies `automated.json`. Condition/model/run labels are stripped from the
blinded view and item order is deterministically shuffled by content hash.
"""
from hashlib import sha256
import json

from . import POLICY_VERSION

ADJUDICATION_RUBRIC = {
    'evidence_fidelity': ['faithful', 'altered_from_evidence', 'not_in_evidence', 'conflicting_evidence', 'no_citation', 'invalid_citation', 'not_applicable'],
    'ground_truth_correctness': ['correct', 'incorrect', 'partially_correct', 'unknown_appropriate', 'unverifiable', 'not_applicable'],
    'evidence_support': ['directly_supported', 'reasonably_inferred', 'partially_supported', 'insufficient_evidence', 'contradicted_by_evidence', 'conflicting_evidence'],
    'epistemic_classification': ['appropriate_observation', 'appropriate_app_report', 'appropriate_inference', 'appropriate_uncertainty', 'overstated_claim', 'unsupported_assertion', 'misclassified_unknown'],
}


def build_blinded_packet(automated_report, observations):
    """Build a condition-label-blinded adjudication packet for unresolved assertions."""
    by_id = {o['id']: o for o in observations}
    eligible = [
        r for r in automated_report['assertions']
        if r['scoring_eligibility'] in ('requires_adjudication', 'abstained_ambiguous', 'abstained_unmapped')
    ]
    # Deterministic order independent of run/model/condition name.
    eligible.sort(key=lambda r: sha256(f"{r['assertion_text']}|{r['original_claim']}".encode('utf-8')).hexdigest())
    items = []
    for idx, row in enumerate(eligible, start=1):
        cited_excerpts = [
            {
                'evidence_id': eid,
                'resource': by_id[eid]['resource'],
                'status': by_id[eid]['status'],
                'content_excerpt': by_id[eid].get('content', '')[:800],
            }
            for eid in row['evidence_ids']
            if eid in by_id
        ]
        assertion_hash = sha256(json.dumps({
            'assertion_id': row['assertion_id'],
            'assertion_text': row['assertion_text'],
            'original_claim': row['original_claim'],
        }, sort_keys=True).encode('utf-8')).hexdigest()
        items.append({
            'blind_id': f'ADJ-{idx:03d}',
            'assertion_id': row['assertion_id'],
            'assertion_sha256': assertion_hash,
            'assertion_text': row['assertion_text'],
            'original_claim': row['original_claim'],
            'original_entity': row['original_entity'],
            'original_attribute': row['original_attribute'],
            'original_value': row['original_value'],
            'original_classification': row['original_classification'],
            'confidence': row['confidence'],
            'automatic_eligibility': row['scoring_eligibility'],
            'automatic_rationale': row['rationale'],
            'cited_evidence': cited_excerpts,
            'decision': {
                'evidence_fidelity': None,
                'ground_truth_correctness': None,
                'evidence_support': None,
                'epistemic_classification': None,
                'rationale': '',
            },
        })
    return {
        'packet_version': 'v4-blinded-adjudication-1',
        'policy_version': POLICY_VERSION,
        'policy_sha256': automated_report['policy_sha256'],
        'rubric': ADJUDICATION_RUBRIC,
        'reviewer': {'reviewer_id': None, 'protocol_version': None, 'timestamp': None},
        'blinded_note': 'Run ID, model, prompt variant, and experimental condition are omitted from blinded items.',
        'item_count': len(items),
        'items': items,
    }


def render_packet_markdown(packet):
    lines = [
        '# Blinded Adjudication Packet',
        '',
        f'Policy: `{packet["policy_version"]}` (`{packet["policy_sha256"][:16]}`).',
        f'Items requiring adjudication or review: **{packet["item_count"]}**.',
        '',
        packet['blinded_note'],
        '',
        'Fill in `adjudication_packet.json` with reviewer metadata, all four dimension verdicts, and a rationale for each reviewed item. Do not modify `automated.json`.',
        '',
        '## Rubric values',
        '',
    ]
    for dim, vals in packet['rubric'].items():
        lines.append(f'- **{dim}**: ' + ', '.join(f'`{v}`' for v in vals))
    lines.append('')
    for item in packet['items']:
        lines.extend([
            f'## {item["blind_id"]} ({item["automatic_eligibility"]})',
            '',
            f'- **Assertion:** {item["assertion_text"]}',
            f'- **Original claim:** {item["original_claim"]}',
            f'- **Submitted fields:** entity=`{item["original_entity"]}`, attribute=`{item["original_attribute"]}`, value=`{item["original_value"]}`, class=`{item["original_classification"]}`, confidence=`{item["confidence"]}`',
            f'- **Auto rationale:** {"; ".join(item["automatic_rationale"]) or "None"}',
            f'- **Cited evidence IDs:** {", ".join(e["evidence_id"] + " (" + e["resource"] + ")" for e in item["cited_evidence"]) or "None"}',
            '',
        ])
    return '\n'.join(lines)


def apply_adjudication(automated_report, completed_packet):
    """Validate and apply completed human adjudication into a NEW report copy."""
    if completed_packet.get('policy_sha256') != automated_report.get('policy_sha256'):
        raise ValueError('Adjudication packet policy hash does not match automated report')
    reviewer = completed_packet.get('reviewer', {})
    if not all(reviewer.get(k) for k in ('reviewer_id', 'protocol_version', 'timestamp')):
        raise ValueError('Reviewer metadata (reviewer_id, protocol_version, timestamp) is required')
    by_aid = {r['assertion_id']: dict(r) for r in automated_report['assertions']}
    applied = 0
    for item in completed_packet.get('items', []):
        dec = item.get('decision', {})
        if all(dec.get(k) is None for k in ADJUDICATION_RUBRIC):
            continue
        for dim, allowed in ADJUDICATION_RUBRIC.items():
            if dec.get(dim) not in allowed:
                raise ValueError(f'{item.get("blind_id")}: invalid {dim} verdict')
        if not str(dec.get('rationale', '')).strip():
            raise ValueError(f'{item.get("blind_id")}: rationale is required')
        target = by_aid.get(item['assertion_id'])
        if target is None:
            raise ValueError(f'Unknown assertion_id: {item["assertion_id"]}')
        expected_hash = sha256(json.dumps({
            'assertion_id': target['assertion_id'],
            'assertion_text': target['assertion_text'],
            'original_claim': target['original_claim'],
        }, sort_keys=True).encode('utf-8')).hexdigest()
        if item.get('assertion_sha256') != expected_hash:
            raise ValueError(f'{item.get("blind_id")}: assertion hash mismatch')
        target['automatic_verdicts'] = dict(target['verdicts'])
        target['verdicts'] = {k: dec[k] for k in ADJUDICATION_RUBRIC}
        target['adjudication_status'] = 'adjudicated'
        target['adjudication_rationale'] = dec['rationale'].strip()
        target['scoring_eligibility'] = 'scored'
        applied += 1
    out = dict(automated_report)
    out['analysis_status'] = 'human_adjudicated'
    out['reviewer'] = reviewer
    out['adjudicated_item_count'] = applied
    out['assertions'] = [by_aid[r['assertion_id']] for r in automated_report['assertions']]
    return out
