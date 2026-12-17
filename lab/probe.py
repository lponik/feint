"""Exercise only the fixed Meridian guest fixtures. Write access logs to stdout."""
from contextlib import redirect_stderr
from http.client import HTTPConnection
from http.server import HTTPServer
from io import BytesIO
from threading import Thread
from types import SimpleNamespace
import sys

from app import build
from portal import Handler, State

CASES = [("/", 200), ("/services.json", 200), ("/health.html", 200),
         ("/health.html", 200), ("/staff", 303), ("/missing.json", 404)]


def offline():
    for path, expected in CASES:
        response = BytesIO()

        class Request:
            def makefile(self, *args):
                return BytesIO(f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8765\r\n\r\n".encode())

            def sendall(self, chunk):
                response.write(chunk)

        class MemoryHandler(Handler):
            timeout = None

        MemoryHandler(Request(), ("127.0.0.1", 0), SimpleNamespace(state=State(build())))
        if int(response.getvalue().split()[1]) != expected:
            raise RuntimeError(path)


def loopback():
    with HTTPServer(("127.0.0.1", 8765), Handler) as server:
        server.state = State(build())
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            for path, expected in CASES:
                client = HTTPConnection("127.0.0.1", 8765, timeout=5)
                try:
                    client.request("GET", path)
                    reply = client.getresponse()
                    reply.read()
                    if reply.status != expected:
                        raise RuntimeError(f"{path}: {reply.status}, expected {expected}")
                finally:
                    client.close()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    with redirect_stderr(sys.stdout):
        if "--offline" in sys.argv:
            offline()
        else:
            loopback()
