"""
Deterministic ("canonical") serialization of a logbook's data.

This is the single most bug-prone part of the whole system: the exact
same byte sequence must be produced both when a logbook is *sealed*
(institution approves/edits) and when it is later *verified*
(``GET /verify/{token}``). If the two code paths ever diverge — a
different field order, a different date format, an extra whitespace —
genuine, unmodified logbooks will fail verification.

To guard against that, there is exactly **one** function
(``build_canonical_logbook_payload``) that both the sealing code
(``hmac_service.seal_logbook``) and the verification code
(``hmac_service.verify_logbook``) call. Never duplicate this logic
elsewhere.

Determinism rules enforced here:
    1. Dict keys are always sorted (``sort_keys=True``).
    2. No extraneous whitespace (compact ``separators``).
    3. Entries are sorted by their primary key (``id``) before
       serialization, so insertion order in the database can never
       change the resulting hash.
    4. All dates/datetimes are rendered as ISO-8601 strings.
    5. UUIDs are rendered as plain strings.
"""

import json
from typing import Any, Iterable

from app.models.logbook import Logbook
from app.models.logbook_entry import LogbookEntry


def _serialize_entry(entry: LogbookEntry) -> dict[str, Any]:
    """Convert a single ``LogbookEntry`` into a canonical, JSON-safe dict."""
    return {
        "id": str(entry.id),
        "unit_id": str(entry.unit_id),
        "supervisor_id": str(entry.supervisor_id),
        "clinical_center_id": str(entry.clinical_center_id),
        "entry_date": entry.entry_date.isoformat(),
        "title": entry.title,
        "description": entry.description or "",
        "examination": entry.examination,
        "aided": entry.aided,
        "outcome": entry.outcome or "",
    }


def build_canonical_logbook_payload(logbook: Logbook, entries: Iterable[LogbookEntry]) -> str:
    """
    Build the canonical JSON string representing a logbook's sealed state.

    Parameters
    ----------
    logbook:
        The parent ``Logbook`` row (used for stable identifying metadata).
    entries:
        The entries belonging to that logbook at the moment of sealing
        or verification. Order does not matter — this function sorts
        them deterministically by ``id``.

    Returns
    -------
    str
        A compact, deterministically ordered JSON string. This is the
        exact byte sequence that gets HMAC-signed / re-checked.
    """
    sorted_entries = sorted(entries, key=lambda e: str(e.id))

    payload = {
        "student_id": str(logbook.student_id),
        "logbook_type": logbook.logbook_type.value,
        "locked_at": logbook.locked_at.isoformat() if logbook.locked_at else None,
        "entries": [_serialize_entry(e) for e in sorted_entries],
    }

    return json.dumps(payload, sort_keys=True, separators=(",", ":"))
