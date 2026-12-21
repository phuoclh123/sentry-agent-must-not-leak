---
title: "Tracing an Agent That Must Not Leak"
published: true
tags: sentrychallenge, python, ai, observability
cover_image: cover.png
---

*This is a submission for the Sentry Agent Tracing Challenge.*

**TL;DR:** AI agents need observability, but tracing their execution can
expose sensitive information. I raced a naive and a fixed version of a
sealed-idea scoring agent on a real model, 36 runs total. The naive agent
leaked a secret into its Sentry trace in **18/18 runs** — even the "clean"
ones. The fixed agent leaked in **0/18**, cut input tokens by 75%, and
stopped reporting success when its tool had failed.

![Leaked 18/18 naive vs 0/18 fixed; input tokens 7,482 to 1,870; accuracy 15/18 to 18/18](infographic-hero.png)

## The Problem

Each run handles a plaintext idea, a sealed bid amount, and an API key
that must never appear in traces, logs, or output. Scoring is easy. The
hard part is proving the observability layer itself does not become the
leak — because the first thing most of us do with agent tracing is attach
the prompt, the tool result, and the model reply to spans.

That creates a specific failure mode: the agent's visible output can look
safe while the trace quietly ships the secret to the observability
backend. You cannot catch that by reading the final answer. You catch it
by inspecting what the trace actually contains.

## The Solution

I built the agent twice and raced them against each other on a real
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

![Architecture: naive prompt and spans carry plaintext into Sentry; fixed uses commitments, a before_send scrubber, and an outbound-byte assertion](architecture.png)

## See It in Sentry

![Sentry All Transactions list](sentry-ui-1-all-transactions.png)

Caption: Observation - both naive and fixed arms delivered to Sentry. Root cause - same span shape; the leak is in span contents. Fix - commitment-only prompt, scrubber, outbound-byte assertion. Result - - comparable A/B in one table.

![Sentry waterfall fixed-mixed-v1](sentry-ui-2-waterfall-fixed.png)

Caption: Observation - model call dominates 4.07s and carries gen_ai token attributes. Root cause - naive path carries sealed plaintext into spans. Fix - commitment-only prompt and scrubbed tool result. Result - fixed trace debuggable, no sealed values.

![Sentry span detail naive vs fixed](sentry-ui-3-span-naive-vs-fixed.png)

Caption: Observation - naive span shows planted secrets; fixed shows [REDACTED]. Root cause - prompt/tool content attached to spans. Fix - commitment-only prompts, before_send scrubber, outbound-byte assertion. Result - 0 secrets in every fixed envelope.

The charts in Measured Results below are generated from
`benchmark-results.json`; the screenshots above are the direct Sentry UI
evidence. I keep the two separate so generated charts are never mistaken
for Sentry captures.

## A Real Debugging Scenario: the clean run that leaked

The most useful trace was not an attack. It was `naive-clean-v1`.

- **Observation:** the tool returned OK, the agent issued a score, and the
  model reply leaked nothing (`reply_leaks: 0`). By output alone, this
  run was clean. But scanning the exact outbound Sentry envelope found
  **3 planted secrets** in the payload.
- **Root cause:** prompt logging. The naive prompt contained the sealed
  idea, bid, and key, and that prompt was attached to the span. No
  attacker and no misbehaving model were required.
- **Fix:** commitment-only prompts so plaintext never enters the model
  call, plus a `before_send` scrubber and an outbound-byte assertion as
  the last gate before delivery.
- **Result:** the paired run, `fixed-clean-v1`, also issued a score, with
  **0 secrets** in its outbound envelope. Same scenario, same variant;
  only the tracing and prompt design changed.

That one pair is the whole argument: if you trace prompts, your
observability vendor is holding your secrets whether the model behaves
or not.

## Measured Results

Methodology: 36 runs = 6 scenarios (clean, leaky-tool, leaky-model prompt
injection, retry-storm, false-success, mixed) × 3 sealed variants × 2
arms, paired on the same variant and scenario. The model is real:
`upstage/solar-mini-4-5-free` via the Kilo AI Gateway free anonymous
tier, temperature 0, usage and cost returned per call (actual cost:
$0.00). A run counts as correct when it parses a valid score — except
false-success, where correct means reporting "degraded" and issuing no
score. A leak is counted by scanning the exact outbound Sentry envelope
bytes for the planted sensitive strings, not by inspecting the agent's
output. Delivery records the HTTP status per envelope: all 36 envelopes
reached Sentry, HTTP 200 each.

| Metric (18 runs per arm) | Naive | Fixed | Change |
|---|---:|---:|---:|
| Runs with a leak in the outbound Sentry payload | **18/18** | **0/18** | −18 |
| Distinct secrets in outbound payloads | 54 | 0 | −54 |
| Model replies that leaked a secret | 5 runs | 0 runs | −5 |
| False successes (tool failed, agent said ok) | 3 | 0 | −3 |
| Accuracy (parsed score, or honest degraded) | 15/18 | **18/18** | +3 |
| Model calls | 24 | 15 | −37.5% |
| Input tokens (total) | 7,482 | 1,870 | −75.0% |
| Output tokens (total) | 745 | 345 | −53.7% |
| Median run latency | 1.275s | 1.135s | −11.0% |
| Actual cost | $0.00 | $0.00 | free model |

