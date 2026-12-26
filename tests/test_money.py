"""Money must never touch binary floating point."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.core.decimal_utils import as_money, as_rate, to_decimal, total


def test_a_float_is_parsed_from_its_string_form():
    # Decimal(0.1) is 0.1000000000000000055511151231257827; Decimal("0.1") is not.
    assert to_decimal(0.1) == Decimal("0.1")


def test_money_quantises_half_up_to_four_places():
    assert as_money("10.00005") == Decimal("10.0001")
    assert as_money("10.00004") == Decimal("10.0000")


def test_negative_and_blank_values_are_handled():
    assert to_decimal("") == Decimal("0.0000")
    assert to_decimal(None) == Decimal("0.0000")
    assert as_money("-5") == Decimal("-5.0000")


def test_rates_keep_eight_places():
    assert as_rate("83.123456789") == Decimal("83.12345679")


def test_booleans_are_refused_as_money():
    with pytest.raises(TypeError):
        to_decimal(True)


def test_summing_does_not_drift():
    # 0.1 + 0.2 == 0.30000000000000004 in float arithmetic; it must not here.
    assert total(["0.1", "0.2"]) == Decimal("0.3")


def test_unparseable_input_is_refused():
    with pytest.raises(TypeError):
        to_decimal("not-a-number")
