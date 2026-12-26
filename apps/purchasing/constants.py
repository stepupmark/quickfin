"""Purchasing vocabulary."""

from __future__ import annotations

#: Rounding quantum for a document's grand total (whole rupees).
ROUNDING_QUANTUM = "1"

#: ``AuditAction``-style labels for the document lifecycle.
EVENT_CREATE = "CREATE"
EVENT_UPDATE = "UPDATE"
EVENT_DELETE = "DELETE"
EVENT_POST = "POST"
EVENT_VOID = "VOID"
