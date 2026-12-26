# FinLedger AI — Complete Walkthrough Guide

> **Who this document is for.** You are new to accounting and you have to explain this
> project to a client. This guide assumes you know **nothing** about accounting and
> nothing about this codebase. It is written in three parts:
>
> - **Part 1 — How a real company works.** Accounting from first principles, in plain
>   English, using one small company as the running example.
> - **Part 2 — How FinLedger AI models that.** The architecture, security and rules
>   that turn those ideas into software.
> - **Part 3 — Every API in the project, with a test scenario for each.** Copy-paste
>   ready. Every scenario is lifted from the actual passing test suite, so what you
>   show the client is what the software really does.
>
> Read Part 1 first even if you are impatient. If you understand Part 1, Part 3 becomes
> obvious, because every endpoint in Part 3 is just one accounting action with a URL.

---

## Table of contents

**Part 1 — Accounting for a non-accountant**
1. [What a business actually is](#1-what-a-business-actually-is)
2. [Every transaction has two sides](#2-every-transaction-has-two-sides)
3. [The five kinds of account](#3-the-five-kinds-of-account)
4. [Debit and credit, finally explained](#4-debit-and-credit-finally-explained)
5. [The accounting equation](#5-the-accounting-equation)
6. [The chart of accounts](#6-the-chart-of-accounts)
7. [Vouchers: how a transaction is written down](#7-vouchers-how-a-transaction-is-written-down)
8. [The accounting cycle](#8-the-accounting-cycle)
9. [Financial years, periods and the period lock](#9-financial-years-periods-and-the-period-lock)
10. [Why posted entries are frozen forever](#10-why-posted-entries-are-frozen-forever)
11. [The four reports everyone asks for](#11-the-four-reports-everyone-asks-for)
12. [The audit trail](#12-the-audit-trail)

**Part 2 — How FinLedger AI is built**
13. [The product in one paragraph](#13-the-product-in-one-paragraph)
14. [Module map (the ten apps)](#14-module-map-the-ten-apps)
15. [Multi-tenancy: how one database serves many companies safely](#15-multi-tenancy)
16. [Roles and permissions](#16-roles-and-permissions)
17. [The request pipeline](#17-the-request-pipeline)
18. [Money is never a float](#18-money-is-never-a-float)
19. [Where the rules are enforced](#19-where-the-rules-are-enforced)
20. [Idempotency: making retries safe](#20-idempotency)
21. [Signing up: the bootstrap flow](#21-signing-up-the-bootstrap-flow)

**Part 3 — API reference with test scenarios**
22. [Conventions every endpoint shares](#22-conventions-every-endpoint-shares)
23. [Auth & token endpoints](#23-auth--token-endpoints)
24. [Membership endpoints](#24-membership-endpoints)
25. [Organisation endpoints](#25-organisation-endpoints)
26. [Financial year & period endpoints](#26-financial-year--period-endpoints)
27. [Chart of accounts endpoints](#27-chart-of-accounts-endpoints)
28. [Journal entry endpoints](#28-journal-entry-endpoints)
29. [Report endpoints](#29-report-endpoints)
30. [Party endpoints — customers & suppliers](#30-party-endpoints--customers--suppliers)
31. [GST master endpoints — tax rates & HSN/SAC codes](#31-gst-master-endpoints--tax-rates--hsnsac-codes)
32. [Sales endpoints — invoices & credit notes](#32-sales-endpoints--invoices--credit-notes)
33. [Purchase endpoints — bills & debit notes](#33-purchase-endpoints--bills--debit-notes)
34. [Payment endpoints — receipts, payments & allocations](#34-payment-endpoints--receipts-payments--allocations)
35. [Error codes](#35-error-codes)
36. [Running the project & the test suite](#36-running-the-project--the-test-suite)
37. [A 15-minute client demo script](#37-a-15-minute-client-demo-script)

---
---

# PART 1 — ACCOUNTING FOR A NON-ACCOUNTANT

---

## 1. What a business actually is

Strip away the product and the marketing, and a company is a machine that does four
things over and over:

1. **It owns things** — cash in the bank, stock in the warehouse, a laptop, money
   customers owe it.
2. **It owes things** — a loan from the bank, an unpaid supplier bill, wages not yet
   paid.
3. **It earns** — money from selling goods or services.
4. **It spends** — rent, salaries, electricity, raw material.

Accounting is nothing more than **writing these four things down accurately and
proving that the numbers add up.** That is the whole discipline. Everything else —
GST returns, balance sheets, audits — is a report you build on top of a correct
written record.

The written record has a name: **the books**. This software *is* the books.

### The one company we will use throughout this guide

> **Acme Traders** is a small shop. It starts with ₹0.
> On 15 April 2025 it sells goods for ₹1,000 cash.
> On 10 May 2025 it pays ₹200 rent.
>
> Those two events are the entire history of Acme Traders for this guide. Every report
> in Part 3 is calculated from exactly these two transactions, so you can verify every
> number by hand. This is the same fixture the automated test suite uses.

---

## 2. Every transaction has two sides

Here is the single most important idea in accounting, and the one that gives it its
name: **double-entry bookkeeping.**

Think about Acme's cash sale. The shop hands over goods and receives ₹1,000. Two things
happened at once:

- **Cash went up** by ₹1,000.
- **Sales went up** by ₹1,000.

You cannot record one without the other. Money does not appear from nowhere; it moves
*from* somewhere *to* somewhere. Accounting simply refuses to record a movement that
only has one end.

So every transaction is recorded as at least two lines that describe the two ends of
one movement. Those lines always describe equal amounts. That is why the golden rule of
this entire system is:

> **The sum of all the debit amounts must equal the sum of all the credit amounts.**

If they do not, the software refuses to save the transaction. Not "warns you" —
**refuses**, at the database level (see [§19](#19-where-the-rules-are-enforced)). You
literally cannot corrupt the books by accident.

This is what makes the books *self-proving*. If every single entry balances, then the
entire ledger balances, forever, and anyone can check your work in one step.

---

## 3. The five kinds of account

Every single thing a company writes down lands in one of exactly five buckets. These
five buckets are the entire vocabulary of accounting.

| # | Account type | What it holds | Real examples | It grows when you… |
|---|---|---|---|---|
| 1 | **ASSET** | What the business *owns* | Cash, bank, stock, accounts receivable (customers owe you), furniture, computers | **Debit** |
| 2 | **LIABILITY** | What the business *owes* | Bank loan, accounts payable (you owe suppliers), GST payable, salaries payable | **Credit** |
| 3 | **EQUITY** | The owners' stake | Capital the owner put in, retained profits, owner's drawings | **Credit** |
| 4 | **INCOME** | Money earned | Sales of goods, sales of services, other income | **Credit** |
| 5 | **EXPENSE** | Money consumed to earn income | Rent, salaries, purchases, electricity, bank charges | **Debit** |

Two of them — **ASSET** and **EXPENSE** — grow on the **debit** side. The other three —
**LIABILITY**, **EQUITY**, **INCOME** — grow on the **credit** side.

That single sentence is encoded directly in the codebase as:

```
DEBIT_BALANCE_ACCOUNT_TYPES = {ASSET, EXPENSE}
```

Everything else in the accounting engine is a consequence of that one line.

> **Analogy that works with clients.** Debit and credit are just "left column" and
> "right column". Which column makes a number go *up* depends on which bucket you are
> in — like temperature, where the same number means "freezing" in Celsius and "warm"
> in Fahrenheit. There is no moral meaning to debit and credit; it is pure bookkeeping
> notation.

---

## 4. Debit and credit, finally explained

People get stuck on these two words because they expect them to mean "good" and "bad".
They do not. **They are the left and right columns of a table.** That is all.

Read them as **Dr** and **Cr**:

```
        Every transaction is written like this

        Dr  <some account>      amount
        Cr  <some other account> amount
```

Which account goes on the Dr line and which goes on the Cr line is decided by a fixed
set of rules you will memorise in a week:

| The transaction | Which account goes up | Which account goes down | The entry you write |
|---|---|---|---|
| **Sell goods for cash** | Cash (asset ↑) | Sales (income ↑) | **Dr Cash — Cr Sales** |
| **Pay rent** | Rent (expense ↑) | Cash (asset ↓) | **Dr Rent — Cr Cash** |
| **Buy stock on credit** | Inventory (asset ↑) | Payable (liability ↑) | **Dr Inventory — Cr Accounts Payable** |
| **Pay off a supplier** | Payable (liability ↓) | Cash (asset ↓) | **Dr Accounts Payable — Cr Cash** |
| **Owner invests money** | Cash (asset ↑) | Capital (equity ↑) | **Dr Cash — Cr Capital** |
| **Take a bank loan** | Cash (asset ↑) | Loan (liability ↑) | **Dr Cash — Cr Bank Loan** |

### Applying it to Acme Traders

**15 April 2025 — sold goods for ₹1,000 cash:**

```
Dr  1010  Cash in Hand              1,000.00
    Cr  4010  Sales - Goods                 1,000.00
```

Cash (an asset) went up, so it takes the debit. Sales (income) went up, so it takes the
credit.

**10 May 2025 — paid ₹200 rent:**

```
Dr  5030  Rent                        200.00
    Cr  1010  Cash in Hand                    200.00
```

Rent (an expense) went up, so it takes the debit. Cash (an asset) went down, so it
takes the credit.

After both entries, Acme's cash is 1,000 − 200 = **₹800**. Its profit is 1,000 income −
200 expense = **₹800**. You can see both of these numbers in the reports in Part 3.

---

## 5. The accounting equation

There is one equation that always holds, in every company, on every day:

```
        ASSETS  =  LIABILITIES  +  EQUITY
```

In words: *everything the company owns was paid for by either borrowing it (liability)
or by the owners' money and profits (equity).* It is a tautology — it cannot fail, if
the books are kept correctly.

Now expand "equity" and you get the version that includes day-to-day trading:

```
        ASSETS  =  LIABILITIES  +  EQUITY  +  (INCOME − EXPENSES)
```

`INCOME − EXPENSES` is the **profit**, and profit belongs to the owners. So a company
that is profitable is simply a company whose equity is growing.

**Check it for Acme:** assets = ₹800 cash. Liabilities = ₹0. Equity = ₹0. Profit = ₹800.
So `800 = 0 + 0 + 800`. ✓ It balances.

This equation is why the **Balance Sheet** report (Part 3, §29) reports a field called
`is_balanced`. The software computes both sides independently and tells you whether they
agree. If they ever disagree, something is very wrong — and this system is designed so
that it cannot happen.

### What accountants call the "books"

Three classic books, which in software are three views of the same data:

| Book | What it is | In this system |
|---|---|---|
| **Journal** | The diary: every transaction in date order | The `journal-entries` table |
| **Ledger** | The same transactions, grouped per account | The **General Ledger** report |
| **Trial Balance** | Every account's total, proving Dr == Cr | The **Trial Balance** report |

You will meet all three again in Part 3.

---

## 6. The chart of accounts

A company cannot post to "cash" as a vague idea. It needs a concrete, named, numbered
list of the accounts it is allowed to use. That list is the **chart of accounts (CoA)**.

Every account has:

- a **code** — a number, conventionally grouped by type
- a **name** — human readable
- a **type** — one of the five from §3
- optionally a **parent** — because accounts form a tree of headings and leaves

The convention, which FinLedger follows so a migrating accountant feels at home:

| Code range | Type |
|---|---|
| `1000`s | Assets |
| `2000`s | Liabilities |
| `3000`s | Equity |
| `4000`s | Income |
| `5000`s | Expenses |

### Headings vs leaves — the `is_group` flag

Some accounts are **headings** — they exist only to group things and you may never post
to them. For example `1000 Current Assets` is a heading; `1010 Cash in Hand` is a leaf
under it and *is* postable. The software records this with a flag called `is_group`, and
the engine **refuses** to post to a heading:

> *"Account 4000 is a group heading and cannot be posted to."*

This is what keeps reports unambiguous — a rupee is counted exactly once, on a leaf.

### What FinLedger seeds for you

When a new organisation is created, FinLedger can seed a ready-made chart of **41
accounts**, codes `1000`–`5110`. You do not have to invent an accounting structure to
start; you get a professional default and edit from there. Here it is in full:

**Assets**

| Code | Name | Group? | System key |
|---|---|---|---|
| 1000 | Current Assets | yes | |
| 1010 | Cash in Hand | | `CASH` |
| 1020 | Bank Accounts | yes | |
| 1021 | Bank Account - Primary | | `BANK` |
| 1100 | Accounts Receivable | | `AR` |
| 1200 | Inventory | | `INVENTORY` |
| 1300 | GST Input Credit | | `GST_INPUT` |
| 1400 | Fixed Assets | yes | |
| 1410 | Furniture & Fixtures | | |
| 1420 | Computer Equipment | | |
| 1430 | Office Equipment | | |

**Liabilities**

| Code | Name | Group? | System key |
|---|---|---|---|
| 2000 | Current Liabilities | yes | |
| 2010 | Accounts Payable | | `AP` |
| 2020 | GST Output Payable | | `GST_OUTPUT` |
| 2030 | TDS Payable | | `TDS_PAYABLE` |
| 2040 | Salaries Payable | | |
| 2050 | Duties & Taxes | yes | |
| 2100 | Long-term Liabilities | yes | |
| 2110 | Bank Loan | | |

**Equity**

| Code | Name | Group? | System key |
|---|---|---|---|
| 3000 | Equity | yes | |
| 3010 | Capital Account | | `CAPITAL` |
| 3020 | Retained Earnings | | `RETAINED_EARNINGS` |
| 3030 | Owner's Drawings | | |
| 3040 | Opening Balance Adjustment | | `OPENING_BALANCE` |

**Income**

| Code | Name | Group? | System key |
|---|---|---|---|
| 4000 | Revenue | yes | |
| 4010 | Sales - Goods | | `SALES` |
| 4020 | Sales - Services | | `SALES_SERVICES` |
| 4030 | Other Income | | |
| 4040 | Discount Received | | |

**Expenses**

| Code | Name | Group? | System key |
|---|---|---|---|
| 5000 | Expenses | yes | |
| 5010 | Purchases | | `PURCHASES` |
| 5020 | Salaries & Wages | | |
| 5030 | Rent | | |
| 5040 | Utilities | | |
| 5050 | Office Supplies | | |
| 5060 | Travel & Conveyance | | |
| 5070 | Professional & Legal Fees | | |
| 5080 | Bank Charges | | |
| 5090 | Depreciation | | |
| 5100 | Discount Allowed | | |
| 5110 | Miscellaneous Expenses | | |

### What is a `system_key`?

You will notice a column called **system key** on some accounts. As the product grows
(invoicing, GST returns, payments), the software needs to *find* certain accounts
reliably — "the sales account", "the receivables account" — without a human pointing at
it. A `system_key` is a stable handle for exactly that: a machine-readable name that
survives renaming the account. A human might rename "Sales - Goods" to "Sales -
Wholesale", but `SALES` stays `SALES`.

### Who creates the chart of accounts, and when?

A brand-new organisation starts with **no accounts**. Somebody has to seed them. There
are two ways:

1. Call the seed endpoint (`POST /api/v1/ledger/accounts/seed-defaults/`) — see §27.
2. Create accounts one by one (`POST /api/v1/ledger/accounts/`).

The seeder is **idempotent**: if an account code already exists it is skipped, so you can
run it repeatedly and it will never duplicate. This matters in practice — a client will
click "seed my accounts" twice, and the software must not create 82 accounts.

A subtle, important detail: **you must seed the chart of accounts before you can post
anything.** There is nothing to post *to* otherwise. And you must create a **financial
year** before you can post, because posting needs a period to belong to (§9).

So the real-world setup order is:

```
1. Register / create organisation
2. Create a financial year      →  this auto-generates 12 monthly periods
3. Seed the chart of accounts
4. Now you can post transactions
```

---

## 7. Vouchers: how a transaction is written down

In Indian accounting practice (which FinLedger follows — note `base_currency = INR`,
`country_code = IN`, `timezone = Asia/Kolkata`), each transaction is captured on a
**voucher**: a dated document that says who did what.

Different business events use different voucher types, and each gets its own document
number prefix so you can tell at a glance what kind of document you are looking at.

| Voucher type | Meaning | Prefix | Example number |
|---|---|---|---|
| `JOURNAL` | A general adjustment | `JV` | `JV-0001` |
| `PAYMENT` | Money going out | `PV` | `PV-0001` |
| `RECEIPT` | Money coming in | `RV` | `RV-0001` |
| `SALES` | A sales invoice | `SI` | `SI-0001` |
| `PURCHASE` | A purchase bill | `PI` | `PI-0001` |
| `CONTRA` | Cash ↔ bank transfer | `CV` | `CV-0001` |
| `OPENING` | Opening balances when migrating | `OB` | `OB-0001` |

If you only ever use `JOURNAL` (the default), you will be fine — but the vocabulary is
there because a client migrating from Tally will expect their sales invoices to be
numbered `SI-…` and their payments `PV-…`.

### The document number is allocated safely

Numbers must never repeat, and must never have gaps caused by two people posting at the
same instant. So FinLedger keeps a **counter table** (`NumberSeries`) and hands out the
next number **under a database row lock**. The number is `prefix` + zero-padded counter,
so the first journal voucher is `JV-0001`, the second `JV-0002`, and so on, independently
per voucher type per organisation.

---

## 8. The accounting cycle

"Real companies" run on a loop, monthly or annually. The loop is:

```
   ┌──────────────────────────────────────────────────────────────┐
   │                                                              │
   │  1. RECORD      Capture every transaction as a balanced      │
   │                 journal entry (a voucher).                   │
   │                                                              │
   │  2. POST        Promote it from a draft to a permanent       │
   │                 posted fact. After this it cannot change.    │
   │                                                              │
   │  3. RECONCILE   Check it against the bank statement and      │
   │                 the customers' and suppliers' accounts.      │
   │                                                              │
   │  4. REPORT      Produce Trial Balance, P&L, Balance Sheet.   │
   │                                                              │
   │  5. ADJUST      Fix mistakes (by REVERSING, never editing).  │
   │                                                              │
   │  6. CLOSE       Lock the period/year so nothing more can be  │
   │                 posted into it.                              │
   │                                                              │
   └──────────────────────────┬───────────────────────────────────┘
                              │  next month
                              ▼
```

Every step maps to a real API in this system:

| Step | In FinLedger |
|---|---|
| Record | `POST /api/v1/ledger/journal-entries/` with `post: false` |
| Post | `POST /api/v1/ledger/journal-entries/{id}/post/` |
| Reconcile | General Ledger report + journal-entry list filters |
| Report | The four endpoints under `/api/v1/reports/` |
| Adjust | `POST /api/v1/ledger/journal-entries/{id}/reverse/` |
| Close | `POST /api/v1/accounting-periods/{id}/status/` |

You will use exactly this sequence in the client demo at the end of this document.

---

## 9. Financial years, periods and the period lock

A **financial year** is the accounting year. In India it runs **1 April → 31 March**,
so "FY 2025-26" is 1 Apr 2025 to 31 Mar 2026. FinLedger's test fixtures use exactly
that.

A financial year is divided into **periods** — by default one per month. When you create a
financial year with `generate_periods: true` (the default), FinLedger automatically
creates 12 monthly periods named `Apr 2025`, `May 2025`, …, `Mar 2026`.

```
   FY 2025-26            1 Apr 2025 ─────────────────────────► 31 Mar 2026
     ├── Apr 2025    1 Apr ─ 30 Apr      OPEN
     ├── May 2025    1 May ─ 31 May      OPEN
     ├── …
     └── Mar 2026    1 Mar ─ 31 Mar      OPEN
```

### Why periods exist: so the past can be frozen

At the end of every month, an accountant says: *"the books for April are final; nobody
touches April again."* That is what a **period lock** does.

Each period has a status:

| Status | Postings allowed? | Meaning |
|---|---|---|
| `OPEN` | ✅ yes | Normal working month |
| `SOFT_LOCKED` | ✅ yes | A gentle warning stage |
| `LOCKED` | ❌ no | Finalised; reject everything |
| `CLOSED` | ❌ no | Finalised and archived |

Locking an April period means **any attempt to post into April fails**, whether it is a
new transaction, a posting of an old draft, or a reversal. See [§28](#28-journal-entry-endpoints)
for the test that proves it.

### The single most important safeguard here

**Posting requires that a period covers the transaction date.** If you try to post a
transaction dated 2027-06-01 and no financial year covers 2027, the software says:

> *"No accounting period covers 2027-06-01. Create the financial year before posting."*

And the database ensures **periods can never overlap** for one organisation — a GiST
exclusion constraint makes it physically impossible to have two periods both covering
May 2025 (see [§19](#19-where-the-rules-are-enforced)). That is what turns period
locking from a *suggestion* into a *guarantee*: "which period covers this date?" always
has exactly one answer.

Interesting detail you can show the client: **a draft can be created outside any
period**, because a draft is not yet a fact. Only *posting* needs a period. This is
deliberate — it lets an accountant key in a future-dated entry, look at it, and post it
later once the period exists.

---

## 10. Why posted entries are frozen forever

This is the design decision that separates real accounting software from a spreadsheet,
and it is worth spending time on with a client.

Consider Acme's ₹1,000 sale. It has been posted, reported to the GST authority, and
audited. Now someone spots an error: it should have been ₹900.

A **spreadsheet** would just change the 1,000 to 900. The report would change. The
auditor's copy would no longer match. Nothing tells you what happened.

A **real ledger** does this instead:

```
Original entry (15 Apr):
    Dr  1010  Cash in Hand              1,000.00
        Cr  4010  Sales - Goods                 1,000.00

Correction — a NEW entry that mirrors it (a "reversal"):
    Dr  4010  Sales - Goods             1,000.00
        Cr  1010  Cash in Hand                  1,000.00

Then the correct entry:
    Dr  1010  Cash in Hand                900.00
        Cr  4010  Sales - Goods                   900.00
```

The original is **never touched**. It stays in the books exactly as it was. The
correction is an additional entry that cancels it. Anyone, years later, can see the
full story: what was recorded, that it was reversed, and what replaced it.

In FinLedger, this rule is absolute:

- The original posted entry carries a flag showing **it has been reversed**
  (`is_reversed`).
- The new entry links back to the original through a field called `reversal_of`.
- The API **has no update and no delete endpoint for journal entries at all.** The only
  way to change the ledger is to add to it.
- The database has triggers that **physically refuse** to update or delete a posted
  entry, even from a raw SQL session (see [§19](#19-where-the-rules-are-enforced)).

This is the auditability guarantee. When a client asks *"can I trust these numbers?"* the
answer is: **you can prove them, because nothing was ever erased.**

---

## 11. The four reports everyone asks for

Every accounting system, from Tally to SAP, produces these four. FinLedger has all
four, as read-only JSON endpoints.

### 11.1 Trial Balance

**Question it answers:** *what is every account's balance right now, and do the debit
and credit totals agree?*

It lists, per account, the total debits, total credits, and the net position. Then it
sums the net debits and net credits and checks they are equal. If they are, the books
are internally consistent.

For Acme, the trial balance shows:

| Code | Account | Net debit | Net credit |
|---|---|---|---|
| 1010 | Cash in Hand | 800.00 | |
| 4010 | Sales - Goods | | 1000.00 |
| 5030 | Rent | 200.00 | |
| | **Totals** | **1000.00** | **1000.00** |

Balanced. ✓ (Cash is 1000 in − 200 out = 800.)

### 11.2 General Ledger

**Question it answers:** *show me every movement on one specific account, in order,
with a running balance.*

You pick an account (say `1010 Cash in Hand`) and get each transaction that touched it,
with the balance building up line by line. For Acme:

| Date | Entry | Debit | Credit | Running balance |
|---|---|---|---|---|
| 15 Apr 2025 | JV-0001 | 1000.00 | | 1000.00 |
| 10 May 2025 | JV-0002 | | 200.00 | 800.00 |

Ending balance ₹800. This is the report an auditor uses to trace a single number back
to its source documents.

### 11.3 Profit & Loss (P&L) / Income Statement

**Question it answers:** *did we make money, and where from?*

It takes income accounts, takes expense accounts, and subtracts:

```
        Net profit  =  Total income  −  Total expense
```

For Acme: income ₹1,000, expense ₹200, **net profit ₹800**.

### 11.4 Balance Sheet

**Question it answers:** *what do we own, what do we owe, and what is the owners' stake,
as at a date?*

It is the accounting equation (§5) made into a report:

```
        Assets  =  Liabilities  +  Equity
```

One clever, client-pleasing detail: Acme's profit of ₹800 has not been "closed" into the
Retained Earnings account yet (because the year has not ended), yet the balance sheet
still balances. FinLedger does this by computing **current earnings** (income − expenses
so far) and folding it into equity automatically. So the balance sheet is correct **at
any date**, with no manual year-end step. The response even includes the raw
`current_earnings` figure and an `is_balanced` flag so you can show your working.

### A rule all four reports share

**Only posted entries count.** A draft is invisible to every report. You can prove this
too — the test suite posts a ₹5,000 draft and shows the trial balance totals are
unchanged (see §29). This is exactly what an accountant expects: a rough entry you
keyed in but have not committed yet must not affect the reported numbers.

---

## 12. The audit trail

If you have ever been audited, you know the first question is never *"what are the
numbers?"* — it is *"how do you know these numbers are right?"*

The audit trail is the answer. In FinLedger, every action that changes anything writes
an immutable row recording:

- **who** did it (user id and email)
- **from where** (IP address, user agent)
- **when**
- **what** (`CREATE`, `UPDATE`, `POST`, `REVERSE`, `LOCK_PERIOD`, `LOGIN`, …)
- **on what** (entity type and id)
- **before and after** — the exact field values, so a change is reconstructable
- the **request id** and, for financial writes, the **idempotency key**

The audit table is append-only: the code raises an error if anything tries to update or
delete an audit row, and the intent is for the database user to be granted INSERT-only
access in production. You cannot quietly rewrite history.

Practical consequence for the client: if an auditor asks *"who changed the rent account
on 3 May, and what was it before?"* — that is one query, and the answer is definitive.

Common actions recorded (the `AuditAction` vocabulary):

`CREATE`, `UPDATE`, `DELETE`, `POST`, `REVERSE`, `VOID`, `LOCK_PERIOD`,
`UNLOCK_PERIOD`, `LOGIN`, `LOGOUT`, `SWITCH_ORGANIZATION`.

---
---

# PART 2 — HOW FINLEDGER AI IS BUILT

---

## 13. The product in one paragraph

**FinLedger AI** is a multi-tenant, double-entry accounting and taxation platform —
a modern replacement for Tally, Zoho Books and QuickBooks. It is built on **Django 5 +
Django REST Framework + PostgreSQL 16 + JWT**, exposed as a **JSON API** (there is no
server-rendered UI in this build; a front end will consume these endpoints). It is
designed so that one deployment safely serves many organisations — including a chartered
accountant firm serving many client companies from one login.

What is built and verified today. It ships in two tiers, both complete:

**Tier A — Ledger Core (Phase 1)**

- ✅ Multi-tenant infrastructure and isolation
- ✅ Authentication, JWT, roles and permissions
- ✅ Immutable audit trail
- ✅ The full double-entry ledger engine
- ✅ Chart-of-accounts seeder (41 accounts)
- ✅ Financial years, periods and period locking
- ✅ Four core reports: Trial Balance, General Ledger, P&L, Balance Sheet

**Tier B — Business documents & GST (Phase 2)**

- ✅ Customer and supplier masters, with GSTIN and state-code validation
- ✅ GST rate masters (the 0/5/12/18/28% slabs) and HSN/SAC codes
- ✅ Sales invoices and credit notes, with automatic CGST/SGST vs IGST
- ✅ Purchase bills and debit notes, with input tax credit
- ✅ Receipts, payments and the allocations that settle documents
- ✅ Day book, sales register, purchase register, receivables/payables aging, party statement
- ✅ GST returns: a GST summary, GSTR-1 and GSTR-3B
- ✅ Printable PDF for every document (invoice, credit note, bill, debit note, receipt/payment voucher)
- ✅ A passing test suite (**138 tests**) that proves all of the above

What is deliberately **not** in this build (so you do not over-promise): inventory
(stock, godowns, batch and expiry), bank reconciliation, payroll, budgets, attachments
and file uploads, report export to PDF/Excel (the *documents* print, the *reports* are
JSON only), and payment gateways. Those are the next tiers.

---

## 14. Module map (the ten apps)

The codebase is a **modular monolith**: one deployable application, internally divided
into apps with a strict, one-way dependency order. An app may import from everything
listed **above** it and nothing below it — and the order in `INSTALLED_APPS` is
load-bearing, because it is what keeps the graph acyclic.

```
        core                    ← foundation: no imports from anything below
          │
          ▼
        tenants                 ← organisations, financial years, periods
          │
          ▼
     accounts_rbac              ← users, memberships, roles, auth
          │
          ▼
        ledger                  ← chart of accounts, journal entries, posting engine
          │
          ▼
       parties                  ← customers and suppliers (FK to a ledger control account)
          │
          ▼
      taxation                  ← GST rate slabs and HSN/SAC codes
          │
          ▼
        sales                   ← sales invoices and credit notes
          │
          ▼
      purchasing                ← purchase bills and debit notes
          │
          ▼
       payments                 ← receipts, payments and their allocations
          │
          ▼
       reports                  ← read-only reporting on documents, GST and the ledger
```

Two arrows are worth explaining, because they are the whole reason for this order:

- **`parties` sits above `ledger`.** A `Customer` owns a `receivable_account` and a
  `Supplier` owns a `payable_account`, and both are `ledger.Account` rows. Parties need
  the ledger; the ledger never needs parties.
- **`reports` sits last.** It reads sales, purchasing, payments *and* the ledger — so
  everything it depends on must come before it. (The GST *return* endpoints live in
  `reports` for exactly this reason, even though the GST *masters* live in `taxation`.)

| App | Owns | Key files |
|---|---|---|
| **core** | Base models, tenant managers, request context, audit, errors, idempotency, permissions, decimal helpers, PDF helper, middleware | `models.py`, `managers.py`, `context.py`, `audit.py`, `exceptions.py`, `idempotency.py`, `middleware.py`, `permissions.py`, `decimal_utils.py`, `documents.py`, `constants.py`, `hooks.py` |
| **tenants** | `Organization`, `FinancialYear`, `AccountingPeriod`, `OrganizationSettings`; period locking | `models.py`, `services.py`, `views.py`, `serializers.py` |
| **accounts_rbac** | `User`, `OrganizationMembership`; register, login, tokens, members | `models.py`, `services.py`, `views.py`, `serializers.py`, `authentication.py` |
| **ledger** | `Account`, `JournalEntry`, `JournalLine`, `NumberSeries`; the posting engine | `models.py`, `services.py`, `views.py`, `serializers.py`, `selectors.py`, `constants.py`, `coa_defaults.py` |
| **parties** | `Customer`, `Supplier`; GSTIN and state-code validation, control accounts | `models.py`, `services.py`, `views.py`, `serializers.py`, `selectors.py`, `constants.py` |
| **taxation** | `TaxRate`, `HSNCode`; the one GST computation every document shares | `models.py`, `services.py`, `views.py`, `serializers.py`, `selectors.py`, `constants.py` |
| **sales** | `SalesInvoice`, `CreditNote` (+ lines); numbering, totals, posting | `models.py`, `services.py`, `views.py`, `serializers.py`, `selectors.py`, `renderers.py` |
| **purchasing** | `PurchaseBill`, `DebitNote` (+ lines); input tax credit | `models.py`, `services.py`, `views.py`, `serializers.py`, `selectors.py` |
| **payments** | `Payment`, `PaymentAllocation`; receipts, payments, settlement | `models.py`, `services.py`, `views.py`, `serializers.py`, `selectors.py`, `constants.py` |
| **reports** | Every read-only report and the three GST returns | `views.py`, `selectors.py`, `serializers.py`, `urls.py`, `gst_urls.py` |

### The service/selector/view discipline

Inside every app the code is split by **responsibility**, not by convenience:

| Layer | File | Rule |
|---|---|---|
| **Services** | `services.py` | The **only** place that writes data. Contains the business rules. Raises domain errors. |
| **Selectors** | `selectors.py` | The **only** place that reads data for views. Always filters by `organization_id` explicitly. |
| **Views** | `views.py` | Thin. Parses the request, calls a service or selector, serialises the result. No business logic. |
| **Serializers** | `serializers.py` | Shape and validate the wire format. |
| **Models** | `models.py` | Schema and database-level invariants. |

**Why this matters to a client:** when a rule is wrong, there is exactly one file to look
in. When a vulnerability is reported, there is exactly one place to audit. The service
layer is the single chokepoint through which all changes must pass.

### `core.hooks` — the trick that keeps the app graph acyclic

`core` sits at the bottom and must not import `accounts_rbac`, yet the tenant middleware
needs to resolve an organisation (an `accounts_rbac` concern). The resolution is an
**extension-point registry**: `core` defines a slot; `accounts_rbac` fills it during
startup.

```
core/hooks.py             register_tenant_resolver(resolver)
                            register_organization_provisioner(provisioner)
accounts_rbac/apps.py     ready():  registers both implementations
```

The payoff: the dependency arrow never points backwards, and extracting an app into a
separate service later is a wiring change rather than a rewrite.

---

## 15. Multi-tenancy

**Multi-tenancy** means one running system serves many customers ("tenants") without any
of them ever seeing each other's data. In FinLedger, a tenant is an **organisation**.

The hard part of multi-tenancy is not storing the data — it is **remembering to filter
by tenant on every single query**. Forget once, and Company A sees Company B's books.
That is a career-ending bug.

### How FinLedger makes it impossible to forget

The active organisation is stored in a **request-scoped context** (a Python
`contextvars` value). A custom model manager, `TenantManager`, reads that context and
**automatically appends a filter** to every query:

```
Account.objects.all()          # actually becomes:
                               # SELECT ... WHERE organization_id = <active org>
```

So the ordinary, natural way to write a query is *already scoped* to the current tenant.
Forgetting is not the default — forgetting requires explicitly reaching for the
escape hatch.

| Manager | What it does | Used for |
|---|---|---|
| `objects` (`TenantManager`) | Hides soft-deleted rows **and** pins to the active organisation | All normal application code |
| `all_objects` (`AllObjectsManager`) | No filtering at all — every organisation, including deleted rows | Reports, audit reads, admin, data migrations — *deliberate* uses only |

### How the tenant is chosen — and why it is not in the token

A client sends `X-Organization-Id: <uuid>` with each request. The middleware resolves
that id **against the membership table**, live, on every request.

It is deliberately **not** baked into the JWT. Why? Because a JWT is valid until it
expires. If organisation access were a claim in the token, revoking a CA's access to a
client company would only take effect when their token happened to expire — up to 30
minutes of unauthorised access. By resolving per request, **revocation is immediate**.

If the header names an organisation the user is not a member of, the request is rejected
with **403 `tenant_isolation_violation`** before any view code runs.

### Two-layer defence

Isolation is enforced twice over, on purpose:

1. **In the query layer** — `TenantManager` auto-filters, so the common case is safe by
   default.
2. **In the selectors** — every read query in `ledger/selectors.py` and
   `reports/selectors.py` filters by `organization_id` **explicitly**, so a selector can
   never be the component that leaks.

Defence in depth: if either layer has a bug, the other still holds.

### CA firms: one login, many clients

The `Organization` model supports an **organisation hierarchy**. A **CA firm**
(`organization_type = CA_FIRM`) is a parent organisation that owns one or more **client**
organisations. A CA's memberships are automatically expanded to include the clients of
their firm (`list_memberships_for_user`), so one login reaches every client — while each
client's books remain a separate, isolated tenant.

A sanity constraint enforces the shape at the database level: a `CLIENT` organisation
**must** have a parent (you cannot have an orphan client), and a GSTIN, if present, must
match the official 15-character format and be unique.

---

## 16. Roles and permissions

There are five roles, ordered most to least privileged:

| Role | Code | Can read | Can write accounting data | Can administer the org |
|---|---|---|---|---|
| **Super Admin** | `SUPER_ADMIN` | ✅ | ✅ | ✅ |
| **CA / Accountant** | `CA_ACCOUNTANT` | ✅ | ✅ | ✅ |
| **Business Owner** | `BUSINESS_OWNER` | ✅ | ✅ | ❌ |
| **Auditor** | `AUDITOR` | ✅ | ❌ | ❌ |
| **Viewer** | `VIEWER` | ✅ | ❌ | ❌ |

Two groupings drive everything:

```
WRITE_ROLES = (SUPER_ADMIN, CA_ACCOUNTANT, BUSINESS_OWNER)   # may change the books
ADMIN_ROLES = (SUPER_ADMIN, CA_ACCOUNTANT)                   # may administer the org
```

**Everyone can read. Not everyone can write. Fewer still can administer.**

"Administer" covers the sensitive structural things: managing members, and
**locking/unlocking accounting periods**. An Auditor can read everything but can change
nothing — which is exactly what an auditor should be.

### How permissions are checked

The rules live in `core/permissions.py` and read from the request-scoped membership:

- **`HasAccountingAccess`** — the default for ledger endpoints. Reads: any role. Writes:
  `WRITE_ROLES`.
- **`IsOrganizationAdmin`** — for members and period locking. Writes: `ADMIN_ROLES`.
- **`RolePermission`** — the base; a subclass sets `read_roles` and `write_roles`.

### An important gotcha, so you are not surprised

Permissions read the **membership**, not just "am I logged in". If you create a user
with Django's `createsuperuser` command and nothing else, that user has **no
membership** — so `RolePermission` denies everything, and the API returns 403 even though
they are a "superuser". This is deliberate: a global Django superuser is not
automatically a member of any organisation's books.

The supported way in is the **registration endpoint** (`POST /api/v1/auth/register/`),
which creates the user, the organisation, and a `SUPER_ADMIN` membership in one atomic
transaction. See [§21](#21-signing-up-the-bootstrap-flow).

---

## 17. The request pipeline

Every incoming HTTP request passes through three custom middlewares, in this fixed
order:

```
  Request
    │
    ▼
  ① RequestContextMiddleware
    │   assign a request id (or honour X-Request-ID)
    │   record caller IP
    │   open the contextvars lifecycle  ← the ONLY place context is cleared
    ▼
  ② TenantMiddleware
    │   authenticate the caller (JWT) BEFORE the view runs
    │   read X-Organization-Id
    │   resolve it against the membership table
    │   pin (user, organization, membership) into the context
    │   → 403 tenant_isolation_violation if not a member
    ▼
  ③ IdempotencyMiddleware
    │   for non-safe methods carrying an Idempotency-Key:
    │   claim the key, or replay the stored response
    ▼
  View → Service/Selector → Database
    │
    ▼
  Response  (carries X-Request-ID back)
```

### Why authentication happens in middleware, before the view

DRF normally resolves `request.user` inside the view. But both tenant scoping and
idempotency need the *actor* — and they run **before** the view. So the middleware
authenticates the raw Django request explicitly, ahead of DRF's own dispatch. This is why
the test suite uses real JWTs rather than DRF's `force_authenticate`: `force_authenticate`
would bypass the very middleware chain under test.

### Request ids

Every response carries an `X-Request-ID`. If the client sends one, it is honoured;
otherwise one is generated. That id is written into every audit row created during the
request, so **any change in the books can be traced back to the exact HTTP request that
caused it.**

---

## 18. Money is never a float

This is a small technical decision with large consequences, and clients who have been
burned by rounding errors appreciate hearing about it.

**Floats are wrong for money.** In binary floating point, `0.1 + 0.2` does not equal
`0.3` — it equals `0.30000000000000004`. Do that a million times over a year's
transactions and your balance sheet is off by rupees, with no single entry you can point
at as the culprit.

FinLedger's rules:

1. **Money is stored as `Decimal(19, 4)`** — 19 significant digits, 4 decimal places.
   Never `float`.
2. **Amounts are quantised with `ROUND_HALF_UP`** (commercial rounding, *not* Python's
   banker's rounding).
3. **On the wire, money is always a fixed-scale string**: `"1000.0000"`, never
   `1000.0`. So nothing ever round-trips through a JavaScript float in a browser.
4. **When a float arrives (from JSON), it is parsed from its string form**
   (`Decimal(str(value))`), so `0.1` stays `0.1` instead of inheriting binary error.
5. **Booleans are refused** as monetary values — `to_decimal(True)` raises. `True` is
   not `1`, and quietly treating it as one is how bugs get into ledgers.

The test suite has an entire file devoted to this (`tests/test_money.py`), including a
test that `0.1 + 0.2 == 0.3` exactly. You can show a client that test and say: *your
paisa will not go missing.*

---

## 19. Where the rules are enforced

A recurring design principle: **important rules are enforced more than once, at
different layers.** The service layer gives a clean error message; the database makes
the rule physically unbreakable.

### The double-entry rule — three layers

| Layer | Mechanism | What you see |
|---|---|---|
| Service | `_normalise_lines` checks Dr == Cr before writing | A clean `400` with the difference |
| Database | A **deferrable constraint trigger** fires at `COMMIT` | An exception — no row is ever committed |
| Database | `CHECK` constraints (`line_single_sided`, `line_not_zero`, non-negative) | A row physically cannot be both Dr and Cr, or neither, or negative |

The trigger is **deferred** on purpose. Lines are written one `INSERT` at a time, so a
check that ran immediately would fail on the first line — before the second line
balances it. Deferring the check to `COMMIT` means it only runs when the whole
transaction is complete, which is the only moment the check is meaningful.

The practical consequence, and a great line for the client: **an unbalanced entry can
never be committed to the database — not by the API, not by a script, not by a DBA in
`psql`.**

### The immutability rule — two layers

| Layer | Mechanism |
|---|---|
| ORM | `JournalEntry.save()` raises if a stored `POSTED` row is saved again; only the one-way posting transition is permitted |
| Database | `BEFORE UPDATE/DELETE` triggers raise on any change to a posted entry **or its lines** |

### The non-overlapping-periods rule — one layer, but airtight

A **GiST exclusion constraint** (using the `btree_gist` extension so UUIDs can take part)
makes overlapping date ranges impossible for the same organisation:

```sql
EXCLUDE USING gist (
    organization_id WITH =,
    daterange(period_start, period_end, '[]') WITH &&
)
```

`&&` means "overlaps". So for one organisation, five periods cannot overlap. This is
what guarantees "the period covering a date" is always exactly one row — and therefore
what makes period locking enforceable.

### Why the tests must use PostgreSQL

Those invariants are enforced by the *database engine*, so there is nothing meaningful
to prove on SQLite. The test suite runs against PostgreSQL on purpose, and the tests
that assert on the deferred triggers use `TransactionTestCase` — because inside an
ordinary test nothing ever commits, so the trigger would never fire and the test would
pass for the wrong reason.

### The error envelope — one consistent shape

Every domain error comes back in one predictable JSON envelope, with a stable
machine-readable code the front end can branch on:

```json
{
  "error": {
    "code": "unbalanced_journal_entry",
    "message": "Debits (1000.0000) do not equal credits (900.0000).",
    "details": {
      "total_debit": "1000.0000",
      "total_credit": "900.0000",
      "difference": "100.0000"
    }
  }
}
```

`code` is the contract. `message` is for humans. `details` carries the specifics. The
complete table is in [§30](#30-error-codes).

---

## 20. Idempotency

**The problem:** a client clicks "Save Invoice". The network hiccups. Their browser
retries. Now there are two invoices — and two customers' worth of revenue — from one
click. In financial software, a duplicate is not an annoyance; it is a real accounting
error.

**The fix:** an **idempotency key**. The client generates a unique string per intended
action and sends it as `Idempotency-Key`. If it retries, it sends the *same* key. The
server recognises the retry and **returns the original response** instead of doing the
work twice.

The state machine:

| State | Meaning | Response |
|---|---|---|
| `NEW` | First time seeing this key | Process the request normally |
| `REPLAY` | Same key, same payload, already completed | Return the **stored** response verbatim |
| `IN_FLIGHT` | Same key, still being processed | **409** `idempotent_request_in_flight` |
| `CONFLICT` | Same key, **different** payload | **409** `idempotency_conflict` |

### The subtle part that makes it correct under concurrency

The claim row is written to the database **with a `NULL` response status, before the view
runs**. It acts as a lock:

- A **concurrent duplicate** sees a row that exists but is not finished — `IN_FLIGHT` —
  and gets a clean **409** instead of racing into a second journal entry.
- A **failed** request (non-2xx) **releases** the claim, so the client can legitimately
  retry after fixing their input.

The key is scoped to `(organisation, key, endpoint)`, and the payload is fingerprinted
with a SHA-256 hash of `method + path + query + body`. That hash is what distinguishes a
genuine retry (`REPLAY`) from a key reused with different data (`CONFLICT`) — the latter
must never silently return a stale answer.

Idempotency only applies to **non-safe** methods (not GET/HEAD/OPTIONS/TRACE) and only
when a key is supplied. Safe methods never need it.

---

## 21. Signing up: the bootstrap flow

The very first user of a workspace has a chicken-and-egg problem: they need an
organisation to exist, and to be a member of it, before they can use any tenant-scoped
endpoint — but the endpoints that create organisations require a membership. The
registration endpoint solves it, and it is the **only** unauthenticated write in the
system.

`POST /api/v1/auth/register/` does this in **one atomic transaction**:

```
   1. create the User            (email + password)
   2. create the Organization    (+ its OrganizationSettings)
   3. grant the user a SUPER_ADMIN membership on it
   4. set it as the user's default organization
   5. mint an access + refresh token pair
   ── all or nothing; a failure rolls back every step ──
```

It returns the tokens, the user, and the list of organisations they can switch into — so
a front end can go straight from signup to a working session with no second call.

**Login** (`POST /api/v1/auth/token/`) does the same token issuance and also records the
caller's IP address, writing a `LOGIN` row to the audit trail.

**Token lifecycle:** access tokens live **30 minutes**, refresh tokens **7 days**.
Refresh tokens **rotate** on use and the old one is **blacklisted**, so a stolen refresh
token can only be used once — and using it revokes the chain. Logout blacklists the
refresh token outright.

---
---

# PART 3 — API REFERENCE WITH TEST SCENARIOS

---

## 22. Conventions every endpoint shares

**Base URL:** `http://127.0.0.1:8000` in local development.
**API prefix:** everything lives under `/api/v1/`.

### Standard request headers

| Header | Required | Purpose |
|---|---|---|
| `Authorization: Bearer <access_token>` | For everything except register/login/refresh | Identifies the user |
| `X-Organization-Id: <uuid>` | For every tenant-scoped endpoint | Selects the active organisation |
| `Idempotency-Key: <unique string>` | Optional; strongly recommended on financial writes | Makes retries safe |
| `X-Request-ID: <string>` | Optional | Your own correlation id; echoed back |
| `Content-Type: application/json` | On writes | — |

> **Shortcut:** the organisation can also be passed as a query parameter
> `?organization_id=<uuid>` instead of the header. The header takes precedence.

### Standard pagination envelope

Every *list* endpoint returns this shape:

```json
{
  "count": 1,
  "num_pages": 1,
  "page": 1,
  "page_size": 50,
  "next": null,
  "previous": null,
  "results": [ ... ]
}
```

Defaults: `page_size = 50`, maximum `500` (via `?page_size=`), page selection via
`?page=`.

### Interactive documentation

| URL | What it is |
|---|---|
| `/api/v1/docs/` | **Swagger UI** — click-through, try-it-out |
| `/api/v1/redoc/` | **ReDoc** — clean reference reading |
| `/api/v1/schema/` | The raw OpenAPI schema |

> The user prefers **Postman** over Swagger, so treat Swagger as a reference and drive
> the demo from Postman (or the `curl` snippets below).

### Full endpoint inventory

| # | Method | URL | Permission |
|---|---|---|---|
| 1 | POST | `/api/v1/auth/register/` | AllowAny |
| 2 | POST | `/api/v1/auth/token/` | AllowAny |
| 3 | POST | `/api/v1/auth/token/refresh/` | AllowAny |
| 4 | POST | `/api/v1/auth/logout/` | Authenticated |
| 5 | GET | `/api/v1/auth/me/` | Authenticated |
| 6 | POST | `/api/v1/auth/switch-organization/` | Authenticated |
| 7 | POST | `/api/v1/auth/change-password/` | Authenticated |
| 8 | GET | `/api/v1/members/` | Org Admin (read: any role) |
| 9 | POST | `/api/v1/members/` | Org Admin |
| 10 | GET | `/api/v1/members/{id}/` | Org Admin (read: any role) |
| 11 | PUT/PATCH | `/api/v1/members/{id}/` | Org Admin |
| 12 | DELETE | `/api/v1/members/{id}/` | Org Admin |
| 13 | GET | `/api/v1/organizations/` | Any member |
| 14 | POST | `/api/v1/organizations/` | Any write role |
| 15 | GET | `/api/v1/organizations/{id}/` | Any member |
| 16 | GET | `/api/v1/financial-years/` | Org Admin |
| 17 | POST | `/api/v1/financial-years/` | Org Admin |
| 18 | GET | `/api/v1/financial-years/{id}/` | Org Admin |
| 19 | GET | `/api/v1/accounting-periods/` | Any role |
| 20 | GET | `/api/v1/accounting-periods/{id}/` | Any role |
| 21 | POST | `/api/v1/accounting-periods/{id}/status/` | Org Admin |
| 22 | GET | `/api/v1/ledger/accounts/` | Any role |
| 23 | POST | `/api/v1/ledger/accounts/` | Write role |
| 24 | GET | `/api/v1/ledger/accounts/{id}/` | Any role |
| 25 | PUT/PATCH | `/api/v1/ledger/accounts/{id}/` | Write role |
| 26 | DELETE | `/api/v1/ledger/accounts/{id}/` | Write role |
| 27 | POST | `/api/v1/ledger/accounts/seed-defaults/` | Write role |
| 28 | GET | `/api/v1/ledger/journal-entries/` | Any role |
| 29 | POST | `/api/v1/ledger/journal-entries/` | Write role |
| 30 | GET | `/api/v1/ledger/journal-entries/{id}/` | Any role |
| 31 | POST | `/api/v1/ledger/journal-entries/{id}/post/` | Write role |
| 32 | POST | `/api/v1/ledger/journal-entries/{id}/reverse/` | Write role |
| 33 | GET | `/api/v1/reports/trial-balance/` | Any role |
| 34 | GET | `/api/v1/reports/general-ledger/` | Any role |
| 35 | GET | `/api/v1/reports/profit-and-loss/` | Any role |
| 36 | GET | `/api/v1/reports/balance-sheet/` | Any role |
| 37 | GET | `/api/v1/reports/day-book/` | Any role |
| 38 | GET | `/api/v1/reports/sales-register/` | Any role |
| 39 | GET | `/api/v1/reports/purchase-register/` | Any role |
| 40 | GET | `/api/v1/reports/receivables-aging/` | Any role |
| 41 | GET | `/api/v1/reports/payables-aging/` | Any role |
| 42 | GET | `/api/v1/reports/party-statement/` | Any role |
| 43 | GET | `/api/v1/parties/customers/` | Any role |
| 44 | POST | `/api/v1/parties/customers/` | Write role |
| 45 | GET | `/api/v1/parties/customers/{id}/` | Any role |
| 46 | PUT/PATCH | `/api/v1/parties/customers/{id}/` | Write role |
| 47 | DELETE | `/api/v1/parties/customers/{id}/` | Write role (deactivates) |
| 48 | GET | `/api/v1/parties/suppliers/` | Any role |
| 49 | POST | `/api/v1/parties/suppliers/` | Write role |
| 50 | GET | `/api/v1/parties/suppliers/{id}/` | Any role |
| 51 | PUT/PATCH | `/api/v1/parties/suppliers/{id}/` | Write role |
| 52 | DELETE | `/api/v1/parties/suppliers/{id}/` | Write role (deactivates) |
| 53 | GET | `/api/v1/gst/tax-rates/` | Org Admin |
| 54 | POST | `/api/v1/gst/tax-rates/` | Org Admin |
| 55 | GET | `/api/v1/gst/tax-rates/{id}/` | Org Admin |
| 56 | PUT/PATCH | `/api/v1/gst/tax-rates/{id}/` | Org Admin |
| 57 | DELETE | `/api/v1/gst/tax-rates/{id}/` | Org Admin (deactivates) |
| 58 | POST | `/api/v1/gst/tax-rates/seed-defaults/` | Org Admin |
| 59 | GET | `/api/v1/gst/hsn-codes/` | Org Admin |
| 60 | POST | `/api/v1/gst/hsn-codes/` | Org Admin |
| 61 | GET | `/api/v1/gst/hsn-codes/{id}/` | Org Admin |
| 62 | PUT/PATCH | `/api/v1/gst/hsn-codes/{id}/` | Org Admin |
| 63 | DELETE | `/api/v1/gst/hsn-codes/{id}/` | Org Admin (deactivates) |
| 64 | GET | `/api/v1/gst/summary/` | Any role |
| 65 | GET | `/api/v1/gst/gstr-1/` | Any role |
| 66 | GET | `/api/v1/gst/gstr-3b/` | Any role |
| 67 | GET | `/api/v1/sales/invoices/` | Any role |
| 68 | POST | `/api/v1/sales/invoices/` | Write role |
| 69 | GET | `/api/v1/sales/invoices/{id}/` | Any role |
| 70 | PUT/PATCH | `/api/v1/sales/invoices/{id}/` | Write role (drafts only) |
| 71 | DELETE | `/api/v1/sales/invoices/{id}/` | Write role (drafts only) |
| 72 | POST | `/api/v1/sales/invoices/{id}/post/` | Write role |
| 73 | POST | `/api/v1/sales/invoices/{id}/void/` | Write role |
| 74 | GET | `/api/v1/sales/invoices/{id}/pdf/` | Any role |
| 75 | POST | `/api/v1/sales/invoices/{id}/credit-note/` | Write role |
| 76 | GET | `/api/v1/sales/credit-notes/` | Any role |
| 77 | POST | `/api/v1/sales/credit-notes/` | Write role |
| 78 | GET | `/api/v1/sales/credit-notes/{id}/` | Any role |
| 79 | PUT/PATCH | `/api/v1/sales/credit-notes/{id}/` | Write role (drafts only) |
| 80 | DELETE | `/api/v1/sales/credit-notes/{id}/` | Write role (drafts only) |
| 81 | POST | `/api/v1/sales/credit-notes/{id}/post/` | Write role |
| 82 | POST | `/api/v1/sales/credit-notes/{id}/void/` | Write role |
| 83 | GET | `/api/v1/sales/credit-notes/{id}/pdf/` | Any role |
| 84 | GET | `/api/v1/purchases/bills/` | Any role |
| 85 | POST | `/api/v1/purchases/bills/` | Write role |
| 86 | GET | `/api/v1/purchases/bills/{id}/` | Any role |
| 87 | PUT/PATCH | `/api/v1/purchases/bills/{id}/` | Write role (drafts only) |
| 88 | DELETE | `/api/v1/purchases/bills/{id}/` | Write role (drafts only) |
| 89 | POST | `/api/v1/purchases/bills/{id}/post/` | Write role |
| 90 | POST | `/api/v1/purchases/bills/{id}/void/` | Write role |
| 91 | GET | `/api/v1/purchases/bills/{id}/pdf/` | Any role |
| 92 | POST | `/api/v1/purchases/bills/{id}/debit-note/` | Write role |
| 93 | GET | `/api/v1/purchases/debit-notes/` | Any role |
| 94 | POST | `/api/v1/purchases/debit-notes/` | Write role |
| 95 | GET | `/api/v1/purchases/debit-notes/{id}/` | Any role |
| 96 | PUT/PATCH | `/api/v1/purchases/debit-notes/{id}/` | Write role (drafts only) |
| 97 | DELETE | `/api/v1/purchases/debit-notes/{id}/` | Write role (drafts only) |
| 98 | POST | `/api/v1/purchases/debit-notes/{id}/post/` | Write role |
| 99 | POST | `/api/v1/purchases/debit-notes/{id}/void/` | Write role |
| 100 | GET | `/api/v1/purchases/debit-notes/{id}/pdf/` | Any role |
| 101 | GET | `/api/v1/payments/` | Any role |
| 102 | POST | `/api/v1/payments/` | Write role |
| 103 | GET | `/api/v1/payments/{id}/` | Any role |
| 104 | PUT/PATCH | `/api/v1/payments/{id}/` | Write role (drafts only) |
| 105 | DELETE | `/api/v1/payments/{id}/` | Write role (drafts only) |
| 106 | POST | `/api/v1/payments/{id}/post/` | Write role |
| 107 | POST | `/api/v1/payments/{id}/void/` | Write role |
| 108 | GET | `/api/v1/payments/{id}/allocations/` | Any role |
| 109 | POST | `/api/v1/payments/{id}/allocations/` | Write role |
| 110 | DELETE | `/api/v1/payments/{id}/allocations/{allocation_id}/` | Write role |
| 111 | GET | `/api/v1/payments/{id}/pdf/` | Any role |

Rows 1–36 are Part 1 ("Ledger Core"); rows 37–111 are Part 2 (documents, masters,
payments, aging and GST returns).

**Known gap to be aware of (do not demo):** `OrganizationViewSet` implements `list`,
`create` and `retrieve`. Its inherited `update`/`destroy` have no `queryset` configured,
so they will error. This is also the source of one of the OpenAPI schema warnings.
Everything else in the table above is exercised by the passing suite.

### The canonical walkthrough

Everything below is easier to follow if you set up this state once, then replay the
scenarios against it. **All scenarios in this document use this setup:**

```
Organisation : Acme Traders   (owner@acme.test / Str0ng-Passw0rd!)
Financial Year: FY 2025-26    1 Apr 2025 ─ 31 Mar 2026
Chart of accounts: the 41 seeded defaults
Transaction 1 : 15 Apr 2025 cash sale of ₹1,000      → JV-0001
Transaction 2 : 10 May 2025 rent payment of ₹200     → JV-0002
```

The Part 2 sections (§30–§34) add a few actors on top of the above — the same ones the
Phase 2 fixtures in `tests/conftest.py` build:

```
GST slabs  : the five seeded slabs (0 / 5 / 12 / 18 / 28 %)
Customer   : Sunrise Retail   (GSTIN 27AAPFU0939F1ZV, state 27 — same as the seller)
Supplier   : Deccan Wholesale (GSTIN 29AACCT1234M1Z5, state 29 — Karnataka)
Invoice    : 15 Apr 2025, 10 × ₹100 @ 18%   → SI-0001   (₹1,180, CGST + SGST)
Bill       : 15 Apr 2025, 10 × ₹100 @ 18%   → PI-0001   (₹1,180, IGST)
Receipt    : 15 Apr 2025, ₹500 against SI-0001 → RV-0001
```

These are exactly the fixtures in `tests/conftest.py` and the report tests, so every
number you see below is asserted by an automated test.

---

## 23. Auth & token endpoints

### 23.1 Register — `POST /api/v1/auth/register/`

**What it does:** creates a user, an organisation, and a Super Admin membership in one
atomic transaction, then returns tokens. This is the bootstrap path — the only
unauthenticated write in the system.

**No auth headers required.**

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `email` | string | ✅ | Must be unique; stored lower-cased |
| `password` | string | ✅ | Minimum 8 characters, plus Django's validators |
| `full_name` | string | ✅ | — |
| `organization_name` | string | ✅ | — |
| `organization_type` | enum | — | `STANDALONE` (default) or `CA_FIRM` |
| `state_code` | string(2) | — | GST state code, drives intra/inter-state tax later |
| `gstin` | string(15) | — | Validated against the official format |

**Example request**

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "owner@acme.test",
    "password": "Str0ng-Passw0rd!",
    "full_name": "Ada Owner",
    "organization_name": "Acme Traders",
    "organization_type": "STANDALONE",
    "state_code": "29",
    "gstin": "29ABCDE1234F1Z5"
  }'
```

**Expected response — `201 Created`**

```json
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9....",
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9....",
  "user": {
    "id": "0f8a...-uuid",
    "email": "owner@acme.test",
    "full_name": "Ada Owner",
    "phone": "",
    "is_active": true,
    "default_organization": "3c1d...-uuid",
    "last_login": null,
    "created_at": "2025-04-01T09:00:00Z"
  },
  "organizations": [
    {
      "id": "3c1d...-uuid",
      "organization": "3c1d...-uuid",
      "organization_name": "Acme Traders",
      "organization_type": "STANDALONE",
      "base_currency": "INR",
      "state_code": "29",
      "role": "SUPER_ADMIN",
      "is_active": true,
      "joined_at": "2025-04-01T09:00:00Z"
    }
  ]
}
```

**Test scenario — proves the bootstrap works and is atomic**

```
GIVEN  an empty database
WHEN   I POST to /api/v1/auth/register/ with a new email and an organization name
THEN   I receive 201
       the response contains a working access token
       the response shows exactly one organization, with role SUPER_ADMIN
```

This is what the `owner` + `organization` fixtures do (`tests/conftest.py`), and it is
the reason the test suite never needs `createsuperuser`.

**What it proves to the client:** one signup call gives a working, isolated workspace
with the right role — no manual database setup.

---

### 23.2 Login — `POST /api/v1/auth/token/`

**What it does:** exchanges email and password for a token pair, records the caller's IP,
and writes a `LOGIN` audit row.

**Request body**

```json
{ "email": "owner@acme.test", "password": "Str0ng-Passw0rd!" }
```

**Expected response — `200 OK`:** the same shape as register minus the `organizations`
list semantics difference — `access`, `refresh`, `user`, `organizations`.

**Failure case:** wrong password → `401` with `"code": "invalid_credentials"`. An
inactive user is refused the same way, so the response does not reveal whether the
account exists.

**Test scenario — proves credentials are checked and failures are clean**

```
GIVEN  a registered user with a known password
WHEN   I POST the correct email and password
THEN   200, with a usable access token

WHEN   I POST the same email with a wrong password
THEN   401, error.code == "invalid_credentials"
```

---

### 23.3 Refresh — `POST /api/v1/auth/token/refresh/`

**What it does:** exchanges a refresh token for a new access token, **rotating** the
refresh token and **blacklisting** the old one.

**Request body**

```json
{ "refresh": "<the refresh token>" }
```

**Expected response — `200 OK`**

```json
{ "access": "<new access token>", "refresh": "<new refresh token>" }
```

**Test scenario — proves rotation and revocation**

```
GIVEN  a logged-in user with a valid refresh token
WHEN   I exchange it at /auth/token/refresh/
THEN   200, with a NEW access token and a NEW refresh token
WHEN   I try to reuse the ORIGINAL refresh token
THEN   401 — it was blacklisted on rotation
```

---

### 23.4 Logout — `POST /api/v1/auth/logout/`

**What it does:** blacklists a refresh token so it can never be exchanged again, and
writes a `LOGOUT` audit row.

**Headers:** `Authorization: Bearer <access>`

**Request body:** `{ "refresh": "<the refresh token>" }`

**Expected response — `204 No Content`**

**Test scenario — proves logout is permanent**

```
GIVEN  a logged-in user
WHEN   I POST to /auth/logout/ with my refresh token
THEN   204
WHEN   I try to use that refresh token at /auth/token/refresh/
THEN   401 — it is blacklisted
```

---

### 23.5 Who am I — `GET /api/v1/auth/me/`

**What it does:** returns the current user, every organisation they can switch into, and
which one is currently active. This is the endpoint a front end calls on page load to
build the workspace picker.

**Headers:** `Authorization: Bearer <access>`, optionally `X-Organization-Id`

**Expected response — `200 OK`**

```json
{
  "user": { "id": "...", "email": "owner@acme.test", "full_name": "Ada Owner", "...": "..." },
  "organizations": [
    { "id": "...", "organization": "...", "organization_name": "Acme Traders",
      "role": "SUPER_ADMIN", "is_active": true, "...": "..." }
  ],
  "active_organization": "3c1d...-uuid"
}
```

**Test scenario — proves the workspace picker is correct**

```
GIVEN  a user who is a member of Acme Traders
WHEN   I GET /auth/me/ with the X-Organization-Id header set to Acme
THEN   200
       organizations contains exactly one entry, "Acme Traders"
       active_organization equals Acme's id
```

---

### 23.6 Switch organisation — `POST /api/v1/auth/switch-organization/`

**What it does:** sets the caller's *default* organisation (used when no header is sent)
and writes a `SWITCH_ORGANIZATION` audit row. Useful for a CA who works across clients.

**Request body:** `{ "organization": "<uuid>" }`

**Expected response — `200 OK`**

```json
{ "active_organization": "<uuid>", "role": "SUPER_ADMIN" }
```

**Failure case:** switching to an organisation you are not a member of → `403`
`tenant_isolation_violation`.

**Test scenario — proves cross-tenant switching is guarded**

```
GIVEN  user A is a member of Acme but NOT of Globex
WHEN   A posts { "organization": <Globex id> } to /auth/switch-organization/
THEN   403, error.code == "tenant_isolation_violation"
```

---

### 23.7 Change password — `POST /api/v1/auth/change-password/`

**What it does:** replaces the **caller's own** password. It is the counterpart to an
admin issuing a temporary password when they add a member (§24.2): the member signs in
with the temporary one, then rotates it to a password only they know. Writes an `UPDATE`
audit row against the user.

**Headers:** `Authorization: Bearer <access>`

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `current_password` | string | ✅ | must match the password currently in use |
| `new_password` | string | ✅ | at least 8 characters; must pass Django's password validators |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/change-password/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "Content-Type: application/json" \
  -d '{"current_password": "Temp-Passw0rd!", "new_password": "Ch0sen-Passw0rd!"}'
```

**Expected response — `204 No Content`**

**Failure cases**

| Situation | Result |
|---|---|
| `current_password` does not match | `400` — field error on `current_password` |
| `new_password` is shorter than 8 characters | `400` — field error on `new_password` |
| `new_password` fails a validator (e.g. `"password"`) | `400` — the validator's messages are returned |
| No `Authorization` header | `401` |

**Test scenario — proves a temporary password can be rotated**

```
GIVEN  the owner added newcomer@acme.test with the temporary password Temp-Passw0rd!
WHEN   the member signs in, then POSTs /auth/change-password/ with
       { "current_password": "Temp-Passw0rd!", "new_password": "Ch0sen-Passw0rd!" }
THEN   204
WHEN   they sign in again with the OLD password
THEN   401
WHEN   they sign in with the NEW password
THEN   200
```

*(Asserted by `tests/test_membership.py`.)*

---

## 24. Membership endpoints

Members are the people who can log in to an organisation. All mutations require an
**Org Admin** role (`SUPER_ADMIN` or `CA_ACCOUNTANT`); reads are allowed for every role.

### 24.1 List members — `GET /api/v1/members/`

**Query parameters:** `role`, `is_active`, `page`, `page_size`

**Expected response — `200 OK`** (paginated envelope)

```json
{
  "count": 2,
  "num_pages": 1,
  "page": 1,
  "page_size": 50,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "...",
      "organization": "...",
      "organization_name": "Acme Traders",
      "organization_type": "STANDALONE",
      "base_currency": "INR",
      "state_code": "29",
      "role": "SUPER_ADMIN",
      "is_active": true,
      "joined_at": "2025-04-01T09:00:00Z"
    }
  ]
}
```

**Test scenario — proves list scoping and isolation**

```
GIVEN  Acme has one member (the owner)
WHEN   the owner GETs /api/v1/members/
THEN   200, count == 1
```

### 24.2 Add a member — `POST /api/v1/members/`

**What it does:** adds a user to the organisation and, for a brand-new email, creates
their account. A `CREATE` audit row is written.

**How the password is decided**

The API sends **no invitation email**, so whoever adds a member has to hand over the
password themselves. Exactly one of three things happens:

| Case | What the API does |
|---|---|
| Email has **no account** and you send `password` | the account is created with **your** password |
| Email has **no account** and you omit `password` | the account is created with a **random, unknowable** password — the member cannot sign in until an admin resets it, so always send `password` |
| Email **already has an account** | the account is left untouched (its existing password still works); only the membership is created or its role updated |

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `email` | string | ✅ | |
| `role` | enum | ✅ | one of `SUPER_ADMIN`, `CA_ACCOUNTANT`, `BUSINESS_OWNER`, `AUDITOR`, `VIEWER` |
| `full_name` | string | — | used only when the account is created |
| `password` | string | — | temporary password for a **new** account; at least 8 chars, must pass Django's validators; ignored when the email already has an account |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/members/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"email": "auditor@acme.test", "role": "AUDITOR", "full_name": "Al Audit",
       "password": "Temp-Passw0rd!"}'
```

**Expected response — `201 Created`:** a single `MembershipSerializer` object, as in the
list above.

**Failure cases**

| Situation | Result |
|---|---|
| `password` shorter than 8 characters or failing a validator | `400` |
| caller is not an Org Admin | `403` |
| `role` is not a valid role | `400` |

**Test scenario — proves a new member can sign in, and that an auditor is read-only (used in §28)**

```
GIVEN  the owner adds newcomer@acme.test as VIEWER with password "Temp-Passw0rd!"
WHEN   the newcomer signs in at /auth/token/ with that password
THEN   200, and organizations lists the company with role VIEWER
GIVEN  the owner adds auditor@acme.test with role AUDITOR
WHEN   the auditor tries to POST a journal entry
THEN   403 — AUDITOR is not in WRITE_ROLES
WHEN   the auditor GETs the journal-entry list
THEN   200 — read access is granted to every role
```

*(Asserted by `tests/test_membership.py`.)*

### 24.3 Change a member's role — `PUT/PATCH /api/v1/members/{id}/`

**Request body:** `{ "role": "CA_ACCOUNTANT" }` — `role` is **required**; a request
without it returns `400` with `"code": "role_required"`. An invalid role returns `400`
with the list of valid roles in `details`. An `UPDATE` audit row captures the before and
after.

### 24.4 Remove a member — `DELETE /api/v1/members/{id}/`

**What it does:** **deactivates** the membership (`is_active = false`) rather than
deleting the row. The audit trail still refers to them, so the row must survive. Returns
`204 No Content` and writes a `DELETE` audit row with the before state.

**Test scenario — proves removal is a deactivation, not a deletion**

```
GIVEN  a member exists
WHEN   an admin DELETEs their membership
THEN   204
       the membership row still exists with is_active == false
       the removed user can no longer act in that organization
```

---

## 25. Organisation endpoints

### 25.1 List organisations — `GET /api/v1/organizations/`

**What it does:** returns **every organisation the caller can access** — this is the
workspace picker. Note it deliberately spans organisations (it is not tenant-scoped),
because the whole point is to choose one. For a CA, this includes their firm plus all
the firm's clients.

**Expected response — `200 OK`**

```json
[
  {
    "id": "3c1d...-uuid",
    "name": "Acme Traders",
    "legal_name": "",
    "slug": "acme-traders",
    "organization_type": "STANDALONE",
    "parent": null,
    "base_currency": "INR",
    "country_code": "IN",
    "state_code": "29",
    "gstin": "29ABCDE1234F1Z5",
    "pan": "",
    "timezone": "Asia/Kolkata",
    "is_active": true,
    "created_at": "2025-04-01T09:00:00Z",
    "updated_at": "2025-04-01T09:00:00Z"
  }
]
```

**Test scenario — proves the picker spans exactly the right organisations**

```
GIVEN  the owner is a member of Acme only
WHEN   they GET /api/v1/organizations/
THEN   200, and the list contains exactly one organisation: "Acme Traders"
```

### 25.2 Create an organisation — `POST /api/v1/organizations/`

**What it does:** creates an organisation owned by the caller. Used when a CA firm wants
to add a new client workspace, or a business wants a second entity.

**Request body**

| Field | Type | Required | Default |
|---|---|---|---|
| `name` | string | ✅ | — |
| `legal_name` | string | — | `""` |
| `organization_type` | enum | — | `STANDALONE` |
| `parent` | uuid | — | `null` (required for a `CLIENT`) |
| `base_currency` | string(3) | — | `INR` |
| `country_code` | string(2) | — | `IN` |
| `state_code` | string(2) | — | `""` |
| `gstin` | string(15) | — | — |
| `pan` | string(10) | — | `""` |
| `timezone` | string | — | `Asia/Kolkata` |

**Expected response — `201 Created`:** a single organisation object, as above.

**Note:** creating an organisation also creates its `OrganizationSettings` row and, via
the provisioning hook, grants the creator a `SUPER_ADMIN` membership — in one atomic
transaction.

**Test scenario — proves a new tenant is fully provisioned**

```
GIVEN  a CA firm workspace
WHEN   I POST /api/v1/organizations/ with name "Globex Corp"
THEN   201, and the response has a unique slug
       and the creator is now a SUPER_ADMIN member of it
```

### 25.3 Retrieve an organisation — `GET /api/v1/organizations/{id}/`

**What it does:** returns one organisation, but **only if the caller is a member**. Any
other id returns `404` (not `403` — the system does not confirm the existence of
organisations you cannot see).

> **Known gap:** `update` and `destroy` are not implemented for organisations (no
> `queryset` is configured for the default `ModelViewSet` implementations). Use the list,
> create and retrieve endpoints.

---

## 26. Financial year & period endpoints

### 26.1 Create a financial year — `POST /api/v1/financial-years/`

**What it does:** creates the accounting year and, by default, **generates its monthly
periods**. This is step 2 of setup, and it is a **hard prerequisite for posting** — you
cannot post anything until a period covers the date.

**Permission:** Org Admin. **Headers:** `Authorization`, `X-Organization-Id`.

**Request body**

| Field | Type | Required | Default |
|---|---|---|---|
| `name` | string(32) | ✅ | — |
| `start_date` | date | ✅ | — |
| `end_date` | date | ✅ | — |
| `generate_periods` | bool | — | `true` |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/financial-years/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"name": "FY 2025-26", "start_date": "2025-04-01", "end_date": "2026-03-31"}'
```

**Expected response — `201 Created`**

```json
{
  "id": "...",
  "name": "FY 2025-26",
  "start_date": "2025-04-01",
  "end_date": "2026-03-31",
  "is_closed": false,
  "closed_at": null,
  "created_at": "2025-04-01T09:05:00Z"
}
```

**Side effect:** 12 periods are created — `Apr 2025` … `Mar 2026`, each `OPEN`.

**Failure case:** `end_date` not after `start_date` → `400`.

**Test scenario — proves the year and its periods appear**

```
GIVEN  an organization with no financial year
WHEN   I POST a financial year 2025-04-01 → 2026-03-31
THEN   201
WHEN   I GET /api/v1/accounting-periods/
THEN   200, and there are 12 periods
       the first is "Apr 2025" (1 Apr – 30 Apr), status OPEN
       the last  is "Mar 2026" (1 Mar – 31 Mar), status OPEN
```

### 26.2 List financial years — `GET /api/v1/financial-years/`

**Permission:** Org Admin. Returns the paginated envelope of financial-year objects for
the active organisation.

### 26.3 List periods — `GET /api/v1/accounting-periods/`

**Permission:** any role. **Query parameters:** `financial_year`, `status`, `page`,
`page_size`.

**Expected response — `200 OK`**

```json
{
  "count": 12,
  "results": [
    {
      "id": "...",
      "financial_year": "...",
      "financial_year_name": "FY 2025-26",
      "name": "Apr 2025",
      "period_start": "2025-04-01",
      "period_end": "2025-04-30",
      "status": "OPEN",
      "is_open_for_posting": true,
      "locked_at": null,
      "locked_by": null
    }
  ]
}
```

**Test scenario — proves filtering works**

```
GIVEN  FY 2025-26 with 12 OPEN periods
WHEN   I GET /api/v1/accounting-periods/?status=OPEN
THEN   200, count == 12
WHEN   I GET /api/v1/accounting-periods/?status=LOCKED
THEN   200, count == 0
```

### 26.4 Lock / unlock / close a period — `POST /api/v1/accounting-periods/{id}/status/`

**What it does:** changes a period's status. This is the month-end freeze. Locking writes
a `LOCK_PERIOD` audit row; unlocking writes `UNLOCK_PERIOD`. Both record the before and
after status and who did it.

> **This is the single most satisfying endpoint to demo.** After locking April, every
> attempt to post into April is refused — new entries, posting old drafts, and reversals
> alike.

**Permission:** Org Admin. **Request body:** `{ "status": "LOCKED" }`

Valid values: `OPEN`, `SOFT_LOCKED`, `LOCKED`, `CLOSED`.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/accounting-periods/$APR_ID/status/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"status": "LOCKED"}'
```

**Expected response — `200 OK`**

```json
{
  "id": "...",
  "name": "Apr 2025",
  "status": "LOCKED",
  "is_open_for_posting": false,
  "locked_at": "2025-05-31T18:00:00Z",
  "locked_by": "..."
}
```

**Test scenario — proves a locked period is a hard wall**

```
GIVEN  a posted entry in April 2025, and the April period is OPEN
WHEN   I set the April period status to LOCKED
THEN   200, is_open_for_posting == false

WHEN   I try to POST a new journal entry dated 2025-04-15
THEN   409, error.code == "period_locked"

WHEN   I try to POST /reverse/ on the existing April entry
THEN   409, error.code == "period_locked"

WHEN   I set the period back to OPEN
THEN   200, and posting works again
```

Both the lock-blocking-post and the lock-blocking-reversal cases are asserted in
`tests/test_ledger_engine.py`.

**Also worth showing — a period must exist at all:**

```
GIVEN  FY 2025-26 exists but there is no year covering 2027
WHEN   I try to POST a journal entry dated 2027-06-01 with post=true
THEN   400, error.code == "invalid_journal_entry"
       message mentions "No accounting period"

WHEN   I create the same entry with post=false (a draft)
THEN   201 — a draft is allowed outside any period
```

---

## 27. Chart of accounts endpoints

### 27.1 List accounts — `GET /api/v1/ledger/accounts/`

**Permission:** any role. **Query parameters:** `account_type`, `is_group`, `is_active`,
`search`, plus pagination.

| Parameter | Example | Effect |
|---|---|---|
| `account_type` | `ASSET` | Only accounts of that type |
| `is_group` | `true` | Only headings, or only leaves with `false` |
| `is_active` | `false` | Only deactivated accounts |
| `search` | `cash` | Substring match on code **or** name |

```bash
curl "http://127.0.0.1:8000/api/v1/ledger/accounts/?account_type=EXPENSE&search=rent" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "count": 1,
  "results": [
    {
      "id": "...",
      "code": "5030",
      "name": "Rent",
      "account_type": "EXPENSE",
      "parent": "...",
      "parent_code": "5000",
      "is_group": false,
      "is_active": true,
      "system_key": "",
      "description": "",
      "currency": "",
      "normal_balance": "DEBIT",
      "created_at": "...",
      "updated_at": "..."
    }
  ]
}
```

Note `normal_balance` — a computed, read-only field telling you which side this account
grows on (see §3). For `Rent` it is `DEBIT`. Handy for building a UI.

**Test scenario — proves the chart exists and filters work**

```
GIVEN  the 41-account default chart is seeded
WHEN   I GET /api/v1/ledger/accounts/
THEN   200, count == 41
WHEN   I GET /api/v1/ledger/accounts/?account_type=LIABILITY
THEN   200, every result has account_type == "LIABILITY"
WHEN   I GET /api/v1/ledger/accounts/?is_group=false
THEN   every result is a postable leaf
```

### 27.2 Seed the default chart — `POST /api/v1/ledger/accounts/seed-defaults/`

**What it does:** creates the 41 default accounts. **Idempotent** — any code that already
exists is skipped, so calling it twice creates nothing the second time. Returns the count
created and the accounts created.

**Permission:** write role. **Request body:** none.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ledger/accounts/seed-defaults/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" -d '{}'
```

**Expected response — `200 OK`**

```json
{
  "created": 41,
  "accounts": [ { "code": "1000", "name": "Current Assets", "...": "..." }, "..." ]
}
```

**Test scenario — proves idempotency (a real, tested scenario)**

```
GIVEN  an organization with no accounts
WHEN   I POST /api/v1/ledger/accounts/seed-defaults/
THEN   200, created > 0
WHEN   I POST it AGAIN
THEN   200, created == 0     ← nothing was duplicated
```

This exact test is `test_seeding_defaults_over_http_is_idempotent` in
`tests/test_api_ledger.py`.

### 27.3 Create a single account — `POST /api/v1/ledger/accounts/`

**Permission:** write role.

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `code` | string(20) | ✅ | Unique within the organisation |
| `name` | string | ✅ | — |
| `account_type` | enum | ✅ | One of the five |
| `parent` | uuid | — | Must exist and have the **same type** |
| `is_group` | bool | — | `false` = postable leaf |
| `system_key` | string | — | Stable machine handle |
| `description` | string | — | — |
| `currency` | string(3) | — | Blank = organisation base currency |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ledger/accounts/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"code": "5120", "name": "Software Subscriptions", "account_type": "EXPENSE",
       "parent": "<uuid of 5000>", "is_group": false}'
```

**Expected response — `201 Created`:** a single account object.

**Failure cases**

| Situation | Result |
|---|---|
| Code already used in this organisation | `400 invalid_journal_entry` — "already exists" |
| Parent from another organisation | `403 tenant_isolation_violation` |
| Parent of a different account type | `400` — "must have the same type as its parent" |
| No code supplied | `400` — "An account code is required" |
| Unknown type | `400` — with `details.valid_types` |

**Test scenario — proves uniqueness and tenant isolation**

```
GIVEN  the default chart is seeded (so 1010 exists)
WHEN   I POST another account with code "1010"
THEN   400, error.code == "invalid_journal_entry", message mentions "already exists"

GIVEN  Globex has a parent account
WHEN   I (a member of Acme only) try to create an Acme account whose parent is that Globex account
THEN   403, error.code == "tenant_isolation_violation"
```

Both are asserted in `tests/test_tenant_isolation.py`.

### 27.4 Update an account — `PUT/PATCH /api/v1/ledger/accounts/{id}/`

**What it does:** updates the *mutable* attributes only. **`code` and `account_type` are
immutable** — reports and integrated systems key off them, so changing them silently
would break history.

**Mutable fields:** `name`, `description`, `is_active`, `is_group`, `system_key`,
`parent`.

A subtlety worth knowing: `parent` uses an "unset" sentinel. If you **omit** `parent`,
the existing parent is left alone. If you send `"parent": null`, the parent is
**explicitly cleared**. Those are different requests.

**Failure cases:** a parent that is the account itself → `400`; a parent that would
create a **cycle** in the tree → `400` ("That parent would create a cycle").

**Test scenario — proves parent semantics and cycle prevention**

```
GIVEN  account 1010 currently has parent 1000
WHEN   I PATCH with only {"name": "Petty Cash"}
THEN   200, name changed AND parent still 1000   ← omitting parent leaves it alone

WHEN   I PATCH with {"parent": null}
THEN   200, parent is now null

GIVEN  accounts 1000 (heading) and 1020 (its child)
WHEN   I PATCH 1000 with {"parent": <1020's id>}
THEN   400, message mentions "cycle"
```

All three are asserted in `tests/test_tenant_isolation.py`.

### 27.5 Deactivate an account — `DELETE /api/v1/ledger/accounts/{id}/`

**What it does:** a **soft delete**. The account is marked inactive and hidden from
normal queries, but the row survives — because posted history must keep resolving the
account it was booked against. Returns `204 No Content`.

Consequence: **you can no longer post to a deactivated account.**

**Test scenario — proves soft delete preserves history**

```
GIVEN  a posted entry that used account 1010
WHEN   an admin DELETEs account 1010
THEN   204
WHEN   I try to post a NEW entry using 1010
THEN   400, message mentions "inactive"
WHEN   I GET the original posted entry
THEN   200 — it still resolves 1010 correctly
```

---

## 28. Journal entry endpoints

This is the heart of the system. Read §2 and §10 again before demoing these.

**Note what is missing from this section: there is no update and no delete.** That is not
an oversight — it is the design. A posted entry is corrected by **reversing** it.

### 28.1 Create a journal entry — `POST /api/v1/ledger/journal-entries/`

**Permission:** write role. **Headers:** `Authorization`, `X-Organization-Id`, and
**strongly recommended** `Idempotency-Key`.

**Request body**

| Field | Type | Required | Default | Notes |
|---|---|---|---|---|
| `entry_date` | date | ✅ | — | Must fall inside an open period if posting |
| `voucher_type` | enum | — | `JOURNAL` | `JOURNAL`/`PAYMENT`/`RECEIPT`/`SALES`/`PURCHASE`/`CONTRA`/`OPENING` |
| `narration` | string | — | `""` | Free text |
| `reference` | string(64) | — | `""` | Your own reference |
| `post` | bool | — | `true` | Post immediately, or save as a draft |
| `posting_date` | date | — | entry date | When it becomes effective |
| `lines` | array | ✅ | — | **At least two** |

Each line: `{ "account": <uuid>, "debit": "0.0000", "credit": "0.0000",
"description": "" }` — supply a debit **or** a credit, never both, never neither.

**Example — Acme's cash sale (this creates `JV-0001`)**

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ledger/journal-entries/ \
  -H "Authorization: Bearer $ACCESS" \
  -H "X-Organization-Id: $ORG" \
  -H "Idempotency-Key: sale-2025-04-15-001" \
  -H "Content-Type: application/json" \
  -d '{
    "entry_date": "2025-04-15",
    "voucher_type": "JOURNAL",
    "narration": "Cash sale",
    "lines": [
      { "account": "<uuid of 1010 Cash in Hand>", "debit": "1000.0000" },
      { "account": "<uuid of 4010 Sales - Goods>", "credit": "1000.0000" }
    ]
  }'
```

**Expected response — `201 Created`**

```json
{
  "id": "8a2b...-uuid",
  "entry_number": "JV-0001",
  "entry_date": "2025-04-15",
  "posting_date": "2025-04-15",
  "voucher_type": "JOURNAL",
  "status": "POSTED",
  "narration": "Cash sale",
  "reference": "",
  "currency": "INR",
  "total_debit": "1000.0000",
  "total_credit": "1000.0000",
  "posted_at": "2025-04-15T10:00:00Z",
  "posted_by": "...",
  "created_by": "...",
  "reversal_of": null,
  "reversal_of_number": null,
  "is_reversed": false,
  "lines": [
    { "line_no": 1, "account": "...", "account_code": "1010", "account_name": "Cash in Hand",
      "debit": "1000.0000", "credit": "0.0000", "description": "" },
    { "line_no": 2, "account": "...", "account_code": "4010", "account_name": "Sales - Goods",
      "debit": "0.0000", "credit": "1000.0000", "description": "" }
  ],
  "created_at": "...",
  "updated_at": "..."
}
```

**Sample scenario A — the happy path (a real, tested scenario)**

```
GIVEN  Acme has a seeded chart and FY 2025-26
WHEN   I POST a balanced entry: Dr 1010 1000.0000 / Cr 4010 1000.0000
THEN   201
       status == "POSTED"
       entry_number == "JV-0001"       ← first journal voucher for this org
       total_debit == "1000.0000"
       lines has exactly 2 entries
       is_reversed == false
```

**Sample scenario B — unbalanced is refused**

```
GIVEN  the same accounts
WHEN   I POST Dr 1010 1000.0000 / Cr 4010 900.0000
THEN   400
       error.code == "unbalanced_journal_entry"
       error.details.difference == "100.0000"
```

**Sample scenario C — one line is not an entry**

```
WHEN   I POST a single line: Dr 1010 10.0000
THEN   400    ← "A journal entry needs at least two lines"
```

The engine also refuses, with a clean `400`:

| Rule | Message |
|---|---|
| Posting to a group heading | "Account 4000 is a group heading and cannot be posted to." |
| Posting to an inactive account | "Account 1010 is inactive." |
| A line with both debit and credit | "A line cannot carry both a debit and a credit." |
| A line with neither | "A line must carry a debit or a credit." |
| A negative amount | "Debit and credit amounts cannot be negative." |
| An account from another organisation | `403 tenant_isolation_violation` |

**Sample scenario D — idempotency prevents double-posting (tested)**

```
GIVEN  a payload and the header Idempotency-Key: sale-2025-04-15-001
WHEN   I POST it once
THEN   201, entry_number "JV-0001"
WHEN   I POST the EXACT same payload with the SAME key
THEN   201 — the ORIGINAL response is replayed
       entry_number is still "JV-0001"     ← not JV-0002
       and the database contains exactly ONE journal entry
```

**Sample scenario E — same key, different payload is a conflict (tested)**

```
WHEN   I POST with key "sale-conflict-001" and amount 1000.0000  → 201
WHEN   I POST with the SAME key but amount 250.0000
THEN   409, error.code == "idempotency_conflict"
```

Showing D and E together to a client is very persuasive — it demonstrates duplicate
protection *and* that the protection cannot be abused to launder a different request.

### 28.2 List journal entries — `GET /api/v1/ledger/journal-entries/`

**Permission:** any role. **Query parameters:**

| Parameter | Example | Effect |
|---|---|---|
| `status` | `POSTED` | Only that status |
| `voucher_type` | `SALES` | Only that voucher type |
| `date_from` | `2025-04-01` | Entry date on or after |
| `date_to` | `2025-04-30` | Entry date on or before |
| `account_id` | `<uuid>` | Only entries touching that account |
| `search` | `cash` | Substring on entry number, narration, or reference |

```bash
curl "http://127.0.0.1:8000/api/v1/ledger/journal-entries/?status=POSTED&search=cash" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`** (paginated envelope of entry objects, each with its
`lines`).

**Test scenario — proves role read access and tenant isolation**

```
GIVEN  the owner has posted one entry
WHEN   an AUDITOR GETs /api/v1/ledger/journal-entries/
THEN   200, count == 1              ← read-only roles can still read

WHEN   I GET with X-Organization-Id set to Globex (which I am not a member of)
THEN   403, error.code == "tenant_isolation_violation"

WHEN   I GET with no Authorization header at all
THEN   401
```

All three are asserted in `tests/test_api_ledger.py`.

### 28.3 Retrieve one entry — `GET /api/v1/ledger/journal-entries/{id}/`

Returns a single entry with all its lines. This is what an auditor drills into from the
general ledger.

### 28.4 Post a draft — `POST /api/v1/ledger/journal-entries/{id}/post/`

**What it does:** promotes a `DRAFT` entry to `POSTED` — the point of no return.
**Request body:** none.

Under the hood it:

1. re-reads the entry **under `SELECT ... FOR UPDATE`** (so two concurrent postings
   cannot both succeed),
2. refuses if it is already posted (`409 invalid_entry_state`),
3. re-checks the covering period is open,
4. **re-verifies the balance against the persisted lines** — not the caller's payload,
5. flips the status and writes a `POST` audit row.

**Expected response — `200 OK`:** the entry, now with `status: "POSTED"`.

**Test scenario — proves drafts are real and posting is one-way**

```
GIVEN  a draft entry (created with post=false)
WHEN   I POST /api/v1/ledger/journal-entries/{id}/post/
THEN   200, status == "POSTED"
WHEN   I POST the same /post/ again
THEN   409, error.code == "invalid_entry_state"   ← "already posted"
```

### 28.5 Reverse a posted entry — `POST /api/v1/ledger/journal-entries/{id}/reverse/`

**What it does:** posts a **mirror image** of the original and links the two. The original
is never modified. This is how a correction is made — see §10.

**Request body (all optional):**

| Field | Type | Default |
|---|---|---|
| `reversal_date` | date | the original's entry date |
| `narration` | string | "Reversal of JV-0001" |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ledger/journal-entries/$ENTRY_ID/reverse/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" -d '{}'
```

**Expected response — `201 Created`:** the *reversal* entry, which carries
`reversal_of` set to the original id.

**Test scenario — proves the mirror-image property (tested over HTTP)**

```
GIVEN  JV-0001: Dr 1010 1000.0000 / Cr 4010 1000.0000 (POSTED)
WHEN   I POST /reverse/ on it
THEN   201
       body["reversal_of"] == the ORIGINAL's id
       the reversal's total_debit == the original's total_credit
       the reversal's total_credit == the original's total_debit
```

The service-level test goes further and shows the ledger genuinely cancels out:

```
       reversal lines:  Dr 1010 0.0000 / Cr 1010 1000.0000
                        Dr 4010 1000.0000 / Cr 4010 0.0000
       and the ORIGINAL is unchanged: still POSTED, narration still "Cash sale",
       still exactly 2 lines
```

**Failure cases:**

| Situation | Result |
|---|---|
| Reversing a draft | `409 invalid_entry_state` — "Only a posted entry can be reversed." |
| Reversing a reversal | `409` — "A reversal entry cannot itself be reversed." |
| Reversing twice | `409` — "This entry has already been reversed." |
| Reversing into a locked period | `409 period_locked` |

### 28.6 There is no update endpoint — and that is the point

**Test scenario — proves immutability over HTTP**

```
GIVEN  a posted entry
WHEN   I PUT /api/v1/ledger/journal-entries/{id}/ with a new narration
THEN   405 Method Not Allowed
```

And at the service/database level, three further tests prove the rule holds even when the
API is bypassed:

```
WHEN   I set an already-posted entry's narration in Python and save it
THEN   PermissionError: "A posted journal entry is immutable. Reverse it instead."

WHEN   I try to DELETE a posted entry
THEN   PermissionError: "A posted journal entry cannot be deleted. Reverse it."

WHEN   I try to UPDATE a posted entry with a raw SQL UPDATE (bypassing the ORM entirely)
THEN   an IntegrityError — the database trigger refuses
```

That last one is the killer fact for a client: **not even a database administrator with
`psql` can alter a posted entry.**

---

## 29. Report endpoints

Every report is **read-only**, **JSON only**, requires **any role**, and reads **only
posted documents** — a draft invoice is invisible to every one of them, exactly as a
draft journal entry is. There is no `?export=` parameter: exports were out of scope for
this build, so a report is always the JSON below.

The four ledger reports (§29.1–§29.4) can also be produced by hand-posting journal
entries; the six book-keeping and GST reports (§29.7–§29.15) read the business documents
invented in Part 2 and will be empty until you raise some.

> Every number in §29.1–§29.6 comes from the two-transaction canonical setup (§22):
> a ₹1,000 cash sale on 15 Apr 2025 and a ₹200 rent payment on 10 May 2025 — the same
> fixture as `tests/test_reports.py`. The Part 2 reports use the Phase 2 setup (an
> `SI-0001` invoice of ₹1,180 and a `PI-0001` bill of ₹1,180) — the fixture in
> `tests/test_reports_phase2.py`.

### 29.1 Trial Balance — `GET /api/v1/reports/trial-balance/`

**Query parameters:** `start` (optional), `as_of` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/trial-balance/?as_of=2025-12-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "start": null,
  "as_of": "2025-12-31",
  "lines": [
    { "account_id": "...", "code": "1010", "name": "Cash in Hand", "account_type": "ASSET",
      "debit_total": "1000.0000", "credit_total": "200.0000",
      "net_debit": "800.0000", "net_credit": "0.0000", "balance": "800.0000" },
    { "account_id": "...", "code": "4010", "name": "Sales - Goods", "account_type": "INCOME",
      "debit_total": "0.0000", "credit_total": "1000.0000",
      "net_debit": "0.0000", "net_credit": "1000.0000", "balance": "-1000.0000" },
    { "account_id": "...", "code": "5030", "name": "Rent", "account_type": "EXPENSE",
      "debit_total": "200.0000", "credit_total": "0.0000",
      "net_debit": "200.0000", "net_credit": "0.0000", "balance": "200.0000" }
  ],
  "total_debit": "1000.0000",
  "total_credit": "1000.0000",
  "is_balanced": true
}
```

**Test scenario A — proves the books balance**

```
GIVEN  the two-transaction setup
WHEN   I GET the trial balance as_of 2025-12-31
THEN   200, is_balanced == true
       and total_debit == total_credit
```

**Test scenario B — proves the per-account maths**

```
THEN   line "1010" net_debit == "800.0000"     ← 1000 in, 200 out
       line "4010" net_credit == "1000.0000"
       line "5030" net_debit == "200.0000"
```

**Test scenario C — proves the date filter works**

```
WHEN   I GET with start=2025-05-01 and as_of=2025-12-31
THEN   the returned account codes are exactly {"1010", "5030"}
       ← April's sale is excluded; only the May rent remains
```

### 29.2 General Ledger — `GET /api/v1/reports/general-ledger/`

**`account_id` is REQUIRED.** Missing it returns `400 invalid_report_parameter`.

**Query parameters:** `account_id` (required), `date_from`, `date_to`.

```bash
curl "http://127.0.0.1:8000/api/v1/reports/general-ledger/?account_id=<uuid of 1010>" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "account": { "account_id": "...", "code": "1010", "name": "Cash in Hand" },
  "date_from": null,
  "date_to": null,
  "opening_balance": "0.0000",
  "rows": [
    { "entry_id": "...", "entry_number": "JV-0001", "entry_date": "2025-04-15",
      "narration": "Cash sale", "description": "",
      "debit": "1000.0000", "credit": "0.0000", "balance": "1000.0000" },
    { "entry_id": "...", "entry_number": "JV-0002", "entry_date": "2025-05-10",
      "narration": "Rent", "description": "",
      "debit": "0.0000", "credit": "200.0000", "balance": "800.0000" }
  ],
  "total_debit": "1000.0000",
  "total_credit": "200.0000",
  "closing_balance": "800.0000"
}
```

**Test scenario A — proves the running balance accumulates**

```
GIVEN  the two-transaction setup
WHEN   I GET the general ledger for account 1010 (Cash in Hand)
THEN   200
       account.code == "1010"
       the row balances are exactly ["1000.0000", "800.0000"]
       closing_balance == "800.0000"
```

**Test scenario B — proves the required parameter**

```
WHEN   I GET the general ledger with NO account_id
THEN   400, error.code == "invalid_report_parameter"
```

**Test scenario C — an account from another organisation is not leaked**

```
WHEN   I request the ledger for an account id that belongs to Globex
THEN   400 invalid_report_parameter — "The requested account does not exist."
       ← it is reported as missing, not as forbidden; existence is not disclosed
```

### 29.3 Profit & Loss — `GET /api/v1/reports/profit-and-loss/`

**Query parameters:** `start`, `as_of` (and the view also honours `end`).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/profit-and-loss/?start=2025-04-01&as_of=2025-12-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "start": "2025-04-01",
  "end": "2025-12-31",
  "income_lines": [
    { "account_id": "...", "code": "4010", "name": "Sales - Goods", "amount": "1000.0000" }
  ],
  "expense_lines": [
    { "account_id": "...", "code": "5030", "name": "Rent", "amount": "200.0000" }
  ],
  "total_income": "1000.0000",
  "total_expense": "200.0000",
  "net_profit": "800.0000"
}
```

**Test scenario — proves income minus expense**

```
GIVEN  the two-transaction setup
WHEN   I GET the P&L for 2025-04-01 → 2025-12-31
THEN   200
       total_income  == "1000.0000"
       total_expense == "200.0000"
       net_profit    == "800.0000"
```

> Small discrepancy worth knowing before a client asks: the P&L view reads `end` first
> and falls back to `as_of`, but its OpenAPI documentation lists only `start` and
> `as_of`. In practice both work — send `as_of` and you will be fine.

### 29.4 Balance Sheet — `GET /api/v1/reports/balance-sheet/`

**Query parameters:** `as_of`.

```bash
curl "http://127.0.0.1:8000/api/v1/reports/balance-sheet/?as_of=2025-12-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "as_of": "2025-12-31",
  "assets":      [ { "code": "1010", "name": "Cash in Hand", "amount": "800.0000" } ],
  "liabilities": [],
  "equity":      [],
  "total_assets": "800.0000",
  "total_liabilities": "0.0000",
  "total_equity": "800.0000",
  "current_earnings": "800.0000",
  "total_liabilities_and_equity": "800.0000",
  "difference": "0.0000",
  "is_balanced": true
}
```

**Test scenario — proves the accounting equation holds, with no year-end close**

```
GIVEN  the two-transaction setup, and no closing entry has been made
WHEN   I GET the balance sheet as_of 2025-12-31
THEN   200
       is_balanced == true
       total_assets == "800.0000"
       current_earnings == "800.0000"
       total_liabilities_and_equity == "800.0000"
```

This is the test that lets you tell the client: *"the balance sheet is correct on any
date you ask, and the profit of ₹800 is folded into equity automatically — you do not
have to run a closing process for the report to make sense."*

### 29.5 Drafts are invisible — the rule that ties every report together

**Test scenario — proves drafts never pollute the reports**

```
GIVEN  the two-transaction setup (total debit 1000.0000)
WHEN   I create an additional DRAFT entry of Dr 1010 5000.0000 / Cr 4010 5000.0000
       (created with post=false, so it is never posted)
AND    I GET the trial balance
THEN   total_debit is STILL "1000.0000"    ← the draft is invisible
```

### 29.6 Reports respect tenant isolation

```
GIVEN  I am a member of Acme, not Globex
WHEN   I GET any report with X-Organization-Id set to Globex
THEN   403, error.code == "tenant_isolation_violation"
```

### 29.7 Day Book — `GET /api/v1/reports/day-book/`

**What it does:** every posted voucher in a date range, with its lines — the journal in
date order. This is the report an accountant calls "the day book" and reconciles the
whole ledger against.

**Query parameters:** `start` (optional), `end` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/day-book/?start=2025-04-01&end=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "start": "2025-04-01",
  "end": "2026-03-31",
  "rows": [
    {
      "entry_id": "...", "entry_number": "SI-0001", "entry_date": "2025-04-15",
      "voucher_type": "SALES", "narration": "SI-0001 - Sunrise Retail",
      "reference": "SI-0001", "total_debit": "1180.0000", "total_credit": "1180.0000",
      "lines": [
        { "account_code": "1020", "account_name": "Accounts Receivable",
          "description": "SI-0001 - Sunrise Retail", "debit": "1180.0000", "credit": "0.0000" },
        { "account_code": "4010", "account_name": "Sales - Goods",
          "description": "Sales", "debit": "0.0000", "credit": "1000.0000" },
        { "account_code": "2140", "account_name": "GST Output - CGST",
          "description": "CGST", "debit": "0.0000", "credit": "90.0000" },
        { "account_code": "2150", "account_name": "GST Output - SGST",
          "description": "SGST", "debit": "0.0000", "credit": "90.0000" }
      ]
    }
  ],
  "total_debit": "1180.0000",
  "total_credit": "1180.0000"
}
```

**Test scenario — proves an invoice appears as a balanced voucher**

```
GIVEN  the SI-0001 invoice is posted
WHEN   I GET the day book for FY 2025-26
THEN   200, and one row for entry_number "SI-0001"
       with total_debit == total_credit
```

*(The day book's arithmetic is asserted indirectly by every document test that reads the
Trial Balance; the register tests below cover the document-level reports.)*

### 29.8 Sales Register — `GET /api/v1/reports/sales-register/`

**What it does:** posted sales invoices **and** credit notes for a period, with the
period totals the GST return needs. Only posted documents appear.

**Query parameters:** `start` (optional), `end` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/sales-register/?start=2025-04-01&end=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "start": "2025-04-01",
  "end": "2026-03-31",
  "count": 1,
  "totals": {
    "taxable_value": "1000.0000", "cgst": "90.0000", "sgst": "90.0000",
    "igst": "0.0000", "cess": "0.0000", "grand_total": "1180.0000"
  },
  "rows": [
    { "kind": "INVOICE", "document_id": "...", "number": "SI-0001",
      "document_date": "2025-04-15", "due_date": "2025-04-30",
      "party_id": "...", "party_name": "Sunrise Retail", "party_gstin": "27AAPFU0939F1ZV",
      "place_of_supply": "27", "supply_type": "INTRA_STATE",
      "taxable_value": "1000.0000", "cgst": "90.0000", "sgst": "90.0000",
      "igst": "0.0000", "cess": "0.0000", "grand_total": "1180.0000",
      "status": "POSTED" }
  ]
}
```

**Test scenario — the register totals equal the invoices that produced them**

```
GIVEN  two posted invoices: 10 × ₹100 and 5 × ₹200, both @ 18%
WHEN   I GET the sales register for FY 2025-26
THEN   200, count == 2
       totals.grand_total == first.grand_total + second.grand_total
       rows[].number == ["SI-0001", "SI-0002"]
```

Asserted by `tests/test_reports_phase2.py::test_sales_register_totals_equal_the_posted_invoices`.

### 29.9 Purchase Register — `GET /api/v1/reports/purchase-register/`

**What it does:** the purchase mirror of the sales register — posted bills and debit
notes, with period totals (including the input tax credit the bills carry).

**Query parameters:** `start` (optional), `end` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/purchase-register/?start=2025-04-01&end=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`** — the same shape as §29.8, with `kind` of `"BILL"` or
`"DEBIT_NOTE"`.

**Test scenario**

```
GIVEN  one posted bill of ₹1,180 (inter-state, IGST)
WHEN   I GET the purchase register
THEN   200, count == 1, rows[0].kind == "BILL", rows[0].number == "PI-0001"
       totals.grand_total == the bill's grand_total
```

Asserted by `tests/test_reports_phase2.py::test_purchase_register_totals_equal_the_posted_bills`.

### 29.10 Receivables Aging — `GET /api/v1/reports/receivables-aging/`

**What it does:** what customers owe, bucketed by how long each outstanding invoice has
been unpaid. An invoice's *outstanding* amount is its grand total minus whatever has been
allocated against it, so a receipt reduces the bucket it lands in.

**Query parameters:** `as_of` (optional; buckets are aged against this date).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/receivables-aging/?as_of=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "as_of": "2026-03-31",
  "parties": [
    { "party_id": "...", "party_name": "Sunrise Retail",
      "days_0_30": "0.0000", "days_31_60": "0.0000", "days_61_90": "0.0000",
      "days_over_90": "1180.0000", "total": "1180.0000" }
  ],
  "bucket_totals": {
    "days_0_30": "0.0000", "days_31_60": "0.0000",
    "days_61_90": "0.0000", "days_over_90": "1180.0000"
  },
  "total": "1180.0000"
}
```

**Test scenario A — an overdue invoice lands in the oldest bucket**

```
GIVEN  SI-0001 of ₹1,180, due 30 Apr 2025, with no receipt against it
WHEN   I GET receivables aging as_of 2026-03-31
THEN   parties[0].party_name == "Sunrise Retail"
       parties[0].days_over_90 == "1180.0000"
       bucket_totals.days_over_90 == "1180.0000"
```

**Test scenario B — a receipt nets off the outstanding amount**

```
GIVEN  the same invoice and a ₹500 receipt allocated to it
WHEN   I GET receivables aging as_of 2026-03-31
THEN   total == "680.0000"        ← 1180 − 500
```

Asserted by `tests/test_reports_phase2.py::test_receivables_aging_buckets_an_outstanding_invoice`
and `::test_receivables_aging_nets_off_an_allocation`.

### 29.11 Payables Aging — `GET /api/v1/reports/payables-aging/`

**What it does:** the mirror of §29.10 — what the organisation owes its suppliers, with
the same buckets and the same netting of allocations.

**Query parameters:** `as_of` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/payables-aging/?as_of=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Test scenario**

```
GIVEN  a posted ₹1,180 bill from Deccan Wholesale, unpaid
WHEN   I GET payables aging as_of 2026-03-31
THEN   parties[0].party_name == "Deccan Wholesale"
       total == the bill's grand_total
```

Asserted by `tests/test_reports_phase2.py::test_payables_aging_buckets_an_outstanding_bill`.

### 29.12 Party Statement — `GET /api/v1/reports/party-statement/`

**What it does:** a running account for one customer or supplier — every invoice, credit
note, bill, debit note and payment in date order, with an opening balance and a closing
balance. It is the customer's or supplier's version of the general ledger.

**Query parameters:** `party_type` (**required**, `CUSTOMER` or `SUPPLIER`), `party_id`
(**required**), `date_from` (optional), `date_to` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/reports/party-statement/?party_type=CUSTOMER&party_id=<uuid>" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "party_type": "CUSTOMER", "party_id": "...", "party_name": "Sunrise Retail",
  "date_from": null, "date_to": null,
  "opening_balance": "0.0000",
  "rows": [
    { "date": "2025-04-15", "kind": "INVOICE", "document_id": "...", "number": "SI-0001",
      "due_date": "2025-04-30", "debit": "1180.0000", "credit": "0.0000", "balance": "1180.0000" },
    { "date": "2025-05-01", "kind": "RECEIPT", "document_id": "...", "number": "RV-0001",
      "due_date": null, "debit": "0.0000", "credit": "500.0000", "balance": "680.0000" }
  ],
  "total_debit": "1180.0000",
  "total_credit": "500.0000",
  "closing_balance": "680.0000"
}
```

**Test scenario A — the statement agrees with the ledger**

```
GIVEN  SI-0001 of ₹1,180 posted
WHEN   I GET the party statement for the customer
THEN   closing_balance == "1180.0000"
       ← and it equals the Trial Balance's AR net_debit, i.e. the statement and the
         ledger are two views of the same receivable
```

**Test scenario B — a receipt shows up as a credit row**

```
GIVEN  the same invoice and a ₹500 receipt
WHEN   I GET the party statement
THEN   rows[].kind == ["INVOICE", "RECEIPT"]
       total_credit == "500.0000", closing_balance == "680.0000"
```

**Failure cases**

| Situation | Result |
|---|---|
| `party_type` missing or not CUSTOMER/SUPPLIER | `400 invalid_report_parameter` |
| `party_id` missing | `400 invalid_report_parameter` |
| `party_id` does not exist in this organisation | `400 invalid_report_parameter` — reported as missing, never as forbidden |

Asserted by `tests/test_reports_phase2.py::test_party_statement_closing_balance_matches_the_receivable_ledger`,
`::test_party_statement_reflects_a_receipt` and `::test_a_statement_for_an_unknown_party_is_refused`.

### 29.13 GST Summary — `GET /api/v1/gst/summary/`

**What it does:** the headline of the GST return — output tax on outward supplies less
the input tax credit on inward supplies, for a period. One number: what is payable.

**Query parameters:** `start` (optional), `end` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/gst/summary/?start=2025-04-01&end=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "start": "2025-04-01",
  "end": "2026-03-31",
  "outward":   { "taxable_value": "1000.0000", "cgst": "90.0000", "sgst": "90.0000",
                 "igst": "0.0000", "cess": "0.0000", "tax_total": "180.0000" },
  "inward_itc":{ "taxable_value": "1000.0000", "cgst": "0.0000", "sgst": "0.0000",
                 "igst": "180.0000", "cess": "0.0000", "tax_total": "180.0000" },
  "net_tax_payable": "0.0000"
}
```

**Test scenario**

```
GIVEN  an intra-state invoice (CGST+SGST 180) and an inter-state bill (IGST ITC 180)
WHEN   I GET the GST summary for FY 2025-26
THEN   outward.tax_total == "180.0000"
       inward_itc.tax_total == "180.0000"
       net_tax_payable == "0.0000"
```

Asserted by `tests/test_gst_returns.py::test_gst_summary_nets_the_two_sides`.

### 29.14 GSTR-1 — `GET /api/v1/gst/gstr-1/`

**What it does:** the outward-supply return, projected from posted invoices and credit
notes: the B2B invoice list, the B2B credit notes, a rate-wise summary and an HSN
summary. It is a *projection* — this build computes the shape, it does not file it with
the GST portal.

**Query parameters:** `start` (optional), `end` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/gst/gstr-1/?start=2025-04-01&end=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "start": "2025-04-01",
  "end": "2026-03-31",
  "b2b": [
    { "invoice_number": "SI-0001", "invoice_date": "2025-04-15",
      "party_gstin": "27AAPFU0939F1ZV", "party_name": "Sunrise Retail",
      "place_of_supply": "27", "supply_type": "INTRA_STATE",
      "invoice_value": "1180.0000", "taxable_value": "1000.0000",
      "cgst": "90.0000", "sgst": "90.0000", "igst": "0.0000", "cess": "0.0000" }
  ],
  "b2b_totals": { "invoice_value": "1180.0000", "taxable_value": "1000.0000",
                  "cgst": "90.0000", "sgst": "90.0000", "igst": "0.0000", "cess": "0.0000" },
  "b2b_credit_notes": [],
  "b2b_credit_note_totals": { "invoice_value": "0.0000", "taxable_value": "0.0000",
                              "cgst": "0.0000", "sgst": "0.0000", "igst": "0.0000", "cess": "0.0000" },
  "rate_wise": [
    { "key": "18.00", "taxable_value": "1000.0000", "cgst": "90.0000",
      "sgst": "90.0000", "igst": "0.0000", "cess": "0.0000" }
  ],
  "hsn_summary": [
    { "key": "8471", "taxable_value": "1000.0000", "cgst": "90.0000",
      "sgst": "90.0000", "igst": "0.0000", "cess": "0.0000", "quantity": "10.0000" }
  ]
}
```

**Test scenario**

```
GIVEN  SI-0001 posted (intra-state, 18%, HSN 8471)
WHEN   I GET GSTR-1 for FY 2025-26
THEN   len(b2b) == 1, b2b[0].invoice_number == "SI-0001", supply_type == "INTRA_STATE"
       b2b_totals.cgst == "90.0000", b2b_totals.sgst == "90.0000", b2b_totals.igst == "0.0000"
       rate_wise[0].key == 18, hsn_summary[0].key == "8471", hsn_summary[0].quantity == 10
```

Asserted by `tests/test_gst_returns.py::test_gstr1_reports_the_b2b_invoice_and_its_totals`
and `::test_gstr1_summarises_by_rate_and_by_hsn`.

### 29.15 GSTR-3B — `GET /api/v1/gst/gstr-3b/`

**What it does:** the summary return shape — outward taxable supplies, the input tax
credit available, and the net tax payable head by head. A head's payable is
`outward − ITC`, so a negative number is a credit carried forward, not an error.

**Query parameters:** `start` (optional), `end` (optional).

```bash
curl "http://127.0.0.1:8000/api/v1/gst/gstr-3b/?start=2025-04-01&end=2026-03-31" \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "start": "2025-04-01",
  "end": "2026-03-31",
  "outward_taxable_supplies": { "taxable_value": "1000.0000", "igst": "0.0000",
                                "cgst": "90.0000", "sgst": "90.0000", "cess": "0.0000" },
  "itc_available": { "igst": "180.0000", "cgst": "0.0000",
                     "sgst": "0.0000", "cess": "0.0000" },
  "tax_payable": { "igst": "-180.0000", "cgst": "90.0000",
                   "sgst": "90.0000", "cess": "0.0000", "total": "0.0000" }
}
```

**Test scenario**

```
GIVEN  an intra-state invoice (CGST 90 / SGST 90) and an inter-state bill (IGST ITC 180)
WHEN   I GET GSTR-3B for FY 2025-26
THEN   outward.taxable_value == "1000.0000", outward.cgst == "90.0000", outward.sgst == "90.0000"
       itc_available.igst == "180.0000"
       tax_payable.cgst == "90.0000", tax_payable.sgst == "90.0000",
       tax_payable.igst == "-180.0000"     ← ITC exceeds the IGST due, so it carries
       tax_payable.total == "0.0000"
```

Asserted by `tests/test_gst_returns.py::test_gstr3b_nets_output_tax_against_input_tax_credit`.

---

## 30. Party endpoints — customers & suppliers

**What these are.** `Customer` and `Supplier` are **two separate tables**, not one "party"
table with a type flag. A customer is someone who owes *us*; a supplier is someone *we*
owe. They carry different control accounts (receivable vs payable), post through different
recipes and carry different unique rules — so the database keeps them apart.

**Where they sit in the app order.** `parties` is loaded *above* `ledger` (§14), because
each table holds a foreign key to `ledger.Account`. That is the whole reason the dependency
graph is ordered the way it is.

**Both are soft-deleted.** `DELETE` marks the row deleted and hides it from every list, but
a posted document keeps resolving the party forever. Deleting a master must never orphan
history. (§27.5 makes exactly the same point about accounts.)

### 30.1 Create a customer — `POST /api/v1/parties/customers/`

**What it does:** creates a buyer. The **only required field is `name`** — everything else
is optional or defaulted, so you can start invoicing before you have the full GST details.

**Permission:** write role.

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string(255) | ✅ | Unique within the organisation |
| `legal_name` | string(255) | — | Name exactly as on the GST registration |
| `gstin` | string(15) | — | Blank = unregistered (B2C). Must match `^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$` |
| `pan` | string(10) | — | — |
| `state_code` | string(2) | — | Two digits, e.g. `"27"` |
| `billing_address` / `shipping_address` | text | — | — |
| `email` | email | — | — |
| `phone` | string(20) | — | — |
| `credit_days` | int ≥ 0 | — | **Defaults to `30`**; sets an invoice's default due date |
| `opening_balance` | decimal(19,4) | — | A migration figure from a previous system. Informational — post an opening-balance journal to bring it into the ledger |
| `notes` | text | — | — |
| `is_active` | bool | — | Defaults to `true` |
| `receivable_account` | uuid | — | Overrides the organisation's default Accounts Receivable account |

Two response fields are **computed, not stored**: `is_gst_registered` is `bool(gstin)`, and
`display_state_code` falls back to the GSTIN's first two digits when `state_code` is blank.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/parties/customers/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"name": "Sunrise Retail", "gstin": "27AAPFU0939F1ZV", "state_code": "27"}'
```

**Expected response — `201 Created`**

```json
{
  "id": "b1f0c2a4-...",
  "name": "Sunrise Retail",
  "legal_name": "",
  "gstin": "27AAPFU0939F1ZV",
  "pan": "",
  "state_code": "27",
  "display_state_code": "27",
  "is_gst_registered": true,
  "billing_address": "",
  "shipping_address": "",
  "email": "",
  "phone": "",
  "credit_days": 30,
  "opening_balance": "0.0000",
  "notes": "",
  "is_active": true,
  "created_at": "2025-04-15T09:00:00Z",
  "updated_at": "2025-04-15T09:00:00Z",
  "receivable_account": null
}
```

**Failure cases**

| Situation | Result |
|---|---|
| GSTIN fails the 15-character pattern (`27ABCDE1234F1Z`) | `400 invalid_party` — "is not a valid 15-character GSTIN" |
| `state_code` disagrees with the GSTIN's first two digits | `400 invalid_party` — "must match the first two digits of the GSTIN" |
| `state_code` is not two digits (`"7"`) | `400 invalid_party` — "must be a two-digit GST state code" |
| A customer with that name already exists in the organisation | `400 invalid_party` — "already exists" |
| `receivable_account` is a group heading or an inactive account | `400 invalid_party` |
| `receivable_account` belongs to another tenant | `403 tenant_isolation_violation` |

**Test scenario**

```
GIVEN  an empty customer master
WHEN   I POST {"name": "Sunrise Retail", "gstin": "27AAPFU0939F1ZV", "state_code": "27"}
THEN   201, gstin == "27AAPFU0939F1ZV"
       is_gst_registered == true, display_state_code == "27"

WHEN   I POST the same name a second time
THEN   400, error.code == "invalid_party"
```

Asserted by `tests/test_parties.py::test_a_customer_is_created_with_a_valid_gstin` and
`::test_a_duplicate_customer_name_is_rejected`; the three malformed-payload variations are
the parametrised `::test_a_malformed_gstin_or_state_code_is_rejected`.

### 30.2 List, retrieve, update and deactivate a customer

**List — `GET /api/v1/parties/customers/`.** Returns the shared pagination envelope (§22),
ordered by `name`. Optional filters:

| Query parameter | Meaning |
|---|---|
| `is_active` | `1`/`true`/`yes`/`on` → only active; `0`/anything falsy → only inactive |
| `state_code` | Exact two-digit match |
| `search` | Case-insensitive substring over `name`, `legal_name`, `gstin`, `phone`, `email` |

**Retrieve — `GET /api/v1/parties/customers/{id}/`.** One object, the create response's shape.

**Update — `PUT/PATCH /api/v1/parties/customers/{id}/`.** Every field optional — an update
is a partial by default. The same GSTIN / state-code / duplicate rules apply.

**Deactivate — `DELETE /api/v1/parties/customers/{id}/`.** A **soft delete**: the row is
marked deleted and leaves every list, but it survives so posted documents keep resolving it.
Returns `204 No Content`.

**Test scenario — proves the soft delete preserves history**

```
GIVEN  a posted invoice raised on "Sunrise Retail"
WHEN   I DELETE that customer
THEN   204
WHEN   I GET the customer list
THEN   count == 0                                ← it is gone from the master
WHEN   I GET that invoice
THEN   200, customer_name == "Sunrise Retail"    ← the history still names it
```

Asserted by `tests/test_parties.py::test_a_deactivated_customer_leaves_the_list_but_keeps_its_history`.

### 30.3 Suppliers — the same shape, mirrored

`/api/v1/parties/suppliers/` is the same endpoint with two differences: the control-account
field is **`payable_account`** instead of `receivable_account`, and bills credit it instead
of debiting it. The validation, the filters, the soft delete and the tenant gate are
identical, because both viewsets share one base class, `_PartyViewSet`.

```
GIVEN  an empty supplier master
WHEN   I POST {"name": "Deccan Wholesale", "gstin": "29AACCT1234M1Z5", "state_code": "29"}
THEN   201, name == "Deccan Wholesale"
       the response carries a "payable_account" key
```

Asserted by `tests/test_parties.py::test_a_supplier_is_created_and_lists_its_payable_side`.

---

## 31. GST master endpoints — tax rates & HSN/SAC codes

**What these are.** The masters every document prices from. A document line names a
`tax_rate`; the rate carries the CGST/SGST/IGST split that the posting recipe turns into
ledger lines (§31.3).

**Permission — read vs write as a deliberate asymmetry.** Reads are open to **any role**;
writes are `IsOrganizationAdmin`, i.e. **Super Admin or CA/Accountant only**. A change here
silently re-prices every future document, so it is not a viewer's or an auditor's job.

### 31.1 Seed the standard slabs — `POST /api/v1/gst/tax-rates/seed-defaults/`

**What it does:** creates the five standard slabs (0 / 5 / 12 / 18 / 28%) with their
CGST/SGST/IGST splits already filled in. **Existing rates are left alone**, so calling it
twice is harmless.

**Permission:** admin role.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/gst/tax-rates/seed-defaults/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG"
```

**Expected response — `200 OK`**

```json
{
  "created": 5,
  "tax_rates": [
    { "id": "...", "name": "GST 18%", "total_rate": "18.00",
      "cgst_rate": "9.00", "sgst_rate": "9.00", "igst_rate": "18.00",
      "cess_rate": "0.00", "effective_from": null, "effective_to": null,
      "is_active": true, "created_at": "...", "updated_at": "..." }
  ]
}
```

Called a second time it answers `{"created": 0, "tax_rates": []}`.

### 31.2 Create, list and update a tax rate — `/api/v1/gst/tax-rates/`

**Request body** (required on `POST` as marked; on `PATCH` every field is optional)

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string(64) | ✅ | e.g. `"GST 18%"` |
| `total_rate` | decimal(5,2) | ✅ | The headline rate |
| `cgst_rate` | decimal(5,2) | — | Defaults to `0` |
| `sgst_rate` | decimal(5,2) | — | Defaults to `0` |
| `igst_rate` | decimal(5,2) | — | Defaults to `0` |
| `cess_rate` | decimal(5,2) | — | Defaults to `0` |
| `effective_from` | date | — | Blank = valid from the beginning of time |
| `effective_to` | date | — | Blank = open-ended |
| `is_active` | bool | — | Defaults to `true` |

`GET` accepts `is_active` and `search`. `DELETE` deactivates (soft delete, `204`).

**The effective-date rule.** A rate only applies on a date it *covers*. **Test scenario**

```
GIVEN  a rate "GST 18% (old)" effective 2025-04-01 → 2025-06-30
WHEN   I ask whether it covers 2025-05-01
THEN   yes
WHEN   I ask whether it covers 2025-01-01 or 2025-07-01
THEN   no
```

Asserted by `tests/test_taxation.py::test_a_rate_only_applies_within_its_effective_dates`.

### 31.3 The GST split — the rule every document shares (no endpoint of its own)

This is not an endpoint. It is the single computation in
`apps.taxation.services.resolve_supply_type` / `split_tax`, and every invoice, credit note,
bill and debit note calls it rather than re-implementing it.

- **Supply type comes from two state codes.** `seller_state != place_of_supply` →
  `INTER_STATE`; equal, or either side blank → `INTRA_STATE`. Blank/blank resolving to
  intra-state is the conservative choice: it splits the tax rather than guessing.
- **The split.** Intra-state puts half the rate on CGST and half on SGST. Inter-state puts
  the whole rate on IGST.
- **A taxable line with no rate is a hard error**, never a silent zero: `400 invalid_tax`.

```
GIVEN  a taxable value of 1000 at 18%
WHEN   the supply is intra-state (27 → 27)
THEN   cgst == 90, sgst == 90, igst == 0, total_tax == 180, total == 1180
WHEN   the supply is inter-state (27 → 29)
THEN   igst == 180, cgst == 0, sgst == 0
WHEN   the tax_rate is None
THEN   400, error.code == "invalid_tax"
```

Asserted by `tests/test_taxation.py` — `test_matching_states_split_into_cgst_and_sgst`,
`test_different_states_produce_igst_only`, `test_a_zero_rated_line_carries_no_tax`,
`test_supply_type_comes_from_the_two_state_codes` and
`test_a_taxable_line_without_a_rate_is_a_hard_error`.

### 31.4 HSN / SAC codes — `/api/v1/gst/hsn-codes/`

**What it does:** the goods-and-services classification codes a document line may carry.

**Permission:** admin role.

| Field | Type | Required | Notes |
|---|---|---|---|
| `code` | string(8) | ✅ | The HSN (goods) or SAC (services) code |
| `code_type` | enum | — | `GOODS` (default) or `SERVICE` |
| `description` | string(255) | — | — |
| `default_tax_rate` | uuid | — | Must be a tax rate **of this organisation** |
| `is_active` | bool | — | Defaults to `true` |

`GET` accepts `code_type`, `is_active` and `search`; the response adds a read-only
`default_tax_rate_name`. An HSN code naming a tax rate that does not exist in this
organisation is refused with `400 invalid_tax` — the same code a bad rate on a document line
raises, because it is the same failure.

---

## 32. Sales endpoints — invoices & credit notes

**The lifecycle, once.** An invoice and a credit note share one lifecycle and one set of
endpoints:

```
DRAFT ──post──► POSTED ──allocate──► PARTIALLY_PAID ──► PAID
  |                |
  |  edit/delete   └── void ──► VOID   (the original voucher is never touched)
  └── only a DRAFT may be edited or deleted
```

An **invoice** sends value out (`Dr AR / Cr Sales / Cr tax`); a **credit note** brings it
back (`Dr Sales Returns / Cr AR`). A credit note may be raised **against** a specific
invoice, and it is refused if it would exceed what that invoice is still worth.

**The invariant that holds this app together.** `post` does not write to the ledger itself.
It calls the same `create_journal_entry()` engine the journal endpoints use (§19, §28), so
balance checking, posted-immutability, period locking and the audit trail apply to invoices
automatically. There is no second, weaker path into the ledger.

### 32.1 Create an invoice — `POST /api/v1/sales/invoices/`

**Permission:** write role.

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `document_date` | date | ✅ | The invoice date |
| `customer` | uuid | ✅ | Must exist in this organisation |
| `lines` | array | ✅ | At least one; the total must be non-zero |
| `due_date` | date | — | Defaults to `document_date + customer.credit_days`; may not precede `document_date` |
| `place_of_supply` | string(2) | — | Defaults to the customer's state code; decides intra- vs inter-state |
| `reference` | string(64) | — | — |
| `narration` | text | — | — |
| `terms` | text | — | — |

**Each line**

| Field | Type | Required | Notes |
|---|---|---|---|
| `item_name` | string(255) | ✅ | — |
| `quantity` | decimal(19,4) | — | Defaults to `1` |
| `uom` | string(16) | — | Defaults to `"NOS"` |
| `unit_price` | decimal(19,4) | — | Defaults to `0` |
| `discount` | decimal(19,4) | — | Defaults to `0` |
| `tax_rate` | uuid | — | A rate from §31; required for a *taxable* line |
| `hsn_code` | string(8) | — | — |
| `revenue_account` | uuid | — | Overrides the organisation's default Sales account |
| `description` | text | — | — |

The totals (`taxable_value`, `cgst_total`, …) are **computed server-side** — the client
never sends them. `grand_total` is rounded to the nearest whole rupee and the paisa lands on
the round-off account, so the total still equals the movement in receivables exactly.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/sales/invoices/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"document_date": "2025-04-15",
       "customer": "<customer uuid>",
       "narration": "April sale",
       "lines": [{"item_name": "Widget", "quantity": "10", "unit_price": "100",
                  "hsn_code": "8471", "tax_rate": "<tax rate uuid>"}]}'
```

**Expected response — `201 Created`**

```json
{
  "id": "7c9e...",
  "number": "SI-0001",
  "document_date": "2025-04-15",
  "due_date": "2025-04-30",
  "customer": "b1f0...",
  "customer_name": "Sunrise Retail",
  "place_of_supply": "27",
  "supply_type": "INTRA_STATE",
  "reference": "",
  "narration": "April sale",
  "terms": "",
  "discount_total": "0.0000",
  "taxable_value": "1000.0000",
  "cgst_total": "90.0000",
  "sgst_total": "90.0000",
  "igst_total": "0.0000",
  "cess_total": "0.0000",
  "tax_total": "180.0000",
  "round_off": "0.0000",
  "grand_total": "1180.0000",
  "amount_in_words": "One Thousand One Hundred Eighty Rupees Only",
  "status": "DRAFT",
  "journal_entry": null,
  "journal_entry_number": null,
  "posted_at": null,
  "posted_by": null,
  "is_reversed": false,
  "allocated_amount": "0.0000",
  "outstanding_amount": "1180.0000",
  "lines": [
    { "id": "...", "line_no": 1, "item_name": "Widget", "description": "",
      "hsn_code": "8471", "quantity": "10.0000", "uom": "NOS",
      "unit_price": "100.0000", "discount": "0.0000", "taxable_value": "1000.0000",
      "tax_rate": "...", "tax_rate_name": "GST 18%",
      "cgst": "90.0000", "sgst": "90.0000", "igst": "0.0000", "cess": "0.0000",
      "line_total": "1180.0000", "revenue_account": null, "revenue_account_code": null }
  ],
  "created_at": "2025-04-15T09:00:00Z",
  "updated_at": "2025-04-15T09:00:00Z"
}
```

**Failure cases**

| Situation | Result |
|---|---|
| No `customer` | `400` (serializer) |
| `customer` unknown, or from another tenant | `400 invalid_party` |
| Empty `lines` | `400` (serializer) |
| The invoice totals zero | `400 invalid_document` |
| A taxable line with no `tax_rate` | `400 invalid_tax` |
| `revenue_account` from another tenant | `400 invalid_document` |
| A system account the recipe needs is absent from the chart | `400 missing_account` — a setup problem; the message names the missing `system_key` |

**Test scenario**

```
GIVEN  the chart is seeded and "Sunrise Retail" is a customer in state 27 (credit_days 15)
WHEN   I POST the invoice above
THEN   201, number == "SI-0001"
       supply_type == "INTRA_STATE", cgst_total == "90.0000", sgst_total == "90.0000"
       grand_total == "1180.0000"                 ← 1000 taxable + 180 tax
       due_date == "2025-04-30"                   ← 2025-04-15 + 15 credit days
       status == "DRAFT", journal_entry_number == null

WHEN   I POST the same invoice with no customer
THEN   400
```

Asserted by `tests/test_invoicing.py::test_an_invoice_is_created_and_posted_through_the_api`,
`::test_an_intra_state_invoice_splits_the_tax` and
`::test_an_invoice_without_a_customer_is_rejected`. An inter-state invoice is
`::test_an_inter_state_invoice_carries_igst_only`.

### 32.2 Post and void an invoice

**Post — `POST /api/v1/sales/invoices/{id}/post/`**

**What it does:** takes the document number (`SI-0001`), creates a `SALES` voucher through
the ledger engine, posts it, and flips the document to `POSTED`. The body may carry
`posting_date` to book into a different period than the document date; with no body, the
document date is used.

```
GIVEN  a draft invoice of 1180
WHEN   I POST .../post/
THEN   200, status == "POSTED"
       journal_entry_number == "SI-0001"    ← the voucher is numbered like the document
       the voucher balances at 1180.0000, and the AR account's net debit in the trial
       balance equals the invoice's grand_total
```

Asserted by `tests/test_invoicing.py::test_posting_writes_one_balanced_journal_entry` and
`::test_posting_an_invoice_moves_the_receivable_by_its_grand_total`.

**Failure cases:** posting a document with no lines → `400 invalid_document`; posting an
already-posted or already-voided document → `409 invalid_document_state`; posting into a
`LOCKED`/`CLOSED` period → `409 period_locked`.

**Void — `POST /api/v1/sales/invoices/{id}/void/`.** Posts the invoice's **reversal**. The
original voucher stays posted and untouched; the document becomes `VOID` with
`is_reversed: true`. The body may carry `reversal_date`. Voiding a document that already has
allocations against it is refused with `409 document_already_settled` — remove the
allocations first.

**Test scenario**

```
GIVEN  a posted invoice whose voucher is SI-0001
WHEN   I void it
THEN   the document's status == "VOID", is_reversed == true
       the ORIGINAL voucher is still POSTED with total_debit == 1180.0000   ← untouched
       a separate reversal entry exists, itself POSTED

GIVEN  April is set to LOCKED
WHEN   I POST a new invoice dated in April, then try to post it
THEN   201 for the draft, then 409, error.code == "period_locked"          ← period locking is enforced on posting
```

Asserted by `tests/test_invoicing.py::test_voiding_posts_a_mirror_and_leaves_the_original_untouched`
and `::test_an_invoice_dated_inside_a_locked_period_cannot_be_posted`.

### 32.3 Edit and delete — drafts only

**Update — `PUT/PATCH /api/v1/sales/invoices/{id}/`.** Every field optional; when `lines` is
supplied it replaces the whole set. **Only a `DRAFT` may be edited.**

**Delete — `DELETE /api/v1/sales/invoices/{id}/`.** Drafts only; `204 No Content`.

```
GIVEN  a POSTED invoice
WHEN   I PUT to it
THEN   409, error.code == "invalid_document_state"
WHEN   I DELETE it
THEN   409, error.code == "invalid_document_state"
```

Asserted by `tests/test_invoicing.py::test_a_posted_invoice_cannot_be_edited` and
`::test_a_posted_invoice_cannot_be_deleted`.

### 32.4 List invoices — `GET /api/v1/sales/invoices/`

Returns the pagination envelope. A **draft never appears in the register or in a report** —
the business-document reports only ever see posted documents (§29.5).

| Query parameter | Meaning |
|---|---|
| `status` | `DRAFT` / `POSTED` / `PARTIALLY_PAID` / `PAID` / `VOID` |
| `customer` | Customer uuid |
| `date_from`, `date_to` | Inclusive document-date window |
| `supply_type` | `INTRA_STATE` / `INTER_STATE` |
| `search` | Substring over the number and the party name |

### 32.5 Raise a credit note against an invoice — `POST /api/v1/sales/invoices/{id}/credit-note/`

**What it does:** creates a credit note pre-linked to that invoice. `customer` and
`against_invoice` are taken from the invoice when you do not send them, so the minimal body
is a date plus lines. **It is refused if the note would exceed the invoice's remaining
value.** Returns `201` with a credit-note object — the invoice's read shape plus
`against_invoice` and `against_invoice_number`. The number comes from the `CN` series.

### 32.6 Credit notes — `/api/v1/sales/credit-notes/`

The credit note is the invoice's twin: the same `create / list / retrieve / update / delete`,
the same `post`, `void` and `pdf` actions, and the same read shape plus the two link fields.
The body is identical to §32.1 with one addition — **`against_invoice` (uuid, optional)**.
Posting it debits Sales Returns and the tax heads, and credits AR by the grand total.

### 32.7 Print an invoice — `GET /api/v1/sales/invoices/{id}/pdf/`

Returns `application/pdf`, rendered from the posted document — the title `TAX INVOICE` (or
the organisation's `invoice_title` override), the party, the lines and the totals — and named
after the document number. `GET /api/v1/sales/credit-notes/{id}/pdf/` does the same with the
`CREDIT NOTE` title.

---

## 33. Purchase endpoints — bills & debit notes

**The mirror image.** A purchase bill is the supplier-side twin of an invoice: it
`Dr Purchases / Dr input tax / Cr AP`. A debit note is the twin of a credit note. Every
endpoint, action and rule from §32 applies unchanged — the same lifecycle, the same
"drafts only" editing, the same "nothing writes to the ledger directly" invariant.

**Three extra header fields are the only difference in the payload**, and they matter to GST:

| Field | Type | Required | Notes |
|---|---|---|---|
| `supplier` | uuid | ✅ | Replaces `customer` |
| `supplier_bill_no` | string(64) | — | The supplier's own invoice number |
| `supplier_bill_date` | date | — | The supplier's date |
| `itc_eligible` | bool | — | Defaults to `true` — whether input tax credit may be claimed |
| `reverse_charge` | bool | — | Defaults to `false` |

Reads add `supplier_name`; the debit note adds `against_bill` and `against_bill_number`. A
line may override its expense account with **`expense_account`** — the purchase-side
counterpart of `revenue_account`. The PDF title is `PURCHASE BILL` (or `DEBIT NOTE`), and the
supplier's bill number and date are printed as extra rows.

### 33.1 Create and post a bill — `POST /api/v1/purchases/bills/`

```bash
curl -X POST http://127.0.0.1:8000/api/v1/purchases/bills/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"document_date": "2025-04-15",
       "supplier": "<supplier uuid>",
       "supplier_bill_no": "DL/2025/0042",
       "lines": [{"item_name": "Raw material", "quantity": "10", "unit_price": "100",
                  "hsn_code": "8471", "tax_rate": "<tax rate uuid>"}]}'
```

The bill takes the first number in the **`PI`** series.

**Test scenario — proves the posting recipe and the payables ledger**

```
GIVEN  "Deccan Wholesale" is a supplier in state 29 and the seller is in state 27
WHEN   I POST and post the bill above
THEN   201 then 200, number == "PI-0001", status == "POSTED"
       supply_type == "INTER_STATE"             ← 27 vs 29
       igst_total == "180.0000", grand_total == "1180.0000"
       the voucher debits  Purchases        1000.0000
                           GST IGST Input    180.0000
                    and credits Payables      1180.0000
       the AP account's net credit in the trial balance == the bill's grand_total
```

Asserted by `tests/test_purchases.py::test_a_bill_takes_the_first_number_in_the_pi_series`,
`::test_a_bill_debits_purchases_and_input_tax_and_credits_payables`,
`::test_a_bill_moves_payables_by_its_grand_total` and
`::test_a_bill_is_created_and_posted_through_the_api`.

### 33.2 Raise a debit note — `POST /api/v1/purchases/bills/{id}/debit-note/`

Creates a debit note pre-linked to that bill (`against_bill`), numbered from the **`DN`**
series. `POST /api/v1/purchases/debit-notes/{id}/post/` posts it. The recipe is the bill's,
mirrored:

```
GIVEN  a posted bill of 1180
WHEN   I raise a debit note for 2 × 100 @ 18% and post it
THEN   number == "DN-0001", status == "POSTED"
       the voucher debits  Payables            236.0000
                    and credits Purchase Returns 200.0000
                                GST IGST Input     36.0000
```

Asserted by `tests/test_purchases.py::test_a_debit_note_mirrors_the_bill`.

### 33.3 The rest of the purchase surface

`GET /api/v1/purchases/bills/` and `/debit-notes/` list with `status`, `supplier`,
`date_from`, `date_to`, `supply_type` and `search`. `PUT/PATCH` and `DELETE` are drafts-only.
`post` and `void` behave exactly as in §32.2, and `GET .../{id}/pdf/` prints the bill.

---

## 34. Payment endpoints — receipts, payments & allocations

**One endpoint, two directions.** A **receipt** is money coming in; a **payment** is money
going out. They are the same table and the same endpoints, separated by `payment_type`:

```
RECEIPT  (a customer pays us)    Dr Cash / Bank      Cr AR
PAYMENT  (we pay a supplier)     Dr AP               Cr Cash / Bank
```

**Allocation is the part that gives money meaning.** A posted receipt or payment has an
`amount` and an `unallocated_amount`. Money is *applied* to an invoice or a bill through an
allocation — and that is what moves the document from `POSTED` to `PARTIALLY_PAID` or `PAID`.
Money that has not been applied sits against the party as an advance, and is findable with
`?unallocated=1`.

### 34.1 Create a receipt — `POST /api/v1/payments/`

**Permission:** write role.

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `payment_type` | enum | ✅ | `RECEIPT` or `PAYMENT` |
| `payment_date` | date | ✅ | — |
| `amount` | decimal(19,4) | ✅ | Starts fully unallocated |
| `customer` | uuid | ✅ for a receipt | A receipt carries a customer |
| `supplier` | uuid | ✅ for a payment | A payment carries a supplier |
| `mode` | enum | — | `CASH`, `BANK` (default), `UPI`, `CHEQUE`, `CARD`, `OTHER` |
| `bank_account` | uuid | — | The cash/bank account that moves |
| `instrument_no` | string(64) | — | Cheque number, UTR, … |
| `reference` | string(64) | — | — |
| `narration` | text | — | — |

**A receipt carries a customer; a payment carries a supplier. Never both.** This is enforced
in the serializer: sending the wrong party for the type is stripped, and omitting the right
one is a `400`.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/payments/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"payment_type": "RECEIPT", "payment_date": "2025-04-15", "amount": "500",
       "customer": "<customer uuid>", "bank_account": "<cash account uuid>"}'
```

**Expected response — `201 Created`**

```json
{
  "id": "4d2a...",
  "number": "RV-0001",
  "payment_type": "RECEIPT",
  "customer": "b1f0...",
  "supplier": null,
  "party_name": "Sunrise Retail",
  "payment_date": "2025-04-15",
  "mode": "BANK",
  "bank_account": "...",
  "bank_account_code": "1010",
  "instrument_no": "",
  "reference": "",
  "amount": "500.0000",
  "unallocated_amount": "500.0000",
  "narration": "",
  "status": "DRAFT",
  "journal_entry": null,
  "journal_entry_number": null,
  "posted_at": null,
  "posted_by": null,
  "is_reversed": false,
  "allocations": [],
  "created_at": "2025-04-15T09:00:00Z",
  "updated_at": "2025-04-15T09:00:00Z"
}
```

**Failure cases**

| Situation | Result |
|---|---|
| `payment_type: "RECEIPT"` with no `customer` | `400` — "A receipt requires the customer paying" |
| `payment_type: "PAYMENT"` with no `supplier` | `400` — "A payment requires the supplier being paid" |
| The party belongs to another tenant | `400 invalid_party` |

**Test scenario — proves the numbering and the posting recipe**

```
GIVEN  a customer and a cash account
WHEN   I create and post a ₹500 receipt
THEN   number == "RV-0001", status == "POSTED"
       the voucher debits  Cash 500.0000  and credits  AR 500.0000

WHEN   I create a receipt with no customer
THEN   400
```

Asserted by `tests/test_payments.py::test_a_receipt_takes_the_first_number_in_the_rv_series`,
`::test_a_receipt_debits_cash_and_credits_receivables` and
`::test_a_receipt_without_a_customer_is_refused`. The outgoing direction is
`::test_a_payment_debits_payables_and_credits_bank`, whose number is `PV-0001`.

### 34.2 Allocate money to a document — `POST /api/v1/payments/{id}/allocations/`

**What it does:** applies part — or all — of a **posted** payment to one invoice (for a
receipt) or one bill (for a payment). The document's status is recomputed: fully allocated →
`PAID`, partly → `PARTIALLY_PAID`. Returns `201` with the allocation.

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `amount` | decimal(19,4) | ✅ | Cannot exceed the payment's unallocated pool **or** the document's outstanding value |
| `invoice` | uuid | — | For a receipt |
| `bill` | uuid | — | For a payment |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/payments/$PAYMENT/allocations/ \
  -H "Authorization: Bearer $ACCESS" -H "X-Organization-Id: $ORG" \
  -H "Content-Type: application/json" \
  -d '{"amount": "500", "invoice": "<invoice uuid>"}'
```

**Expected response — `201 Created`**

```json
{
  "id": "c8e1...",
  "payment": "4d2a...",
  "invoice": "7c9e...",
  "bill": null,
  "document_kind": "SALES_INVOICE",
  "document_id": "7c9e...",
  "document_number": "SI-0001",
  "document_date": "2025-04-15",
  "amount": "500.0000",
  "created_at": "2025-04-15T09:05:00Z"
}
```

`document_kind` is `SALES_INVOICE` for a receipt and `PURCHASE_BILL` for a payment.

**Failure cases:** `400 invalid_allocation` when the amount exceeds the document's
outstanding value or the payment's unallocated pool; `409 invalid_document_state` when the
payment has not been posted.

**Test scenario — proves the status machine**

```
GIVEN  a posted invoice of 1180 and a posted receipt of 500
WHEN   I allocate 500 to the invoice
THEN   201
       the invoice's status == "PARTIALLY_PAID"
       the receipt's unallocated_amount == "0.0000"

GIVEN  a posted receipt of 1180
WHEN   I allocate the full 1180
THEN   the invoice's status == "PAID"

GIVEN  a posted receipt of 2000 and an invoice of 1180
WHEN   I try to allocate 2000
THEN   400, error.code == "invalid_allocation"     ← more than the invoice is worth
```

Asserted by `tests/test_payments.py::test_a_partial_allocation_marks_the_invoice_partially_paid`,
`::test_a_full_allocation_marks_the_invoice_paid` and
`::test_an_allocation_beyond_the_invoice_is_refused`.

### 34.3 List allocations, and take money back

**List — `GET /api/v1/payments/{id}/allocations/`.** The allocations on one payment, in the
shape above.

**De-allocate — `DELETE /api/v1/payments/{id}/allocations/{allocation_id}/`.** Removes the
allocation and **returns the money to the payment's unallocated pool**; the document's status
is recomputed. `204 No Content`. An allocation id that is not on that payment → `400
invalid_allocation`. It does not silently succeed, because the id might belong to another
tenant.

**Voiding the payment releases everything.** `POST /api/v1/payments/{id}/void/` posts the
payment's reversal, and every allocation it carried is released, so the documents go back to
where they were:

```
GIVEN  a posted receipt fully allocated to an invoice, so the invoice is PAID
WHEN   I void the receipt
THEN   the receipt's status == "VOID"
       the invoice's status == "POSTED"     ← it is owed again
```

Asserted by `tests/test_payments.py::test_voiding_a_receipt_returns_the_invoice_to_posted`.

### 34.4 List payments — `GET /api/v1/payments/`

| Query parameter | Meaning |
|---|---|
| `payment_type` | `RECEIPT` / `PAYMENT` |
| `customer`, `supplier` | Party uuid |
| `status` | `DRAFT` / `POSTED` / `PARTIALLY_PAID` / `PAID` / `VOID` |
| `mode` | Payment mode |
| `date_from`, `date_to` | Inclusive payment-date window |
| `unallocated` | `1`/`true`/`True` → only payments that still have money unapplied |
| `search` | Substring over the number and the party name |

`PUT/PATCH` and `DELETE` are drafts-only, and `GET /api/v1/payments/{id}/pdf/` prints the
receipt or payment voucher together with its allocations.

---

## 35. Error codes

Every domain error returns the same envelope:

```json
{ "error": { "code": "...", "message": "...", "details": { ... } } }
```

| HTTP | `error.code` | When it happens | What to tell the client |
|---|---|---|---|
| 400 | `organization_context_required` | No `X-Organization-Id` and no default organisation | "Tell the system which company you are working on." |
| 400 | `invalid_journal_entry` | A general validation failure (duplicate code, group account, inactive account, both-sided line, zero line, negative amount, no covering period) | Varies; `details` says which line |
| 400 | `unbalanced_journal_entry` | Debits ≠ credits, or fewer than two lines | "The entry must balance" — `details.difference` shows by how much |
| 400 | `invalid_report_parameter` | A report parameter is missing or bad (e.g. `account_id` absent) | "Pick an account first." |
| 400 | `role_required` | Changing a membership without supplying `role` | "Choose a role." |
| 400 | `invalid_party` | A customer or supplier is missing, malformed, duplicates a name/GSTIN, or belongs to another tenant | "Check the party details." |
| 400 | `invalid_document` | A business document failed validation — no lines, a zero total, or an account from another tenant | Varies; `details` says which field |
| 400 | `invalid_allocation` | An allocation exceeds the payment's unallocated pool or the document's outstanding value | "That is more than is owed." |
| 400 | `invalid_tax` | A taxable line has no rate, or an HSN code names a rate that does not exist | "Set a tax rate on the line." |
| 400 | `missing_account` | A system account the posting recipe needs is absent (or inactive) in the chart of accounts — a setup problem | "Seed the default chart." |
| 401 | `invalid_credentials` | Wrong email/password, or an inactive user | "Email or password is incorrect." |
| 403 | `tenant_isolation_violation` | The header names an organisation the user is not a member of | "You do not have access to that company." |
| 405 | *(DRF default)* | `PUT`/`DELETE` on a journal entry | "Posted entries cannot be edited — reverse them." |
| 409 | `posted_entry_immutable` | An attempt to change a posted entry | — |
| 409 | `invalid_entry_state` | Posting an already-posted entry; reversing a draft, a reversal, or twice | — |
| 409 | `period_locked` | Posting or reversing into a locked/closed period | "That month is closed." |
| 409 | `invalid_document_state` | Editing or deleting something that is not a draft; posting an already-posted document; voiding twice | "That document is not editable." |
| 409 | `document_already_settled` | Voiding a document that already has payments allocated against it | "Remove the allocations first." |
| 409 | `idempotency_conflict` | Same `Idempotency-Key`, different payload | — |
| 409 | `idempotent_request_in_flight` | Same key, first request still processing | Retry shortly |
| 401 | *(DRF default)* | No/invalid `Authorization` header | "Please log in." |

Error codes are defined centrally in `apps/core/exceptions.py`, so the front end can
branch on them safely and the list above is exhaustive.

---

## 36. Running the project & the test suite

### Prerequisites

- Python (the project targets **3.10**)
- **PostgreSQL 16** running locally
- No Docker (a deliberate choice for this project)

### Setup

```bash
# 1. virtual environment
python -m venv .venv
.venv\Scripts\activate            # Windows

# 2. dependencies
pip install -r requirements/dev.txt

# 3. configuration
copy .env.example .env            # then edit the values

# 4. create the database (must match .env)
#    POSTGRES_DB=finledger  POSTGRES_USER=finledger  POSTGRES_PASSWORD=...

# 5. schema + database triggers
python manage.py migrate

# 6. run
python manage.py runserver
```

Because the ledger's guarantees live in database **triggers** and a **GiST exclusion
constraint**, `migrate` is not optional — the triggers are created by migrations
`ledger/0002_double_entry_triggers.py` and `tenants/0002_period_exclusion_constraints.py`.

> **Remember to restart `runserver`** after pulling changes to `admin.py` — a running
> instance keeps the old code.

### The test suite

```bash
pytest
```

- **138 tests**, all passing.
- `pytest.ini` sets `DJANGO_SETTINGS_MODULE = config.settings.test`.
- `pytest` is pinned to `>=8.4,<9` because pytest 9 breaks pytest-django 4.x.
- The suite runs against **PostgreSQL on purpose** — the invariants under test are
  enforced by the database engine.

| Test file | Tests | What it proves |
|---|---|---|
| `tests/test_money.py` | 7 | Money never touches a float; half-up rounding; `0.1 + 0.2 == 0.3` |
| `tests/test_ledger_engine.py` | 19 | The posting rules: balancing, account eligibility, immutability, reversal, period locking, audit rows |
| `tests/test_ledger_constraints.py` | 7 | The database itself refuses unbalanced / posted-mutation / overlapping rows |
| `tests/test_tenant_isolation.py` | 7 | One organisation cannot read another's data |
| `tests/test_api_ledger.py` | 12 | The same rules over real HTTP, through the middleware chain |
| `tests/test_reports.py` | 9 | Trial balance, general ledger, P&L, balance sheet arithmetic |
| `tests/test_parties.py` | 8 | GSTIN validation, duplicate names, soft delete, tenant gate |
| `tests/test_taxation.py` | 7 | The one GST split every document shares, plus rate windows and round-off |
| `tests/test_invoicing.py` | 12 | Invoice numbering, the journal it posts, immutability, voiding, period lock |
| `tests/test_purchases.py` | 5 | Bill numbering, the input-tax/payables recipe, the debit note mirror |
| `tests/test_payments.py` | 8 | Receipts and payments, the allocation status machine, voiding |
| `tests/test_gst_returns.py` | 4 | GST summary, GSTR-1 and GSTR-3B net the two sides correctly |
| `tests/test_reports_phase2.py` | 8 | Registers, aging buckets and the party statement agree with their documents |
| `tests/test_phase2_isolation.py` | 19 | Every Phase 2 endpoint is behind the tenant gate |
| `tests/test_membership.py` | 6 | Member invitations, the admin-issued temporary password, and self-service password change |

> **Worth saying out loud on a demo:** the Phase 2 suite caught **two real production
> bugs** before they shipped — a `select_related` that named a control account the model
> did not have (`get_party`), and a party resolver that passed a model instance where a
> tenant-scoped id was expected (`_resolve_party`). Both are the kind of fault that a
> manual click-through misses and a test does not.

### Admin site

`/admin/` is registered for **26 models across the ten apps**, with a tenant-aware base
class that lets you pick an organisation when creating a row and then fixes it
read-only on edit (because re-homing a voucher would strand its lines in another
tenant's ledger).

---

## 37. A 15-minute client demo script

A sequence that tells a story rather than dumping endpoints. Each step has a point.

| # | Do this | The point it makes |
|---|---|---|
| 1 | `POST /auth/register/` with a new company name | "One call creates your company, your user, and your admin rights — atomically." |
| 2 | `POST /financial-years/` for 1 Apr 2025 → 31 Mar 2026 | "Twelve monthly periods were created for you." |
| 3 | `GET /accounting-periods/` | Show the 12 `OPEN` months. |
| 4 | `POST /ledger/accounts/seed-defaults/` **twice** | "41 professional accounts. Click it again — created: 0. It cannot duplicate." |
| 5 | `POST /ledger/journal-entries/` — Dr 1010 / Cr 4010, ₹1,000 | "This is a sale. Note `entry_number: JV-0001`." |
| 6 | `POST` the same entry with **credit 900** | "400 — debits do not equal credits. It physically cannot be saved." |
| 7 | `POST` it again **with the same `Idempotency-Key`** | "Same response replayed. One sale in the database, not two." |
| 8 | `POST` with the same key and **₹250 instead** | "409 conflict — the key cannot be reused for different data." |
| 9 | `POST` the rent payment (10 May, ₹200) → `JV-0002` | "Now a second, unrelated transaction." |
| 10 | `GET /reports/trial-balance/` | "Cash 800, Sales 1000, Rent 200. Balanced." |
| 11 | `GET /reports/general-ledger/?account_id=<cash>` | "Every rupee that moved through cash, with a running balance." |
| 12 | `GET /reports/profit-and-loss/` | "Income 1000, expense 200, profit 800." |
| 13 | `GET /reports/balance-sheet/` | "Assets 800 = liabilities 0 + equity 800. `is_balanced: true`." |
| 14 | `PUT` a journal entry | "405. There is no edit endpoint — by design." |
| 15 | `POST /journal-entries/{id}/reverse/` | "The correction is a mirror entry. The original is untouched, forever." |
| 16 | `POST /accounting-periods/<Apr>/status/` → `LOCKED`, then try to post into April | "April is closed. The past cannot be changed." |
| 17 | `POST /gst/tax-rates/seed-defaults/` **twice** | "The five GST slabs. Click it again — created: 0." |
| 18 | `POST /parties/customers/` (GSTIN 27…), then `POST /parties/suppliers/` (GSTIN 29…) | "Two masters, two tables. The buyer's state is what decides the tax split." |
| 19 | `POST /sales/invoices/`, then `POST .../{id}/post/` | "`SI-0001`, ₹1,180 — CGST 90 + SGST 90, because buyer and seller are both in state 27." |
| 20 | `POST /purchases/bills/`, then `POST .../{id}/post/` | "`PI-0001`, IGST 180 — the supplier is in state 29. Payables are credited ₹1,180." |
| 21 | `POST /payments/` (receipt ₹500), then `POST /payments/{id}/allocations/` | "`RV-0001` applies ₹500 to the invoice — it is now `PARTIALLY_PAID`." |
| 22 | `GET /reports/sales-register/` | "The register totals equal the invoices — `SI-0001`, ₹1,180. The report agrees with the books." |
| 23 | `GET /reports/receivables-aging/` | "₹680 still outstanding, aged into a bucket. Nobody has to compute that by hand." |
| 24 | `GET /gst/summary/` then `GET /gst/gstr-1/` | "Output tax ₹180 against ITC ₹180, net ₹0 — the return is built from the same postings." |
| 25 | `GET /sales/invoices/{id}/pdf/` | "A printable tax invoice, rendered from the posted document." |
| 26 | `POST /sales/invoices/{id}/void/` | "The original voucher is still posted; a separate mirror entry reverses it." |
| 27 | Add an **Auditor** member, then have them try to post | "403 — auditors read, they do not write." |
| 28 | `GET` a report with the **other company's** id | "403 — your books and your neighbour's never touch." |
| 29 | Open `/admin/` | "And there is an operations console for your staff." |
| 30 | Run `pytest` | "138 automated tests prove all of the above, every time we change the code." |

**The one sentence to end on:**

> *Every number in this system can be traced to the entry that created it, every entry
> balances by construction, and nothing that has been posted can ever be quietly changed
> — not by a user, not by an administrator, not even by someone with direct database
> access.*

---

*End of guide. Generated from the actual source and the passing test suite — every
endpoint, field name, error code and figure above is taken from the code, not invented.*
