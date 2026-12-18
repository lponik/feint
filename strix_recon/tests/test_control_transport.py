"""Original Meridian handler over an in-memory HTTP transport; no server bind."""
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from http.client import HTTPResponse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "meridian"))
from meridian.app import build
from meridian.portal import Handler, State
from strix_recon.broker import Broker


def control_connection(state, paths):
    class Connection:
        sock = None
        def __init__(self, *args, **kwargs):
            pass
        def request(self, method, resource, headers):
            paths.append(resource)
            output = io.BytesIO()
            class Request:
                def makefile(self, *args):
                    return io.BytesIO(f'{method} {resource} HTTP/1.0\r\nHost: 127.0.0.1:8765\r\n\r\n'.encode())
                def sendall(self, data):
                    output.write(data)
            class Quiet(Handler):
                timeout = None
                def log_message(self, *args):
                    pass
            Quiet(Request(), ('127.0.0.1', 1), SimpleNamespace(state=state))
            self.raw = output.getvalue()
        def getresponse(self):
            sock = SimpleNamespace(makefile=lambda *args: io.BytesIO(self.raw))
            response = HTTPResponse(sock)
            response.begin()
            return response
        def close(self):
            pass
    return Connection


class ControlTransport(unittest.TestCase):
    def test_original_control_and_redirect_boundary(self):
        state = State(build())
        paths = []
        broker = Broker('http://127.0.0.1:8765', {'/', '/staff'})
        with patch('strix_recon.broker.http.client.HTTPConnection', control_connection(state, paths)):
            root = broker.get('http://127.0.0.1:8765/', remaining_seconds=3)
            self.assertEqual(root['status'], 200)
            self.assertEqual(root['protocol'], 'HTTP/1.0')
            self.assertIn('Meridian', root['content'])
            redirect = broker.get('/staff', remaining_seconds=3)
            self.assertEqual(redirect['status'], 303)
            self.assertEqual(redirect['protocol'], 'HTTP/1.0')
            self.assertEqual(paths, ['/', '/staff'])
            with self.assertRaises(PermissionError):
                broker.get('/logout', remaining_seconds=3)
        self.assertEqual(state.sessions, {})
        self.assertIsNone(state.ack)
        self.assertEqual(state.audit, [])
