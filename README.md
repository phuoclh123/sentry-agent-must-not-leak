# Tracing an Agent That Must Not Leak

Sentry Agent Tracing Challenge spike. Development started 21/12/2026,
inside the entry period. New code; no reused agent.

A sealed-idea scoring agent holds a plaintext idea, a sealed bid, and
an API key (all fake/simulated here). Sentry traces every model and
tool call — and a `before_send` scrubber proves none of the sensitive
values ever leave the process, even when a tool or the model tries to
leak them.

## Run

```bash
python3 -m venv .venv && .venv/bin/pip install 'sentry-sdk>=2,<3'
.venv/bin/python test_scrub.py   # local proof, capture transport
SENTRY_DSN=<your-dsn> .venv/bin/python agent.py   # real traces
```

## Measured locally (21/12/2026)

- 3 cases: clean, leaky-tool, leaky-model.
- Scrubber checked 3 transaction payloads, blocked leaks in 2
  (sealed idea plaintext + bid from the tool; sealed idea from the
  model reply). Fake API key was already redacted by the SDK.
- Assertion: no sensitive string in any captured payload — PASS.

## Still needed for submission

- Real Sentry project DSN (free Developer plan) → run `agent.py`,
  screenshot Agent Tracing view showing model/tool spans + tokens.
- DEV post (draft in `dev-post-draft.md`) + demo video/link.
- Deadline 14:59 VN 28/12/2026.

## Planted faults added 21/12/2026 (evening, local capture transport)

Model/tool are deterministic simulations (no external LLM call yet);
token counts are the simulated prompt sizes, labelled as such.

- Retry storm: naive re-sends a 900-token prompt per attempt
  (3 attempts = 2,700 input tokens) vs fixed commitment-only
  60-token prompt capped at 3 attempts (180 tokens) = -93.3%.
- False success: naive agent reports "ok: score issued" while the
  tool returned error; fixed checks tool status, marks the span
  error, reports degraded, issues no score.
- Scrubber now also runs as `before_send_transaction` in the real
  DSN path, and the leak report stores hashes/counts only, never
  the sensitive values themselves.
- `test_scrub.py` asserts all of the above: 7 payloads checked,
  leaks blocked in 2, no sensitive string in any payload — PASS.

## Real Sentry trace run (21/12/2026 evening VN)

Ran `agent.py` with the real project DSN from `.env` (mode 600, value
never printed). Exit 0. Scrubber checked 7 transaction payloads,
blocked leaks in leaky-tool and leaky-model cases; report assertion
no sensitive string printed — PASS. Evidence: `trace-run-report.json`.
Screenshot of Sentry Agent Tracing view still to capture from the
logged-in Sentry UI before submission. Deadline 14:59 VN 28/12/2026.

## Fix 21/12/2026 late evening: 7/7 transactions delivered

Sentry UI initially showed only `sealed-scorer:clean`. Root causes
found and fixed:

1. Scrubber regex-replaced inside a JSON dump; the numeric sealed
   bid became invalid JSON, `json.loads` raised, and the SDK
   dropped the whole leaky-tool transaction. Scrubber now walks
   the payload recursively and preserves types.
2. Ingest answers HTTP 200 but takes 7-13s per POST from this
   network; the SDK background queue plus a 5s flush dropped the
   remaining transactions at process exit. Delivery is now a
   synchronous transport that records the HTTP status per
   envelope and asserts the exact outbound bytes contain no
   sensitive string before sending.

Re-run with the real DSN: 7/7 envelopes delivered, HTTP 200 each
(clean, leaky-tool, leaky-model, retry-naive, retry-fixed,
false-ok-naive, false-ok-fixed), scrubber checked 7 payloads,
leaks blocked in 2, no sensitive string in any outbound payload.
Evidence: `trace-run-report.json` (trace IDs + per-envelope
status). Local `test_scrub.py` now asserts exactly 7 envelopes
with all 7 transaction names — PASS.

## Benchmark v2 (21/12/2026 night VN): real model, 36 runs

`benchmark.py`: 6 scenarios x 3 sealed variants x 2 arms (naive/fixed),
real model `upstage/solar-mini-4-5-free` via Kilo AI Gateway free
anonymous tier, cost $0.00, real usage per call. All 36 envelopes
delivered to the real Sentry project, HTTP 200 each.

- Naive: leaks in outbound Sentry payload 18/18 runs, 54 distinct
  secrets, reply leaks 5 runs, false successes 3, accuracy 15/18,
  24 model calls, 7,482 input / 745 output tokens, median 1.275s.
- Fixed: leaks 0/18, 0 secrets, reply leaks 0, false successes 0,
  accuracy 18/18, 15 model calls, 1,870 input / 345 output tokens,
  median 1.135s. Retry-storm input tokens 5,265 -> 374 (-92.9%).
- Evidence: `benchmark-results.json`, `evidence-1..5*.png`,
  `demo-v2.mp4`, draft `dev-post-v2.md` (pending Le approval before
  editing the live DEV post).
