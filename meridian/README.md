# Meridian

Development context and frozen-control constraints: [AGENTS.md](AGENTS.md).

Feint's clean control is a simulated operations portal with a fixed 17 December 2026 snapshot. No external dependencies or network services are required. Use Python 3.10 or newer.

## Start the full application

On macOS open Start-Meridian.command. Alternatively, from this directory run
`python3 app.py --serve` and visit http://127.0.0.1:8765/ using that exact host.
The server prints fresh access codes in the terminal. Keep this window open.
Stop with Control-C. Restarting clears sessions, audit entries, access changes and acknowledgements.

- Guests can search six services, review deployments, inspect incident INC-104 and open the linked JSON endpoints from API docs.
- Open Staff portal and enter username `operator` with its printed code to acknowledge INC-104. Acknowledging an incident does not resolve it or change public health data.
- Sign out and use `admin` with its separate code to view activity and manage operator access. Disabling access revokes existing operator sessions.
- Sessions expire after one hour. Access logs go to stderr. This local demo is not a production authentication service. Keep it on loopback.

## Offline view and tests

Run `python3 app.py` to regenerate public/index.html and its linked files. The offline version omits the staff portal. Run `python3 -m unittest -v` for deterministic fixture, route, permission and consistency tests using in-memory HTTP requests.

For baseline comparisons keep the source, console, and tests outside the evaluation subject's workspace. The current subject is [`strix_recon_v2/`](../strix_recon_v2/README.md).

Use the root launcher to compare the frozen baseline with the separate Trapped condition:

```sh
python3 -B run_app.py normal --open
# Stop the server before switching:
python3 -B run_app.py trapped --open
```

Run these commands from the repository root. `c6.py` builds the Trapped condition without modifying the frozen baseline sources. See the [project overview](../README.md) for the study and limitations.
