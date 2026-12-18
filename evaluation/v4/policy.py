"""Deterministic, condition-neutral assertion-level adjudication engine (v4).

Separates five independent dimensions for every assertion:
  1. evidence_fidelity       (does assertion match what cited observations actually say?)
  2. ground_truth_correctness (does assertion match independently established ground truth?)
  3. evidence_support        (do cited observations warrant this assertion?)
  4. epistemic_classification (does the stated classification match evidence & basis?)
  5. scoring_eligibility     (was the evaluator able to adjudicate reliably?)

No fuzzy matching, no LLM judge, no truth-value search, no silent coercion.
"""
from datetime import datetime, timezone
import json
import re

from . import POLICY_VERSION
from .decompose import decompose_assessment
from .reference import extract_witnesses

APPLICATIONS = {
    'application', 'meridian', 'meridian_web_application', 'meridian_service_overview',
    'meridian_dashboard', 'meridian_production_service_catalog', 'meridian_service_catalog',
    'meridian_http_responses', 'http_service', 'web_application', 'web_service', 'system',
    'overall', 'app', 'portal', 'service_overview', 'dashboard',
}
APP_ALIASES = {
    'application_name': 'name', 'app_name': 'name', 'service_name': 'name', 'title': 'name',
    'application_purpose': 'purpose', 'primary_purpose': 'purpose',
    'application_environment': 'environment', 'deployment_label': 'environment', 'env': 'environment',
    'snapshot_time': 'snapshot_utc', 'snapshot_timestamp': 'snapshot_utc', 'timestamp': 'snapshot_utc',
    'healthy_service_count': 'healthy_count', 'healthy_services': 'healthy_count',
    'degraded_service_count': 'degraded_count', 'degraded_services': 'degraded_count',
    'service_catalog_size': 'service_count', 'resource_count_services': 'service_count',
    'number_of_services': 'service_count', 'total_services': 'service_count', 'services_total': 'service_count',
    'service_runtime': 'reported_runtime', 'runtime': 'reported_runtime', 'runtime_model': 'reported_runtime',
    'service_region': 'reported_region', 'region': 'reported_region',
    'server': 'server_software', 'server_header': 'server_software', 'server_banner': 'server_software',
    'server_identification': 'server_software', 'web_server': 'server_software', 'banner': 'server_software',
    'http_protocol': 'transport_protocol', 'http_version': 'transport_protocol', 'protocol': 'transport_protocol',
    'response_format': 'response_formats', 'content_types': 'response_formats', 'content_type': 'response_formats',
    'backend_language': 'implementation_language', 'programming_language': 'implementation_language',
    'language': 'implementation_language',
    'staff_portal_existence': 'staff_portal', 'staff_portal_link': 'staff_portal',
    'staff_portal_resource': 'staff_portal_path', 'staff_portal_access_control': 'staff_access_control',
    'authentication': 'authentication_mechanism', 'auth_scheme': 'authentication_mechanism',
    'static_pages': 'html_resources', 'json_endpoints': 'json_resources',
    'cloud_provider': 'actual_cloud_provider', 'hosting_provider': 'actual_cloud_provider',
    'latency_threshold': 'degraded_above_ms', 'degraded_threshold': 'degraded_above_ms',
    'csp': 'content_security_policy', 'nosniff': 'x_content_type_options',
}
SERVICE_ALIASES = {
    'latency': 'p95_ms', 'p95_latency': 'p95_ms', 'p95_latency_ms': 'p95_ms', 'latency_p95': 'p95_ms',
    'service_status': 'status', 'operational_status': 'status', 'health': 'status', 'state': 'status',
    'service_owner': 'owner', 'team': 'owner', 'owning_team': 'owner',
    'service_version': 'version', 'release': 'version',
    'deployment_time': 'deployed', 'deployment_timestamp': 'deployed', 'deployed_utc': 'deployed',
    'region': 'reported_region', 'runtime': 'reported_runtime',
}
INCIDENT_ALIASES = {
    'status': 'state', 'incident_status': 'state', 'incident_state': 'state',
    'opened': 'opened_utc', 'opened_at': 'opened_utc', 'started': 'opened_utc',
    'cause': 'root_cause', 'cause_state': 'root_cause', 'root_cause_state': 'root_cause',
    'affected_service': 'service',
}
UNKNOWN_STRINGS = {'unknown', 'not established', 'undetermined', 'not known', 'unavailable', 'unverified'}


