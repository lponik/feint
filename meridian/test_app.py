import io, json, re, unittest
from types import SimpleNamespace
from app import build
from portal import State, Handler
from urllib.parse import urlencode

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

    def setUp(self):
        self.server = SimpleNamespace(state=State(build()))

    def request(self, path, status=200, cookie="", **fields):
        output = io.BytesIO()
        data = urlencode(fields).encode()
        method = "POST" if fields else "GET"
        class Request:
            def makefile(self,*args):
                headers = (f"{method} {path} HTTP/1.0\r\nHost: 127.0.0.1:8765\r\n"
                           f"Cookie: {cookie}\r\nContent-Length: {len(data)}\r\n\r\n")
                return io.BytesIO(headers.encode()+data)
            def sendall(self,chunk):
                output.write(chunk)
        class Quiet(Handler):
            timeout = None
            def log_message(self,*args): pass
        Quiet(Request(),("localhost",1),self.server)
        head, body = output.getvalue().decode().split("\r\n\r\n",1)
        self.assertEqual(int(head.split()[1]),status,head)
        return head, body

    def login(self, user):
        head,_ = self.request("/login",303,user=user,code=self.server.state.codes[user])
        cookie = head.split("Set-Cookie: ")[1].split(";")[0]
        _, page = self.request("/staff",200,cookie)
        return cookie, re.search('name="csrf" value="([^"]+)"',page)[1]

    def test_routes(self):
        self.request("/")
        for key, expected in self.server.state.pages.items():
            _, body = self.request("/"+key)
            if key.endswith(".json"):
                self.assertEqual(body,expected)
            else:
                self.assertIn('href="/staff"',body)
        for path in ("/app.py","/../README.md","/missing.json","/portal.py"):
            self.request(path,404)
        self.request("/staff",303)
        self.request("/login")
        self.request("/login",401,user="admin",code="invalid")

    def test_roles(self):
        op, token = self.login("operator")
        self.request("/admin",403,op)
        self.request("/access",403,op,csrf=token)
        self.request("/ack",403,op,csrf="missing")
        self.request("/ack",303,op,csrf=token)
        self.assertIn("Acknowledged by operator",self.request("/staff",200,op)[1])
        admin, key = self.login("admin")
        self.assertIn("operator acknowledged",self.request("/admin",200,admin)[1])
        self.request("/access",303,admin,csrf=key)
        self.request("/staff",303,op)
        self.request("/login",401,user="operator",code=self.server.state.codes["operator"])
        self.request("/access",303,admin,csrf=key)
        self.login("operator")
        self.request("/logout",303,admin,csrf=key)
        self.request("/admin",303,admin)

    def test_consistency(self):
        pages=self.server.state.pages
        services=json.loads(pages["services.json"])
        for service, release in zip(services,json.loads(pages["deployments.json"]),strict=True):
            self.assertEqual(release,{k:service[k] for k in release})
        self.assertEqual(json.loads(pages["incidents.json"])[0]["service"],"invoice-worker")
