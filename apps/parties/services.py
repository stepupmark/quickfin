"""Write operations for customers and suppliers.

Validation lives here rather than in the serializers so that the admin, the API and any
future import tool all enforce the same rules. The three that matter:

* a GSTIN must match the official 15-character pattern and be unique in the tenant;
* a registered party must carry a state code, because GST is decided by the two states
  involved (see :mod:`apps.taxation.services`);
* a soft-deleted party must keep resolving, so deactivation never touches history.
"""

from __future__ import annotations

import re
from typing import Any

from django.db import transaction

from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction
from apps.core.exceptions import InvalidPartyError, TenantIsolationError
from apps.parties.constants import STATE_CODE_REGEX
from apps.parties.models import Customer, Supplier
from apps.tenants.models import GSTIN_REGEX

#: Writable fields shared by both party models, in a stable order for audit diffs.
COMMON_FIELDS: tuple[str, ...] = (
    "name",
    "legal_name",
    "gstin",
    "pan",
    "state_code",
    "billing_address",
    "shipping_address",
    "email",
    "phone",
    "credit_days",
    "opening_balance",
    "notes",
    "is_active",
)

_TEXT_FIELDS = frozenset(
    {
        "name",
        "legal_name",
        "gstin",
        "pan",
        "state_code",
        "billing_address",
        "shipping_address",
        "email",
        "phone",
        "notes",
    }
)


def create_customer(*, organization, actor=None, **fields) -> Customer:
    return _create(Customer, organization=organization, actor=actor, fields=fields)


def create_supplier(*, organization, actor=None, **fields) -> Supplier:
    return _create(Supplier, organization=organization, actor=actor, fields=fields)


@transaction.atomic
def update_party(party: Customer | Supplier, *, actor=None, **fields):
    """Update a party in place. Works for both kinds - the model is the instance's."""
    before = snapshot(party, list(COMMON_FIELDS) + ["receivable_account", "payable_account"])
    data = _clean(party.organization, type(party), fields, instance=party)
    for name, value in data.items():
        setattr(party, name, value)
    party.save()
    record_audit(
        action=AuditAction.UPDATE,
        entity_type=_entity_type(party),
        entity_id=party.pk,
        organization_id=party.organization_id,
        entity_label=str(party),
        before=before,
        after=snapshot(
            party, list(COMMON_FIELDS) + ["receivable_account", "payable_account"]
        ),
    )
    return party


@transaction.atomic
def deactivate_party(party: Customer | Supplier, *, actor=None):
    """Soft-delete a party. Posted documents keep resolving it."""
    party.is_active = False
    party.save(update_fields=["is_active", "updated_at"])
    before = snapshot(party, ["is_active", "deleted_at"])
    party.delete()
    record_audit(
        action=AuditAction.DELETE,
        entity_type=_entity_type(party),
        entity_id=party.pk,
        organization_id=party.organization_id,
        entity_label=str(party),
        before=before,
    )
    return party


# --- Internals --------------------------------------------------------------------


def _entity_type(party) -> str:
    return f"parties.{type(party).__name__.lower()}"


@transaction.atomic
def _create(model, *, organization, actor, fields):
    data = _clean(organization, model, fields)
    party = model.objects.create(organization=organization, **data)
    record_audit(
        action=AuditAction.CREATE,
        entity_type=_entity_type(party),
        entity_id=party.pk,
        organization_id=organization.pk,
        entity_label=str(party),
        after=snapshot(party, list(COMMON_FIELDS)),
    )
    return party


def _clean(organization, model, fields: dict[str, Any], instance=None) -> dict[str, Any]:
    """Normalise and validate the incoming payload; returns the fields to persist."""
    data: dict[str, Any] = {}
    for name, value in fields.items():
        if value is None and name in _TEXT_FIELDS:
            value = ""
        if name in _TEXT_FIELDS and isinstance(value, str):
            value = value.strip()
        data[name] = value

    name = data.get("name")
    if name is not None and not name:
        raise InvalidPartyError("A party name is required.", details={"field": "name"})

    _clean_gstin_and_state(organization, data)
    _resolve_control_account(organization, model, data)

    _assert_unique(organization, model, data, instance=instance)
    return data


def _clean_gstin_and_state(organization, data: dict[str, Any]) -> None:
    """Validate the GSTIN, and make it and the state code agree with each other."""
    if "gstin" in data:
        gstin = (data["gstin"] or "").upper()
        data["gstin"] = gstin or None
        if gstin and not re.match(GSTIN_REGEX, gstin):
            raise InvalidPartyError(
                f"'{gstin}' is not a valid 15-character GSTIN.",
                details={"field": "gstin", "value": gstin},
            )

    if "state_code" in data:
        state_code = data["state_code"] or ""
        if state_code and not re.match(STATE_CODE_REGEX, state_code):
            raise InvalidPartyError(
                "'state_code' must be a two-digit GST state code, e.g. '27'.",
                details={"field": "state_code", "value": state_code},
            )
        data["state_code"] = state_code

    gstin = data.get("gstin")
    state_code = data.get("state_code")
    if gstin and state_code and gstin[:2] != state_code:
        raise InvalidPartyError(
            "The state code must match the first two digits of the GSTIN.",
            details={"gstin": gstin, "state_code": state_code},
        )


def _resolve_control_account(organization, model, data: dict[str, Any]) -> None:
    """A control-account override must be a postable account of the same tenant."""
    key = "receivable_account" if model is Customer else "payable_account"
    if key not in data:
        return
    account = data[key]
    if account is None:
        return
    if str(account.organization_id) != str(organization.pk):
        raise TenantIsolationError(
            "The account belongs to a different organization.",
            details={"field": key, "account_id": str(account.pk)},
        )
    if account.is_group or not account.is_active:
        raise InvalidPartyError(
            f"Account {account.code} cannot be used as a control account.",
            details={"field": key, "account_id": str(account.pk)},
        )


def _assert_unique(organization, model, data: dict[str, Any], instance=None) -> None:
    """Pre-check the unique constraints so the caller gets a domain error, not a 500."""
    queryset = model.all_objects.filter(organization=organization)
    if instance is not None:
        queryset = queryset.exclude(pk=instance.pk)

    if data.get("name") and queryset.filter(name=data["name"]).exists():
        raise InvalidPartyError(
            f"A {model._meta.verbose_name} named '{data['name']}' already exists.",
            details={"field": "name", "value": data["name"]},
        )
    gstin = data.get("gstin")
    if gstin and queryset.filter(gstin=gstin).exists():
        raise InvalidPartyError(
            f"GSTIN '{gstin}' is already used by another party in this organization.",
            details={"field": "gstin", "value": gstin},
        )


__all__ = [
    "COMMON_FIELDS",
    "create_customer",
    "create_supplier",
    "deactivate_party",
    "update_party",
]
