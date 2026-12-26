"""Shared vocabulary constants.

These live in ``core`` because ``core`` sits at the bottom of the dependency graph
and must not import from other apps. Any app may import from here.
"""

from __future__ import annotations

from django.db import models

# --- Transport level conventions -------------------------------------------------
ORGANIZATION_HEADER = "X-Organization-Id"
IDEMPOTENCY_HEADER = "Idempotency-Key"
REQUEST_ID_HEADER = "X-Request-ID"


class RoleCode(models.TextChoices):
    """Organization-scoped roles, ordered from most to least privileged."""

    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
    CA_ACCOUNTANT = "CA_ACCOUNTANT", "CA / Accountant"
    BUSINESS_OWNER = "BUSINESS_OWNER", "Business Owner"
    AUDITOR = "AUDITOR", "Auditor"
    VIEWER = "VIEWER", "Viewer"


#: Every role, used for read-only endpoints.
ALL_ROLES: tuple[str, ...] = tuple(role.value for role in RoleCode)

#: Roles permitted to create or mutate accounting data.
WRITE_ROLES: tuple[str, ...] = (
    RoleCode.SUPER_ADMIN,
    RoleCode.CA_ACCOUNTANT,
    RoleCode.BUSINESS_OWNER,
)

#: Roles permitted to administer the organization itself (members, periods, lock).
ADMIN_ROLES: tuple[str, ...] = (
    RoleCode.SUPER_ADMIN,
    RoleCode.CA_ACCOUNTANT,
)


class AuditAction(models.TextChoices):
    CREATE = "CREATE", "Created"
    UPDATE = "UPDATE", "Updated"
    DELETE = "DELETE", "Deleted"
    POST = "POST", "Posted"
    REVERSE = "REVERSE", "Reversed"
    VOID = "VOID", "Voided"
    LOCK_PERIOD = "LOCK_PERIOD", "Period locked"
    UNLOCK_PERIOD = "UNLOCK_PERIOD", "Period unlocked"
    LOGIN = "LOGIN", "Login"
    LOGOUT = "LOGOUT", "Logout"
    SWITCH_ORGANIZATION = "SWITCH_ORGANIZATION", "Organization switched"
    ALLOCATE = "ALLOCATE", "Allocated"
    DEALLOCATE = "DEALLOCATE", "Deallocated"


class DocumentStatus(models.TextChoices):
    """Lifecycle of a business document (invoice, bill, payment).

    Shared by ``sales``, ``purchasing`` and ``payments`` because the states mean the
    same thing everywhere: a document is a draft until it is posted, and a posted
    document is settled as payments are allocated against it. A document is never
    deleted once posted - it is voided by posting a reversal.
    """

    DRAFT = "DRAFT", "Draft"
    POSTED = "POSTED", "Posted"
    PARTIALLY_PAID = "PARTIALLY_PAID", "Partially paid"
    PAID = "PAID", "Paid"
    VOID = "VOID", "Void"


#: Statuses in which a document may still be edited or deleted.
EDITABLE_DOCUMENT_STATUSES: tuple[str, ...] = (DocumentStatus.DRAFT,)


class SupplyType(models.TextChoices):
    """Whether a supply is within one GST state or between two.

    Intra-state supplies split tax into CGST + SGST; inter-state supplies levy a
    single IGST. The rule is decided by comparing the seller's ``state_code`` with
    the place of supply.
    """

    INTRA_STATE = "INTRA_STATE", "Intra-state (CGST + SGST)"
    INTER_STATE = "INTER_STATE", "Inter-state (IGST)"
