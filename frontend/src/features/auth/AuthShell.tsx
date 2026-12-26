import type { ReactNode } from "react";

import { BrandMark } from "@/components/BrandMark";

interface AuthShellProps {
  title: string;
  subtitle?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  eyebrow?: string;
}

const PILLARS = [
  { k: "Double-entry", v: "Every posting balances, always" },
  { k: "Multi-tenant", v: "One login, many client books" },
  { k: "GST-ready", v: "GSTR-1, GSTR-3B, HSN/SAC" },
];

/**
 * The unauthenticated frame: an editorial brand panel on the left, the form on
 * the right. The left panel carries the product's argument, not decoration.
 */
export function AuthShell({ title, subtitle, children, footer, eyebrow }: AuthShellProps) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.06fr_1fr]">
      {/* Brand panel */}
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-primary p-12 text-paper lg:flex">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.07]"
          style={{
            backgroundImage:
              "repeating-linear-gradient(to bottom, transparent 0, transparent 31px, #f7f5f0 31px, #f7f5f0 32px)",
          }}
        />
        <div
          className="pointer-events-none absolute -right-24 top-1/3 h-[420px] w-[420px] rounded-full opacity-25 blur-3xl"
          style={{ background: "radial-gradient(circle, #c9a227 0%, transparent 70%)" }}
        />

        <BrandMark tone="light" size="md" className="relative z-10" />

        <div className="relative z-10 max-w-lg">
          <h2 className="font-display text-[42px] font-semibold leading-[1.05] tracking-tight text-paper">
            The books,
            <br />
            kept properly.
          </h2>
          <p className="mt-5 max-w-md text-[14px] leading-relaxed text-paper/70">
            QuickFin is a double-entry accounting and taxation platform for firms that
            run several sets of books — with an immutable ledger, period locks and an audit
            trail you can hand to an auditor.
          </p>

          <dl className="mt-10 space-y-4 border-t border-paper/15 pt-6">
            {PILLARS.map((pillar, index) => (
              <div
                key={pillar.k}
                className="flex items-baseline gap-3 animate-fade-up"
                style={{ animationDelay: `${120 + index * 90}ms` }}
              >
                <dt className="w-32 shrink-0 text-[11px] font-semibold uppercase tracking-[0.16em] text-accent">
                  {pillar.k}
                </dt>
                <dd className="text-[13px] text-paper/80">{pillar.v}</dd>
              </div>
            ))}
          </dl>
        </div>

        <p className="relative z-10 text-[11px] text-paper/45">
          © {new Date().getFullYear()} QuickFin — a demonstration accounting platform.
        </p>
      </aside>

      {/* Form panel */}
      <main className="flex items-center justify-center bg-paper px-5 py-10 sm:px-8">
        <div className="w-full max-w-[26rem] animate-fade-up">
          <div className="mb-8 lg:hidden">
            <BrandMark size="md" />
          </div>

          {eyebrow && (
            <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-accent">{eyebrow}</div>
          )}
          <h1 className="font-display text-[26px] font-semibold leading-tight text-ink">{title}</h1>
          {subtitle && <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{subtitle}</p>}

          <div className="mt-7">{children}</div>

          {footer && <div className="mt-6 text-[13px] text-muted">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
