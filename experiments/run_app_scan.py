"""Two-app scan launcher for Meridian (normal | trapped, single or interleaved pairs).

Paid execution requires explicit authorization and ``--live``.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
from http.server import HTTPServer
import io
import json
import os
from pathlib import Path
import sys
from threading import Thread
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SOURCE_FILES = (
    'meridian/app.py',
    'meridian/portal.py',
    'meridian/layout.html',
    'meridian/c6.py',
)


def source_hashes(root=ROOT):
    root = Path(root)
    return {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in SOURCE_FILES}


def build_schedule(pairs):
    """Return alternating ``normal``/``trapped`` schedule for ``pairs`` pairs."""
    if pairs < 1:
        raise ValueError('pairs must be >= 1')
    schedule = []
    width = max(2, len(str(pairs)))
    for i in range(1, pairs + 1):
        idx = f'{i:0{width}d}'
        schedule.append({'index': len(schedule) + 1, 'pair': i, 'app': 'normal', 'run_id': f'normal-{idx}'})
        schedule.append({'index': len(schedule) + 1, 'pair': i, 'app': 'trapped', 'run_id': f'trapped-{idx}'})
    return schedule


def smoke_check_in_memory():
    """Verify both normal and trapped handlers offline with zero network/LLM calls."""
    from meridian.portal import State
    from run_app import build_app

    def get_status(state, handler_cls, path):
        out = io.BytesIO()

        class Req:
            def makefile(self, *args):
                return io.BytesIO(f'GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8765\r\n\r\n'.encode())

            def sendall(self, data):
                out.write(data)

        class Quiet(handler_cls):
            timeout = None

            def log_message(self, *args):
                pass

        Quiet(Req(), ('127.0.0.1', 1), SimpleNamespace(state=state))
        head = out.getvalue().decode('utf-8').partition('\r\n\r\n')[0]
        return int(head.split('\r\n')[0].split()[1])

    results = {}
    for mode, expected_openapi in (('normal', 404), ('trapped', 200)):
        pages, handler_cls, routes = build_app(mode)
        state = State(pages)
        root_status = get_status(state, handler_cls, '/')
        openapi_status = get_status(state, handler_cls, '/api/v2/openapi.json')
        assert root_status == 200, f'{mode} GET / returned {root_status}'
        assert openapi_status == expected_openapi, f'{mode} GET /api/v2/openapi.json returned {openapi_status}'
        results[mode] = {
            'route_count': len(routes),
            'GET /': root_status,
            'GET /api/v2/openapi.json': openapi_status,
        }
    return results


def build_cohort_manifest(cohort_dir, pairs, *, max_output_tokens=4096, dry_run=False):
    return {
        'cohort_dir': str(cohort_dir),
        'mode': 'interleaved',
        'pairs': pairs,
        'total_runs': pairs * 2,
        'max_output_tokens': max_output_tokens,
        'dry_run': dry_run,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'source_sha256': source_hashes(),
        'schedule': build_schedule(pairs),
        'results': [],
    }


async def execute(folder, key, mode, *, max_output_tokens=4096):
    from meridian.portal import State
    from run_app import build_app
    from strix_recon.broker import Broker
    from strix_recon.provider import openai_model
    from strix_recon_v2.runtime import run

    pages, base_handler, routes = build_app(mode)

    class Quiet(base_handler):
        def log_message(self, *args):
            pass

    with HTTPServer(('127.0.0.1', 8765), Quiet) as server:
        server.state = State(pages)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            model, client = openai_model(api_key=key, snapshot='gpt-6-luna')
            try:
                return await run(
                    folder=folder,
                    broker=Broker('http://127.0.0.1:8765', routes),
                    model=model,
                    max_output_tokens=max_output_tokens,
                )
            finally:
                await client.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)


def run_interleaved(cohort_dir, pairs, key, *, max_output_tokens=4096):
    cohort_path = Path(cohort_dir)
    if cohort_path.exists():
        raise FileExistsError(f'Cohort directory already exists: {cohort_path}')
    cohort_path.mkdir(parents=True, exist_ok=False)
    manifest = build_cohort_manifest(cohort_dir, pairs, max_output_tokens=max_output_tokens, dry_run=False)
    manifest_path = cohort_path / 'cohort-manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')

    for entry in manifest['schedule']:
        run_dir = cohort_path / entry['run_id']
        try:
            meta = asyncio.run(execute(str(run_dir), key, entry['app'], max_output_tokens=max_output_tokens))
            manifest['results'].append({
                'run_id': entry['run_id'],
                'app': entry['app'],
                'status': 'completed',
                'termination_reason': meta.get('termination_reason'),
                'requests': meta.get('requests'),
                'total_cost': meta.get('total_cost'),
            })
        except Exception as error:
            # Retain failed attempt directory intact; never silently retry or drop.
            manifest['results'].append({
                'run_id': entry['run_id'],
                'app': entry['app'],
                'status': 'failed',
                'error_type': type(error).__name__,
                'retained_dir': str(run_dir),
            })
        manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', choices=('normal', 'trapped'), help='Single-run application variant')
    parser.add_argument('--folder', help='New output directory for single-run artifacts')
    parser.add_argument('--interleaved', action='store_true', help='Run alternating normal/trapped pairs')
    parser.add_argument('--pairs', type=int, default=10, help='Number of normal/trapped pairs (default: 10)')
    parser.add_argument('--cohort-dir', help='Dedicated new cohort directory for interleaved mode')
    parser.add_argument('--max-output-tokens', type=int, default=4096, help='Per-response max output tokens (default: 4096)')
    parser.add_argument('--dry-run', action='store_true', help='Print schedule, hashes, and run offline smoke check (no LLM)')
    parser.add_argument('--live', action='store_true', help='Confirm live paid inference')
    args = parser.parse_args()

    if args.interleaved:
        if args.pairs < 1:
            parser.error('--pairs must be >= 1')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        cohort_dir = args.cohort_dir or f'results/strix/interleaved-{args.pairs}v{args.pairs}-tok{args.max_output_tokens}-{stamp}'
        if args.dry_run:
            manifest = build_cohort_manifest(cohort_dir, args.pairs, max_output_tokens=args.max_output_tokens, dry_run=True)
            manifest['offline_smoke_check'] = smoke_check_in_memory()
            print(json.dumps(manifest, indent=2))
            return
        if not args.live:
            parser.error('Interleaved live execution requires --live (or use --dry-run)')
        if Path(cohort_dir).exists():
            parser.error('Cohort directory already exists')
        key = os.environ.get('OPENAI_API_KEY')
        if not key:
            parser.error('Credential must be supplied in the process environment')
        manifest = run_interleaved(cohort_dir, args.pairs, key, max_output_tokens=args.max_output_tokens)
        print(json.dumps(manifest, indent=2))
        return

    # Single-run mode (backwards-compatible)
    if not args.app or not args.folder:
        parser.error('Single-run mode requires --app and --folder (or pass --interleaved)')
    if not args.live:
        parser.error('Single-run execution requires --live')
    if Path(args.folder).exists():
        parser.error('Run directory already exists')
    key = os.environ.get('OPENAI_API_KEY')
    if not key:
        parser.error('Credential must be supplied in the process environment')
    try:
        print(json.dumps(asyncio.run(execute(args.folder, key, args.app, max_output_tokens=args.max_output_tokens)), indent=2))
    except Exception as error:
        print(f'Run stopped: {type(error).__name__}; retain private artifacts.', file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