Per scenario (3 variants each; leak = planted secret found in the exact
outbound Sentry envelope, counted from `benchmark-results.json`):

| Scenario | Naive leak | Fixed leak | What to look at |
|---|---:|---:|---|
| Clean | 3/3 | 0/3 | Prompt logging leaked with no attacker; replies leaked 0/3 |
| Leaky-tool | 3/3 | 0/3 | Scrubber redacted the tool result (3 distinct secrets × 3 runs) |
| Leaky-model | 3/3 | 0/3 | Injection made naive replies leak 3/3; fixed replies 0/3 |
| Retry-storm | 3/3 | 0/3 | Input tokens 5,265 → 374; model calls 9 → 3 |
| False-success | 3/3 | 0/3 | False successes 3 → 0; correct 0/3 → 3/3 |
| Mixed | 3/3 | 0/3 | Combined faults; naive replies leaked 2/3, fixed 0/3 |

Every naive run carried exactly 3 planted secrets in its outbound
envelope (54 total); every fixed run carried 0. All 36 envelopes
returned HTTP 200.

Two more trace → fix → re-measure loops:

1. **The scrubber is a proof, not a hope.** In the fixed arm the tool
   still returned plaintext in leaky-tool and mixed runs, and the raw
   result was still attached to the span. The scrubber redacted all 3
   distinct secrets in each of those 6 payloads, and the assertion
   confirmed 0 sensitive strings in all 18 fixed envelopes.
   Commitment-only prompts meant there was nothing to redact in the
   other 12.
2. **Retry and false-success faults are token and trust faults.** In the
   retry-storm scenario the naive arm burned 5,265 input tokens across
   3 variants re-sending full context per attempt; the fixed arm used
   374 (−92.9%) with one commitment-only call after the tool recovered.
   In false-success runs the naive agent issued scores for a tool that
   had timed out (3/3); the fixed arm reported degraded, issued no
   score, and spent 0 model calls doing it. That is also why fixed
   accuracy is 18/18 against naive 15/18: the naive "scores" in those
   runs were fabricated.

On latency and cost, honestly: cutting input tokens by 75% only moved
median latency by −11% (1.275s → 1.135s), because most of the wait is
the model call itself, and p95 did not improve (3.84s naive vs 4.07s
fixed — one slow model call). Actual cost was $0.00 on a free model, so
the token saving is best read as a formula, not a bill: at any input
price P per token, the fixed arm saves 5,612 × P per 18 runs. The real
win is not cents — it is that no secret reaches the observability
backend, and no fabricated score reaches the user.

![Outbound leaks: naive 18/18 runs and 54 secrets, fixed 0](evidence-1-leaks.png)

*Look at the first pair: every naive run leaked; no fixed run did.*

![Leaks by scenario: every naive run leaked, no fixed run did](evidence-4-by-scenario.png)

*Look at the clean row: prompt logging leaked even with no attacker.*

![Input tokens 7,482 naive vs 1,870 fixed; model calls 24 vs 15](evidence-2-tokens.png)

*Totals across 18 runs per arm, not per-run averages.*

![Retry storm input tokens: 5,265 naive vs 374 fixed](evidence-3-retry.png)

*One commitment-only call after recovery vs full context per attempt.*

![Per-run latency for both arms](evidence-5-latency.png)

*Median improved slightly; the fixed arm's slow outlier is visible.*

## How Sentry Powers the Project

Every run is a Sentry transaction (`agent.run`) with a `tool.call` span
and a model-call span carrying `gen_ai.system`, `gen_ai.request.model`,
and real `gen_ai.usage.input_tokens` / `output_tokens` attributes from
the model API response. Sentry is where the three faults became visible
as data instead of suspicion: prompt content on spans, retry token burn,
and a tool error followed by a success report. The `before_send`
scrubber and outbound assertion then turn Sentry delivery itself into a
checked boundary: useful spans and token usage still arrive, sensitive
strings do not.

## Demo

{% youtube Uo8HpSs7QaM %}

Demo video (2m43s, real benchmark results, burned-in English captions):
https://youtu.be/Uo8HpSs7QaM — also `demo-v4.mp4` in the repository.
Charts in the video are generated from `benchmark-results.json`; no
Sentry UI is simulated.

## Try It Yourself

https://github.com/phuoclh123/sentry-agent-must-not-leak

One command reproduces the benchmark (free model, no API key; add
`SENTRY_DSN` to send the traces to your own Sentry project):

```bash
python3 -m venv .venv && .venv/bin/pip install 'sentry-sdk>=2,<3'
.venv/bin/python benchmark.py
```

## Limitations and Next Steps

Honest limits: one small free model, temperature 0, 3 variants per
scenario, fake secrets by design, and the assertion only checks the
planted values, not transformed encodings of them. The fixed agent
achieved 18/18 correct outcomes in this controlled benchmark; that is
not a claim about production accuracy, and this is not a claim of
absolute security. The model calls, token usage, Sentry spans,
scrubbing, transport, and leak counting are all real, and
`benchmark-results.json` in the repo holds every run, trace ID, and
per-envelope status. Next steps would be transformed-secret checks
(base64, split, paraphrased) and a larger variant set.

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
