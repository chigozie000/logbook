"""
Logbook tamper-evidence via HMAC.

Design recap (see project design document, Section 5):

- No separate "signatures" table exists. Because HMAC is deterministic,
  the digest is stored directly on ``logbooks.integrity_hash`` and is
  simply recomputed and overwritten whenever the logbook is (re)sealed.
- Sealing happens exactly twice in the system's lifecycle:
    1. When an institution *approves* a logbook (first lock).
    2. When an institution *edits* an already-locked logbook to fix an
       error (re-lock).
- Verification recomputes the digest from the *current* database state
  using the identical canonical serialization and compares it to the
  stored value using a constant-time comparison.

The signing key (``HMAC_SECRET``) lives only in application
configuration and is never exposed via any API response.
"""

import hashlib
import hmac
from collections.abc import Iterable

from app.config import get_settings
from app.models.logbook import Logbook
from app.models.logbook_entry import LogbookEntry
from app.utils.canonical_json import build_canonical_logbook_payload

settings = get_settings()


def compute_integrity_hash(logbook: Logbook, entries: Iterable[LogbookEntry]) -> str:
    """
    Compute the HMAC-SHA256 integrity hash for a logbook's current state.

    Parameters
    ----------
    logbook:
        The logbook whose state is being sealed or checked.
    entries:
        The entries currently belonging to that logbook.

    Returns
    -------
    str
        A hex-encoded HMAC-SHA256 digest.
    """
    canonical_payload = build_canonical_logbook_payload(logbook, entries)
    digest = hmac.new(
        key=settings.hmac_secret.encode("utf-8"),
        msg=canonical_payload.encode("utf-8"),
        digestmod=hashlib.sha256,
    )
    return digest.hexdigest()


def seal_logbook(logbook: Logbook, entries: Iterable[LogbookEntry]) -> str:
    """
    Compute and return a fresh integrity hash to store on the logbook.

    Called at the moment of institution approval (first lock) and again
    any time the institution edits a locked logbook. The caller is
    responsible for assigning the returned value to
    ``logbook.integrity_hash`` and committing the change.
    """
    return compute_integrity_hash(logbook, entries)


def verify_logbook(logbook: Logbook, entries: Iterable[LogbookEntry]) -> bool:
    """
    Check whether a logbook's current data matches its stored integrity hash.

    Uses ``hmac.compare_digest`` for a constant-time comparison, which
    avoids leaking timing information that could otherwise assist an
    attacker probing for a matching hash.

    Returns
    -------
    bool
        True if the current data is unmodified since the last seal,
        False if it has drifted (including the case where no hash has
        ever been stored, e.g. an un-locked logbook).
    """
    if not logbook.integrity_hash:
        return False

    recomputed = compute_integrity_hash(logbook, entries)
    return hmac.compare_digest(recomputed, logbook.integrity_hash)
