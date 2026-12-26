"""Currency-safe decimal helpers.

Money never touches ``float``. ``Decimal(str(value))`` is used when coercing, so
that a float arriving from JSON (``0.1 + 0.2``) is parsed from its string form
instead of inheriting binary floating point error.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable

#: 4 decimal places for money and quantities, per the ledger schema.
MONEY_PLACES = Decimal("0.0001")

#: 8 decimal places for FX rates.
RATE_PLACES = Decimal("0.00000001")

#: 4 decimal places for tax percentages.
PERCENT_PLACES = Decimal("0.0001")

ZERO = Decimal("0.0000")


def to_decimal(value: object, default: Decimal = ZERO) -> Decimal:
    """Coerce ``value`` to ``Decimal`` without ever going through binary float math."""
    if value is None or value == "":
        return default
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise TypeError("Booleans are not valid monetary values.")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # str() first: Decimal(0.1) != Decimal("0.1")
        return Decimal(str(value))
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise TypeError(f"Cannot convert {value!r} to Decimal.") from exc


def money(places: int = 4) -> Decimal:
    """Return the quantisation quantum for money with ``places`` decimals."""
    return Decimal(1).scaleb(-places)


def quantize(value: object, places: int = 4) -> Decimal:
    """Round ``value`` to ``places`` decimals using commercial (half-up) rounding."""
    return to_decimal(value).quantize(money(places), rounding=ROUND_HALF_UP)


def as_money(value: object) -> Decimal:
    """Quantise to the ledger's 4-decimal money scale."""
    return quantize(value, 4)


def as_rate(value: object) -> Decimal:
    """Quantise to the 8-decimal FX rate scale."""
    return to_decimal(value).quantize(RATE_PLACES, rounding=ROUND_HALF_UP)


def is_zero(value: object, tolerance: Decimal = ZERO) -> bool:
    return abs(to_decimal(value)) <= tolerance


def total(values: Iterable[object]) -> Decimal:
    """Sum money without accumulating rounding drift."""
    running = ZERO
    for value in values:
        running += to_decimal(value)
    return running


def serialise(value: object) -> str:
    """Render a Decimal for JSON transport as a fixed-scale string."""
    return format(as_money(value), "f")


def round_off_difference(value: object, quantum: Decimal = Decimal("1")) -> Decimal:
    """The adjustment needed to bring ``value`` up/down to the nearest ``quantum``.

    Invoices are rounded to the whole rupee; the residual goes to a round-off line so
    the document's grand total always equals the amount actually receivable.
    """
    amount = as_money(value)
    return as_money(amount.quantize(quantum, rounding=ROUND_HALF_UP) - amount)


# --- Amount in words (Indian numbering) ------------------------------------------

_ONES = (
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
    "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
    "Eighteen", "Nineteen",
)
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def _below_hundred(number: int) -> str:
    if number < 20:
        return _ONES[number]
    tens, ones = divmod(number, 10)
    return _TENS[tens] + (f" {_ONES[ones]}" if ones else "")


def _below_thousand(number: int) -> str:
    hundreds, rest = divmod(number, 100)
    parts = []
    if hundreds:
        parts.append(f"{_ONES[hundreds]} Hundred")
    if rest:
        parts.append(_below_hundred(rest))
    return " ".join(parts)


def _indian_words(number: int) -> str:
    """Group digits the Indian way: crore, lakh, thousand, hundred."""
    if number < 1000:
        return _below_thousand(number)
    parts: list[str] = []
    for scale, size in (("Crore", 10_000_000), ("Lakh", 100_000), ("Thousand", 1_000)):
        count, number = divmod(number, size)
        if count:
            parts.append(f"{_indian_words(count)} {scale}")
    if number:
        parts.append(_below_thousand(number))
    return " ".join(parts)


def amount_in_words(
    value: object, *, currency_name: str = "Rupees", subunit_name: str = "Paise"
) -> str:
    """Render money as words, e.g. ``Rupees One Lakh and Fifty Paise Only``."""
    amount = as_money(value)
    prefix = "Minus " if amount < 0 else ""
    amount = abs(amount)
    whole = int(amount)
    fraction = int(((amount - whole) * 100).to_integral_value(rounding=ROUND_HALF_UP))

    words = f"{currency_name} {_indian_words(whole)}"
    if fraction:
        words += f" and {_below_hundred(fraction)} {subunit_name}"
    return f"{prefix}{words} Only"
