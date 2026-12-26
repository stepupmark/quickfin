"""Payment vocabulary: direction and instrument."""
from __future__ import annotations

from django.db import models


class PaymentType(models.TextChoices):
    """Which way the money moves.

    A ``RECEIPT`` is money in, settling a customer's invoice; a ``PAYMENT`` is money
    out, settling a supplier's bill. One model carries both because everything except
    the direction is identical.
    """

    RECEIPT = "RECEIPT", "Receipt (money in)"
    PAYMENT = "PAYMENT", "Payment (money out)"


class PaymentMode(models.TextChoices):
    CASH = "CASH", "Cash"
    BANK = "BANK", "Bank transfer"
    UPI = "UPI", "UPI"
    CHEQUE = "CHEQUE", "Cheque"
    CARD = "CARD", "Card"
    OTHER = "OTHER", "Other"


#: Document number prefixes are already in ``ledger.VOUCHER_PREFIXES`` (``RV``/``PV``);
#: the payment draws its number from the matching voucher series so the voucher and the
#: document share one number.
