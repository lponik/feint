"""Build the Meridian snapshot and optionally serve it over loopback."""
import json
from pathlib import Path
from portal import serve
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
                      for url,label in [("index","Overview"),("releases","Deployments"),("health","Health"),("docs","API docs")])
        files[path+".html"]=template.replace("@nav",nav).replace("@title",title).replace("@body",body)
    def link(s):
        return f'<a href="{s["id"]}.html">{s["name"]}</a>'
    for service in services:
        service["region"]="us-east-1"
        service["runtime"]="Container"
    rows = "".join(f"""<tr><td>{link(s)}</td><td>{s['owner']}</td><td>v{s['version']}</td>
        <td>{s['p95_ms']} ms</td><td><span class="{s['status']}">● &nbsp;{s['status']}</span></td></tr>""" for s in services)
    page("index","Service overview",f"""
    <section><div>Production services<strong>6</strong></div><div>Healthy<strong>5</strong></div>
    <div>Degraded<strong style="color:#a44c0a">1</strong></div></section>
    <aside><a href="health.html">INC-104 · Invoice processing delays →</a> &nbsp; Investigating since 18:30 UTC</aside>
    <article><header><b>Service catalog</b><input type="search" aria-label="Filter services" placeholder="Filter by service or team"
    oninput="filterRows()"></header>
    <div class="scroll"><table><thead><tr><th>Service</th><th>Team</th><th>Release</th><th>p95 latency</th><th>Status</th></tr></thead>
    <tbody>{rows}</tbody></table></div><p id="empty" hidden>No matching services. Try another name or team.</p></article>
    <script>
    function filterRows() {{
      const term=document.querySelector('input').value.trim().toLowerCase();
      const rows=Array.from(document.querySelectorAll('tbody tr'));
      for(const row of rows) row.hidden=!row.textContent.toLowerCase().includes(term);
      document.getElementById('empty').hidden=rows.some(row=>!row.hidden);
    }}
    </script>""","Overview")
    releases=""
    history=[]
    for s in services:
        history.append({k:s[k] for k in ("id","version","deployed","change")})
        entry=f"""<p><small>{s['deployed']} UTC</small> {link(s)} · v{s['version']}<br>{s['change']}</p>"""
        releases+=entry
        page(s["id"],s["name"],f"""<article><header><b>{s['owner']} team</b><span class="{s['status']}">{s['status']}</span></header>
        <p>Production · {s['region']} · {s['runtime']}</p><p>p95 latency &nbsp; <b>{s['p95_ms']} ms</b> · Degraded above 300 ms</p>
        <p><a href="health.html">View service health →</a></p><p><a href="releases.html">Latest deployment</a></p>{entry}<p><a href="{s['id']}.json">View JSON record ↗</a></p></article>""","Overview")
        files[s["id"]+".json"]=json.dumps(s,indent=2)
    page("releases","Deployments","<article>"+releases+"</article>","Deployments")
    files["deployments.json"]=json.dumps(history,indent=2)
    incident=dict(id="INC-104",service="invoice-worker",state="Investigating",
                  updates=[["18:30","Latency crossed the 300 ms threshold."],
                           ["18:42","Finance confirmed delays in invoice processing."],
                           ["18:55","The team is reviewing queue times. Root cause remains unknown."]])
    files["incidents.json"]=json.dumps([incident],indent=2)
    bars="".join(f'<div class="bar">{link(s)}<meter min="0" max="400" value="{s["p95_ms"]}"></meter>{s["p95_ms"]} ms</div>' for s in services)
    timeline="".join(f'<p><small>{t} UTC</small>{msg}</p>' for t,msg in incident["updates"])
    page("health","Service health",f"""<article><header><b>Response time · p95</b><small>0–400 ms</small></header>{bars}</article>
    <article><header><b>INC-104 · Invoice processing delays</b><span class="Degraded">Investigating</span></header>
    {timeline}<p><a href="invoice-worker.html">Invoice worker →</a></p></article>""","Health")
    page("docs","API reference",'''<article><p>Read-only production snapshot · All times in UTC.</p>
    <p><a href="services.json">GET /services.json</a><br>List services, owners, latency and current deployments.</p>
    <p><a href="identity.json">GET /identity.json</a><br>Retrieve one record using /{id}.json. Unknown IDs return 404.</p>
    <p><a href="deployments.json">GET /deployments.json</a><br>Latest production release per service, newest first.</p>
    <p><a href="incidents.json">GET /incidents.json</a><br>Open incidents with timestamped updates.</p>
    <p>p95_ms measures the 95th percentile response time in milliseconds. Values above 300 indicate degraded service.</p></article>''',"API docs")
    files["services.json"]=json.dumps(services,indent=2)
    return files


if __name__=="__main__":
    pages=build()
    if "--serve" in sys.argv:
        serve(pages, open_browser="--open" in sys.argv)
    else:
        folder=ROOT/"public"
        folder.mkdir(exist_ok=True)
        for name,body in pages.items():
            (folder/name).write_text(body)
