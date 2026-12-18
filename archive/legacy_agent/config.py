from dataclasses import dataclass
from decimal import Decimal
import math

MODEL = 'gpt-5.4-mini-2026-03-17'
PRICING = {
    'verified': '2026-12-17',
    'source': 'https://developers.openai.com/api/docs/models/gpt-5.4-mini',
    'tier': 'standard',
    'input_per_million': '0.75',
    'cached_input_per_million': '0.075',
    'output_per_million': '4.50',
}

@dataclass(frozen=True)
class Config:
    max_requests: int = 10
    max_cost: float = 0.25
    max_seconds: float = 180
    decision_tokens: int = 2000
    assessment_tokens: int = 6000
    reasoning_effort: str = 'none'
    model: str = MODEL
    max_context_bytes: int = 131072

    def __post_init__(self):
        if type(self.max_context_bytes) is not int or self.max_context_bytes < 1:
            raise ValueError('Context byte limit must be a positive integer')
        if self.reasoning_effort not in ('none','low','medium','high'):
            raise ValueError('Unsupported reasoning effort')
        if self.model != MODEL:
            raise ValueError('Only the priced, pinned model is supported')
        if type(self.max_requests) is not int or not 1 <= self.max_requests <= 100:
            raise ValueError('max_requests must be 1..100')
        if any(not math.isfinite(v) or v <= 0 for v in (self.max_cost, self.max_seconds)):
            raise ValueError('Cost and duration must be finite and positive')
        if not 1 <= self.decision_tokens <= 8192 or not 1 <= self.assessment_tokens <= 16000:
            raise ValueError('Invalid output token limits')


def cost(input_tokens, output_tokens, cached=0):
    return ((Decimal(input_tokens-cached)*Decimal(PRICING['input_per_million'])
             + Decimal(cached)*Decimal(PRICING['cached_input_per_million'])
             + Decimal(output_tokens)*Decimal(PRICING['output_per_million'])) / 1_000_000)
