# FinLedger AI — Phase 2 Backend Plan

> **Purpose.** Phase 1 delivered the accounting *engine* (ledger core). Phase 2 delivers
> the *business documents* that sit on top of it, so the platform becomes a usable
> accounting product: customers/suppliers, sales invoices, purchase bills, receipts and
> payments, GST, and PDF/Excel output.
>
> **Scope of this phase: BACKEND ONLY.** Front end is Phase 3. Every deliverable below is
> JSON API (plus file downloads for PDF/Excel), built with the same conventions as
> Phase 1 — no new patterns, no rewrites.
>
> **Guiding rule:** *nothing in Phase 2 writes to the ledger directly.* Invoices, bills
> and payments post through the existing engine,
> [`create_journal_entry`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/apps/ledger/services.py),
> so every Phase 1 guarantee (balance, immutability, period lock, audit) applies to
> business documents for free.

---

## Table of contents

1. [Definition of done](#1-definition-of-done)
2. [Scope](#2-scope)
3. [New apps and dependency order](#3-new-apps-and-dependency-order)
4. [CoA extensions required first](#4-coa-extensions-required-first)
5. [Module: Parties](#5-module-parties)
6. [Module: Taxation (GST)](#6-module-taxation-gst)
7. [Module: Sales (invoicing)](#7-module-sales-invoicing)
8. [Module: Purchasing (bills)](#8-module-purchasing-bills)
9. [Module: Payments (receipts, payments, allocation)](#9-module-payments)
10. [The posting recipes (debit/credit per document)](#10-the-posting-recipes)
11. [Module: Reports and exports](#11-module-reports-and-exports)
12. [PDF and Excel generation](#12-pdf-and-excel-generation)
13. [Cross-cutting requirements](#13-cross-cutting-requirements)
14. [Phase 1 gaps folded in](#14-phase-1-gaps-folded-in)
15. [Full API surface](#15-full-api-surface)
16. [Error codes added](#16-error-codes-added)
17. [Testing plan](#17-testing-plan)
18. [Build slices (critical path first)](#18-build-slices)
19. [Requirements and config changes](#19-requirements-and-config-changes)
20. [Risks and open questions](#20-risks-and-open-questions)

---

## 1. Definition of done

Phase 2 is done when this end-to-end flow works over HTTP, with tests:

```
1.  Create a customer                          (gstin + state code captured)
2.  Raise a sales invoice with GST lines       → numbered SI-0001, DRAFT
3.  Post it                                    → balanced journal entry created by the engine
4.  Download the invoice as PDF
5.  Record a customer receipt, allocate it     → invoice flips to PARTIALLY_PAID / PAID
6.  Raise a purchase bill from a supplier      → PI-0001, posts to AP + GST input
7.  Pay the supplier                           → PV-0001, reduces AP
8.  Ask for the GST summary for the month      → outward tax, ITC, net payable
9.  Export Trial Balance to Excel
10. Try to post into a LOCKED period           → 409 period_locked (unchanged behaviour)
```

Plus: every new document class is tenant-scoped, audited, idempotent where applicable,
registered in the admin, and covered by pytest.

---

## 2. Scope

### In scope

| Area | Deliverable |
|---|---|
| **Parties** | Customer / supplier master with GSTIN, state, addresses |
| **Taxation** | GST tax rates master, HSN/SAC, intra-state vs inter-state tax computation |
| **Sales** | Sales invoice, credit note, invoice posting, void, PDF |
| **Purchasing** | Purchase bill, debit note, bill posting |
| **Payments** | Customer receipts, supplier payments, allocation against documents |
| **GST reports** | GSTR-1 (outward supplies), GSTR-3B summary, HSN summary |
| **Reports** | Sales register, purchase register, AR aging, AP aging, customer/supplier statement |
| **Exports** | PDF for invoices; PDF + Excel (`xlsx`) for all reports |

### Out of scope (defer to a later phase — say so up front, do not over-promise)

- Inventory / stock valuation, warehouses, stock ledger
- Payroll, TDS returns, e-invoice IRN / e-way bill integration
- Bank feeds, bank reconciliation, payment gateway integration
- Recurring invoices, quotations / estimates → sales order flow
- Front end / screens (Phase 3)
- Multi-currency revaluation

---

## 3. New apps and dependency order

Phase 1's app graph is strictly one-way:
`core → tenants → accounts_rbac → ledger → reports`. Phase 2 inserts four new apps
without breaking that direction — **no new arrows pointing backwards.**

```
core ─► tenants ─► accounts_rbac ─► parties ─► taxation ─► ledger ─► sales ─► purchasing ─► payments ─► reports
```

| New app | Owns | Depends on |
|---|---|---|
| `parties` | `Party`, addresses | `core`, `tenants` |
| `taxation` | `TaxRate`, `HSNCode` | `core`, `tenants` |
| `sales` | `SalesInvoice`, `SalesInvoiceLine`, `CreditNote` | `ledger`, `parties`, `taxation` |
| `purchasing` | `PurchaseBill`, `PurchaseBillLine`, `DebitNote` | `ledger`, `parties`, `taxation` |
| `payments` | `Payment`, `PaymentAllocation` | `ledger`, `parties`, `sales`, `purchasing` |

`reports` stays last and gains new selectors that read the new tables.

Each app follows the Phase 1 layout exactly: `models.py`, `services.py` (all writes),
`selectors.py` (all reads), `views.py` (thin), `serializers.py`, `urls.py`, `admin.py`,
`constants.py`, `apps.py`.

**Register in [base.py](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/config/settings/base.py)
`INSTALLED_APPS` in the order above** — order matters for the `system_key` lookups and
for `reports` reading everything.

---

## 4. CoA extensions required first

Phase 1 seeded **one** GST output account (`2020 GST Output Payable`) and **one** input
account (`1300 GST Input Credit`). Indian GST does not work that way for a return:
CGST, SGST and IGST are separate taxes with separate liabilities, and GSTR-1/3B must
report them separately. So the chart must be extended before the invoice engine is
written.

Add to [`coa_defaults.py`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/apps/ledger/coa_defaults.py):

**Assets (input tax credit)**

| Code | Name | System key |
|---|---|---|
| 1301 | CGST Input Credit | `GST_CGST_INPUT` |
| 1302 | SGST Input Credit | `GST_SGST_INPUT` |
| 1303 | IGST Input Credit | `GST_IGST_INPUT` |

**Liabilities (output tax)**

| Code | Name | System key |
|---|---|---|
| 2021 | CGST Output Payable | `GST_CGST_OUTPUT` |
| 2022 | SGST Output Payable | `GST_SGST_OUTPUT` |
| 2023 | IGST Output Payable | `GST_IGST_OUTPUT` |

**Income / expense**

| Code | Name | Type | System key |
|---|---|---|---|
| 4050 | Sales Returns | INCOME | `SALES_RETURNS` |
| 5035 | Purchase Returns | EXPENSE | `PURCHASE_RETURNS` |
| 5120 | Round Off | EXPENSE | `ROUND_OFF` |

Keep `1300` and `2020` as posting parents, or repurpose them as the group headings for
the three new codes. **This is a required, first-class task** — the invoice engine looks
these up by `system_key`, never by hard-coded code.

> **Note on existing data.** The seeder is already idempotent (skips existing codes), so
> adding accounts is safe to re-run. Existing organisations seeded before this change
> will pick the new accounts up on the next `seed-defaults` call — no data migration
> needed, but document it.

---

## 5. Module: Parties

**Why.** A sales invoice needs a buyer; a purchase bill needs a seller. Both need a
GSTIN and a state code, because **GST is decided by the two states involved** (§6).

### Model — `Party`

| Field | Type | Notes |
|---|---|---|
| `organization` | FK | Set by `TenantScopedAdmin`/service |
| `name` | char | Display name |
| `legal_name` | char | As per GST registration |
| `party_type` | enum | `CUSTOMER`, `SUPPLIER`, `BOTH` |
| `gstin` | char(15) | Validated format; nullable for unregistered (B2C) |
| `gst_registered` | bool | Derived / explicit |
| `pan` | char(10) | Optional |
| `state_code` | char(2) | **Required for GST** — drives intra/inter |
| `billing_address` | text | |
| `shipping_address` | text | |
| `email`, `phone` | char | |
| `credit_days` | int | Default due date offset |
| `credit_limit` | money | `Decimal(19,4)`, checked on invoice post |
| `opening_balance` | money | For migration; posts via `OPENING_BALANCE` |
| `receivable_account` / `payable_account` | FK to `ledger.Account` | Optional override of the default AR/AP control account |
| `is_active` | bool | Soft delete |

Unique constraint: `(organization, name, party_type)`.

### Endpoints — `/api/v1/parties/`

| Method | URL | Permission |
|---|---|---|
| GET | `/api/v1/parties/` | any role |
| POST | `/api/v1/parties/` | write role |
| GET | `/api/v1/parties/{id}/` | any role |
| PUT/PATCH | `/api/v1/parties/{id}/` | write role |
| DELETE | `/api/v1/parties/{id}/` | write role (soft) |
| GET | `/api/v1/parties/{id}/statement/` | any role — ledger statement (Phase 2, §11) |

Filters: `party_type`, `state_code`, `is_active`, `search` (name/gstin/phone).

**Rules.** GSTIN format validated (15 chars, official pattern) and unique per
organisation. `state_code` is required when `gstin` is present. Deactivation is a soft
delete — posted invoices must keep resolving their party.

---

## 6. Module: Taxation (GST)

**Why.** The tax on a line depends on three things: the tax rate, whether the supply is
goods or a service (HSN vs SAC), and **whether seller and buyer are in the same state**.

### Models — app `taxation`

**`TaxRate`**

| Field | Type | Notes |
|---|---|---|
| `organization` | FK | Rates are per tenant |
| `name` | char | e.g. "GST 18%" |
| `total_rate` | decimal(5,2) | 18.00 |
| `cgst_rate`, `sgst_rate`, `igst_rate`, `cess_rate` | decimal(5,2) | Per-component |
| `effective_from` / `effective_to` | date | Rate history is preserved, never mutated |
| `is_active` | bool | |

**`HSNCode`**

| Field | Type | Notes |
|---|---|---|
| `organization` | FK | |
| `code` | char(8) | HSN (goods) or SAC (services) |
| `code_type` | enum | `GOODS` / `SERVICE` |
| `description` | char | |
| `default_tax_rate` | FK → `TaxRate` | Pre-selects on the invoice line |

**Defaults seeded** on organisation creation: the standard slabs **0 / 5 / 12 / 18 /
28%** with correct CGST/SGST/IGST splits (e.g. 18% → CGST 9 + SGST 9, IGST 18).

### The intra-state vs inter-state rule (the core GST logic)

```
seller.state_code == place_of_supply   →  INTRA-STATE
        CGST = taxable × cgst_rate
        SGST = taxable × sgst_rate
        (IGST = 0)

seller.state_code != place_of_supply   →  INTER-STATE
        IGST = taxable × igst_rate
        (CGST = SGST = 0)
```

`place_of_supply` defaults to the party's `state_code` and is **overridable per invoice**
(for bill-to/ship-to differences). Implement this as **one shared service** so sales,
purchasing, credit notes and debit notes all use the same function — no duplicated tax
logic.

**Rules.** Rounding is per-tax-component with `ROUND_HALF_UP` via
[`as_money`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/apps/core/decimal_utils.py);
any residual paisa becomes a **round-off line** posted to `ROUND_OFF`. Tax amounts are
always serialised as fixed-scale strings (Phase 1 rule).

### Endpoints — `/api/v1/gst/`

| Method | URL | Permission |
|---|---|---|
| GET/POST | `/api/v1/gst/tax-rates/` | read: any; write: admin |
| GET/PATCH | `/api/v1/gst/tax-rates/{id}/` | as above |
| GET/POST | `/api/v1/gst/hsn-codes/` | read: any; write: admin |
| GET | `/api/v1/gst/summary/?from=&to=` | any role |
| GET | `/api/v1/gst/gstr1/?month=&year=` | any role |
| GET | `/api/v1/gst/gstr3b/?month=&year=` | any role |

See §11 for what the three return endpoints return.

---

## 7. Module: Sales (invoicing)

### Models — app `sales`

**`SalesInvoice`**

| Field | Type | Notes |
|---|---|---|
| `organization` | FK | |
| `number` | char | `SI-0001` — allocated under row lock |
| `invoice_date` | date | |
| `due_date` | date | Derived from party `credit_days` if omitted |
| `party` | FK → `Party` | Must belong to the same organisation |
| `place_of_supply` | char(2) | Defaults to party state |
| `supply_type` | enum | `INTRA_STATE` / `INTER_STATE` (computed) |
| `reference` | char | Customer PO |
| `narration` / `terms` | text | |
| `discount_total` | money | Header-level discount |
| `taxable_value` | money | Sum of line taxable values |
| `cgst_total`, `sgst_total`, `igst_total`, `cess_total` | money | |
| `round_off` | money | |
| `grand_total` | money | |
| `amount_in_words` | char | For the PDF |
| `status` | enum | `DRAFT`, `POSTED`, `PARTIALLY_PAID`, `PAID`, `VOID` |
| `journal_entry` | FK → `ledger.JournalEntry` | The posted facts |
| `posted_at`, `posted_by` | | |
| `is_reversed` | bool | Set when voided by reversal |

**`SalesInvoiceLine`**

`invoice`, `line_no`, `item_name` / `description`, `hsn_code`, `quantity`,
`uom`, `unit_price`, `discount`, `taxable_value`, `tax_rate` FK, `cgst`, `sgst`,
`igst`, `cess`, `line_total`, `revenue_account` FK (defaults to the `SALES` account),
`cost_centre` (nullable, reserved).

**`CreditNote`** — same shape, `number` prefix `CN-`, linked to the original invoice via
`against_invoice` (nullable for a standalone credit note).

**`CreditNoteLine`** — as the invoice line.

### Lifecycle

```
DRAFT ──post──► POSTED ──(payment allocated)──► PARTIALLY_PAID ──► PAID
  │                 │
  └── edit/delete   └── void ──► VOID  (posts a mirror journal entry, never mutates)
```

**Rules**

- **Only a `DRAFT` is editable or deletable.** Posting is one-way.
- **Posting** computes tax lines, creates a balanced journal entry via the ledger
  engine, writes the `journal_entry` FK, and sets `POSTED`. Writes a `POST` audit row.
- **Voiding** calls the ledger **reversal** service, sets `VOID`, and leaves the original
  untouched — exactly the Phase 1 correction model. Writes `REVERSE` + `VOID` audit rows.
- **Posting requires an open period** covering `invoice_date` — inherited from the engine.
- Credit note must not exceed the original invoice's taxable value unless explicitly
  allowed (rule configurable on `OrganizationSettings`).
- `grand_total` must equal the AR movement on the journal entry — assert in tests.

### Endpoints — `/api/v1/sales/`

| Method | URL | Permission |
|---|---|---|
| GET | `/api/v1/sales/invoices/` | any role |
| POST | `/api/v1/sales/invoices/` | write role |
| GET | `/api/v1/sales/invoices/{id}/` | any role |
| PUT/PATCH | `/api/v1/sales/invoices/{id}/` | write role — **draft only** |
| DELETE | `/api/v1/sales/invoices/{id}/` | write role — **draft only** |
| POST | `/api/v1/sales/invoices/{id}/post/` | write role |
| POST | `/api/v1/sales/invoices/{id}/void/` | write role |
| POST | `/api/v1/sales/invoices/{id}/credit-note/` | write role |
| GET | `/api/v1/sales/invoices/{id}/pdf/` | any role |
| GET | `/api/v1/sales/credit-notes/` (+ `/{id}/`) | any role |
| POST | `/api/v1/sales/credit-notes/{id}/post/` | write role |

Filters on the list: `status`, `party`, `date_from`, `date_to`, `supply_type`, `search`
(number/reference/party name).

---

## 8. Module: Purchasing (bills)

**Why.** The mirror image of sales. Where an invoice creates a receivable, a bill
creates a payable; where an invoice collects output tax, a bill claims **input tax
credit (ITC)**. It is a deliberately separate module because the two have different
accounts, different registers, different GST treatment and different aging.

### Models — app `purchasing`

**`PurchaseBill`** — the same field set as `SalesInvoice` (§7) with these differences:

| Field | Difference |
|---|---|
| `number` | `PI-0001` (purchase invoice prefix from `VOUCHER_PREFIXES`) |
| `party` | Must be a `SUPPLIER` |
| `supplier_bill_no` | The supplier's own invoice number, stored for reconciliation |
| `itc_eligible` | bool — whether input tax credit may be claimed |
| `reverse_charge` | bool — RCM purchases post tax to the liability account |
| `cgst_total` / `sgst_total` / `igst_total` | Input tax instead of output tax |

**`PurchaseBillLine`** — as the invoice line, but defaults
`expense_account` to `PURCHASES` (`5010`) and `tax_rate` drives CGST/SGST/IGST **input**
accounts.

**`DebitNote`** — the mirror of a credit note, prefix `DN-`, linked to the original bill
via `against_bill`.

### Lifecycle and rules

Identical to sales (§7): `DRAFT → POSTED → PARTIALLY_PAID → PAID`, with `VOID` by way of
a ledger reversal. Only drafts are editable or deletable. Posting goes through the
ledger engine and therefore inherits balance checking, immutability, period locking and
audit.

Additional rules:

- `itc_eligible = false` → the tax amount is **capitalised into the expense/inventory
  line** instead of being posted to an input-tax account, so the books stay correct for
  ineligible bills.
- `reverse_charge = true` → tax is posted to both an input account and the matching
  output liability account (self-assessed), which is how RCM is represented.
- The party's `supplier_bill_no` must be unique per supplier per organisation, to catch
  the same bill entered twice.

### Endpoints — `/api/v1/purchases/`

| Method | URL | Permission |
|---|---|---|
| GET | `/api/v1/purchases/bills/` | any role |
| POST | `/api/v1/purchases/bills/` | write role |
| GET | `/api/v1/purchases/bills/{id}/` | any role |
| PUT/PATCH | `/api/v1/purchases/bills/{id}/` | write role — **draft only** |
| DELETE | `/api/v1/purchases/bills/{id}/` | write role — **draft only** |
| POST | `/api/v1/purchases/bills/{id}/post/` | write role |
| POST | `/api/v1/purchases/bills/{id}/void/` | write role |
| POST | `/api/v1/purchases/bills/{id}/debit-note/` | write role |
| GET | `/api/v1/purchases/bills/{id}/pdf/` | any role |
| GET | `/api/v1/purchases/debit-notes/` (+ `/{id}/`) | any role |
| POST | `/api/v1/purchases/debit-notes/{id}/post/` | write role |

Filters: `status`, `party`, `date_from`, `date_to`, `itc_eligible`, `search`
(number/supplier bill no/party name).

**Reuse note.** The list/retrieve/post/void plumbing is structurally identical to sales,
so build the sales module first (§18, Slice 1) and mirror it — the sales module is the
reference implementation for the document lifecycle.

---

## 9. Module: Payments

**Why.** An invoice is a claim; a payment is the settlement of that claim. Without
allocation, you can never answer *"which invoices are still unpaid?"* — which is the
whole point of an aging report.

### Models — app `payments`

**`Payment`** — one model, two directions.

| Field | Type | Notes |
|---|---|---|
| `organization` | FK | |
| `number` | char | `RV-0001` (receipt) / `PV-0001` (payment) |
| `payment_type` | enum | `RECEIPT` (money in) / `PAYMENT` (money out) |
| `party` | FK → `Party` | |
| `payment_date` | date | |
| `mode` | enum | `CASH`, `BANK`, `UPI`, `CHEQUE`, `CARD`, `OTHER` |
| `bank_account` | FK → `ledger.Account` | Cash/bank account to post against |
| `instrument_no` | char | Cheque no / UTR / reference |
| `amount` | money | |
| `unallocated_amount` | money | Amount not yet applied to any document |
| `narration` | text | |
| `status` | enum | `DRAFT`, `POSTED`, `VOID` |
| `journal_entry` | FK | |

**`PaymentAllocation`**

`payment`, `invoice` (or `bill`), `amount`, `created_at`. Unique per
`(payment, invoice)`.

### Rules

- Allocation **cannot exceed** the payment's unallocated amount, nor the invoice's
  outstanding amount → `400` otherwise.
- On allocation, recompute the invoice's paid total → flip status to `PARTIALLY_PAID`
  or `PAID`.
- The receipt's journal entry always balances: `Dr Cash/Bank — Cr AR` (or `Dr AP —
  Cr Cash/Bank` for a payment). Allocation does **not** create extra journal lines —
  it only redistributes which invoices the existing AR movement belongs to. This keeps
  one payment = one journal entry, which keeps reconciliation simple.
- Voiding a payment reverses its journal entry and un-allocates, restoring invoice
  statuses. Audit rows: `REVERSE` + `VOID`.

### Endpoints — `/api/v1/payments/`

| Method | URL | Permission |
|---|---|---|
| GET | `/api/v1/payments/` | any role |
| POST | `/api/v1/payments/` | write role |
| GET | `/api/v1/payments/{id}/` | any role |
| PUT/PATCH | `/api/v1/payments/{id}/` | write role — **draft only** |
| DELETE | `/api/v1/payments/{id}/` | write role — **draft only** |
| POST | `/api/v1/payments/{id}/post/` | write role |
| POST | `/api/v1/payments/{id}/void/` | write role |
| POST | `/api/v1/payments/{id}/allocations/` | write role |
| DELETE | `/api/v1/payments/{id}/allocations/{alloc_id}/` | write role |
| GET | `/api/v1/payments/unallocated/` | any role — receipts/payments with money left to apply |

Filters: `payment_type`, `party`, `status`, `mode`, `date_from`, `date_to`.

---

## 10. The posting recipes

Every document above resolves to **one** journal entry, created by the Phase 1 engine.
These are the exact debit/credit recipes; they are the specification the tests assert on.

### Sales invoice — intra-state (seller and buyer in the same state)

```
Dr  Accounts Receivable (AR)                 grand_total
    Cr  Sales - Goods (SALES)                taxable_value
    Cr  CGST Output Payable (GST_CGST_OUTPUT) cgst_total
    Cr  SGST Output Payable (GST_SGST_OUTPUT) sgst_total
    [Cr Round Off (ROUND_OFF)                 round_off, if any]
```

### Sales invoice — inter-state

```
Dr  Accounts Receivable (AR)                 grand_total
    Cr  Sales - Goods (SALES)                taxable_value
    Cr  IGST Output Payable (GST_IGST_OUTPUT) igst_total
```

### Credit note — the exact mirror

```
Dr  Sales Returns (SALES_RETURNS)            taxable_value
Dr  CGST Output / SGST Output / IGST Output  tax (whichever applied)
    Cr  Accounts Receivable (AR)             grand_total
```

### Purchase bill — intra-state

```
Dr  Purchases (PURCHASES)                    taxable_value
Dr  CGST Input Credit (GST_CGST_INPUT)       cgst_total
Dr  SGST Input Credit (GST_SGST_INPUT)       sgst_total
    Cr  Accounts Payable (AP)                grand_total
```

### Purchase bill — inter-state

```
Dr  Purchases (PURCHASES)                    taxable_value
Dr  IGST Input Credit (GST_IGST_INPUT)       igst_total
    Cr  Accounts Payable (AP)                grand_total
```

### Customer receipt

```
Dr  Cash / Bank (bank_account)               amount
    Cr  Accounts Receivable (AR)             amount
```

### Supplier payment

```
Dr  Accounts Payable (AP)                    amount
    Cr  Cash / Bank (bank_account)           amount
```

All of these use `VoucherType.SALES / PURCHASE / RECEIPT / PAYMENT`, whose prefixes
(`SI`/`PI`/`RV`/`PV`) already exist in
[`VOUCHER_PREFIXES`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/apps/ledger/constants.py).

---

## 11. Module: Reports and exports

### New reports — `/api/v1/reports/`

| Endpoint | Query params | Returns |
|---|---|---|
| `/reports/sales-register/` | `from`, `to`, `party` | Every posted invoice in the period, with tax break-up |
| `/reports/purchase-register/` | `from`, `to`, `party` | Every posted bill, with ITC break-up |
| `/reports/ar-aging/` | `as_of` | Outstanding per customer, bucketed 0-30 / 31-60 / 61-90 / 90+ |
| `/reports/ap-aging/` | `as_of` | Outstanding per supplier, same buckets |
| `/reports/party-statement/` | `party_id` (required), `from`, `to` | Running ledger for one party — the "statement of account" |
| `/reports/day-book/` | `date` or `from`/`to` | All posted vouchers in date order, any type |

All read **only posted** entries, exactly like the Phase 1 reports. Aging is computed
from `grand_total − allocated`, not by re-deriving from the ledger.

### GST returns — `/api/v1/gst/`

| Endpoint | Returns |
|---|---|
| `/gst/summary/?from=&to=` | Outward taxable + CGST/SGST/IGST, ITC, net tax payable |
| `/gst/gstr1/?month=&year=` | Outward supplies JSON in GSTR-1 shape: B2B invoices, B2C, credit notes, HSN summary |
| `/gst/gstr3b/?month=&year=` | Summary-return JSON: 3.1 outward, 4 ITC, 5 tax payable |

These are **data-preparation endpoints**, not filing integrations — the JSON is shaped to
match the return, ready for export or manual upload. Say this explicitly to the client so
"GST filing" is not over-promised as a government integration.

### Exports

Two ways, both acceptable — pick one and apply it consistently:

| Approach | Example |
|---|---|
| Query param on existing endpoints | `/reports/trial-balance/?as_of=...&export=xlsx` |
| Dedicated action | `/sales/invoices/{id}/pdf/` |

Recommendation: `?export=xlsx` / `?export=pdf` for all reports, plus a dedicated
`pdf/` action only for documents (invoice, credit note, bill).

Exports must **stream** (`StreamingHttpResponse`) so a large Trial Balance does not
build a whole file in memory, and must go through the same permission + tenant checks as
the JSON endpoint.

---

## 12. PDF and Excel generation

**Constraint: no Docker, Windows, pure-Python deps preferred.**

| Need | Library | Why |
|---|---|---|
| Excel (`.xlsx`) | **`openpyxl`** | Pure Python, no native build, writes real xlsx |
| Invoice / report PDF | **`reportlab`** | Pure Python, no system libraries, full control via Platypus |
| *(alternative if HTML templates are preferred)* | `xhtml2pdf` | Template-driven, also pure Python |

**Avoid `WeasyPrint`** — it needs GTK native libraries, which is a known pain on
Windows without Docker. Do not pick it.

Put all of it behind one service module — `apps/core/documents.py` (or
`apps/reports/exporters.py`) — exposing:

```
render_pdf(template_key, context) -> bytes
render_xlsx(sheets) -> bytes
```

so no view ever imports a PDF library directly.

---

## 13. Cross-cutting requirements

These are inherited behaviours; Phase 2 must **use** them, not re-invent them.

| Requirement | How Phase 2 satisfies it |
|---|---|
| **Tenant isolation** | Every new model gets `organization` + `TenantManager`; every selector filters by `organization_id` explicitly |
| **Multi-tenant via contextvars** | Nothing to do — `TenantMiddleware` already scopes everything |
| **Document numbering** | Reuse `NumberSeries` + the row-locked allocator in [`_allocate_entry_number`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/apps/ledger/services.py); import from `ledger` (already a downstream dependency) rather than moving it into `core` |
| **Idempotency** | Free — `IdempotencyMiddleware` covers any non-safe method with an `Idempotency-Key`. Invoices/receipts get duplicate protection with no new code |
| **Audit trail** | Call the Phase 1 audit helper on every create/update/post/void. `AuditAction` already has `CREATE`, `UPDATE`, `POST`, `REVERSE`, `VOID` |
| **Period locking** | Free — posting goes through the engine, so `period_locked` is enforced automatically |
| **Permissions** | Reuse `HasAccountingAccess` (any role reads, `WRITE_ROLES` writes) and `IsOrganizationAdmin` for GST masters |
| **Money** | `Decimal(19,4)` + `as_money()`; **fixed-scale strings on the wire**. No floats anywhere |
| **Error envelope** | Same `{"error": {code, message, details}}` shape; add the codes in §16 |
| **Admin** | Register every new model with the existing `TenantScopedAdmin` base from [`core/admin.py`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/apps/core/admin.py) |
| **OpenAPI** | Tag new endpoints with drf-spectacular `@extend_schema` tags so `/api/v1/docs/` stays readable |

---

## 14. Phase 1 gaps folded in

Small, cheap fixes that should be done in Phase 2 because they touch the same files:

1. **`OrganizationViewSet`** — add a `queryset` (or `get_queryset`) so the inherited
   `update`/`destroy` work, or explicitly restrict the viewset to
   `ListModelMixin + CreateModelMixin + RetrieveModelMixin`. Currently
   `update`/`destroy` would error. This also clears one drf-spectacular warning.
2. **P&L `end` vs `as_of`** — make the view and its documented parameters agree.
3. **drf-spectacular warnings** — add an `OpenApiAuthenticationExtension` for the JWT
   auth so Swagger's **Authorize** button works, and resolve the enum name collisions
   (`StatusC4aEnum`-style names).

---

## 15. Full API surface

Complete list of Phase 2 additions.

| Method | URL | Permission |
|---|---|---|
| GET/POST | `/api/v1/parties/` | read any / write role |
| GET/PUT/PATCH/DELETE | `/api/v1/parties/{id}/` | read any / write role |
| GET | `/api/v1/parties/{id}/statement/` | any role |
| GET/POST | `/api/v1/gst/tax-rates/` | read any / write admin |
| GET/PATCH | `/api/v1/gst/tax-rates/{id}/` | read any / write admin |
| GET/POST | `/api/v1/gst/hsn-codes/` | read any / write admin |
| GET | `/api/v1/gst/summary/` | any role |
| GET | `/api/v1/gst/gstr1/` | any role |
| GET | `/api/v1/gst/gstr3b/` | any role |
| GET/POST | `/api/v1/sales/invoices/` | read any / write role |
| GET/PUT/PATCH/DELETE | `/api/v1/sales/invoices/{id}/` | read any / write role (draft only) |
| POST | `/api/v1/sales/invoices/{id}/post/` | write role |
| POST | `/api/v1/sales/invoices/{id}/void/` | write role |
| POST | `/api/v1/sales/invoices/{id}/credit-note/` | write role |
| GET | `/api/v1/sales/invoices/{id}/pdf/` | any role |
| GET/POST | `/api/v1/sales/credit-notes/` | read any / write role |
| POST | `/api/v1/sales/credit-notes/{id}/post/` | write role |
| GET/POST | `/api/v1/purchases/bills/` | read any / write role |
| GET/PUT/PATCH/DELETE | `/api/v1/purchases/bills/{id}/` | read any / write role (draft only) |
| POST | `/api/v1/purchases/bills/{id}/post/` | write role |
| POST | `/api/v1/purchases/bills/{id}/void/` | write role |
| POST | `/api/v1/purchases/bills/{id}/debit-note/` | write role |
| GET | `/api/v1/purchases/bills/{id}/pdf/` | any role |
| GET/POST | `/api/v1/purchases/debit-notes/` | read any / write role |
| GET/POST | `/api/v1/payments/` | read any / write role |
| GET/PUT/PATCH/DELETE | `/api/v1/payments/{id}/` | read any / write role (draft only) |
| POST | `/api/v1/payments/{id}/post/` | write role |
| POST | `/api/v1/payments/{id}/void/` | write role |
| POST | `/api/v1/payments/{id}/allocations/` | write role |
| DELETE | `/api/v1/payments/{id}/allocations/{alloc_id}/` | write role |
| GET | `/api/v1/payments/unallocated/` | any role |
| GET | `/api/v1/reports/sales-register/` | any role |
| GET | `/api/v1/reports/purchase-register/` | any role |
| GET | `/api/v1/reports/ar-aging/` | any role |
| GET | `/api/v1/reports/ap-aging/` | any role |
| GET | `/api/v1/reports/party-statement/` | any role |
| GET | `/api/v1/reports/day-book/` | any role |

---

## 16. Error codes added

Same envelope as Phase 1: `{"error": {"code", "message", "details"}}`. New codes to add
to [`exceptions.py`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/apps/core/exceptions.py):

| HTTP | `code` | When |
|---|---|---|
| 400 | `invalid_party` | Bad GSTIN, missing state for a registered party, party from another organisation |
| 400 | `invalid_invoice` | Generic document validation failure (no lines, missing party, bad dates) |
| 400 | `invalid_tax` | No tax rate on a taxable line, bad HSN, tax figures do not add up |
| 400 | `allocation_exceeds_outstanding` | Allocation more than the invoice/bill outstanding, or more than the payment's unallocated amount |
| 400 | `document_total_mismatch` | Line totals do not equal the header totals |
| 409 | `document_not_editable` | Editing/deleting anything that is not `DRAFT` |
| 409 | `document_not_postable` | Posting something already posted or voided |
| 409 | `document_already_settled` | Voiding a fully-allocated document |
| 409 | `period_locked` | *(reused)* posting into a locked period |
| 409 | `idempotency_conflict` | *(reused)* |

---

## 17. Testing plan

Reuse the Phase 1 fixtures in [`tests/conftest.py`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/tests/conftest.py)
(`owner`, `auditor`, `organization`, `org_context`, `financial_year`, `chart`, `api_client`,
`auth`) and add fixtures for a customer, a supplier, a tax rate, and a posted invoice.

New test files, each asserting on **real behaviour over HTTP** where the surface is HTTP:

| File | Must prove |
|---|---|
| `test_parties.py` | GSTIN validation; tenant isolation on party lookup; soft delete keeps posted history resolvable |
| `test_taxation.py` | Intra-state → CGST+SGST, IGST 0; inter-state → IGST only; rounding → round-off line; rate history respected by date |
| `test_invoicing.py` | `SI-0001` numbering; posting creates a **balanced** journal entry; `grand_total == AR movement`; draft invisible to reports; only drafts editable; `PUT`/`DELETE` on a posted invoice → 409; void posts a mirror entry and leaves the original untouched |
| `test_purchases.py` | `PI-0001`; DR purchases + ITC / CR AP; debit note mirrors |
| `test_payments.py` | Receipt `RV-0001` → Dr bank / Cr AR; partial allocation → `PARTIALLY_PAID`; full allocation → `PAID`; over-allocation → 400; void restores statuses |
| `test_gst_returns.py` | GSTR-1 JSON shape and totals; GSTR-3B net payable = output − ITC; HSN summary |
| `test_reports_phase2.py` | Sales/purchase register totals equal the invoices; AR aging buckets equal outstanding amounts; party statement closing balance equals the AR ledger for that party |
| `test_exports.py` | `?export=xlsx` returns a valid xlsx (`Content-Type` + openable by `openpyxl`); invoice PDF returns `application/pdf` + starts with `%PDF`; both respect permissions and tenant isolation |
| `test_phase2_isolation.py` | Every new endpoint refuses a foreign `X-Organization-Id` with `403 tenant_isolation_violation` |

**The two assertions that matter most**, because they tie Phase 2 back to Phase 1's
guarantees:

```
1. After posting an invoice, the Trial Balance AR account net debit
   EQUALS the sum of that invoice's grand_total.
2. Posting an invoice dated inside a LOCKED period returns 409 period_locked.
```

If those two hold, the new documents are genuinely built on the ledger engine rather than
bypassing it.

---

## 18. Build slices

Sequenced so there is a **demoable product at the end of Slice 1**, and each later slice
adds a complete capability. No time estimates — just order.

### Slice 1 — the minimum demoable loop (critical path)

1. CoA extensions (§4) — accounts for CGST/SGST/IGST in and out, returns, round-off.
2. `parties` app — model, CRUD, GSTIN validation, admin.
3. `taxation` app — `TaxRate`, `HSNCode`, the shared intra/inter tax function, seeds.
4. `sales` app — `SalesInvoice` + lines, create/list/retrieve, **post** (via the engine),
   `SI-` numbering, admin.
5. `payments` app — `Payment` (receipt side only), post, allocate, invoice status flip.
6. Reports: sales register + AR aging.
7. Invoice PDF (reportlab).
8. Tests for all of the above.

**Exit criteria:** the ten-step flow in §1 runs end to end, except purchases and GST
returns.

### Slice 2 — close the loop

9. `purchasing` app — bills, debit notes, posting, `PI-` numbering.
10. Payments — supplier payment side (`PV-`), unallocated list.
11. Credit notes on the sales side.
12. Reports: purchase register, AP aging, party statement, day book.
13. Bill PDF.
14. Tests.

**Exit criteria:** full purchase-to-payment cycle works; AR and AP aging are accurate.

### Slice 3 — compliance and polish

15. GST returns: `summary`, `gstr1`, `gstr3b`, HSN summary.
16. Excel + PDF export on all Phase 1 and Phase 2 reports.
17. Phase 1 gap fixes (§14).
18. drf-spectacular tags and the Authorize fix.
19. Admin polish, README/doc updates, and extend
    [`FINLEDGER_GUIDE.md`](file:///c:/Users/stepu/OneDrive/Desktop/Accounting/docs/FINLEDGER_GUIDE.md)
    with the Phase 2 API reference.

---

## 19. Requirements and config changes

**`requirements/base.txt`** — add:

```
openpyxl        # xlsx export
reportlab       # PDF generation
```

*(and `xhtml2pdf` only if the HTML-template approach is chosen — do not add both.)*

**`config/settings/base.py`**

- Add the five new apps to `INSTALLED_APPS` in the order in §3.
- Add `"parties"`, `"taxation"`, `"sales"`, `"purchasing"`, `"payments"` to
  `SPECTACULAR_SETTINGS["TAGS"]` if tags are enumerated.
- Consider `DATA_UPLOAD_MAX_MEMORY_SIZE` / streaming settings for large exports.

**`config/urls.py`**

- Mount each new app's `urls.py` under `/api/v1/`.
- Existing prefixes: `/api/v1/parties/`, `/api/v1/gst/`, `/api/v1/sales/`,
  `/api/v1/purchases/`, `/api/v1/payments/`, plus the new report paths in `reports`.

**`OrganizationSettings`** — add fields the documents need:

`invoice_prefix`, `invoice_next_number`, `invoice_terms`, `invoice_footer`,
`logo`, `bank_details`, `default_tax_rate`, `default_credit_days`,
`allow_credit_note_exceeding_invoice`.

**Migrations** — one per new app, plus one for the `OrganizationSettings` fields. No
data migrations needed for the CoA extension (the seeder is idempotent).

---

## 20. Risks and open questions

**Risks**

| Risk | Mitigation |
|---|---|
| GST correctness (intra/inter, rounding, credit notes) | One shared tax function, tested against hand-computed amounts; never duplicate the logic per document |
| Invoice totals drifting from the ledger | Assert `grand_total == AR movement` in tests; post only via the engine |
| PDF library friction on Windows | Use `reportlab`, not `WeasyPrint` |
| Scope creep into inventory | Stock valuation is explicitly out of scope; invoice lines carry no stock impact |
| Numbering collisions under concurrency | Reuse the existing row-locked allocator; test with parallel posts |
| Allocations going negative | Validate on both sides (payment unallocated, invoice outstanding); test over-allocation |

**Open questions to settle before coding Slice 1**

1. **One `Party` table or separate customers/suppliers?** Plan assumes one table with
   `party_type`. Confirm.
2. **Invoice series per financial year?** Indian practice often restarts numbering each
   FY (`SI-0001` each April). Plan currently numbers per organisation. Decide.
3. **GST filing depth.** Data-preparation JSON only (plan), or an actual
   GSP/ASP integration? The latter is a much larger commitment.
4. **Credit notes exceeding the original invoice** — allowed? Plan makes it a setting,
   default off.
5. **Inventory** — confirm it stays out of scope for Phase 2, because "purchase bill"
   often implies stock in people's heads.
6. **Attachments** — should invoices accept an uploaded PDF/image? Adds storage config.

---

*End of Phase 2 backend plan. Phase 3 (frontend) starts once Slice 1 is demoable.*