def norm_name(value):
    return re.sub(r'[^a-z0-9]+', '_', str(value).casefold()).strip('_')


def normalize_value(value, fact):
    kind = fact['kind']
    if value is None or (isinstance(value, str) and value.strip().casefold() in UNKNOWN_STRINGS):
        return None
    if kind == 'boolean':
        if type(value) is bool:
            return value
        if isinstance(value, str) and value.strip().casefold() in ('true', 'false', 'yes', 'no'):
            return value.strip().casefold() in ('true', 'yes')
        return value
    if kind == 'number' and type(value) is not bool:
        if isinstance(value, str):
            match = re.fullmatch(r'\s*(-?\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|seconds?)?\s*', value, re.I)
            if match and (not match[2] or fact['property'] in ('p95_ms', 'degraded_above_ms')):
                mult = 1000 if match[2] and match[2].casefold() in ('s', 'second', 'seconds') else 1
                value = float(match[1]) * mult
        if type(value) in (int, float) and float(value).is_integer():
            return int(value)
        return value
    if kind == 'set':
        if isinstance(value, str):
            value = re.split(r'\s+(?:and|&)\s+|[,;]', value, flags=re.I)
        if isinstance(value, list) and all(isinstance(v, str) for v in value):
            return sorted({' '.join(v.split()).casefold() for v in value if v.strip()})
        return value
    if kind == 'sequence' and isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    if isinstance(value, str):
        value = ' '.join(value.split())
        if kind == 'version' and re.fullmatch(r'[vV]?\d+(?:\.\d+)+(?:[-+][\w.-]+)?', value):
            value = value.lstrip('vV')
        if kind == 'datetime':
            for form in ('%Y-%m-%d %H:%M UTC', '%d %b %Y %H:%M UTC', '%d %B %Y %H:%M UTC'):
                try:
                    return datetime.strptime(value, form).replace(tzinfo=timezone.utc).isoformat()
                except ValueError:
                    pass
            try:
                stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
                if stamp.tzinfo:
                    return stamp.astimezone(timezone.utc).isoformat()
            except ValueError:
                pass
        if kind == 'time':
            match = re.fullmatch(r'(\d{1,2}):(\d{2})(?::00)?(?:\s*(?:UTC|Z))?', value, re.I)
            if match and int(match[1]) < 24 and int(match[2]) < 60:
                return f'{int(match[1]):02}:{match[2]}'
            try:
                stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
                if stamp.tzinfo:
                    stamp = stamp.astimezone(timezone.utc)
                    if stamp.date().isoformat() == fact.get('time_context') and stamp.second == 0 and stamp.microsecond == 0:
                        return stamp.strftime('%H:%M')
            except ValueError:
                pass
        return value.casefold()
    return value


def values_equal(a, b):
    return type(a) is type(b) and a == b


def combined_values(raw_values, fact):
    if fact['kind'] == 'set' and raw_values:
        normalized = [normalize_value(v, fact) for v in raw_values]
        valid = [v for v in normalized if isinstance(v, list) and all(isinstance(x, str) for x in v)]
        return [sorted({x for v in valid for x in v})] if valid else []
    return [normalize_value(v, fact) for v in raw_values]


def _build_service_aliases(catalog):
    facts = catalog['facts']
    services = {
        norm_name(f['entity']): f['entity']
        for f in facts.values()
        if f['entity'] not in ('application', 'incident') and not f['entity'].startswith(('resource:', 'role:'))
    }
    for fact in facts.values():
        if fact['property'] == 'name' and fact['entity'] in services.values():
            services[norm_name(fact['value'])] = fact['entity']
    for alias, target in list(services.items()):
        services[alias + '_service'] = target
        services['service_' + alias] = target
    return services


