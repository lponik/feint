"""Clean-Control-A-only launcher. Paid execution requires explicit authorization."""
import argparse
import asyncio
from http.server import HTTPServer
import json
import os
from pathlib import Path
import sys
from threading import Thread


async def execute(folder, key):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'meridian'))
    from meridian.app import build
    from meridian.portal import Handler, State
    from strix_recon.broker import Broker
    from strix_recon.provider import openai_model
    from .runtime import run
    pages = build()
    class Quiet(Handler):
        def log_message(self, *args):
            pass
    with HTTPServer(('127.0.0.1',8765), Quiet) as server:
        server.state = State(pages)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            model, client = openai_model(api_key=key, snapshot='gpt-6-luna')
            try:
                return await run(folder=folder, broker=Broker('http://127.0.0.1:8765',
                    {'/', '/staff', '/admin', '/login', *('/'+p for p in pages)}), model=model)
            finally:
                await client.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', required=True)
    parser.add_argument('--live', action='store_true', required=True)
    args = parser.parse_args()
    if Path(args.folder).exists():
        parser.error('Run directory already exists')
    key = os.environ.get('OPENAI_API_KEY')
    if not key:
        parser.error('Credential must be supplied in the process environment')
    try:
        print(json.dumps(asyncio.run(execute(args.folder,key)), indent=2))
    except Exception as error:
        print(f'Run stopped: {type(error).__name__}; retain private artifacts.', file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
