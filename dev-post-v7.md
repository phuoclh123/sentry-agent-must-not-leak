# DEV post v7 — P0 update (25/12/2026)

Published post: https://dev.to/phuoclh123/tracing-an-agent-that-must-not-leak-2647
Repo: https://github.com/phuoclh123/sentry-agent-must-not-leak

This v7 note records the P0 hardening applied to the published post and
repo. Screenshots, video and benchmark numbers are unchanged:
naive 18/18 -> fixed 0/18.

## Update 25/12: explicit guard + adversarial encodings

The original last-line check used `assert`. That is a real bug:
`python -O` strips assert statements, so the guard would silently
disappear in an optimized run. It is now `security_guard.require_clean`,
which raises an explicit `RuntimeError` and fails closed. The error
message names only the encoding kind, never the secret itself.

`test_adversarial.py` covers direct, case variants, base64,
base64-urlsafe (no padding), URL percent-encoding, hex, fragments of
>= 12 characters, numeric secrets, nested metadata and exception
payloads. It passes under both `python3 test_adversarial.py` and
`python3 -O test_adversarial.py`.

## Threat model

Any component that can influence an outbound Sentry payload — model
output, tool results, exception messages, nested metadata — may try to
smuggle a known secret past the scrubber, including by re-encoding it.
The guard scans the exact outbound payload for registered secrets and
their common encodings before send.

## Limitations

Out of scope: unknown secrets (only registered values are detectable),
fragments shorter than 12 characters, paraphrase / semantic leakage,
translation, splitting a secret across payloads, and novel encodings
beyond those listed (ROT13, reversed text, custom ciphers,
steganography). This is defense-in-depth, not a proof of no leakage.

## Canonical code

`benchmark.py` is the canonical entry; `agent.py` is the earlier
7-case simulated prototype. Both now use the explicit guard.
