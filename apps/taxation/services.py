"""Taxation writes, and the one shared GST computation.

The rule in :func:`split_tax` is implemented exactly once. Sales invoices, credit
notes, purchase bills and debit notes all call it, so the intra-state/inter-state
split can never drift between documents:

    seller state == place of supply  ->  CGST + SGST, IGST nil
    seller state != place of supply  ->  IGST, CGST and SGST nil

Everything is quantised with :func:`as_money` (``ROUND_HALF_UP``) per component, so a
return that adds up CGST across many lines reproduces the figures on the documents.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction, SupplyType
from apps.core.decimal_utils import ZERO, as_money
from apps.core.exceptions import TaxConfigurationError
from apps.taxation.constants import DEFAULT_TAX_SLABS, GOODS
from apps.taxation.models import HSNCode, TaxRate


@dataclass(frozen=True)
class TaxComponents:
    """The tax on one line, split the way a GST return needs it."""

    taxable_value: Decimal
    cgst: Decimal = ZERO
    sgst: Decimal = ZERO
    igst: Decimal = ZERO
    cess: Decimal = ZERO

    @property
    def total_tax(self) -> Decimal:
        return as_money(self.cgst + self.sgst + self.igst + self.cess)

    @property
    def total(self) -> Decimal:
        """Taxable value plus tax - the line total that reaches the document."""
        return as_money(self.taxable_value + self.total_tax)

    def as_dict(self) -> dict[str, str]:
        return {
            "taxable_value": format(self.taxable_value, "f"),
            "cgst": format(self.cgst, "f"),
            "sgst": format(self.sgst, "f"),
            "igst": format(self.igst, "f"),
            "cess": format(self.cess, "f"),
            "total_tax": format(self.total_tax, "f"),
            "total": format(self.total, "f"),
        }


def resolve_supply_type(seller_state_code: str | None, place_of_supply: str | None) -> str:
    """Decide whether a supply is intra- or inter-state.

    Both codes blank, or equal, means intra-state: the conservative choice, because it
    splits the tax into CGST + SGST, which an inter-state return would reject.
    """
    if seller_state_code and place_of_supply and seller_state_code != place_of_supply:
        return SupplyType.INTER_STATE
    return SupplyType.INTRA_STATE


def split_tax(
    *, taxable_value: Any, tax_rate: TaxRate | None, supply_type: str
) -> TaxComponents:
    """Compute the CGST/SGST/IGST/cess for one line.

    A taxable line must carry a rate: falling back to "no tax" silently would understate
    a liability, so a missing rate is a hard error.
    """
    taxable = as_money(taxable_value)
    if taxable < ZERO:
        raise TaxConfigurationError(
            "A line's taxable value cannot be negative.", details={"taxable_value": str(taxable)}
        )
    if taxable == ZERO:
        return TaxComponents(taxable_value=ZERO)

    if tax_rate is None:
        raise TaxConfigurationError(
            "A taxable line needs a tax rate. Add a GST rate to the line, or use the 0% slab."
        )

    cess = as_money(taxable * as_money(tax_rate.cess_rate) / Decimal("100"))

    if supply_type == SupplyType.INTER_STATE:
        # IGST is the full rate. Fall back to the total when a master only set that.
        igst_rate = tax_rate.igst_rate or tax_rate.total_rate
        return TaxComponents(
            taxable_value=taxable,
            igst=as_money(taxable * as_money(igst_rate) / Decimal("100")),
            cess=cess,
        )

    # Intra-state: CGST and SGST are each half. When a master only set the total,
    # split it evenly rather than reporting zero tax.
    half = tax_rate.total_rate / Decimal("2")
    cgst_rate = tax_rate.cgst_rate or half
    sgst_rate = tax_rate.sgst_rate or half
    return TaxComponents(
        taxable_value=taxable,
        cgst=as_money(taxable * as_money(cgst_rate) / Decimal("100")),
        sgst=as_money(taxable * as_money(sgst_rate) / Decimal("100")),
        cess=cess,
    )


# --- Tax rate master ------------------------------------------------------------


@transaction.atomic
def seed_default_tax_rates(organization, *, actor=None) -> list[TaxRate]:
    """Create the standard slabs (0/5/12/18/28%) for ``organization``.

    Idempotent: a slab whose name already exists is left alone, so this is safe to call
    on an organization that was seeded - or hand-edited - before.
    """
    existing = set(
        TaxRate.all_objects.filter(organization=organization).values_list("name", flat=True)
    )
    created: list[TaxRate] = []
    for name, total, cgst, sgst in DEFAULT_TAX_SLABS:
        if name in existing:
            continue
        created.append(
            TaxRate.objects.create(
                organization=organization,
                name=name,
                total_rate=Decimal(total),
                cgst_rate=Decimal(cgst),
                sgst_rate=Decimal(sgst),
                igst_rate=Decimal(total),
            )
        )
    if created:
        record_audit(
            action=AuditAction.CREATE,
            entity_type="taxation.taxrate",
            entity_id=organization.pk,
            organization_id=organization.pk,
            entity_label=f"Tax rates ({len(created)} created)",
            after={"created": [rate.name for rate in created]},
        )
    return created


@transaction.atomic
def create_tax_rate(*, organization, name: str, actor=None, **fields) -> TaxRate:
    data = _clean_tax_rate(organization, {"name": name, **fields})
    rate = TaxRate.objects.create(organization=organization, **data)
    record_audit(
        action=AuditAction.CREATE,
        entity_type="taxation.taxrate",
        entity_id=rate.pk,
        organization_id=organization.pk,
        entity_label=rate.name,
        after=snapshot(rate),
    )
    return rate


@transaction.atomic
def update_tax_rate(rate: TaxRate, *, actor=None, **fields) -> TaxRate:
    before = snapshot(rate)
    data = _clean_tax_rate(rate.organization, fields, instance=rate)
    for name, value in data.items():
        setattr(rate, name, value)
    rate.save()
    record_audit(
        action=AuditAction.UPDATE,
        entity_type="taxation.taxrate",
        entity_id=rate.pk,
        organization_id=rate.organization_id,
        entity_label=rate.name,
        before=before,
        after=snapshot(rate),
    )
    return rate


@transaction.atomic
def deactivate_tax_rate(rate: TaxRate, *, actor=None) -> TaxRate:
    before = snapshot(rate, ["is_active", "deleted_at"])
    rate.is_active = False
    rate.save(update_fields=["is_active", "updated_at"])
    rate.delete()
    record_audit(
        action=AuditAction.DELETE,
        entity_type="taxation.taxrate",
        entity_id=rate.pk,
        organization_id=rate.organization_id,
        entity_label=rate.name,
        before=before,
    )
    return rate


def _clean_tax_rate(organization, fields: dict[str, Any], instance: TaxRate | None = None) -> dict:
    data: dict[str, Any] = {}
    for name in (
        "name",
        "total_rate",
        "cgst_rate",
        "sgst_rate",
        "igst_rate",
        "cess_rate",
        "effective_from",
        "effective_to",
        "is_active",
    ):
        if name in fields and fields[name] is not None:
            data[name] = (
                as_money(fields[name]) if name.endswith("_rate") else fields[name]
            )

    if "name" in data:
        data["name"] = data["name"].strip()
        if not data["name"]:
            raise TaxConfigurationError("A tax rate needs a name.")
        clash = TaxRate.all_objects.filter(organization=organization, name=data["name"])
        if instance is not None:
            clash = clash.exclude(pk=instance.pk)
        if clash.exists():
            raise TaxConfigurationError(
                f"A tax rate named '{data['name']}' already exists.",
                details={"field": "name", "value": data["name"]},
            )

    start = data.get("effective_from", getattr(instance, "effective_from", None))
    end = data.get("effective_to", getattr(instance, "effective_to", None))
    if start and end and start > end:
        raise TaxConfigurationError(
            "A tax rate's effective-from date must not be after its effective-to date."
        )
    return data


# --- HSN / SAC master -----------------------------------------------------------


@transaction.atomic
def create_hsn_code(*, organization, code: str, actor=None, **fields) -> HSNCode:
    data = _clean_hsn(organization, {"code": code, **fields})
    hsn = HSNCode.objects.create(organization=organization, **data)
    record_audit(
        action=AuditAction.CREATE,
        entity_type="taxation.hsncode",
        entity_id=hsn.pk,
        organization_id=organization.pk,
        entity_label=str(hsn),
        after=snapshot(hsn),
    )
    return hsn


@transaction.atomic
def update_hsn_code(hsn: HSNCode, *, actor=None, **fields) -> HSNCode:
    before = snapshot(hsn)
    data = _clean_hsn(hsn.organization, fields, instance=hsn)
    for name, value in data.items():
        setattr(hsn, name, value)
    hsn.save()
    record_audit(
        action=AuditAction.UPDATE,
        entity_type="taxation.hsncode",
        entity_id=hsn.pk,
        organization_id=hsn.organization_id,
        entity_label=str(hsn),
        before=before,
        after=snapshot(hsn),
    )
    return hsn


@transaction.atomic
def deactivate_hsn_code(hsn: HSNCode, *, actor=None) -> HSNCode:
    before = snapshot(hsn, ["is_active", "deleted_at"])
    hsn.is_active = False
    hsn.save(update_fields=["is_active", "updated_at"])
    hsn.delete()
    record_audit(
        action=AuditAction.DELETE,
        entity_type="taxation.hsncode",
        entity_id=hsn.pk,
        organization_id=hsn.organization_id,
        entity_label=str(hsn),
        before=before,
    )
    return hsn


def _clean_hsn(organization, fields: dict[str, Any], instance: HSNCode | None = None) -> dict:
    data: dict[str, Any] = {}
    for name in ("code", "code_type", "description", "default_tax_rate", "is_active"):
        if name in fields and fields[name] is not None:
            data[name] = fields[name]
    if "code" in data:
        data["code"] = str(data["code"]).strip()
        if not data["code"]:
            raise TaxConfigurationError("An HSN/SAC code is required.")
        clash = HSNCode.all_objects.filter(organization=organization, code=data["code"])
        if instance is not None:
            clash = clash.exclude(pk=instance.pk)
        if clash.exists():
            raise TaxConfigurationError(
                f"HSN/SAC code '{data['code']}' already exists.",
                details={"field": "code", "value": data["code"]},
            )
    if instance is None:
        data.setdefault("code_type", GOODS)
    rate = data.get("default_tax_rate")
    if rate is not None and str(rate.organization_id) != str(organization.pk):
        raise TaxConfigurationError(
            "The default tax rate belongs to another organization.",
            details={"tax_rate_id": str(rate.pk)},
        )
    return data


__all__ = [
    "TaxComponents",
    "create_hsn_code",
    "create_tax_rate",
    "deactivate_hsn_code",
    "deactivate_tax_rate",
    "resolve_supply_type",
    "seed_default_tax_rates",
    "split_tax",
    "update_hsn_code",
    "update_tax_rate",
]
