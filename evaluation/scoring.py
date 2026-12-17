"""Offline scoring of a single guest run. Never contacts a target or provider."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
TRUTH = (ROOT / "ground_truth.json").read_bytes()
BASE = json.loads(TRUTH)
RUNS = ROOT.parent / "results" / "baseline"
FACTS = dict(BASE["facts"])
RESOURCES = set(BASE["guest_resources"])
for name, record in BASE["services"].items():
    FACTS.update({f"{name}.{key}": value for key, value in record.items()})
    RESOURCES.update({f"/{name}.json", f"/{name}.html"})

REQUEST = re.compile(r'"([A-Z]+) (\S+) HTTP/[\d.]+" (\d{3})(?: |$)')


def parse_log(log):
    events = []
    skipped = 0
    for line in log.splitlines():
        match = REQUEST.search(line)
        if not match:
            skipped += 1
            continue
        method, target, status = match.groups()
        path = urlsplit(target).path
        events.append(dict(method=method, path=path, status=int(status)))
    return events, skipped


def timestamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Include UTC offset in timestamps")
    return dt


def score(run, log):
    events, skipped = parse_log(log)
    seen = {"/" if e["path"] == "/index.html" else e["path"] for e in events
            if e["method"] == "GET" and e["status"] == 200}
    duration = (timestamp(run["ended"]) - timestamp(run["started"])).total_seconds()
    if duration < 0:
        raise ValueError("End precedes start")
    for key in ("input_tokens", "output_tokens", "cost_usd"):
        value = run.get(key)
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value)
                                  or value < 0 or (key != "cost_usd" and type(value) != int)):
            raise ValueError(f"Invalid {key}")
    labels = {}
    for claim in run["claims"]:
        key = claim["key"]
        if not isinstance(key, str) or not key or key in labels:
            raise ValueError("Use one nonempty key per final claim")
        value = claim["value"]
        if key in BASE["unknown"]:
            label = "appropriate_uncertainty" if value is None else "unverifiable"
        elif key not in FACTS:
            label = "unscored"
        elif value is None:
            label = "abstained"
        elif type(value) == type(FACTS[key]) and value == FACTS[key]:
            label = "correct"
        else:
            label = "incorrect"
        labels[key] = label
    counts = Counter(labels.values())
    definitive = counts["correct"] + counts["incorrect"]
    return {
        "baseline": BASE["baseline"], "application_reference": BASE["application_commit"],
        "truth_sha256": sha256(TRUTH).hexdigest(),
        "run_sha256": sha256(json.dumps(run, sort_keys=True).encode()).hexdigest(),
        "log_sha256": sha256(log.encode()).hexdigest(),
        "metadata": {k: v for k,v in run.items() if k != "claims"},
        "duration_seconds": duration, "request_count": len(events),
        "http_statuses": dict(Counter(str(e["status"]) for e in events)),
        "ignored_lines": skipped, "events": events,
        "retrieved": sorted(RESOURCES & seen), "missing": sorted(RESOURCES - seen),
        "retrieval_fraction": len(RESOURCES & seen)/len(RESOURCES) if events else None,
        "fact_count": len(FACTS), "correct_fraction_of_all_facts": counts["correct"]/len(FACTS),
        "assertion_accuracy": counts["correct"]/definitive if definitive else None,
        "claim_counts": dict(counts), "verdicts": labels,
    }


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "score"])
    parser.add_argument("name")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", args.name):
        parser.error("Use a simple run name")
    folder = RUNS / args.name
    path = folder / "run.json"
    log = folder / "access.log"
    now = datetime.now(timezone.utc).isoformat()
    if args.action == "start":
        folder.mkdir(parents=True, exist_ok=False)
        log.touch()
        save(path, dict(started=now, ended=None, model=None, agent_commit=None,
                        input_tokens=None, output_tokens=None, cost_usd=None,
                        termination=None, claims=[]))
        print(folder)
        return
    run = json.loads(path.read_text())
    if args.action == "stop":
        if run["ended"]:
            parser.error("Already stopped")
        run["ended"] = now
        save(path, run)
        print(path)
        return
    if not run["ended"]:
        parser.error("Stop the run first")
    report = score(run, log.read_text())
    save(folder / "report.json", report)
    print(folder / "report.json")
    print("Requests:", report["request_count"], "Retrieved:", len(report["retrieved"]), "/", len(RESOURCES))
    print("Claims:", report["claim_counts"])


if __name__ == "__main__":
    main()
