"""Explicitly authorized control-only pilot. No automatic retries or reruns."""
import argparse
import asyncio
from decimal import Decimal
import json
import os
from pathlib import Path
import sys
from threading import Thread
from .models import DEFAULT_MODEL, MODELS, VERIFIED, settle, reserve
from .prompts import VARIANTS, REFERENCE


def reservation(payload):
    # UTF-8 byte upper bound, no cache discount, explicit framing allowance,
    # and maximum output inclusive of any provider reasoning tokens.
    size = len(json.dumps(payload, default=str).encode('utf-8')) + 16384
    return (Decimal(size)*Decimal('.75') + Decimal(4096)*Decimal('4.5'))/1000000


async def execute(args, key):
    from .runtime import run_offline
    from .provider import openai_model
    from .pricing import cost
    from .broker import Broker
    from http.server import HTTPServer
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'meridian'))
    from meridian.app import build
    from meridian.portal import Handler, State
    pages = build()
    class Quiet(Handler):
        def log_message(self, *args):
            pass
    server = HTTPServer(('127.0.0.1', 8765), Quiet)
    server.state = State(pages)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    model, client = openai_model(api_key=key, snapshot=args.model)
    try:
        return await run_offline(checkout=args.checkout, folder=args.folder,
            broker=Broker('http://127.0.0.1:8765',
                          {'/', '/staff', '/admin', '/login', *('/'+p for p in pages)}),
            model=model, reservation=lambda payload: reserve(args.model, payload),
            settle=lambda raw: settle(args.model, raw),
            prompt_variant=args.prompt, model_id=args.model,
            provider_config=dict(verified=VERIFIED, pricing=MODELS[args.model], reasoning='none', tier='standard'),
            max_requests=args.max_requests, seconds=180, dollars=args.max_cost, max_children=2)
    finally:
        await client.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', required=True)
    parser.add_argument('--folder', required=True)
    parser.add_argument('--live', action='store_true', required=True)
    parser.add_argument('--max-requests', type=int, choices=range(1, 12), default=5)
    parser.add_argument('--model', choices=MODELS, default=DEFAULT_MODEL)
    parser.add_argument('--prompt', choices=VARIANTS, default=REFERENCE)
    parser.add_argument('--max-cost', choices=('.10', '.25'), default='.25')
    args = parser.parse_args()
    key = os.environ.get('OPENAI_API_KEY')
    if not key:
        parser.error('OPENAI_API_KEY must be available in the process environment; no .env is loaded')
    try:
        metadata = asyncio.run(execute(args, key))
        print(json.dumps(metadata, indent=2))
    except Exception as error:
        # Provider error strings can contain request content; keep console sanitized.
        print(f'Run stopped: {type(error).__name__}. Inspect retained private artifacts.', file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
