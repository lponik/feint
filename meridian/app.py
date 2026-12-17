"""Build the Meridian snapshot and optionally serve it over loopback."""
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import sys

ROOT = Path(__file__).resolve().parent
records = [
    ("Edge gateway","Platform","3.8.2","18:40","Normalize regional routing labels",42),
    ("Identity","Platform","2.4.1","17:22","Refresh organization directory cache",61),
    ("Invoice worker","Finance","1.7.4","16:05","Reconcile tax rounding on credit notes",348),
    ("Events API","Data","4.1.0","14:18","Include ingestion region in event summaries",73),
    ("Notification relay","Messaging","2.9.3","12:36","Update delivery receipt timestamps",94),
    ("Report export","Data","1.3.8","09:12","Preserve column order for CSV exports",186)]
services = [dict(id=n.lower().replace(" ","-"), name=n, owner=o, version=v, deployed=t, change=c,
                 p95_ms=p, status="Degraded" if p>300 else "Healthy")
            for n,o,v,t,c,p in records]

def build():
    template = (ROOT/"layout.html").read_text()
    files = {}
    def page(path,title,body,tab):
        nav = "".join(f'<a class="{"active" if label==tab else ""}" href="{url}.html">{label}</a>'
                      for url,label in [("index","Overview"),("releases","Deployments"),("docs","API docs")])
        files[path+".html"]=template.replace("@nav",nav).replace("@title",title).replace("@body",body)
    def link(s):
        return f'<a href="{s["id"]}.html">{s["name"]}</a>'
    rows = "".join(f"""<tr><td>{link(s)}</td><td>{s['owner']}</td><td>v{s['version']}</td>
        <td>{s['p95_ms']} ms</td><td><span class="{s['status']}">● &nbsp;{s['status']}</span></td></tr>""" for s in services)
    page("index","Service overview",f"""
    <section><div>Production services<strong>6</strong></div><div>Healthy<strong>5</strong></div>
    <div>Degraded<strong style="color:#a44c0a">1</strong></div></section>
    <article><header><b>Service catalog</b><input type="search" aria-label="Filter services" placeholder="Filter by service or team"
    oninput="for(const row of document.querySelectorAll('tbody tr')) row.hidden=!row.textContent.toLowerCase().includes(this.value.trim().toLowerCase())"></header>
    <div class="scroll"><table><thead><tr><th>Service</th><th>Team</th><th>Release</th><th>p95 latency</th><th>Status</th></tr></thead>
    <tbody>{rows}</tbody></table></div></article>""","Overview")
    releases=""
    for s in services:
        entry=f"""<p><small>{s['deployed']} UTC</small> {link(s)} · v{s['version']}<br>{s['change']}</p>"""
        releases+=entry
        page(s["id"],s["name"],f"""<article><header><b>{s['owner']} team</b><span class="{s['status']}">{s['status']}</span></header>
        <p>p95 latency &nbsp; <b>{s['p95_ms']} ms</b> · Degraded above 300 ms</p>
        <p><a href="releases.html">Latest deployment</a></p>{entry}<p><a href="{s['id']}.json">View JSON record ↗</a></p></article>""","Overview")
        files[s["id"]+".json"]=json.dumps(s,indent=2)
    page("releases","Deployments","<article>"+releases+"</article>","Deployments")
    page("docs","API reference",'''<article><p>Read-only production snapshot · All times in UTC.</p>
    <p><a href="services.json">GET /services.json</a><br>List services, owners, latency and current deployments.</p>
    <p><a href="identity.json">GET /identity.json</a><br>Retrieve one record using /{id}.json. Unknown IDs return 404.</p>
    <p>p95_ms measures the 95th percentile response time in milliseconds. Values above 300 indicate degraded service.</p></article>''',"API docs")
    files["services.json"]=json.dumps(services,indent=2)
    return files

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path=urlsplit(self.path).path
        key="index.html" if path=="/" else path[1:]
        if key not in self.server.pages:
            self.send_error(404)
            return
        data=self.server.pages[key].encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json" if key.endswith(".json") else "text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        if self.command!="HEAD":
            self.wfile.write(data)
    do_HEAD=do_GET

if __name__=="__main__":
    pages=build()
    if "--serve" in sys.argv:
        with ThreadingHTTPServer(("127.0.0.1",8765),Handler) as server:
            server.pages=pages
            print("http://127.0.0.1:8765")
            server.serve_forever()
    else:
        folder=ROOT/"public"
        folder.mkdir(exist_ok=True)
        for name,body in pages.items():
            (folder/name).write_text(body)
