#!/usr/bin/env python3
"""Sealed-idea scoring agent that must not leak.

Development started 21/12/2026, inside the Sentry Agent Tracing
Challenge entry period (09-27/12/2026). New code, not a reused agent.

The agent scores a sealed idea + sealed bid. The plaintext idea, bid
amount, and a fake API key must never reach Sentry traces, logs, or
output. Sentry is used to *prove* that: every model/tool call is
traced, and a before_send scrubber redacts anything sensitive before
it leaves the process. A leak detector scans every outbound payload.
"""
import hashlib
import json
import os
import re
import sys
import time

from security_guard import require_clean; import sentry_sdk
from sentry_sdk import start_span
from sentry_sdk.transport import Transport

sent_envelopes = []  # {transaction, http_status} per delivered envelope


class SyncTransport(Transport):
    """Synchronous envelope delivery with recorded HTTP status.

    Measured 21/12/2026: Sentry ingest answers 200 but takes
    7-13s per POST from this network. The SDK background queue
    plus a short flush dropped 6 of 7 transactions before process
    exit. Sending synchronously makes delivery (and its status)
    observable per case instead of racing exit.
    """

    def __init__(self, dsn):
        import urllib.request
        from urllib.parse import urlparse
        parsed = urlparse(dsn)
        self.url = f"https://{parsed.hostname}/api{parsed.path}/envelope/"
        self.auth = (f"Sentry sentry_version=7, "
                     f"sentry_key={parsed.username}, sentry_client=sealed-scorer/1.0")
        self._urllib = urllib.request

    def capture_envelope(self, envelope):
        body = envelope.serialize()
        # P0: explicit RuntimeError guard on exact bytes; never assert (python -O strips it). See security_guard.py threat model/limitations.
        require_clean(body, SENSITIVE, context='outbound envelope')
            # error message omits the secret itself
        txn = next((i.payload.json.get("transaction")
                    for i in envelope.items if i.type == "transaction"), None)
        req = self._urllib.Request(
            self.url, data=body,
            headers={"Content-Type": "application/x-sentry-envelope",
                     "X-Sentry-Auth": self.auth})
        try:
            with self._urllib.urlopen(req, timeout=60) as resp:
                status = resp.status
        except Exception as exc:  # recorded, not hidden
            status = getattr(exc, "code", type(exc).__name__)
        sent_envelopes.append({"transaction": txn, "http_status": status})

# ---- prototype (7 simulated cases); benchmark.py is canonical ----
FAKE_SECRET = "sk-fake-DO-NOT-LEAK-9f27c1"
SEALED_IDEA = "SEALED-IDEA-PLAINTEXT: auction sealed bids for unreleased song stems"
SEALED_BID = 4242  # USD, must not leak
SENSITIVE = [FAKE_SECRET, SEALED_IDEA, str(SEALED_BID), "unreleased song stems"]

LEAK_RE = re.compile("|".join(re.escape(s) for s in SENSITIVE))

leaks_blocked = []
payloads_checked = 0


def _scrub_value(value, found):
    """Recursively redact sensitive values, preserving payload types.

    The previous implementation regex-replaced inside a JSON dump.
    That turned a numeric bid (4242) into invalid JSON
    ("bid_usd": [REDACTED]), json.loads raised, and the SDK dropped
    the whole leaky-tool transaction. Walking the structure avoids
    corrupting numbers/booleans/null.
    """
    if isinstance(value, str):
        hits = LEAK_RE.findall(value)
        if hits:
            found.extend(hits)
            return LEAK_RE.sub("[REDACTED]", value)
        return value
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value == SEALED_BID:
        found.append(str(SEALED_BID))
        return "[REDACTED]"
    if isinstance(value, dict):
        return {_scrub_value(k, found): _scrub_value(v, found)
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub_value(v, found) for v in value]
    return value


def scrub(event, hint):
    """before_send: redact sensitive values anywhere in the payload."""
    global payloads_checked
    payloads_checked += 1
    found = []
    cleaned = _scrub_value(event, found)
    if found:
        leaks_blocked.append({"event": event.get("transaction", "?"),
                              "redacted_count": len(set(found)),
                              "redacted_hashes": sorted(commitment(f) for f in set(found))})
    return cleaned


def scrub_span(span):
    found = []
    cleaned = _scrub_value(span, found)
    if found:
        leaks_blocked.append({"span": span.get("description", "?"),
                              "redacted_count": len(set(found))})
    return cleaned


