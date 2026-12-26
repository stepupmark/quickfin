"""Database-level enforcement of the double-entry and immutability invariants.

The service layer already refuses bad input so the API can return a clean 400. These
triggers are the backstop for everything that bypasses the ORM - a psql session, a
data migration, a future service, or a bug:

* ``ledger_entry_balanced`` / ``ledger_lines_balanced`` - *deferrable* constraint
  triggers that fire at ``COMMIT`` and reject a posted entry whose lines do not sum
  to zero, or that has fewer than two lines. Deferring matters: lines are written
  one statement at a time, so the check can only be meaningful once the whole
  transaction is complete.

* ``ledger_entry_no_update`` / ``ledger_entry_no_delete`` / ``ledger_lines_no_change``
  - a posted entry and its lines are frozen. A correction is a reversal entry, never
  an edit.

Note: because the balance checks are deferred, they only run when a transaction
actually commits. Tests that assert on them must use ``TransactionTestCase``.
"""

from __future__ import annotations

from django.db import migrations

FORWARD_SQL = r"""
-- ---------------------------------------------------------------------------
-- 1. A posted entry must have at least two lines that sum to zero.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ledger_assert_lines_balanced() RETURNS trigger AS $$
DECLARE
    target_id uuid;
    entry_status varchar(16);
    debit_total numeric(19,4);
    credit_total numeric(19,4);
    line_count integer;
BEGIN
    IF TG_OP = 'DELETE' THEN
        target_id := OLD.entry_id;
    ELSE
        target_id := NEW.entry_id;
    END IF;

    SELECT status INTO entry_status FROM ledger_journal_entry WHERE id = target_id;
    IF entry_status IS NULL OR entry_status <> 'POSTED' THEN
        RETURN NULL;
    END IF;

    SELECT COALESCE(SUM(debit), 0), COALESCE(SUM(credit), 0), COUNT(*)
      INTO debit_total, credit_total, line_count
      FROM ledger_journal_line
     WHERE entry_id = target_id;

    IF line_count < 2 THEN
        RAISE EXCEPTION 'Journal entry % must have at least two lines', target_id
            USING ERRCODE = 'check_violation';
    END IF;

    IF debit_total <> credit_total THEN
        RAISE EXCEPTION 'Journal entry % is unbalanced: debits % <> credits %',
            target_id, debit_total, credit_total
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION ledger_assert_entry_balanced() RETURNS trigger AS $$
DECLARE
    debit_total numeric(19,4);
    credit_total numeric(19,4);
    line_count integer;
BEGIN
    IF NEW.status <> 'POSTED' THEN
        RETURN NULL;
    END IF;

    SELECT COALESCE(SUM(debit), 0), COALESCE(SUM(credit), 0), COUNT(*)
      INTO debit_total, credit_total, line_count
      FROM ledger_journal_line
     WHERE entry_id = NEW.id;

    IF line_count < 2 THEN
        RAISE EXCEPTION 'Journal entry % must have at least two lines', NEW.id
            USING ERRCODE = 'check_violation';
    END IF;

    IF debit_total <> credit_total THEN
        RAISE EXCEPTION 'Journal entry % is unbalanced: debits % <> credits %',
            NEW.id, debit_total, credit_total
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER ledger_lines_balanced
AFTER INSERT OR UPDATE OR DELETE ON ledger_journal_line
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION ledger_assert_lines_balanced();

CREATE CONSTRAINT TRIGGER ledger_entry_balanced
AFTER INSERT OR UPDATE ON ledger_journal_entry
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION ledger_assert_entry_balanced();

-- ---------------------------------------------------------------------------
-- 2. A posted entry, and its lines, are frozen.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ledger_block_posted_entry_change() RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'POSTED' THEN
        RAISE EXCEPTION 'Posted journal entry % is immutable; reverse it instead', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION ledger_block_posted_entry_removal() RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'POSTED' THEN
        RAISE EXCEPTION 'Posted journal entry % cannot be deleted; reverse it instead', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION ledger_block_posted_line_change() RETURNS trigger AS $$
DECLARE
    target_id uuid;
    entry_status varchar(16);
BEGIN
    IF TG_OP = 'DELETE' THEN
        target_id := OLD.entry_id;
    ELSE
        target_id := NEW.entry_id;
    END IF;

    SELECT status INTO entry_status FROM ledger_journal_entry WHERE id = target_id;
    IF entry_status = 'POSTED' THEN
        RAISE EXCEPTION 'Lines of posted journal entry % are immutable', target_id
            USING ERRCODE = 'restrict_violation';
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER ledger_entry_no_update
BEFORE UPDATE ON ledger_journal_entry
FOR EACH ROW EXECUTE FUNCTION ledger_block_posted_entry_change();

CREATE TRIGGER ledger_entry_no_delete
BEFORE DELETE ON ledger_journal_entry
FOR EACH ROW EXECUTE FUNCTION ledger_block_posted_entry_removal();

CREATE TRIGGER ledger_lines_no_change
BEFORE INSERT OR UPDATE OR DELETE ON ledger_journal_line
FOR EACH ROW EXECUTE FUNCTION ledger_block_posted_line_change();
"""

REVERSE_SQL = r"""
DROP TRIGGER IF EXISTS ledger_lines_no_change ON ledger_journal_line;
DROP TRIGGER IF EXISTS ledger_entry_no_delete ON ledger_journal_entry;
DROP TRIGGER IF EXISTS ledger_entry_no_update ON ledger_journal_entry;
DROP TRIGGER IF EXISTS ledger_entry_balanced ON ledger_journal_entry;
DROP TRIGGER IF EXISTS ledger_lines_balanced ON ledger_journal_line;

DROP FUNCTION IF EXISTS ledger_block_posted_line_change();
DROP FUNCTION IF EXISTS ledger_block_posted_entry_removal();
DROP FUNCTION IF EXISTS ledger_block_posted_entry_change();
DROP FUNCTION IF EXISTS ledger_assert_entry_balanced();
DROP FUNCTION IF EXISTS ledger_assert_lines_balanced();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(FORWARD_SQL, REVERSE_SQL),
    ]
