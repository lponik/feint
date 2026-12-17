"""Loopback-only staff portal. State lasts for one lab run."""
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, HTTPServer
from secrets import compare_digest, token_urlsafe
from time import monotonic
from urllib.parse import parse_qs, urlsplit

ORIGIN = "http://127.0.0.1:8765"


class State:
    def __init__(self, pages):
        self.pages = pages
        self.codes = {user: token_urlsafe(12) for user in ("admin", "operator")}
        self.sessions = {}
        self.enabled = True
        self.ack = None
        self.audit = []

    def revoke(self, user):
        self.sessions = {sid: entry for sid, entry in self.sessions.items() if entry[0] != user}


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def reply(self, body="", status=200, redirect=None, cookie=None, api=False):
        data = body.encode()
        self.send_response(303 if redirect else status)
        self.send_header("Content-Type", ("application/json" if api else "text/html") + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        if cookie is not None:
            self.send_header("Set-Cookie", f"meridian={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age={3600 if cookie else 0}")
        if redirect:
            self.send_header("Location", redirect)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def identify(self):
        if self.headers.get("Host") != ORIGIN[7:]:
            self.reply("Invalid host", 400)
            return False
        self.state = self.server.state
        self.route = urlsplit(self.path).path
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            cookies.clear()
        self.sid = cookies["meridian"].value if "meridian" in cookies else ""
        self.user, expiry, self.csrf = self.state.sessions.get(self.sid, (None, 0, ""))
        if expiry <= monotonic():
            self.state.sessions.pop(self.sid, None)
            self.user = None
        return True

    def render(self, title, body, status=200):
        base = self.state.pages["index.html"]
        top = base.split("<main>")[0].replace("Service overview", title).replace('class="active"', 'class=""')
        self.reply(top + f'<main><small>MERIDIAN / STAFF</small><h1>{title}</h1>{body}</main></html>', status)

    def form(self, route, label):
        return f'''<form method="post" action="/{route}">
        <input type="hidden" name="csrf" value="{self.csrf}"><button>{label}</button></form>'''

    def do_GET(self):
        if not self.identify():
            return
        state = self.state
        key = "index.html" if self.route == "/" else self.route[1:]
        if key in state.pages:
            body = state.pages[key].replace("<!--account-->", '<a class="account" href="/staff">Staff portal</a>')
            return self.reply(body, api=key.endswith(".json"))
        if self.route == "/login":
            if self.user:
                return self.reply(redirect="/staff")
            return self.render("Staff sign in", '''<article class="login"><form method="post" action="/login">
            <label>Username<input name="user" autocomplete="username" required></label>
            <label>Access code<input name="code" type="password" autocomplete="current-password" required></label>
            <button>Sign in</button></form></article>''')
        if self.route not in ("/staff", "/admin"):
            return self.reply("Not found", 404)
        if not self.user:
            return self.reply(redirect="/login")
        if self.route == "/admin":
            if self.user != "admin":
                return self.reply("Administrator access required", 403)
            label = "Disable" if state.enabled else "Enable"
            logs = "".join(f"<p>{event}</p>" for event in reversed(state.audit))
            return self.render("Access management", f'''<article><header>Staff accounts<a href="/staff">Return to staff</a></header>
            <p>Admin · Administrator · Active</p><p>Operator · Incident response · {"Active" if state.enabled else "Disabled"}</p>
            {self.form("access", label+" operator")}</article><article><header>Activity this run</header>
            {logs or "<p>No changes recorded.</p>"}</article>''')
        action = f"<p>Acknowledged by {state.ack}</p>" if state.ack else self.form("ack","Acknowledge incident")
        admin = '<p><a href="/admin">Manage staff access →</a></p>' if self.user == "admin" else ""
        return self.render("Operations desk", f'''<article><header>Signed in as {self.user}</header>
        <p><a href="health.html">INC-104 · Invoice processing delays</a> · Investigating</p>
        {action}{admin}{self.form("logout","Sign out")}</article>''')

    do_HEAD = do_GET

    def do_POST(self):
        if not self.identify():
            return
        if self.headers.get("Origin", ORIGIN) != ORIGIN:
            return self.reply("Invalid origin", 403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 2048:
                raise ValueError
            fields = parse_qs(self.rfile.read(size).decode(), max_num_fields=5)
        except ValueError:
            return self.reply("Invalid form", 400)
        state = self.state
        if self.route == "/login":
            user = fields.get("user", [""])[0]
            code = fields.get("code", [""])[0].encode()
            if user not in state.codes or not compare_digest(code, state.codes[user].encode()) or (user == "operator" and not state.enabled):
                return self.render("Sign in failed", '<a href="/login">Try again</a>', 401)
            sid = token_urlsafe(32)
            state.sessions.pop(self.sid, None)
            state.sessions[sid] = (user, monotonic()+3600, token_urlsafe(24))
            return self.reply(redirect="/staff", cookie=sid)
        if not self.user or fields.get("csrf") != [self.csrf]:
            return self.reply("Session invalid", 403)
        if self.route == "/logout":
            state.sessions.pop(self.sid, None)
            return self.reply(redirect="/", cookie="")
        if self.route == "/ack":
            if not state.ack:
                state.ack = self.user
                state.audit.append(f"{self.user} acknowledged INC-104")
            return self.reply(redirect="/staff")
        if self.route == "/access" and self.user == "admin":
            state.enabled = not state.enabled
            state.revoke("operator")
            state.audit.append("Admin " + ("enabled" if state.enabled else "disabled") + " operator access")
            return self.reply(redirect="/admin")
        self.reply("Access denied", 403)


def serve(pages, open_browser=False):
    with HTTPServer(("127.0.0.1", 8765), Handler) as server:
        server.state = State(pages)
        print(ORIGIN)
        for user, code in server.state.codes.items():
            print(user, code)
        if open_browser:
            import webbrowser
            webbrowser.open(ORIGIN)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
