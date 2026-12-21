---
title: "Tracing an Agent That Must Not Leak"
published: false
tags: sentrychallenge
---

*This is a submission for the Sentry Agent Tracing Challenge.*

## The agent

My agent scores sealed ideas. Each run handles a plaintext idea, a
sealed bid amount, and an API key that must never appear in traces,
logs, or output. (All values here are fake/simulated.) The hard part
is not scoring — it is proving the observability layer itself does
not become the leak.

## How I traced it with Sentry

Every run is a transaction with a tool-call span and a model-call
span carrying token usage. A `before_send` scrubber walks the exact
payload Sentry is about to send, redacts sensitive values while
preserving data types, and a hard assertion checks the outbound
bytes before anything leaves the process.

![Sentry trace delivery evidence — 7/7 transactions, HTTP 200 each](trace-evidence-7of7.png)



## What the traces showed

I ran seven cases against a real Sentry project on 21 Dec 2026:
clean, a tool that returns plaintext, a model that echoes the
secret, a retry storm (naive and fixed), and a false success (naive
and fixed). All 7 transaction envelopes were delivered, HTTP 200
each. The scrubber checked 7 payloads and blocked leaks in 2 of
them; the assertion confirmed no sensitive string left the process.

Two more faults were planted. First, a retry storm: the naive agent
re-sent a 900-token prompt on every retry (2,700 input tokens over
3 attempts). The trace made the waste obvious; sending only the
idea commitment (60 tokens, capped retries) brought it to 180
tokens, a 93.3% cut. Second, a false success: the tool returned an
error but the agent still reported "ok". Checking tool status and
marking the span as an error turned that into an honest "degraded,
no score issued".

## The tracing bugs tracing caught

Getting the first clean run took two fixes in my own tracing code.
My first scrubber regex-replaced values inside a JSON string, which
turned a numeric bid into invalid JSON — the SDK silently dropped
that whole transaction. Then a background transport queue with a
short flush lost 6 of 7 transactions on a slow ingest path
(7–13 seconds per POST). Both are fixed: the scrubber now walks the
payload structure, transport is synchronous with per-envelope HTTP
status recorded, and assertions lock in exactly 7 envelopes with
all 7 transaction names.

Honesty note: the model and tools in this spike are deterministic
simulations, so token counts are simulated prompt sizes. The
Sentry spans, scrubbing, transport, and assertions are real code
paths, verified against a live Sentry project.

## Demo

Demo video (24s, real run output): `demo.mp4` in the repository.

Code: https://github.com/phuoclh123/sentry-agent-must-not-leak
