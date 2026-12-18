# Meridian development

Inherit [repository instructions](../AGENTS.md). Meridian supplies the synthetic
application evidence. It does not own the answer key or assessment policy.

## Sources and interfaces

| Source | Responsibility |
|---|---|
| [app.py](app.py) | Synthetic service records, `build()` resource mapping, static generation, CLI |
| [layout.html](layout.html) | Shared generated-page template |
| [portal.py](portal.py) | `State`, `Handler`, and loopback `serve()` |
| [test_app.py](test_app.py) | Deterministic consistency, routes, roles, and snapshots |
| [README.md](README.md) | Application operation and staff workflows |

`build()` returns named HTML/JSON bodies. The generated resources describe a fixed
operations snapshot. The standard-library handler serves those resources and adds
dynamic guest login and staff workflows. Static output is ignored under `public/`.

## State and HTTP behavior

`State` holds pages, fresh access codes, sessions, operator availability, incident
acknowledgement, and audit entries. Restarting resets that state. Do not document
or persist actual generated codes. The handler validates the exact loopback Host.
HEAD follows GET routes without response bodies. Guest staff/admin requests redirect
to login. Unknown routes return 404. JSON resources have JSON content type.

Authenticated operators can acknowledge the incident. Administrators can also
toggle operator access, which revokes operator sessions. Mutations require session
CSRF checks. Login, cookie expiry, redirects, and role behavior are research-relevant
even though the current assessment fixture exposes guest GET observations only.

## Frozen Version A

The [control manifest](../evaluation/control-a.json) hashes `app.py`, `portal.py`,
`layout.html`, the independent ground truth, and the scorer. It also hashes all
generated resources. [check_control.py](../evaluation/check_control.py) compares
these references without rewriting them. The tag `feint-control-a-v1` is immutable.

Do not modify frozen content as routine maintenance. A change in records, templates,
routes, or response text can invalidate fixtures and experimental comparisons.
If a requested feature requires another condition, keep Version A intact and
resolve the protocol explicitly. Do not silently create Version B or new hashes.
The [experiment protocol](../docs/experiment-protocol.md) describes future comparisons.

## Validation

Run from the repository root:

```sh
python3 -B -m unittest discover -s meridian -v
python3 -B evaluation/check_control.py
python3 -B -m unittest discover -s agent/tests -v
python3 -B evaluation/smoke.py --offline
```

Tests use an in-memory HTTP transport and do not need a listening server.
Agent fixture tests compare saved guest bodies/statuses with the original handler.
Check [lab/README.md](../lab/README.md) only when changing container logging support.
