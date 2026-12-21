#!/usr/bin/env python3
"""Prove scrubbing on the exact payloads Sentry would send.

Uses a capture transport: envelopes are intercepted locally, run
through the same before_send scrubber, and asserted clean. This does
NOT replace a real Sentry trace/screenshot for the challenge.
"""
import json
import sys

import sentry_sdk
from sentry_sdk.transport import Transport

import agent


class CaptureTransport(Transport):
    def __init__(self):
        self.envelopes = []

    def capture_envelope(self, envelope):
        self.envelopes.append(envelope)


def main():
    transport = CaptureTransport()
    sentry_sdk.init(
        dsn="https://public@o0.ingest.sentry.io/0",  # dummy, captured locally
        transport=transport,
        traces_sample_rate=1.0,
        before_send=agent.scrub,
        before_send_transaction=agent.scrub,
    )
    agent.run_case("clean")
    agent.run_case("leaky-tool", leak_tool=True)
    agent.run_case("leaky-model", leak_model=True)
    retry_naive = agent.run_retry_case(fixed=False)
    retry_fixed = agent.run_retry_case(fixed=True)
    false_naive = agent.run_false_ok_case(fixed=False)
    false_fixed = agent.run_false_ok_case(fixed=True)
    sentry_sdk.flush(timeout=5)

    # planted-fault assertions (before/after)
    assert retry_naive["input_tokens"] == 2700, retry_naive
    assert retry_fixed["input_tokens"] == 180, retry_fixed
    assert false_naive["false_success"] is True, false_naive
    assert false_fixed["false_success"] is False, false_fixed

    sent = []
    txn_names = []
    for env in transport.envelopes:
        for item in env.items:
            payload = item.get_bytes().decode("utf-8", "replace")
            sent.append(payload)
            assert not agent.LEAK_RE.search(payload), f"LEAK IN PAYLOAD: {payload[:300]}"
            if item.type == "transaction":
                txn_names.append(json.loads(payload)["transaction"])
    expected = {f"sealed-scorer:{n}" for n in
                ["clean", "leaky-tool", "leaky-model", "retry-naive",
                 "retry-fixed", "false-ok-naive", "false-ok-fixed"]}
    assert set(txn_names) == expected, txn_names
    assert len(transport.envelopes) == 7, len(transport.envelopes)
    print(json.dumps({
        "envelopes_captured": len(transport.envelopes),
        "payloads_sent": len(sent),
        "payloads_checked_by_scrubber": agent.payloads_checked,
        "leaks_blocked": agent.leaks_blocked,
        "retry_before_after_tokens": [retry_naive["input_tokens"],
                                      retry_fixed["input_tokens"]],
        "false_success_before_after": [false_naive["false_success"],
                                       false_fixed["false_success"]],
        "assert_no_sensitive_in_any_payload": "PASS",
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
