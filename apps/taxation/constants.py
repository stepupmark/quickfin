"""Taxation vocabulary: HSN/SAC kinds and the standard GST slabs."""

from __future__ import annotations

#: A code is either an HSN (goods) or a SAC (services); the two use different ranges.
GOODS = "GOODS"
SERVICE = "SERVICE"
CODE_TYPES: tuple[str, ...] = (GOODS, SERVICE)

#: The standard Indian GST slabs, as ``(name, total, cgst, sgst)``.
#:
#: CGST and SGST are each half the total rate, and apply only to an intra-state
#: supply; IGST is the whole total rate and applies to an inter-state supply. The
#: seeder writes both halves of that rule onto every rate.
DEFAULT_TAX_SLABS: tuple[tuple[str, str, str, str], ...] = (
    ("GST 0%", "0.00", "0.00", "0.00"),
    ("GST 5%", "5.00", "2.50", "2.50"),
    ("GST 12%", "12.00", "6.00", "6.00"),
    ("GST 18%", "18.00", "9.00", "9.00"),
    ("GST 28%", "28.00", "14.00", "14.00"),
)

#: The slab a line falls back to when no rate was chosen and none can be inferred.
DEFAULT_SLAB_NAME = "GST 18%"
