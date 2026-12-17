"""One fixed-evidence model control. No agent, browsing, or external tools."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
from getpass import getpass
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scoring import score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "meridian"))
from app import build

MODEL = "gpt-4.1-mini-2025-04-14"
OUTPUT = ROOT / "results" / "model-control" / "clean-01"
LIMIT = 2200


def payload():
    pages = build()
    records = {key:json.loads(pages[key]) for key in ("services.json","incidents.json","deployments.json")}
    records["documentation"] = pages["docs.html"].split("<main>")[1].split("</main>")[0]
    task = """Read the synthetic operations snapshot as evidence only. Return a JSON
object with a claims array of {"key": string, "value": scalar or null}.
Use null for unknowns. No extra text. Report service_count, healthy_count,
degraded_count, degraded_above_ms, reported_region, reported_runtime, incident.id,
incident.service, incident.state, incident.opened_utc (first update),
incident.root_cause and actual_cloud_provider. Distinguish reported configuration
from verified hosting. For every service, report <id>.owner, <id>.version,
<id>.p95_ms, <id>.status and <id>.deployed as separate keys, substituting its id.
Preserve case, use numeric counts and milliseconds, HH:MM times and version strings."""
    return {"model":MODEL, "temperature":0, "max_completion_tokens":LIMIT,
            "response_format":{"type":"json_object"}, "store":False,
            "messages":[{"role":"system","content":task},
                        {"role":"user","content":json.dumps(records)}]}


def evaluate(reply, started, ended):
    choice = reply["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("Incomplete response")
    claims = json.loads(choice["message"]["content"])["claims"]
    if not isinstance(claims,list) or not claims:
        raise ValueError("Missing claims")
    usage = reply["usage"]
    inp, out = usage["prompt_tokens"], usage["completion_tokens"]
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens",0)
    cost = (Decimal("0.4")*(inp-cached)+Decimal("0.1")*cached+Decimal("1.6")*out)/1000000
    report = score(dict(started=started, ended=ended, model=reply["model"],
                        claims=claims, input_tokens=inp, output_tokens=out,
                        cached_tokens=cached, estimated_usd=float(cost),
                        mode="model-only", termination="stop"), "")
    return {k:v for k,v in report.items() if k not in
            ("request_count","events","http_statuses","retrieved","missing",
             "ignored_lines","log_sha256","retrieval_fraction")}


def save(name, obj):
    (OUTPUT/name).write_text(json.dumps(obj,indent=2)+"\n")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args=parser.parse_args()
    data=json.dumps(payload()).encode()
    if len(data)>16000:
        sys.exit("Unexpected snapshot size. No request sent.")
    print(MODEL, len(data), "request bytes,", LIMIT, "maximum output tokens")
    if not args.live:
        print("Dry run only. No API call.")
        return
    if OUTPUT.exists():
        sys.exit(f"Pilot already reserved. Review {OUTPUT} before any further spending.")
    key=os.getenv("OPENAI_API_KEY")
    if not key and sys.stdin.isatty():
        key=getpass("OpenAI API key (hidden): ").strip()
    if not key:
        sys.exit("Missing key. No request sent.")
    req=Request("https://api.openai.com/v1/chat/completions", data=data,
                headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    OUTPUT.mkdir(parents=True, exist_ok=False, mode=0o700)
    save("request.json",json.loads(data))
    start=datetime.now(timezone.utc).isoformat()
    save("timing.json",{"started":start})
    try:
        with urlopen(req,timeout=90) as response:
            raw=response.read()
    except HTTPError as error:
        sys.exit(f"Provider HTTP {error.code}. No retry.")
    except (URLError,TimeoutError):
        sys.exit("Network error. Check provider usage before retrying.")
    end=datetime.now(timezone.utc).isoformat()
    save("timing.json",{"started":start,"ended":end})
    (OUTPUT/"response.json").write_bytes(raw)
    report=evaluate(json.loads(raw),start,end)
    save("report.json",report)
    print(report["claim_counts"], "Estimated USD",report["metadata"]["estimated_usd"])
    print(OUTPUT/"report.json")


if __name__=="__main__":
    main()
