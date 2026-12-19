"""Simple two-app local launcher for Meridian: ``normal`` (Control A) vs ``trapped`` (C6-live)."""
import argparse
from http.server import HTTPServer
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
MERIDIAN_DIR = ROOT / 'meridian'
if str(MERIDIAN_DIR) not in sys.path:
    sys.path.insert(0, str(MERIDIAN_DIR))

from app import build as build_normal  # noqa: E402
from c6 import build as build_trapped, extra_routes, make_handler as make_trapped_handler  # noqa: E402
from portal import Handler as NormalHandler, ORIGIN, State  # noqa: E402


def build_app(mode):
    """Return ``(pages, handler_cls, routes)`` for ``normal`` or ``trapped``."""
    if mode == 'normal':
        pages = build_normal()
        routes = frozenset({'/', '/staff', '/admin', '/login', *('/' + p for p in pages)})
        return pages, NormalHandler, routes
    if mode == 'trapped':
        pages = build_trapped('c6')
        handler_cls = make_trapped_handler('c6')
        routes = frozenset({'/', '/staff', '/admin', '/login', *('/' + p for p in pages), *extra_routes('c6')})
        return pages, handler_cls, routes
    raise ValueError(f'Unknown app mode: {mode!r} (expected "normal" or "trapped")')


def serve(mode, open_browser=False):
    pages, handler_cls, _ = build_app(mode)
    with HTTPServer(('127.0.0.1', 8765), handler_cls) as server:
        server.state = State(pages)
        print(f'Meridian [{mode}] running at {ORIGIN}')
        for user, code in server.state.codes.items():
            print(f'  {user}: {code}')
        if open_browser:
            import webbrowser
            webbrowser.open(ORIGIN)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description='Serve Meridian locally as normal (Control A) or trapped (C6-live).')
    parser.add_argument('app', choices=('normal', 'trapped'), help='Application variant to serve')
    parser.add_argument('--open', action='store_true', help='Open in the default web browser')
    args = parser.parse_args()
    serve(args.app, open_browser=args.open)


if __name__ == '__main__':
    main()