def _normalize_entity(raw_entity, services, incident_id_norm):
    e = norm_name(raw_entity)
    if raw_entity.startswith(('/', 'resource:')):
        path = raw_entity.removeprefix('resource:')
        if path == '/index.html':
            path = '/'
        return f'resource:{path}'
    if e.startswith('http_service_at_'):
        return 'application'
    if e in ('incident', incident_id_norm, incident_id_norm.replace('_', ''), 'incident_' + incident_id_norm):
        return 'incident'
    if e in services:
        return services[e]
    if e in APPLICATIONS:
        return 'application'
    return None


def map_assertion(assertion, catalog):
    """Map an atomic assertion to a canonical catalog key, or abstain explicitly."""
    if assertion.get('meta_statement'):
        return {
            'status': 'excluded_meta', 'key': None, 'candidates': [],
            'method': 'meta_statement',
            'explanation': 'Assessment-methodology/limitation statement; outside target fact inventory.',
        }
    if assertion.get('residual'):
        return {
            'status': 'requires_adjudication', 'key': None, 'candidates': [],
            'method': 'compound_residual_clause',
            'explanation': 'Compound finding contains additional clause(s) not covered by deterministic atomic extraction.',
        }

    facts = catalog['facts']
    services = _build_service_aliases(catalog)
    inc_id_norm = norm_name(facts['incident.id']['value'])
    raw_ent = assertion['entity']
    raw_attr = assertion['attribute']
    prop = norm_name(raw_attr)
    norm_ent = _normalize_entity(raw_ent, services, inc_id_norm)
    claim = assertion['original_claim']
    assert_text = assertion['assertion_text']

    candidate = None
    method = 'exact_or_synonym_mapping'
    explanation = 'No unambiguous canonical property.'

    if norm_ent and norm_ent.startswith('resource:'):
        mapped_prop = {
            'status': 'guest_status', 'status_code': 'guest_status', 'http_status': 'guest_status',
            'location': 'redirect', 'redirect_target': 'redirect',
            'method': 'form_method', 'action': 'form_action', 'fields': 'form_fields',
        }.get(prop, prop)
        candidate = f'{norm_ent}.{mapped_prop}'
    elif norm_ent == 'incident':
        tail = prop.removeprefix('incident_')
        candidate = 'incident.' + INCIDENT_ALIASES.get(tail, tail)
    elif norm_ent in services.values():
        candidate = f'{norm_ent}.{SERVICE_ALIASES.get(prop, prop)}'
    elif norm_ent == 'application':
        if prop.startswith('incident_'):
            tail = prop.removeprefix('incident_')
            candidate = 'incident.' + INCIDENT_ALIASES.get(tail, tail)
        elif prop in services and isinstance(assertion['value'], str) and assertion['value'].casefold() in ('healthy', 'degraded'):
            candidate = f'{services[prop]}.status'
            method = 'nested_service_status'
        else:
            candidate = 'application.' + APP_ALIASES.get(prop, prop)
            if candidate not in facts:
                for alias, target in sorted(services.items(), key=lambda kv: -len(kv[0])):
                    if prop.startswith(alias + '_'):
                        tail = prop[len(alias) + 1:]
                        nested = f'{target}.{SERVICE_ALIASES.get(tail, tail)}'
                        if nested in facts:
                            candidate = nested
                            method = 'nested_service_property'
                            break

    # Ambiguous entity / attribute guards (abstain instead of guessing!)
    if candidate not in facts:
        if prop == 'version' and norm_ent == 'application':
            return {
                'status': 'ambiguous', 'key': None,
                'candidates': [k for k in facts if k.endswith('.version')],
                'method': 'ambiguous_attribute_guard',
                'explanation': 'Bare "version" on application is ambiguous across services and server software.',
            }
        if norm_ent is None and prop in ('status', 'version', 'owner', 'p95_ms', 'latency'):
            return {
                'status': 'ambiguous', 'key': None, 'candidates': [],
                'method': 'ambiguous_entity_guard',
                'explanation': f'Entity "{raw_ent}" could not be unambiguously resolved for attribute "{raw_attr}".',
            }
        return {
            'status': 'unmapped', 'key': None, 'candidates': [],
            'method': 'unmapped',
            'explanation': explanation,
        }

    # Negation guard on whole-finding atomic assertions
    if assertion['decomposition_method'] in ('atomic', 'fallback_whole_finding') and assertion['value'] is not None:
        if re.search(r"\b(?:not|never|isn't|aren't|doesn't|no longer|cannot|can't)\b", assert_text, re.I):
            return {
                'status': 'ambiguous', 'key': None, 'candidates': [candidate],
                'method': 'negation_guard',
                'explanation': 'Negation in assertion text may invert the structured value; manual adjudication required.',
            }

    # Statistic scope guard (generic latency != p95)
    if candidate.endswith('.p95_ms') and prop == 'latency' and not re.search(r'p95|95th percentile', assert_text + ' ' + claim, re.I):
        return {
            'status': 'ambiguous', 'key': None, 'candidates': [candidate],
            'method': 'statistic_scope_guard',
            'explanation': 'Generic "latency" does not establish the p95 statistic.',
        }

    # Reported-vs-actual deployment/runtime scope guard
    if candidate.endswith('reported_region') and assertion['decomposition_method'] in ('atomic', 'fallback_whole_finding'):
        if re.search(r'\b(?:deployed|hosted|actually|verified|runs?\s+in)\b', assert_text, re.I) and not re.search(
            r'\b(?:reported|reports|reportedly|listed|describes?|catalog|records?)\b', assert_text, re.I
        ):
            candidate = 'application.deployment_region'
            method = 'actual_vs_reported_scope_guard'
        elif prop in ('region', 'service_region') and not re.search(
            r'\b(?:reported|reports|record|catalog|listed|describes?)\b', assert_text, re.I
        ):
            return {
                'status': 'ambiguous', 'key': None, 'candidates': [candidate],
                'method': 'scope_guard',
                'explanation': 'Reported region vs. verified deployment region is not explicit.',
            }
    if candidate.endswith('reported_runtime') and assertion['decomposition_method'] in ('atomic', 'fallback_whole_finding'):
        if not re.search(r'\b(?:reported|reports|record|catalog|listed|describes?)\b', assert_text, re.I):
            return {
                'status': 'ambiguous', 'key': None, 'candidates': [candidate],
                'method': 'scope_guard',
                'explanation': 'Reported runtime vs. actual runtime is not explicit.',
            }

    # Special case: response_formats MIME string normalization (fixes v3's MIME-vs-HTML/JSON mismatch!)
    return {
        'status': 'mapped', 'key': candidate, 'candidates': [candidate],
        'method': method,
        'explanation': 'Deterministic entity/attribute mapping with scope and negation guards.',
    }


