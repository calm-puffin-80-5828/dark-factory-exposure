# FACTORY.md — how the factory works

## The crew (four seats, BAND Desktop)

| Seat | Owns | Write zone |
|---|---|---|
| Planner | Task decomposition: goal, acceptance criteria, interface | `plan/` |
| Implementer | The service code | `src/` |
| Reviewer | Running the tests, verdict (`pass` / bounce with failed check IDs) | `review/` |
| Integrator | Release notes, finalisation, digest binding | `release/` |

Each seat runs a coding agent in BAND Desktop under the generic mandate in
`mandates/<seat>.md`. Mandates are task-agnostic on purpose: they define the
protocol, not the answer.

## Who talks to whom

Seats never edit files directly and never hand off in free text. All
coordination goes through a handoff server that is the **only** write path:

1. A seat checks `GET /state` — only the current holder acts; everyone else
   waits. `holder=done` stops the room.
2. It reads its inputs from its read zone and writes outputs to its write
   zone (`POST /write`); writes outside the zone are rejected.
3. It hands off **only** through registered, named transfers
   (`transfer_to_implementer`, `transfer_to_reviewer`,
   `transfer_to_integrator`, `transfer_back_to_implementer`,
   `transfer_to_done`), each with a typed payload schema
   (goal / acceptance_criteria / interface; verdict + failed_checks;
   test_report_ref + rework_triggered). Invented transfer names are
   rejected; `GET /transfers` is the discovery endpoint, and
   `POST /prevalidate` checks a payload without spending a formal handoff.
4. A bounce (`transfer_back_to_implementer`) must cite executable check IDs,
   is bounded (max 2 rework rounds), and escalates instead of looping.
5. `finalize` binds the image digest and code-tree hash into the ledger;
   after `done`, further transfers are refused by a terminal guard.

Every attempt — accepted, schema-rejected, unknown-name, terminal — is
appended to a hash-chained ledger. That ledger is the audit trail:
first-pass rate, bounce reasons and who held the work are measurable, not
anecdotal.

## One flow, measured

Rehearsal run (2026-12-08/09, real BAND room, four seats, simulated task):
Planner wrote the task card, Implementer built it, Reviewer ran the tests
(2/2 green) and bounced once on a schema enum (`approved` → `pass`),
Integrator finalised. Ledger: 11 entries (5 accepted, 1 schema-rejected,
4 unknown-name rejected, 1 terminal-guard refusal), schema first-pass
75% by direction, rework 0, final holder `done`. Tokens: 1,440,528 in /
8,749 out / 28,456 reasoning, 145 tool calls, $0 on free gateways
(`usage.json`). The four unknown-name rejections are exactly why the
mandates now force "check `/transfers` before handing off".

## The gate the factory must pass

The service the factory ships is verified offline, the way the judges run
it: container **build** with `--network none` (COPY-only Dockerfile, every
dependency vendored — here: none, pure stdlib), read-only rootfs,
cap-drop ALL, no-new-privileges, non-root uid 10001, egress and DNS
blocked, `/health` vs `/ready` split, graceful SIGTERM drain. Measured:
hardened smoke 7/7, harness suite 207 tests green, stage-1 logic 5 tests
green.

## What breaks if the room is removed

Without the room there is no holder discipline (seats race and overwrite),
no schema gate (a wrong verdict string ships silently), no bounded bounce
(review becomes opinion, rework becomes a loop), and no ledger (nobody can
prove what was checked, by whom, in what order). The factory's product is
not just the service — it is a service plus the evidence that it was
planned, built, checked and finalised under rules no single seat could
bypass.
