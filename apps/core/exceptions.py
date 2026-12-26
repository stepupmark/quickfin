"""Domain exceptions and the DRF exception handler that renders them.

Accounting rules are expressed here rather than as bare ``ValueError``s, so the
API can return a stable machine-readable ``error.code`` the frontend can branch on.
"""

from __future__ import annotations

from typing import Any

from rest_framework import status as http_status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    """Base class for a violated business rule."""

    status_code: int = http_status.HTTP_400_BAD_REQUEST
    code: str = "domain_error"
    default_message: str = "The request violates an accounting rule."

    def __init__(self, message: str | None = None, details: dict[str, Any] | None = None):
        self.message = message or self.default_message
        self.details = details or {}
        super().__init__(self.message)


class MissingOrganizationContextError(DomainError):
    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "organization_context_required"
    default_message = "No active organization. Send the X-Organization-Id header."


class TenantIsolationError(DomainError):
    """The requested resource belongs to an organization the actor cannot access."""

    status_code = http_status.HTTP_403_FORBIDDEN
    code = "tenant_isolation_violation"
    default_message = "You do not have access to this organization's data."


class JournalEntryValidationError(DomainError):
    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "invalid_journal_entry"
    default_message = "The journal entry is not valid."


class UnbalancedJournalEntryError(DomainError):
    """SUM(debit) != SUM(credit), or fewer than two lines."""

    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "unbalanced_journal_entry"
    default_message = "Journal entry debits and credits do not balance."


class PostedEntryImmutableError(DomainError):
    """A posted entry was edited or deleted instead of reversed."""

    status_code = http_status.HTTP_409_CONFLICT
    code = "posted_entry_immutable"
    default_message = "A posted journal entry cannot be changed. Reverse it instead."


class InvalidEntryStateError(DomainError):
    status_code = http_status.HTTP_409_CONFLICT
    code = "invalid_entry_state"
    default_message = "This action is not allowed for the entry's current state."


class PeriodLockedError(DomainError):
    """The transaction date falls inside a locked accounting period."""

    status_code = http_status.HTTP_409_CONFLICT
    code = "period_locked"
    default_message = "The accounting period is locked."


class IdempotencyConflictError(DomainError):
    status_code = http_status.HTTP_409_CONFLICT
    code = "idempotency_conflict"
    default_message = "This Idempotency-Key was already used with a different payload."


# --- Business documents (invoices, bills, payments) ------------------------------


class InvalidPartyError(DomainError):
    """A customer or supplier is missing, malformed, or belongs to another tenant."""

    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "invalid_party"
    default_message = "The party is not valid for this organization."


class DocumentValidationError(DomainError):
    """A business document failed validation (no lines, missing party, bad totals)."""

    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "invalid_document"
    default_message = "The document is not valid."


class DocumentStateError(DomainError):
    """An action is not allowed in the document's current state.

    Covers editing something that is not a draft, posting something already posted,
    and voiding something already voided.
    """

    status_code = http_status.HTTP_409_CONFLICT
    code = "invalid_document_state"
    default_message = "This action is not allowed for the document's current state."


class InvalidAllocationError(DomainError):
    """An allocation exceeds the payment or the invoice/bill it is applied to."""

    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "invalid_allocation"
    default_message = "The allocation is not valid."


class TaxConfigurationError(DomainError):
    """Tax could not be computed: a taxable line has no rate, or the rate is invalid."""

    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "invalid_tax"
    default_message = "The tax configuration on the document is not valid."


class DocumentSettledError(DomainError):
    """A document that already has payments allocated against it cannot be voided."""

    status_code = http_status.HTTP_409_CONFLICT
    code = "document_already_settled"
    default_message = (
        "This document has payments allocated to it. Remove the allocations first."
    )


class MissingAccountError(DomainError):
    """A system account the posting recipe needs is not configured.

    Raised when an organization's chart of accounts lacks (or has deactivated) one of
    the ``system_key`` accounts a document has to post to - a setup problem, not a
    payload problem, so the message names the missing key.
    """

    status_code = http_status.HTTP_400_BAD_REQUEST
    code = "missing_account"
    default_message = "A required account is missing from the chart of accounts."


class ExportUnavailableError(DomainError):
    """The requested export format cannot be produced in this deployment."""

    status_code = http_status.HTTP_501_NOT_IMPLEMENTED
    code = "export_unavailable"
    default_message = "That export format is not available."


def domain_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Render ``DomainError`` consistently, then defer to DRF for everything else."""
    if isinstance(exc, DomainError):
        payload = {
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
        }
        return Response(payload, status=exc.status_code)
    return drf_exception_handler(exc, context)
