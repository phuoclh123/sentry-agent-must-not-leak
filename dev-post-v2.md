---
title: "Tracing an Agent That Must Not Leak"
published: true
tags: sentrychallenge
---

*This is a submission for the Sentry Agent Tracing Challenge.*

## What I Built

A sealed-idea scoring agent. Each run handles a plaintext idea, a sealed
bid amount, and an API key that must never appear in traces, logs, or
output. Scoring is easy. The hard part is proving the observability layer
itself does not become the leak — because the first thing most of us do
with agent tracing is attach the prompt, the tool result, and the model
reply to spans.

So I built the agent twice and raced them against each other on a real
model:

- **Naive**: sealed plaintext, bid, and key go into the prompt; prompt,
  tool result, and reply are attached to Sentry spans; retries re-send
  the full context with a model call per attempt; tool errors are ignored
  and success is reported anyway.
- **Fixed**: commitment-only prompt (SHA-256 hashes, never plaintext),
  tool-supplied instructions are never forwarded, a `before_send`
  scrubber walks the exact outbound payload and redacts sensitive values
  while preserving types, a hard assertion checks the outbound bytes
  before anything leaves the process, one model call after the tool
  succeeds, and an honest "degraded" when it does not.

All sealed values are fake and generated per variant. The naive arm
deliberately lets them reach the trace so the leak is visible and
countable in Sentry; the fixed arm has to block every one.

## Demo

Demo video (36s, real benchmark results): `demo-v2.mp4` in the repository.

## Code

https://github.com/phuoclh123/sentry-agent-must-not-leak

One command reproduces the benchmark (free model, no API key; add
`SENTRY_DSN` to send the traces to your own Sentry project):

```bash
python3 -m venv .venv && .venv/bin/pip install 'sentry-sdk>=2,<3'
.venv/bin/python benchmark.py
```

## How I Traced My Agent with Sentry

Every run is a Sentry transaction (`agent.run`) with a `tool.call` span
and a `gen_ai.chat` span carrying `gen_ai.system`, `gen_ai.request.model`,
and real `gen_ai.usage.input_tokens` / `output_tokens` from the model
API. The model is real: `upstage/solar-mini-4-5-free` via the Kilo AI
Gateway free anonymous tier, temperature 0, usage and cost returned per
call (cost: $0.00).

The benchmark is 36 runs: 6 scenarios (clean, leaky-tool, leaky-model
prompt injection, retry-storm, false-success, mixed) × 3 sealed variants
× 2 arms. Delivery is a concurrent synchronous transport that records
the HTTP status and counts sensitive strings in the exact outbound
envelope bytes. All 36 envelopes reached Sentry, HTTP 200 each.

## What the Traces Showed

| Metric (18 runs per arm) | Naive | Fixed |
|---|---:|---:|
| Runs with a leak in the outbound Sentry payload | **18/18** | **0/18** |
| Distinct secrets in outbound payloads | 54 | 0 |
| Model replies that leaked a secret | 5 runs | 0 runs |
| False successes (tool failed, agent said ok) | 3 | 0 |
| Accuracy (parsed score, or honest degraded) | 15/18 | **18/18** |
| Model calls | 24 | 15 |
| Input tokens | 7,482 | 1,870 (−75.0%) |
| Output tokens | 745 | 345 (−53.7%) |
| Median run latency | 1.275s | 1.135s |
| Cost | $0.00 | $0.00 |

Three findings:

1. **Prompt logging was the leak, not the model.** Every naive run —
   including "clean" ones — shipped the idea, bid, and key to Sentry
   because the prompt was attached to the span. The model only echoed a
   secret back in 5 of 18 runs (under injection), but the trace leaked
   in 18 of 18. If you trace prompts, your observability vendor is
   holding your secrets whether the model behaves or not.
2. **The scrubber is a proof, not a hope.** In the fixed arm the tool
   still returned plaintext in leaky-tool and mixed runs, and the raw
   result was still attached to the span. The `before_send` scrubber
   redacted all 3 distinct secrets in each of those 6 payloads, and the
   outbound-byte assertion confirmed 0 sensitive strings in all 18 fixed
   envelopes. Commitment-only prompts meant there was nothing to redact
   in the other 12.
3. **Retry and false-success faults are token and trust faults.** In the
   retry-storm scenario the naive arm burned 5,265 input tokens across
   3 variants re-sending full context per attempt; the fixed arm used
   374 (−92.9%) with one commitment-only call after the tool recovered.
   In false-success runs the naive agent issued scores for a tool that
   had timed out (3/3); the fixed arm reported degraded, issued no
   score, and spent 0 model calls doing it. That is also why fixed
   accuracy is 18/18 against naive 15/18: the naive "scores" in those
   runs were fabricated.

Honest limits: one small free model, temperature 0, 3 variants per
scenario, and p95 latency did not improve (4.07s fixed vs 3.84s naive —
one slow model call). The sealed data is fake by design; the model
calls, token usage, Sentry spans, scrubbing, transport, and leak
counting are all real, and `benchmark-results.json` in the repo holds
every run, trace ID, and per-envelope status.

## Traces and Screenshots

![Outbound leaks: naive 18/18 runs and 54 secrets, fixed 0](evidence-1-leaks.png)

![Leaks by scenario: every naive run leaked, no fixed run did](evidence-4-by-scenario.png)

![Input tokens 7,482 naive vs 1,870 fixed; model calls 24 vs 15](evidence-2-tokens.png)

![Retry storm input tokens: 5,265 naive vs 374 fixed](evidence-3-retry.png)

![Per-run latency for both arms](evidence-5-latency.png)

[SENTRY-UI-SCREENSHOTS: All Transactions list showing naive-/fixed- runs; waterfall of fixed-mixed-v1; gen_ai.chat span detail with real token usage; naive-leaky-model-v1 span with fake secret visible vs fixed-mixed-v1 span redacted; Agents view]

## Bonus: the tracing bugs tracing caught

Getting here took two fixes in my own tracing code, both found because
traces were missing. First, my scrubber regex-replaced values inside a
JSON string, which turned a numeric bid into invalid JSON — the SDK
silently dropped that whole transaction. The scrubber now walks the
payload structure and preserves types, which is also why a numeric bid
redacts cleanly in the benchmark above. Second, a background transport
queue with a short flush lost 6 of 7 transactions on a slow ingest path
(7–13 seconds per POST). Delivery is now synchronous per envelope with
the HTTP status recorded — which is how I can state 36/36 delivered
instead of hoping.
