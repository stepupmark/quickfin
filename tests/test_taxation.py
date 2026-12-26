"""The one GST computation every document shares, plus rate and round-off behaviour."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from apps.core.constants import SupplyType
from apps.core.decimal_utils import round_off_difference
from apps.core.exceptions import TaxConfigurationError
from apps.taxation.services import create_tax_rate, resolve_supply_type, split_tax


def test_matching_states_split_into_cgst_and_sgst(tax_rates):
    components = split_tax(
        taxable_value=Decimal("1000"),
        tax_rate=tax_rates["GST 18%"],
        supply_type=SupplyType.INTRA_STATE,
    )

    assert components.cgst == Decimal("90")
    assert components.sgst == Decimal("90")
    assert components.igst == Decimal("0")
    assert components.total_tax == Decimal("180")
    assert components.total == Decimal("1180")


def test_different_states_produce_igst_only(tax_rates):
    components = split_tax(
        taxable_value=Decimal("1000"),
        tax_rate=tax_rates["GST 18%"],
        supply_type=SupplyType.INTER_STATE,
    )

    assert components.igst == Decimal("180")
    assert components.cgst == Decimal("0")
    assert components.sgst == Decimal("0")
    assert components.total_tax == Decimal("180")


def test_a_zero_rated_line_carries_no_tax(tax_rates):
    components = split_tax(
        taxable_value=Decimal("1000"),
        tax_rate=tax_rates["GST 0%"],
        supply_type=SupplyType.INTRA_STATE,
    )

    assert components.total_tax == Decimal("0")
    assert components.total == Decimal("1000")


def test_supply_type_comes_from_the_two_state_codes():
    # Blank/blank or equal is intra-state: the conservative split.
    assert resolve_supply_type("", "") == SupplyType.INTRA_STATE
    assert resolve_supply_type("27", "27") == SupplyType.INTRA_STATE
    assert resolve_supply_type("27", "29") == SupplyType.INTER_STATE


def test_rounding_the_total_lands_on_the_round_off_quantum():
    # 100.50 @ 18% is 118.59, which rounds to 119.00 - a 0.41 round-off.
    assert round_off_difference(Decimal("118.59"), Decimal("1")) == Decimal("0.41")
    assert round_off_difference(Decimal("118.00"), Decimal("1")) == Decimal("0")


def test_a_rate_only_applies_within_its_effective_dates(organization):
    rate = create_tax_rate(
        organization=organization,
        name="GST 18% (old)",
        total_rate="18",
        cgst_rate="9",
        sgst_rate="9",
        igst_rate="18",
        effective_from=date(2025, 4, 1),
        effective_to=date(2025, 6, 30),
    )

    assert rate.covers(date(2025, 5, 1)) is True
    assert rate.covers(date(2025, 1, 1)) is False
    assert rate.covers(date(2025, 7, 1)) is False


def test_a_taxable_line_without_a_rate_is_a_hard_error():
    with pytest.raises(TaxConfigurationError):
        split_tax(
            taxable_value=Decimal("1000"),
            tax_rate=None,
            supply_type=SupplyType.INTRA_STATE,
        )
