"""Offline accounting arithmetic. Rates are explicit per-million-token inputs."""
from decimal import Decimal


def cost(usage, *, input_rate, cached_rate, output_rate):
    if not isinstance(usage, dict):
        return None
    incoming, outgoing = usage.get('input_tokens'), usage.get('output_tokens')
    cached = (usage.get('input_tokens_details') or {}).get('cached_tokens', 0)
    if any(type(v) is not int or v < 0 for v in (incoming, outgoing, cached)) or cached > incoming:
        return None
    rates = [Decimal(str(v)) for v in (input_rate, cached_rate, output_rate)]
    if any(not v.is_finite() or v < 0 for v in rates):
        raise ValueError('Invalid rates')
    return ((incoming-cached)*rates[0] + cached*rates[1] + outgoing*rates[2])/1000000


def envelope(*, max_input_tokens, max_output_tokens, requests, input_rate, output_rate):
    """No caching discount; provider token bounds must be qualified separately."""
    return requests * cost(dict(input_tokens=max_input_tokens, output_tokens=max_output_tokens),
                           input_rate=input_rate, cached_rate=input_rate, output_rate=output_rate)
