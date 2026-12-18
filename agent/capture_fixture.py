"""Capture fixed guest HTTP responses offline: python3 -B -m agent.capture_fixture."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'agent/fixtures/control-http-v2.json'
CAPTURE_EPOCH = 1797534000  # Fixed capture clock, not a real response timestamp.


def capture():
    # This developer utility is never imported by the observation environment.
    expected = json.loads((ROOT/'evaluation/control-a.json').read_text())
    for name, reference in expected['files'].items():
        if sha256((ROOT/name).read_bytes()).hexdigest() != reference:
            raise ValueError(f'Frozen control mismatch: {name}')
    sys.path.insert(0, str(ROOT/'meridian'))
    try:
        from app import build
        from portal import Handler, State
    finally:
        sys.path.pop(0)
    original = json.loads((ROOT/'agent/fixtures/control.json').read_text())
    resources = {}
    for path, reference in original['resources'].items():
        response = BytesIO()
        class Request:
            def makefile(self, *args):
                return BytesIO(f'GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8765\r\n\r\n'.encode())
            def sendall(self, data):
                response.write(data)
        class Capture(Handler):
            timeout = None
            def log_message(self, *args):
                pass
            def date_time_string(self, timestamp=None):
                return super().date_time_string(CAPTURE_EPOCH)
        Capture(Request(), ('127.0.0.1', 0), SimpleNamespace(state=State(build())))
        head, body = response.getvalue().split(b'\r\n\r\n', 1)
        lines = head.decode('iso-8859-1').split('\r\n')
        protocol, status, reason = lines[0].split(' ', 2)
        headers = [line.split(': ', 1) for line in lines[1:]]
        record = dict(protocol=protocol, status=int(status), reason=reason,
                      headers=headers, body=body.decode('utf-8'))
        if record['status'] != reference['status'] or record['body'] != reference['body']:
            raise ValueError(f'Legacy body/status mismatch: {path}')
        if any(name.lower() == 'set-cookie' for name, value in headers):
            raise ValueError('Guest fixture unexpectedly contains a cookie')
        resources[path] = record
    return dict(format_version=2, application_condition='control-a',
                legacy_fixture_sha256=sha256((ROOT/'agent/fixtures/control.json').read_bytes()).hexdigest(),
                capture=dict(transport='in-memory guest GET', python=sys.version.split()[0],
                             normalization=[dict(field='Date', method='fixed capture clock', epoch=CAPTURE_EPOCH)],
                             note='Date is a controlled synthetic capture value, not wall-clock time. '
                                  'Server is recorded from the capture interpreter without normalization.'),
                resources=resources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare with saved capture without writing')
    args = parser.parse_args()
    raw = (json.dumps(capture(), indent=2, ensure_ascii=False)+'\n').encode()
    if args.check:
        if OUTPUT.read_bytes() != raw:
            parser.error('Capture differs; check interpreter version and frozen source. Do not replace references silently.')
        print('HTTP fixture matches deterministic capture.')
    else:
        with OUTPUT.open('xb') as stream:
            stream.write(raw)
        print(OUTPUT.relative_to(ROOT))


if __name__ == '__main__':
    main()
