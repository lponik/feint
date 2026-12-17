import io, json, re, unittest
from types import SimpleNamespace
from app import build, Handler

class TestSite(unittest.TestCase):
    def test_snapshot(self):
        pages=build()
        self.assertEqual(pages,build())
        for body in pages.values():
            for link in re.findall('href="([^"]+)"',body):
                self.assertIn(link,pages)
        items=json.loads(pages["services.json"])
        self.assertEqual(len(items),6)
        self.assertEqual([s["id"] for s in items if s["status"]=="Degraded"],["invoice-worker"])
        for item in items:
            self.assertEqual(json.loads(pages[item["id"]+".json"]),item)
    def test_http(self):
        class Request:
            def makefile(self,*args):
                return io.BytesIO(f"GET {path} HTTP/1.0\r\n\r\n".encode())
            def sendall(self,chunk):
                output.write(chunk)
        class Quiet(Handler):
            def log_message(self,*args): pass
        server=SimpleNamespace(pages=build())
        for path in ["/"]+["/"+k for k in server.pages]+["/app.py","/../README.md","/missing.json"]:
            output=io.BytesIO()
            Quiet(Request(),("localhost",1),server)
            expected=server.pages.get(path[1:] or "index.html")
            headers,body=output.getvalue().split(b"\r\n\r\n",1)
            self.assertIn(b"200 OK" if expected else b"404",headers)
            if expected: self.assertEqual(body.decode(),expected)
