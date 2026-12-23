# DEV v6 edit — exact insertion (23/12/2026)

Insert the block below into the live article
https://dev.to/phuoclh123/tracing-an-agent-that-must-not-leak-2647
immediately after the "## Try It Yourself" code block, before
"## Limitations and Next Steps". Change nothing else. No new video.

---

## Re-run It Live in Your Browser

Don't take the table on faith — re-run the whole benchmark yourself,
right now, in one click:

**▶ https://raw.githack.com/phuoclh123/sentry-agent-must-not-leak/main/docs/index.html**

The page runs all 36 runs live against the same real free model
(`upstage/solar-mini-4-5-free`, no key, $0), scans each outbound trace
payload for the planted fake secrets, and shows the naive-vs-fixed
table from the responses your browser actually receives. It also
offers a timestamped evidence JSON download of your run. Honest scope:
the browser version scans the constructed outbound payload locally and
does not deliver envelopes to Sentry — `benchmark.py` in the repo is
the canonical run (add your own `SENTRY_DSN` for real delivery).

I re-ran it myself on 23 Dec 2026 before adding this section
(`benchmark-rerun-2026-12-23.json` in the repo): naive leaked in
18/18 runs, fixed in 0/18, and input tokens reproduced exactly —
7,482 → 1,870. One number moved: naive replies leaked in 2 runs this
time instead of 5. That is model variance at temperature 0, reported
as measured; the trace leak, which is the claim of this post, did not
move at all.
