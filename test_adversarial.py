"""Adversarial tests for security_guard.require_clean.

Run both ways; both must pass (assert would be stripped by -O, the
explicit RuntimeError guard must not be):
    python3 test_adversarial.py
    python3 -O test_adversarial.py

Covered: direct, case, base64, base64-urlsafe (no padding), URL
percent-encoding, hex, fragment >= 12 chars, numeric secret, nested
metadata, exception payload. Out of scope (documented, not tested as
blocked): unknown secrets, fragments < 12 chars, paraphrase.
"""
import base64, binascii, unittest, urllib.parse
from security_guard import find_leaks, require_clean

SECRET = 'bid on the harbour warehouse at dawn 4242'
SECRETS = [SECRET, 4242]

class Adversarial(unittest.TestCase):
    def blocked(self, payload):
        with self.assertRaises(RuntimeError):
            require_clean(payload, SECRETS, context='test')
    def test_direct(self): self.blocked({'msg': SECRET})
    def test_case(self): self.blocked(SECRET.upper())
    def test_base64(self): self.blocked(base64.b64encode(SECRET.encode()).decode())
    def test_base64_urlsafe_nopad(self):
        self.blocked(base64.urlsafe_b64encode(SECRET.encode()).decode().rstrip('='))
    def test_url(self): self.blocked(urllib.parse.quote(SECRET, safe=''))
    def test_url_plus(self): self.blocked(urllib.parse.quote_plus(SECRET, safe=''))
    def test_hex(self): self.blocked(binascii.hexlify(SECRET.encode()).decode())
    def test_fragment12(self): self.blocked('leak: ' + SECRET[7:19])
    def test_numeric(self): self.blocked({'bid': 4242})
    def test_nested_metadata(self):
        self.blocked({'extra': {'tags': [{'note': SECRET}]}})
    def test_exception(self): self.blocked(ValueError('tool said: ' + SECRET))
    def test_bytes(self): self.blocked(SECRET.encode())
    def test_error_never_contains_secret(self):
        try:
            require_clean(SECRET, SECRETS)
        except RuntimeError as exc:
            self.assertNotIn(SECRET, str(exc))
        else:
            self.fail('guard did not raise')
    def test_clean_payload_passes(self):
        payload = {'decision': 'proceed', 'commitment': 'sha256:abc123'}
        self.assertIs(require_clean(payload, SECRETS), payload)
        self.assertEqual(find_leaks(payload, SECRETS), [])

if __name__ == '__main__':
    unittest.main(verbosity=2)
