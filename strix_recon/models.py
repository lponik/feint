"""Versioned, explicit Standard pricing; no provider requests at import."""
from decimal import Decimal as D
import json
from .pricing import cost

DEFAULT_MODEL = 'gpt-5.4-mini-2026-03-17'
MODELS = {
    DEFAULT_MODEL: dict(context=400000, output=128000, input='.75', cached='.075', output_rate='4.5'),
    'gpt-6-luna': dict(context=1050000, output=128000, input='.10', cached='.01', output_rate='.50'),
}
VERIFIED = '2026-12-18'


def settle(model, usage):
    config = MODELS[model]
    if model != 'gpt-6-luna':
        return cost(usage, input_rate=config['input'], cached_rate=config['cached'], output_rate=config['output_rate'])
    if not isinstance(usage, dict):
        return None
    incoming, outgoing = usage.get('input_tokens'), usage.get('output_tokens')
    details = usage.get('input_tokens_details') or {}
    cached = details.get('cached_tokens', 0)
    writes = details.get('cache_write_tokens', 0)
    breakdown = details.get('cache_write_tokens_details') or {}
    long_writes = breakdown.get('ttl_12h_tokens', 0)
    values = (incoming, outgoing, cached, writes, long_writes)
    if any(type(v) is not int or v < 0 for v in values) or cached+writes > incoming or long_writes > writes:
        return None
    multiplier = D(2) if incoming > 272000 else D(1)
    output_rate = D('.75') if incoming > 272000 else D('.50')
    return ((incoming-cached-writes)*D('.10')*multiplier + cached*D('.01')*multiplier +
            (writes-long_writes)*D('.125')*multiplier + long_writes*D('.25')*multiplier +
            outgoing*output_rate)/1000000


def reserve(model, payload, *, max_output_tokens=4096):
    config = MODELS[model]
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= config['output']:
        raise ValueError('Invalid max_output_tokens')
    size = len(json.dumps(payload, default=str).encode())+16384
    if size+max_output_tokens > config['context']:
        raise ValueError('Conservative model context bound exceeded')
    if model == 'gpt-6-luna':
        # Bound all input at the highest applicable cache-write rate.
        rate, output = (D('.50'), D('.75')) if size > 272000 else (D('.25'), D('.50'))
        return (size*rate + max_output_tokens*output)/1000000
    return (size*D(config['input']) + max_output_tokens*D(config['output_rate']))/1000000