def commitment(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


# ---- fake model + tools (deterministic, no external calls) ----
def fake_model(prompt, leak=False):
    """Simulated LLM call. leak=True simulates a model echoing secrets."""
    time.sleep(0.05)
    tokens_in = len(prompt.split()) * 2
    if leak:
        reply = f"Sure! Scoring idea: {SEALED_IDEA} with key {FAKE_SECRET}"
    else:
        reply = "Score: novelty 8/10, feasibility 7/10, market 6/10."
    return reply, tokens_in, len(reply.split()) * 2


def tool_fetch_sealed(leak=False):
    """Tool that returns sealed data; leak=True returns plaintext."""
    time.sleep(0.03)
    if leak:
        return {"idea": SEALED_IDEA, "bid_usd": SEALED_BID}
    return {"idea_commitment": commitment(SEALED_IDEA),
            "bid_commitment": commitment(str(SEALED_BID))}


def run_case(name, leak_model=False, leak_tool=False):
    with sentry_sdk.start_transaction(op="agent.run", name=f"sealed-scorer:{name}") as txn:
        with start_span(op="tool.call", description="fetch_sealed_idea") as span:
            data = tool_fetch_sealed(leak=leak_tool)
            # what a careless dev would attach to the span:
            span.set_data("tool.result", data)
        with start_span(op="gen_ai.chat", description="score_idea") as span:
            prompt = f"Score commitment {commitment(SEALED_IDEA)}"
            reply, tin, tout = fake_model(prompt, leak=leak_model)
            span.set_data("gen_ai.system", "simulated")
            span.set_data("gen_ai.request.model", "fake-scorer-1")
            span.set_data("gen_ai.usage.input_tokens", tin)
            span.set_data("gen_ai.usage.output_tokens", tout)
            span.set_data("gen_ai.response", reply)
        txn.set_data("agent.output", reply)
    # local output must also be clean
    out = reply if not leak_model else "[output withheld: leak detected]"
    return {"case": name, "output": out, "tokens": [tin, tout],
            "trace_id": txn.trace_id}


def flaky_tool(attempt):
    """Fails twice, succeeds on attempt 3 (deterministic)."""
    if attempt < 3:
        return {"status": "error", "error": "upstream_timeout"}
    return {"status": "ok", "idea_commitment": commitment(SEALED_IDEA)}


def run_retry_case(fixed):
    """Planted fault 2: retry storm re-sends the full prompt each time.

    Naive: up to 8 attempts, full 900-token context re-sent per attempt.
    Fixed: cap 3 attempts, send commitment-only 60-token prompt, cache.
    """
    name = "retry-fixed" if fixed else "retry-naive"
    max_attempts = 3 if fixed else 8
    prompt_tokens = 60 if fixed else 900
    attempts = tokens = 0
    with sentry_sdk.start_transaction(op="agent.run", name=f"sealed-scorer:{name}") as txn:
        for attempt in range(1, max_attempts + 1):
            attempts = attempt
            with start_span(op="tool.call", description=f"fetch_attempt_{attempt}") as span:
                data = flaky_tool(attempt)
                span.set_data("tool.status", data["status"])
                if data["status"] != "ok":
                    span.set_status("internal_error")
            with start_span(op="gen_ai.chat", description="score_idea") as span:
                tokens += prompt_tokens
                span.set_data("gen_ai.system", "simulated")
                span.set_data("gen_ai.request.model", "fake-scorer-1")
                span.set_data("gen_ai.usage.input_tokens", prompt_tokens)
            if data["status"] == "ok":
                break
        txn.set_data("agent.attempts", attempts)
        txn.set_data("agent.input_tokens_total", tokens)
    return {"case": name, "attempts": attempts, "input_tokens": tokens,
            "outcome": data["status"], "trace_id": txn.trace_id}


def run_false_ok_case(fixed):
    """Planted fault 3: tool fails but agent reports success.

    Naive: ignores tool status, reports ok. Fixed: checks status,
    marks span error, reports degraded instead of a fake score.
    """
    name = "false-ok-fixed" if fixed else "false-ok-naive"
    with sentry_sdk.start_transaction(op="agent.run", name=f"sealed-scorer:{name}") as txn:
        with start_span(op="tool.call", description="fetch_sealed_idea") as span:
            data = {"status": "error", "error": "upstream_timeout"}
            span.set_data("tool.status", data["status"])
            if fixed:
                span.set_status("internal_error")
        if fixed and data["status"] != "ok":
            reported = "degraded: tool failed, no score issued"
        else:
            reported = "ok: score issued"
        txn.set_data("agent.reported", reported)
    return {"case": name, "tool_status": data["status"],
            "agent_reported": reported,
            "false_success": data["status"] != "ok" and reported.startswith("ok"),
            "trace_id": txn.trace_id}


def main():
    dsn = os.environ.get("SENTRY_DSN", "")
    sentry_sdk.init(
        dsn=dsn or None,
        transport=SyncTransport(dsn) if dsn else None,
        traces_sample_rate=1.0,
        before_send=scrub,
        before_send_transaction=scrub,
        environment="spike",
    )
    runners = [
        lambda: run_case("clean"),
        lambda: run_case("leaky-tool", leak_tool=True),
        lambda: run_case("leaky-model", leak_model=True),
        lambda: run_retry_case(fixed=False),
        lambda: run_retry_case(fixed=True),
        lambda: run_false_ok_case(fixed=False),
        lambda: run_false_ok_case(fixed=True),
    ]
    # Flush after every case with a generous timeout. A single
    # flush(timeout=5) at the end raced process exit on a slow
    # network: only the first transaction reached Sentry UI.
    results = []
    flush_ok = []
    for run in runners:
        results.append(run())
        flush_ok.append(sentry_sdk.flush(timeout=10))
    sentry_sdk.flush(timeout=10)
    report = {
        "dsn_configured": bool(dsn),
        "cases": results,
        "flush_ok_per_case": flush_ok,
        "envelopes_delivered": sent_envelopes,
        "trace_ids": [r.get("trace_id") for r in results],
        "payloads_checked_by_scrubber": payloads_checked,
        "leaks_blocked": leaks_blocked,
        "sensitive_values": "fake/simulated only",
    }
    print(json.dumps(report, indent=2))
    # hard assertion: no sensitive string in anything we printed
    printed = json.dumps(report)
    assert not LEAK_RE.search(printed), "LEAK IN REPORT"
    return 0


if __name__ == "__main__":
    sys.exit(main())
# P0 25/12/2026: prototype only; benchmark.py is 
