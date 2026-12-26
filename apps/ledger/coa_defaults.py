"""The default chart of accounts seeded into every new organization.

Codes follow the familiar 1000/2000/3000/4000/5000 convention so a migrating
accountant can find things where they expect them. ``system_key`` marks the
handful of accounts the posting engine needs to locate by name later (AR, AP,
sales, and so on); everything else is free-form.
"""

from __future__ import annotations

from typing import Any

DEFAULT_COA: list[dict[str, Any]] = [
    # --- Assets -----------------------------------------------------------------
    {"code": "1000", "name": "Current Assets", "type": "ASSET", "is_group": True},
    {"code": "1010", "name": "Cash in Hand", "type": "ASSET", "system_key": "CASH", "parent": "1000"},
    {"code": "1020", "name": "Bank Accounts", "type": "ASSET", "is_group": True, "parent": "1000"},
    {"code": "1021", "name": "Bank Account - Primary", "type": "ASSET", "system_key": "BANK", "parent": "1020"},
    {"code": "1100", "name": "Accounts Receivable", "type": "ASSET", "system_key": "AR", "parent": "1000"},
    {"code": "1200", "name": "Inventory", "type": "ASSET", "system_key": "INVENTORY", "parent": "1000"},
    # Indian GST needs CGST, SGST and IGST tracked separately: a return reports them
    # as three distinct taxes, so one "GST input" account is not enough. 1300 stays as
    # the group heading (and keeps the legacy GST_INPUT key); the leaves below are what
    # the document engine posts to.
    {"code": "1300", "name": "GST Input Credit", "type": "ASSET", "is_group": True, "system_key": "GST_INPUT", "parent": "1000"},
    {"code": "1301", "name": "CGST Input Credit", "type": "ASSET", "system_key": "GST_CGST_INPUT", "parent": "1300"},
    {"code": "1302", "name": "SGST Input Credit", "type": "ASSET", "system_key": "GST_SGST_INPUT", "parent": "1300"},
    {"code": "1303", "name": "IGST Input Credit", "type": "ASSET", "system_key": "GST_IGST_INPUT", "parent": "1300"},
    {"code": "1304", "name": "Cess Input Credit", "type": "ASSET", "system_key": "GST_CESS_INPUT", "parent": "1300"},
    {"code": "1400", "name": "Fixed Assets", "type": "ASSET", "is_group": True},
    {"code": "1410", "name": "Furniture & Fixtures", "type": "ASSET", "parent": "1400"},
    {"code": "1420", "name": "Computer Equipment", "type": "ASSET", "parent": "1400"},
    {"code": "1430", "name": "Office Equipment", "type": "ASSET", "parent": "1400"},
    # --- Liabilities ------------------------------------------------------------
    {"code": "2000", "name": "Current Liabilities", "type": "LIABILITY", "is_group": True},
    {"code": "2010", "name": "Accounts Payable", "type": "LIABILITY", "system_key": "AP", "parent": "2000"},
    {"code": "2020", "name": "GST Output Payable", "type": "LIABILITY", "is_group": True, "system_key": "GST_OUTPUT", "parent": "2000"},
    {"code": "2021", "name": "CGST Output Payable", "type": "LIABILITY", "system_key": "GST_CGST_OUTPUT", "parent": "2020"},
    {"code": "2022", "name": "SGST Output Payable", "type": "LIABILITY", "system_key": "GST_SGST_OUTPUT", "parent": "2020"},
    {"code": "2023", "name": "IGST Output Payable", "type": "LIABILITY", "system_key": "GST_IGST_OUTPUT", "parent": "2020"},
    {"code": "2024", "name": "Cess Output Payable", "type": "LIABILITY", "system_key": "GST_CESS_OUTPUT", "parent": "2020"},
    {"code": "2030", "name": "TDS Payable", "type": "LIABILITY", "system_key": "TDS_PAYABLE", "parent": "2000"},
    {"code": "2040", "name": "Salaries Payable", "type": "LIABILITY", "parent": "2000"},
    {"code": "2050", "name": "Duties & Taxes", "type": "LIABILITY", "is_group": True, "parent": "2000"},
    {"code": "2100", "name": "Long-term Liabilities", "type": "LIABILITY", "is_group": True},
    {"code": "2110", "name": "Bank Loan", "type": "LIABILITY", "parent": "2100"},
    # --- Equity -----------------------------------------------------------------
    {"code": "3000", "name": "Equity", "type": "EQUITY", "is_group": True},
    {"code": "3010", "name": "Capital Account", "type": "EQUITY", "system_key": "CAPITAL", "parent": "3000"},
    {"code": "3020", "name": "Retained Earnings", "type": "EQUITY", "system_key": "RETAINED_EARNINGS", "parent": "3000"},
    {"code": "3030", "name": "Owner's Drawings", "type": "EQUITY", "parent": "3000"},
    {"code": "3040", "name": "Opening Balance Adjustment", "type": "EQUITY", "system_key": "OPENING_BALANCE", "parent": "3000"},
    # --- Income -----------------------------------------------------------------
    {"code": "4000", "name": "Revenue", "type": "INCOME", "is_group": True},
    {"code": "4010", "name": "Sales - Goods", "type": "INCOME", "system_key": "SALES", "parent": "4000"},
    {"code": "4020", "name": "Sales - Services", "type": "INCOME", "system_key": "SALES_SERVICES", "parent": "4000"},
    {"code": "4030", "name": "Other Income", "type": "INCOME", "parent": "4000"},
    {"code": "4040", "name": "Discount Received", "type": "INCOME", "parent": "4000"},
    {"code": "4050", "name": "Sales Returns", "type": "INCOME", "system_key": "SALES_RETURNS", "parent": "4000"},
    # --- Expenses ---------------------------------------------------------------
    {"code": "5000", "name": "Expenses", "type": "EXPENSE", "is_group": True},
    {"code": "5010", "name": "Purchases", "type": "EXPENSE", "system_key": "PURCHASES", "parent": "5000"},
    {"code": "5020", "name": "Salaries & Wages", "type": "EXPENSE", "parent": "5000"},
    {"code": "5030", "name": "Rent", "type": "EXPENSE", "parent": "5000"},
    {"code": "5035", "name": "Purchase Returns", "type": "EXPENSE", "system_key": "PURCHASE_RETURNS", "parent": "5000"},
    {"code": "5040", "name": "Utilities", "type": "EXPENSE", "parent": "5000"},
    {"code": "5050", "name": "Office Supplies", "type": "EXPENSE", "parent": "5000"},
    {"code": "5060", "name": "Travel & Conveyance", "type": "EXPENSE", "parent": "5000"},
    {"code": "5070", "name": "Professional & Legal Fees", "type": "EXPENSE", "parent": "5000"},
    {"code": "5080", "name": "Bank Charges", "type": "EXPENSE", "parent": "5000"},
    {"code": "5090", "name": "Depreciation", "type": "EXPENSE", "parent": "5000"},
    {"code": "5100", "name": "Discount Allowed", "type": "EXPENSE", "parent": "5000"},
    {"code": "5110", "name": "Miscellaneous Expenses", "type": "EXPENSE", "parent": "5000"},
    # Absorbs the paisa left over when an invoice total is rounded to the nearest
    # rupee, so the document's grand total still equals the receivable movement.
    {"code": "5120", "name": "Round Off", "type": "EXPENSE", "system_key": "ROUND_OFF", "parent": "5000"},
]
