import { cn } from "@/lib/cn";
import { formatDecimal, formatMoney, type MoneyInput } from "@/lib/money";

export interface MoneyProps {
  value: MoneyInput;
  /** Show the ₹ symbol. Default true. */
  symbol?: boolean;
  decimals?: number;
  /** Colour the figure. Debit/credit are deliberately neutral hues. */
  tone?: "none" | "debit" | "credit" | "success" | "danger" | "muted";
  /** Emphasise zero/blank as a faint em dash. */
  dimZero?: boolean;
  className?: string;
}

const TONES: Record<NonNullable<MoneyProps["tone"]>, string> = {
  none: "",
  debit: "text-debit",
  credit: "text-credit",
  success: "text-success",
  danger: "text-danger",
  muted: "text-muted",
};

/** A right-aligned, tabular figure. Never coerces the decimal string to a float. */
export function Money({ value, symbol = true, decimals = 2, tone = "none", dimZero, className }: MoneyProps) {
  const isZero = value === null || value === undefined || value === "" || /^-?0(\.0+)?$/.test(String(value));
  const text = symbol
    ? formatMoney(value, { decimals })
    : formatDecimal(value, { decimals, symbol: false });

  return (
    <span
      className={cn("figure tabular-nums", TONES[tone], dimZero && isZero && "text-faint", className)}
      title={symbol ? undefined : formatDecimal(value, { decimals: 4, symbol: false })}
    >
      {text}
    </span>
  );
}

/** A quantity figure: four decimals, trailing zeros trimmed. */
export function Quantity({ value, className }: { value: MoneyInput; className?: string }) {
  const raw = value === null || value === undefined || value === "" ? "\u2014" : String(value);
  const trimmed = raw.includes(".") ? raw.replace(/0+$/, "").replace(/\.$/, "") : raw;
  const [intPart, frac] = trimmed.split(".");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return (
    <span className={cn("figure tabular-nums", className)}>
      {frac ? `${grouped}.${frac}` : grouped}
    </span>
  );
}
