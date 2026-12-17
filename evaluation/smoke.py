"""Validate actual Meridian request logs against the offline evaluator."""
import argparse
from datetime import datetime, timezone
import os
import subprocess
import sys

from scoring import ROOT, score


def now():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use an in-memory HTTP transport")
    offline = parser.parse_args().offline
    repo = ROOT.parent
    if offline:
        cmd = [sys.executable, "-B", "lab/probe.py", "--offline"]
        env = dict(os.environ, PYTHONPATH=str(repo / "meridian"))
    else:
        compose = ["docker", "compose", "-f", "compose.yaml", "-p", "feint-smoke"]
        subprocess.run(compose + ["build", "meridian"], cwd=repo, check=True, timeout=300)
        cmd = compose + ["run", "--rm", "-T", "--no-deps", "meridian"]
        env = None
    start = now()
    result = subprocess.run(cmd, cwd=repo, env=env, text=True, stdout=subprocess.PIPE,
                            timeout=45, check=True)
    report = score(dict(started=start, ended=now(), claims=[]), result.stdout)
    print(result.stdout.strip())
    if (report["http_statuses"] != {"200": 4, "303": 1, "404": 1}
            or report["retrieved"] != ["/", "/health.html", "/services.json"]
            or report["request_count"] != 6 or report["assertion_accuracy"] is not None):
        raise SystemExit("FAIL: guest response logs or scoring differ from the reference")
    print("PASS", "in-memory" if offline else "Docker HTTP",
          "| 6 requests | 3 unique resources | 1 redirect | 1 missing page")


if __name__ == "__main__":
    main()
