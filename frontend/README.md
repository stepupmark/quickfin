# QuickFin — Frontend

The web client for **QuickFin**, an enterprise multi-tenant accounting & taxation
platform (a Tally / Zoho Books / QuickBooks replacement for the Indian market).

It is a thin, typed, decimal-safe client over the existing Django REST backend — it
talks to the real API documented in [`../docs/FINLEDGER_GUIDE.md`](../docs/FINLEDGER_GUIDE.md)
(§22–§35) and contains **no mock data**.

---

## Quick start

The backend must be running on `http://127.0.0.1:8000` (see the repo root).

```bash
cd frontend
npm install
npm run dev
```

Then open the printed URL — http://localhost:5173 by default.

### Scripts

| Command | What it does |
| --- | --- |
| `npm run dev` | Start the Vite dev server with HMR and the `/api` proxy. |
| `npm run build` | Type-check (`tsc --noEmit`) and produce a production bundle in `dist/`. |
| `npm run preview` | Serve the built bundle (also proxies `/api`). |
| `npm run typecheck` | Type-check only. |

### Configuration

Copy [`.env.example`](.env.example) to `.env` if you need to change the defaults:

```
VITE_API_BASE_URL=/api/v1
VITE_PROXY_TARGET=http://127.0.0.1:8000
```

> **Why a proxy?** The Django backend ships without CORS middleware. The Vite dev and
> preview servers reverse-proxy `/api` to `VITE_PROXY_TARGET`, so the browser only ever
> talks to the Vite origin and there are **zero cross-origin requests** — and **zero
> backend changes**.
>
> For a production deployment, serve the static `dist/` behind a reverse proxy (nginx,
> Caddy) that forwards `/api` to the backend, and set `VITE_API_BASE_URL` accordingly.

---

## What the app does

Sign in (or sign up — registration creates a user, an organisation and a Super Admin
membership atomically), pick a company, then work the full accounting cycle:

- **Setup** — organisations, members & roles, financial years, accounting periods
  (open → soft-locked → locked → closed).
- **Masters** — chart of accounts (with "seed defaults"), customers, suppliers, GST tax
  rates, HSN/SAC codes.
- **Ledger** — journal entries: create (draft or post), post, and reverse. Posted entries
  are immutable; a reversal is a new mirror-image entry.
- **Documents** — sales invoices, credit notes, purchase bills, debit notes: draft →
  post → void, each with a downloadable PDF.
- **Money** — receipts and payments, plus allocation against open invoices/bills.
- **Reports** — day book, trial balance, general ledger, profit & loss, balance sheet,
  sales register, purchase register, receivables aging, payables aging, party statement,
  GST summary, GSTR-1 and GSTR-3B. Every report is print-friendly.

### Roles

Roles are enforced by the backend and mirrored in the UI (see `src/lib/permissions.ts`):

| Role | Can write the books | Can administer |
| --- | :---: | :---: |
| `SUPER_ADMIN` | ✅ | ✅ |
| `CA_ACCOUNTANT` | ✅ | ✅ |
| `BUSINESS_OWNER` | ✅ | — |
| `AUDITOR` | — | — |
| `VIEWER` | — | — |

Everyone can read. Write controls are hidden unless the active role allows them, and
admin-only routes render a polite refusal instead of the screen.

---

## Architecture

```
src/
├─ app/           providers, router guards, query client, sidebar nav map
├─ components/
│  ├─ ui/         the design system (Button, Card, DataTable, Dialog, Money, …)
│  ├─ common/     cross-feature building blocks (QueryBoundary, DetailList, ReportFrame, …)
│  └─ layout/     AppShell, Sidebar, OrgSwitcher, UserMenu
├─ features/      one folder per domain (auth, organisations, accounts, journal,
│                 sales, purchases, payments, reports, …) — each with its own api.ts
├─ hooks/         useListView (paging/search/sort/filters), useDebouncedValue
├─ lib/
│  ├─ api/        axios transport, domain models, query keys, auth token store
│  ├─ money.ts    decimal-safe formatting (decimal.js)
│  ├─ dates.ts    date helpers (date-fns)
│  ├─ errors.ts   server error code → human copy
│  ├─ options.ts  the single source of truth for enum labels & GST state codes
│  └─ permissions.ts
└─ styles/theme.css  Tailwind v4 `@theme` design tokens
```

### Key decisions

- **Money is never a float.** Every monetary and quantity field is a fixed-scale decimal
  **string** (`"1180.0000"`) exactly as the API returns it. Formatting, grouping
  (Indian lakh/crore) and arithmetic all go through `decimal.js` in `src/lib/money.ts`.
  IEEE-754 cannot represent `0.1`, and an accounting system that drifts by a paisa is
  worse than useless.
- **Tenancy is explicit.** The tenant is not in the JWT: every request carries an
  `X-Organization-Id` header, attached by the axios request interceptor from the active
  organisation. Switching organisations clears the entire query cache.
- **Silent, rotating token refresh.** The access token lives in memory only; the refresh
  token and active org id live in `localStorage`. On a `401` the transport refreshes once,
  **stores the rotated refresh token**, and retries the original request.
- **Idempotency by default.** A fresh `Idempotency-Key` is attached to every mutating
  request in the request interceptor, so a double-click can never create two invoices.
- **One error vocabulary.** The server's `{error:{code,message,details}}` envelope is
  unwrapped into an `ApiError`; known codes get friendly wording, and `details` becomes
  field-level form errors.
- **Route-level code splitting.** Every screen is `lazy()`-loaded, so the shell and login
  stay tiny and each feature ships in its own chunk.

### Design language — "precision instrument"

A warm paper ground, ink-blue structure and a brass accent; Fraunces for display, IBM Plex
Sans for body and IBM Plex Mono for figures (`tabular-nums`, so columns of numbers line up
like a ledger). Hairline rules, uppercase micro-labels, and an em dash where a value is
absent. Define a look with intent, not by accident.

---

## Adding a screen

1. Create `src/features/<domain>/<Name>Page.tsx` with a **default export**.
2. Register it in [`src/App.tsx`](src/App.tsx) with `lazy(() => import("…"))`, wrapped in
   `<Page>` and — for writes or admin-only screens — `<RequirePermission needs="write"|"admin">`.
3. Add a nav entry in [`src/app/nav.tsx`](src/app/nav.tsx) if it belongs in the sidebar.
4. Reuse the building blocks: `useListView` for tables, `QueryBoundary` for detail
   fetches, `DataTable` for grids, `Money` for figures, and `toast` + `errorMessage` for
   feedback. Data access belongs in that feature's `api.ts`, never in the component.
