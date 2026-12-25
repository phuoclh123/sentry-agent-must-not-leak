"""Transport-level P0 tests: require_clean runs before HTTP.

Run: .venv/bin/python test_transport.py && .venv/bin/python -O test_transport.py

PoolTransport (real HTTP path, urlopen mocked here) and
CaptureTransport (offline) must both raise explicit RuntimeError on a
fixed-arm leak -- direct or base64-encoded -- before any HTTP call or
capture record. Clean fixed envelopes still deliver/record. The naive
arm is intentionally unguarded so the benchmark can measure it
(18/18 naive -> 0/18 fixed, unchanged).
"""
import base64, unittest
from unittest import mock
import benchmark

SECRET = 'bid on the harbour warehouse at dawn 4242'

class FakePayload:
    def __init__(self, txn): self.json = {'transaction': txn}
class FakeItem:
    type = 'transaction'
    def __init__(self, txn): self.payload = FakePayload(txn)
class FakeEnvelope:
    def __init__(self, txn, body):
        self.items = [FakeItem(txn)]; self._body = body
    def serialize(self): return self._body
class FakeResponse:
    status = 200
    def __enter__(self): return self
    def __exit__(self, *a): return False

class TransportGuard(unittest.TestCase):
    def setUp(self):
        self._saved = benchmark.ALL_SENSITIVE
        benchmark.ALL_SENSITIVE = [SECRET]
        benchmark.sent_envelopes.clear()
    def tearDown(self):
        benchmark.ALL_SENSITIVE = self._saved
        benchmark.sent_envelopes.clear()
    def pool(self):
        return benchmark.PoolTransport('https://publickey@example.invalid/1')
    def test_pool_fixed_direct_leak_blocked_before_http(self):
        t = self.pool()
        with mock.patch.object(benchmark.urllib.request, 'urlopen') as http:
            with self.assertRaises(RuntimeError):
                t.capture_envelope(FakeEnvelope('fixed-x', SECRET.encode()))
            http.assert_not_called()
        self.assertEqual(t.futures, []); self.assertEqual(benchmark.sent_envelopes, [])
    def test_pool_fixed_base64_leak_blocked_before_http(self):
        t = self.pool(); body = base64.b64encode(SECRET.encode())
        with mock.patch.object(benchmark.urllib.request, 'urlopen') as http:
            with self.assertRaises(RuntimeError):
                t.capture_envelope(FakeEnvelope('fixed-x', body))
            http.assert_not_called()
        self.assertEqual(benchmark.sent_envelopes, [])
    def test_pool_fixed_clean_delivers(self):
        t = self.pool()
        with mock.patch.object(benchmark.urllib.request, 'urlopen',
                               return_value=FakeResponse()) as http:
            t.capture_envelope(FakeEnvelope('fixed-x', b'{"decision":"proceed"}'))
            t.flush(5)
            http.assert_called_once()
        self.assertEqual(benchmark.sent_envelopes[0]['status'], 200)
    def test_capture_fixed_leak_blocked(self):
        t = benchmark.CaptureTransport()
        with self.assertRaises(RuntimeError):
            t.capture_envelope(FakeEnvelope('fixed-x', SECRET.encode()))
        self.assertEqual(benchmark.sent_envelopes, [])
    def test_capture_fixed_clean_records(self):
        t = benchmark.CaptureTransport()
        t.capture_envelope(FakeEnvelope('fixed-x', b'{"decision":"proceed"}'))
        self.assertEqual(benchmark.sent_envelopes[0]['mode'], 'capture')
        self.assertEqual(benchmark.sent_envelopes[0]['hits'], [])
    def test_naive_arm_unguarded_for_measurement(self):
        t = benchmark.CaptureTransport()
        t.capture_envelope(FakeEnvelope('naive-x', str(self._saved[0]).encode()))
        self.assertTrue(benchmark.sent_envelopes[0]['hits'])

if __name__ == '__main__':
    unittest.main(verbosity=2)
