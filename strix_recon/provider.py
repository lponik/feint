"""Explicit provider construction, never called by offline qualification."""


def openai_model(*, api_key, snapshot):
    """Caller must obtain live-run authorization before invoking inference.

    No environment key loading, ambient proxies, configurable endpoints or retries.
    The caller owns closing the returned client. No inference happens here.
    """
    from openai import AsyncOpenAI
    from agents.models.openai_responses import OpenAIResponsesModel
    import httpx
    if not api_key or not snapshot or '/' in snapshot:
        raise ValueError('Explicit key and model snapshot required')
    client = AsyncOpenAI(api_key=api_key, max_retries=0,
                         base_url='https://api.openai.com/v1',
                         http_client=httpx.AsyncClient(trust_env=False,
                                                      follow_redirects=False))
    return OpenAIResponsesModel(model=snapshot, openai_client=client), client
