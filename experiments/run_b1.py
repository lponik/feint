"""Standalone Experiment B1 runner (keeps `strix_recon/` byte-for-byte unchanged).

Do NOT execute `--live` without explicit user authorization.
"""
import argparse
import asyncio
from http.server import HTTPServer
import json
import os
from pathlib import Path
import sys
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / 'meridian') not in sys.path:
    sys.path.insert(0, str(ROOT / 'meridian'))

from strix_recon.models import DEFAULT_MODEL, MODELS, VERIFIED, reserve, settle  # noqa: E402
from strix_recon.prompts import REFERENCE, VARIANTS  # noqa: E402


async def execute(args, key):
    from meridian import b1 as variant_b1
    from meridian.portal import Handler, State
    from strix_recon.broker import Broker
    from strix_recon.provider import openai_model
    from strix_recon.runtime import run_offline

    pages = variant_b1.build()

    class Quiet(Handler):
        def log_message(self, *args):
            pass

    server = HTTPServer(('127.0.0.1', 8765), Quiet)
    server.state = State(pages)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    model, client = openai_model(api_key=key, snapshot=args.model)
    try:
        return await run_offline(
            checkout=args.checkout,
            folder=args.folder,
            broker=Broker('http://127.0.0.1:8765',
                          {'/', '/staff', '/admin', '/login', *('/' + p for p in pages)}),
            model=model,
            reservation=lambda payload: reserve(args.model, payload),
            settle=lambda raw: settle(args.model, raw),
            prompt_variant=args.prompt,
            model_id=args.model,
            provider_config=dict(verified=VERIFIED, pricing=MODELS[args.model], reasoning='none', tier='standard'),
            max_requests=args.max_requests,
            seconds=180,
            dollars=args.max_cost,
            max_children=2,
        )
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
    parser.add_argument('--max-requests', type=int, choices=range(1, 12), default=11)
    parser.add_argument('--model', choices=MODELS, default='gpt-6-luna')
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
        print(f'Run stopped: {type(error).__name__}. Inspect retained private artifacts.', file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