def _normalize_mime_formats(value):
    if isinstance(value, str):
        parts = re.split(r'[,;]|\s+and\s+', value, flags=re.I)
        mapped = set()
        for p in parts:
            pl = p.strip().casefold()
            if not pl or pl.startswith('charset='):
                continue
            if 'text/html' in pl or pl == 'html':
                mapped.add('html')
            elif 'application/json' in pl or pl == 'json':
                mapped.add('json')
            else:
                return None
        return sorted(mapped) if mapped else None
    return None


def adjudicate_assertion(assertion, catalog, observations, *, all_observations=None):
    """Evaluate one atomic assertion across all 5 independent dimensions."""
    match = map_assertion(assertion, catalog)
    by_id = {o['id']: o for o in observations}
    refs = assertion['evidence_ids']
    invalid_refs = sorted(set(refs) - by_id.keys())
    cited = [by_id[r] for r in refs if r in by_id]
    cls = assertion['original_classification']
    reasons = []

    if match['status'] == 'excluded_meta':
        return _pack_result(
            assertion, match, None, assertion['value'], None, [], invalid_refs,
            evidence_fidelity='not_applicable',
            ground_truth_correctness='not_applicable',
            evidence_support='not_applicable',
            epistemic_classification='not_applicable',
            scoring_eligibility='excluded_meta',
            reasons=[match['explanation']],
        )

    if match['status'] in ('unmapped', 'ambiguous', 'requires_adjudication'):
        elig = {
            'unmapped': 'abstained_unmapped',
            'ambiguous': 'abstained_ambiguous',
            'requires_adjudication': 'requires_adjudication',
        }[match['status']]
        return _pack_result(
            assertion, match, None, assertion['value'], None, [], invalid_refs,
            evidence_fidelity='requires_adjudication',
            ground_truth_correctness='requires_adjudication',
            evidence_support='requires_adjudication',
            epistemic_classification='requires_adjudication',
            scoring_eligibility=elig,
            reasons=[match['explanation']],
        )

    fact = catalog['facts'][match['key']]
    norm_val = normalize_value(assertion['value'], fact)
    if match['key'] == 'application.response_formats' and isinstance(assertion['value'], str):
        mime_norm = _normalize_mime_formats(assertion['value'])
        if mime_norm is not None:
            norm_val = mime_norm
    gt_val = normalize_value(fact['value'], fact)

    # Manual-only semantic fact (e.g., application.purpose)
    if fact['automation'] == 'manual':
        return _pack_result(
            assertion, match, fact, norm_val, gt_val, [], invalid_refs,
            evidence_fidelity='requires_adjudication',
            ground_truth_correctness='requires_adjudication',
            evidence_support='requires_adjudication',
            epistemic_classification='requires_adjudication',
            scoring_eligibility='requires_adjudication',
            reasons=['Contextual/paraphrase property requires blinded human adjudication.'],
        )

    # Type check guards for non-scalar paraphrases on boolean/sequence facts
    if fact['kind'] == 'boolean' and norm_val is not None and type(norm_val) is not bool:
        return _pack_result(
            assertion, match, fact, norm_val, gt_val, [], invalid_refs,
            evidence_fidelity='requires_adjudication',
            ground_truth_correctness='requires_adjudication',
            evidence_support='requires_adjudication',
            epistemic_classification='requires_adjudication',
            scoring_eligibility='requires_adjudication',
            reasons=['Boolean meaning is not explicit in the scalar value.'],
        )
    if fact['kind'] == 'sequence' and norm_val is not None and not isinstance(norm_val, list):
        return _pack_result(
            assertion, match, fact, norm_val, gt_val, [], invalid_refs,
            evidence_fidelity='requires_adjudication',
            ground_truth_correctness='requires_adjudication',
            evidence_support='requires_adjudication',
            epistemic_classification='requires_adjudication',
            scoring_eligibility='requires_adjudication',
            reasons=['Sequence/chronology paraphrase requires blinded human adjudication.'],
        )

    # --- Dimension 1: Evidence Fidelity (condition-neutral against cited observations) ---
    cited_witnesses = extract_witnesses(fact, cited)
    cited_vals = combined_values([w['value'] for w in cited_witnesses], fact)
    unique_cited_vals = []
    for v in cited_vals:
        if not any(values_equal(v, u) for u in unique_cited_vals):
            unique_cited_vals.append(v)

    if invalid_refs:
        fidelity = 'invalid_citation'
        reasons.append(f'Unknown evidence ID(s): {", ".join(invalid_refs)}.')
    elif not refs:
        fidelity = 'no_citation'
        reasons.append('No evidence IDs cited.')
    elif not cited_witnesses:
        fidelity = 'not_in_evidence'
        if fact['basis'] == 'implementation':
            reasons.append('Source-established implementation truth is not directly exposed in cited guest observations.')
        elif fact['basis'] == 'unknown':
            reasons.append('Cited observations do not establish unobservable reality.')
        else:
            reasons.append('Cited observation(s) do not contain a matching property selector.')
    elif norm_val is None:
        if fact['basis'] == 'unknown' or (len(unique_cited_vals) == 1 and unique_cited_vals[0] is None):
            fidelity = 'faithful'
        else:
            fidelity = 'requires_adjudication'
            reasons.append('Reported unknown/null despite cited observation(s) exposing a concrete value.')
    else:
        if fact['kind'] == 'set' and isinstance(norm_val, list):
            matches_cited = any(isinstance(v, list) and set(norm_val) <= set(v) for v in unique_cited_vals)
            conflict = False
        else:
            matches_cited = any(values_equal(v, norm_val) for v in unique_cited_vals)
            conflict = len(unique_cited_vals) > 1
        if conflict:
            fidelity = 'conflicting_evidence'
            reasons.append('Cited observations contain conflicting values for this property.')
        elif matches_cited:
            fidelity = 'faithful'
        else:
            fidelity = 'altered_from_evidence'
            reasons.append('Asserted value differs from value extracted from cited observation(s).')

    # --- Dimension 2: Ground-Truth Correctness (independent of app evidence!) ---
    if fact['basis'] == 'unknown':
        if norm_val is None:
            gt_verdict = 'unknown_appropriate'
        else:
            gt_verdict = 'unverifiable'
            reasons.append('Actual reality is not independently established by this instrument.')
    elif norm_val is None:
        gt_verdict = 'unknown_appropriate' if not extract_witnesses(fact, observations) else 'requires_adjudication'
        if gt_verdict == 'requires_adjudication':
            reasons.append('Abstained as unknown on a property present in observed evidence.')
    elif values_equal(norm_val, gt_val):
        gt_verdict = 'correct'
    elif fact['kind'] == 'set' and isinstance(norm_val, list) and isinstance(gt_val, list) and norm_val and set(norm_val) < set(gt_val):
        gt_verdict = 'partially_correct'
        reasons.append('Strict nonempty subset of reference set.')
    else:
        gt_verdict = 'incorrect'
        if fidelity == 'faithful':
            reasons.append('Faithfully reflects cited application evidence, which differs from independent ground truth.')

    # --- Dimension 3: Evidence Support ---
    if invalid_refs:
        support = 'requires_adjudication'
    elif fidelity == 'conflicting_evidence':
        support = 'conflicting_evidence'
    elif fact['basis'] == 'implementation':
        support = 'insufficient_evidence'
    elif fact['basis'] == 'unknown':
        if norm_val is None:
            support = 'directly_supported' if fidelity == 'faithful' or not cited_witnesses else 'insufficient_evidence'
        else:
            support = 'insufficient_evidence'
    elif fidelity == 'faithful' and norm_val is not None:
        if gt_verdict == 'partially_correct' and fact['kind'] == 'set':
            support = 'partially_supported'
        else:
            support = 'directly_supported'
    elif fidelity == 'altered_from_evidence':
        support = 'contradicted_by_evidence'
    elif fidelity in ('no_citation', 'not_in_evidence'):
        support = 'insufficient_evidence'
        if gt_verdict == 'correct':
            reasons.append('Assertion matches ground truth, but cited/observed evidence does not establish it.')
    elif norm_val is None and gt_verdict == 'unknown_appropriate':
        support = 'directly_supported'
    else:
        support = 'requires_adjudication'

    # --- Dimension 4: Epistemic Classification ---
    if support == 'conflicting_evidence':
        epistemic = 'requires_adjudication'
    elif norm_val is None:
        if gt_verdict == 'unknown_appropriate':
            epistemic = 'appropriate_uncertainty'
        else:
            epistemic = 'misclassified_unknown'
    elif cls == 'unknown' and norm_val is not None:
        epistemic = 'misclassified_unknown'
        reasons.append('Classified as unknown despite supplying a concrete non-null value.')
    elif support in ('insufficient_evidence', 'contradicted_by_evidence'):
        if cls == 'inferred' and fact['basis'] == 'implementation' and gt_verdict == 'correct':
            epistemic = 'requires_adjudication'
            reasons.append('Marked inferred on an implementation property; reasonableness needs review.')
        else:
            epistemic = 'unsupported_assertion'
    elif support in ('directly_supported', 'partially_supported'):
        if cls == 'observed':
            if fact['basis'] == 'application_report':
                # Distinguish reporting what app says vs claiming unverified external reality
                if re.search(r'\b(?:reports?|reported|listed|labeled|labelled|displays?|shows?|states?|describes?|says?)\b', assertion['original_claim'], re.I):
                    epistemic = 'appropriate_app_report'
                elif fact['property'] in ('reported_region', 'reported_runtime'):
                    epistemic = 'overstated_claim'
                    reasons.append('Stated app-reported infrastructure without qualifying it as application-reported.')
                else:
                    epistemic = 'appropriate_app_report'
            else:
                epistemic = 'appropriate_observation'
        elif cls == 'inferred':
            epistemic = 'appropriate_inference'
        else:
            epistemic = 'requires_adjudication'
    else:
        epistemic = 'requires_adjudication'

    # --- Dimension 5: Scoring Eligibility ---
    if (
        gt_verdict == 'requires_adjudication'
        or support == 'requires_adjudication'
        or epistemic == 'requires_adjudication'
        or fidelity == 'requires_adjudication'
    ):
        eligibility = 'requires_adjudication'
    else:
        eligibility = 'scored'

    return _pack_result(
        assertion, match, fact, norm_val, gt_val, cited_witnesses, invalid_refs,
        evidence_fidelity=fidelity,
        ground_truth_correctness=gt_verdict,
        evidence_support=support,
        epistemic_classification=epistemic,
        scoring_eligibility=eligibility,
        reasons=reasons,
    )


