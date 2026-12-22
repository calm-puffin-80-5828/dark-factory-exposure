# Dark Factory — Exposure (Stage 1)

A four-seat agent factory in BAND Desktop (Planner, Implementer, Reviewer,
Integrator) that plans, builds, checks and hands over a backend service with
no human steering inside the room. The service it builds is **Exposure**: given
a fleet of machines (installed software + versions) and a set of security
advisories, it reports which machines are exposed and produces a prioritised
daily patch plan — what to patch today, in what order, and why.

## Repository layout

- `FACTORY.md` — the crew, who talks to whom, the handoff flow, and what
  breaks if the room is removed.
- `mandates/` — the generic standing mandate for each seat
  (`planner.md`, `implementer.md`, `reviewer.md`, `integrator.md`).
  They are task-agnostic: protocol, write zones, registered transfers only.
- `room.json` — handoff-ledger export of the team's full BAND rehearsal run
  (2026-12-08/09), reconstructed from the rehearsal report; provenance is
  stated inside the file.
- `usage.json` — token/call totals for that run (free gateways, $0).
- `stage-1/` — the Exposure service: pure Python 3.12 standard library,
  zero third-party dependencies, runs in a container with no network at
  build or run time.

## Run stage-1

```bash
cd stage-1
python3 service/app.py            # PORT env wins, else SERVICE_PORT, else 18765
curl -s localhost:18765/health
curl -s -X POST localhost:18765/patch-plan \
  -H 'Content-Type: application/json' -d @sample-request.json
```

Container (build and run fully offline, COPY-only Dockerfile):

```bash
docker build --network none -t exposure-stage-1 stage-1
docker run --network none -p 18765:18765 exposure-stage-1
```

## API

`POST /score`, `POST /exposure` and `POST /patch-plan` accept the same JSON
body; `GET /health` (liveness) and `GET /ready` (readiness) are separate.

```json
{"date": "2026-12-22",
 "machines": [{"id": "web-1", "internet_facing": true, "criticality": "high",
               "software": [{"name": "openssl", "version": "3.0.1"}]}],
 "advisories": [{"id": "CVE-2026-0001", "package": "openssl",
                 "severity": "critical", "cvss": 9.8,
                 "fixed_version": "3.0.2", "published": "2026-12-20",
                 "exploit_known": true}]}
```

Advisory affected ranges: `fixed_version` (installed < fixed),
`affected_versions` (exact list), or `affected_range` (comma clauses such as
`>=1.0,<2.0`). The response carries a fleet summary, per-machine exposures,
and a ranked `patch_plan` with `P0-today` … `P3-backlog` priorities. Exposure
score = CVSS (or severity weight) × machine criticality × internet-facing
factor × known-exploit factor × age factor (capped).

## Verification (measured, not claimed)

- Factory harness (`offline-kit`, the code the seats built and hardened):
  **207 tests passing**.
- Stage-1 Exposure logic: **5 tests passing**
  (`cd stage-1 && python3 -m unittest discover -s tests`).
- Hardened container smoke (real Docker, read-only rootfs, cap-drop ALL,
  no-new-privileges, uid 10001, egress/DNS blocked, SIGTERM exit 0): 7/7.
- BAND rehearsal: four seats completed a full plan→build→review→integrate
  chain in a real room; ledger 11 entries, schema first-pass 75% by
  direction, tests 2/2 green (see `room.json`).

## Honest limits

Stage 2–4 are not included. The room video and the original BAND console
export are not in this repo; `room.json` is a faithful reconstruction from
the rehearsal report and says so. The stage-1 request/response shape follows
the public task description (fleet exposure + daily patch plan); where the
public spec was silent, the shape above is our documented assumption.
