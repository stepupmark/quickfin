"""Enforce non-overlapping accounting periods at the database level.

The unique constraint on ``(organization, period_start, period_end)`` only stops
*identical* ranges. A GiST exclusion constraint stops *any* overlap, which is what
makes "the period covering a date" a single, well-defined row - and therefore what
makes period locking enforceable rather than advisory.

``btree_gist`` is needed so a ``uuid`` column can take part in a GiST index.
"""

from __future__ import annotations

from django.db import migrations

FORWARD_SQL = """
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE tenants_accounting_period
    ADD CONSTRAINT period_no_overlap
    EXCLUDE USING gist (
        organization_id WITH =,
        daterange(period_start, period_end, '[]') WITH &&
    );

ALTER TABLE tenants_financial_year
    ADD CONSTRAINT financial_year_no_overlap
    EXCLUDE USING gist (
        organization_id WITH =,
        daterange(start_date, end_date, '[]') WITH &&
    );
"""

REVERSE_SQL = """
ALTER TABLE tenants_financial_year
    DROP CONSTRAINT IF EXISTS financial_year_no_overlap;

ALTER TABLE tenants_accounting_period
    DROP CONSTRAINT IF EXISTS period_no_overlap;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("tenants", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(FORWARD_SQL, REVERSE_SQL),
    ]
