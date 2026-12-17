# Meridian — Feint control application

Synthetic read-only service catalog. Python 3.10+, no dependencies.
From this directory run `python3 app.py` and open public/index.html for offline use.
For HTTP run `python3 app.py --serve` and visit http://127.0.0.1:8765/ on the same machine. Stop with Ctrl+C.
Only generated pages and records are served. Access logs go to stderr.
Run `python3 -m unittest` to check responses in memory.

This fixed snapshot has no login, live infrastructure, deception, agent or database.
Keep the source and tests separate from any future evaluation environment.
