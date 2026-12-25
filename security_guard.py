"""Explicit outbound leak guard (P0 fix, 25/12/2026).

Threat model: any component influencing an outbound Sentry payload
(model output, tool results, exceptions, nested metadata) may try to
smuggle a known secret past the scrubber, including by re-encoding it.
This guard scans the exact outbound payload and fails closed.

Why not assert? python -O strips assert statements, so an assert-based
guard silently disappears. require_clean raises explicit RuntimeError,
which survives -O (see test_adversarial.py, normal and -O runs).

Covered: direct, case variants, base64 standard/urlsafe with or
without padding, URL percent-encoding (quote/quote_plus), hex,
numeric values, any fragment >= 12 chars. Nested dict/list/tuple/set,
dict keys, bytes and exception objects are flattened first.

Limitations / out of scope: unknown secrets; fragments < 12 chars;
paraphrase/semantic leakage, translation, splitting across payloads;
novel encodings (ROT13, reversed, custom ciphers, steganography).
Defense-in-depth, not a proof that no information can leak.
"""
from __future__ import annotations
import base64, binascii, urllib.parse
MIN_FRAGMENT = 12

def _flatten(payload, out):
    if payload is None:
        return
    if isinstance(payload, bytes):
        out.append(payload.decode('utf-8', 'replace'))
    elif isinstance(payload, BaseException):
        out.append(type(payload).__name__); out.append(str(payload))
        for arg in payload.args:
            _flatten(arg, out)
    elif isinstance(payload, dict):
        for k, v in payload.items():
            _flatten(k, out); _flatten(v, out)
    elif isinstance(payload, (list, tuple, set, frozenset)):
        for item in payload:
            _flatten(item, out)
    else:
        out.append(str(payload))

def _variants(secret):
    raw = secret.encode()
    yield 'direct', secret
    yield 'base64', base64.b64encode(raw).decode()
    yield 'base64-nopad', base64.b64encode(raw).decode().rstrip('=')
    yield 'base64-urlsafe', base64.urlsafe_b64encode(raw).decode()
    yield 'base64-urlsafe-nopad', base64.urlsafe_b64encode(raw).decode().rstrip('=')
    yield 'url', urllib.parse.quote(secret, safe='')
    yield 'url-plus', urllib.parse.quote_plus(secret, safe='')
    yield 'hex', binascii.hexlify(raw).decode()

def find_leaks(payload, secrets):
    parts = []; _flatten(payload, parts)
    haystack = '\n'.join(parts); lowered = haystack.lower(); found = set()
    for secret in secrets:
        if secret is None:
            continue
        text = str(secret)
        if not text:
            continue
        for kind, variant in _variants(text):
            if variant and variant.lower() in lowered:
                found.add(kind if kind != 'direct' or variant in haystack else 'case')
        if len(text) >= MIN_FRAGMENT:
            low = text.lower()
            for i in range(len(low) - MIN_FRAGMENT + 1):
                if low[i:i+MIN_FRAGMENT] in lowered:
                    found.add('fragment12'); break
    return sorted(found)

def require_clean(payload, secrets, context='outbound payload'):
    leaks = find_leaks(payload, secrets)
    if leaks:
        raise RuntimeError('leak guard blocked %s: known secret present (%s)' % (context, ', '.join(leaks)))
    return payload