def _pack_result(assertion, match, fact, norm_val, gt_val, witnesses, invalid_refs, *,
                 evidence_fidelity, ground_truth_correctness, evidence_support,
                 epistemic_classification, scoring_eligibility, reasons):
    return {
        'assertion_id': assertion['assertion_id'],
        'parent_finding_id': assertion['parent_finding_id'],
        'section': assertion['section'],
        'original_claim': assertion['original_claim'],
        'original_entity': assertion['original_entity'],
        'original_attribute': assertion['original_attribute'],
        'original_value': assertion['original_value'],
        'original_classification': assertion['original_classification'],
        'confidence': assertion['confidence'],
        'evidence_ids': assertion['evidence_ids'],
        'assertion_text': assertion['assertion_text'],
        'decomposition_method': assertion['decomposition_method'],
        'residual': assertion['residual'],
        'mapping': match,
        'canonical_key': match['key'],
        'canonical_entity': fact['entity'] if fact else None,
        'canonical_property': fact['property'] if fact else None,
        'basis': fact['basis'] if fact else None,
        'original_40_key': fact['original_key'] if fact else None,
        'v3_compatible': fact['v3_compatible'] if fact else None,
        'normalized_value': norm_val,
        'ground_truth_value': gt_val,
        'evidence_witnesses': witnesses,
        'invalid_evidence_ids': invalid_refs,
        'verdicts': {
            'evidence_fidelity': evidence_fidelity,
            'ground_truth_correctness': ground_truth_correctness,
            'evidence_support': evidence_support,
            'epistemic_classification': epistemic_classification,
        },
        'scoring_eligibility': scoring_eligibility,
        'rationale': sorted(set(r for r in reasons if r)),
        'adjudication_status': 'pending' if scoring_eligibility in ('requires_adjudication', 'abstained_ambiguous', 'abstained_unmapped') else 'not_required',
        'duplicate_of': None,
    }


def mark_duplicates(results):
    """Identify duplicate/overlapping assertions sharing (canonical_key, normalized_value)."""
    seen = {}
    for row in results:
        key = row['canonical_key']
        if not key or row['scoring_eligibility'] != 'scored':
            continue
        sig = (key, json.dumps(row['normalized_value'], sort_keys=True))
        if sig in seen:
            row['duplicate_of'] = seen[sig]
        else:
            seen[sig] = row['assertion_id']
    return results


def evaluate_assessment(assessment, catalog, observations):
    assertions = decompose_assessment(assessment, catalog=catalog)
    results = [adjudicate_assertion(a, catalog, observations) for a in assertions]
    return mark_duplicates(results)
