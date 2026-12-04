"""Certificates for Curslink's own HTTPS calls (updates, the face model).

The packaged app carries its own Python, and that Python's OpenSSL only
trusts what it finds at a build-time path: on macOS that's nothing at all,
so every GitHub call failed with "unable to get local issuer certificate".
Work and school computers also often put their own root certificate in
front of HTTPS (a proxy, or antivirus web protection such as Bitdefender's),
which only the system's certificate store knows about.

So HTTPS here is verified by the system itself (``truststore``: Keychain on
macOS, the Windows certificate store, the distribution's bundle on Linux),
exactly like a browser on that computer. If that's unavailable, Python's
default store plus ``certifi``'s bundle. Verification is never switched off.

Links between Curslink devices don't use this: they're TLS-PSK
(:mod:`curslink.security`).
"""

from __future__ import annotations

import logging
import ssl
import threading

log = logging.getLogger(__name__)

_lock = threading.Lock()
_context: ssl.SSLContext | None = None


def _fallback_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        return ctx
    try:
        ctx.load_verify_locations(cafile=certifi.where())
    except (OSError, ssl.SSLError) as exc:
        log.warning("couldn't load certifi's certificates: %s", exc)
    return ctx


def build_context() -> ssl.SSLContext:
    """A new client context that checks servers against the system's trust store."""
    try:
        import truststore

        ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception as exc:  # missing, or the platform's API isn't there
        log.info("system certificate store unavailable (%s); using the bundled certificates", exc)
        return _fallback_context()
    return ctx


def https_context() -> ssl.SSLContext:
    """The shared context for urllib (``urlopen(..., context=https_context())``)."""
    global _context
    with _lock:
        if _context is None:
            _context = build_context()
        return _context
