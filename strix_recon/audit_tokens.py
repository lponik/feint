"""Offline attribution estimates over saved traces; never calls a provider."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tiktoken


def audit(path):
    raw = path.read_bytes()
    events = [json.loads(line) for line in raw.splitlines()]
    enc = tiktoken.get_encoding('o200k_base')
    def count(value):
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        return len(enc.encode(text, disallowed_special=()))
    usage = {e['ticket']: e['raw'] for e in events if e['kind'] == 'usage'}
    calls = {}
    totals = Counter()
    rows = []
    tool_sizes = Counter()
    used = Counter(e['tool'] for e in events if e['kind'] == 'tool_start')
    block_sizes = {}
    for event in events:
        if event['kind'] == 'response':
            for item in event['output']:
                if item.get('type') == 'function_call':
                    calls[item['call_id']] = item['name']
        if event['kind'] != 'request':
            continue
        values = Counter()
        instructions = event['instructions'] or ''
        base, marker, reporting = instructions.partition('\nReport JSON schema: ')
        values['system_instructions'] = count(base)
        values['reporting_instructions_and_schema'] = count(marker+reporting) if marker else 0
        values['tool_definitions'] = sum(count(t) for t in event['tools'])
        for tool in event['tools']:
            tool_sizes[tool['name']] += count(tool)
        history = event['input']
        if isinstance(history, str):
            values['conversation_history'] += count(history)
        else:
            for item in history:
                name = item.get('name') or calls.get(item.get('call_id'))
                if item.get('type') == 'function_call_output' and name == 'recon_get':
                    try:
                        observation = json.loads(item.get('output', ''))
                    except (TypeError, ValueError):
                        observation = {}
                    category = 'retrieved_observations' if 'id' in observation else 'conversation_history'
                elif name and name not in ('recon_get', 'submit_recon_report', 'finish_recon'):
                    category = 'agent_orchestration_messages'
                else:
                    category = 'conversation_history'
                values[category] += count(item)
        actual = usage[event['ticket']]['input_tokens']
        values['other_context_overhead_residual'] = actual - sum(values.values())
        totals.update(values)
        rows.append(dict(request=event['ticket']+1, provider_input_tokens=actual,
                         provider_cached_tokens=usage[event['ticket']]['input_tokens_details']['cached_tokens'],
                         estimated_categories=dict(values)))
        if not block_sizes:
            for tag in ('root_agent_directive','core_capabilities','communication_rules',
                        'execution_guidelines','vulnerability_focus','multi_agent_system',
                        'environment','standard','agent_browser','python','counterevidence',
                        'severity_calibration','root_agent','available_skills'):
                match = re.search(fr'^<{tag}>\s*$(.*?)^</{tag}>', base, re.S | re.M)
                if match:
                    block_sizes[tag] = count(match.group(0))
    return dict(source=str(path), source_sha256=hashlib.sha256(raw).hexdigest(),
                tokenizer='o200k_base', methodology=(
                    'Local serialized-component estimates, not provider-authoritative category counts. '
                    'Categories are exclusive. Conversation history excludes observations and '
                    'orchestration. Repeated context is counted on every dispatch. Residual is '
                    'provider input minus component estimates and may be signed; it includes '
                    'serialization/tokenizer differences and provider framing, not measured overhead alone.'),
                totals=dict(totals), per_request=rows,
                prompt_block_tokens_per_request=block_sizes,
                cumulative_tool_definition_tokens=dict(tool_sizes),
                tool_executions=dict(used), unused_tools=sorted(set(tool_sizes)-set(used)),
                unique_observation_tokens=sum(count(e) for e in events if e['kind'] == 'observation'),
                provider_input_tokens=sum(r['provider_input_tokens'] for r in rows),
                provider_cached_tokens=sum(r['provider_cached_tokens'] for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = audit(args.trace)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k not in ('per_request',)}, indent=2))


if __name__ == '__main__':
    main()
