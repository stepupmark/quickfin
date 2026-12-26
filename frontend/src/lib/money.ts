import Decimal from "decimal.js";

// Money in QuickFin is always a fixed-scale decimal string ("1180.0000").
// It is never a JS number: IEEE-754 cannot represent 0.1 exactly, and an
// accounting system that drifts by a paisa is worse than useless.
Decimal.set({ precision: 40, rounding: Decimal.ROUND_HALF_UP, toExpNeg: -30, toExpPos: 40 });

export type MoneyInput = string | number | Decimal | null | undefined;

const CURRENCY_SYMBOL = "\u20b9";

export function toDecimal(value: MoneyInput): Decimal {
  if (value === null || value === undefined || value === "") return new Decimal(0);
  if (value instanceof Decimal) return value;
  return new Decimal(value);
}

/** Group a bare integer digit string. "Indian" groups the last three then pairs. */
function groupDigits(digits: string, style: "indian" | "western"): string {
  if (style === "western") {
    return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }
  if (digits.length <= 3) return digits;
  const head = digits.slice(0, digits.length - 3);
  const tail = digits.slice(digits.length - 3);
  const groupedHead = head.replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  return `${groupedHead},${tail}`;
}

export interface FormatOptions {
  /** Decimal places to render. Default 2. */
  decimals?: number;
  /** Prefix the currency symbol. Default false. */
  symbol?: boolean;
  /** Digit grouping convention. Default "indian" (lakh/crore). */
  grouping?: "indian" | "western" | "none";
  /** Show an explicit + on positive numbers (useful for differences). */
  plusSign?: boolean;
  /** Render negatives in parentheses, as accountants do. Default false. */
  accountingNegatives?: boolean;
  /** What to render for null/undefined/empty. Default "\u2014". */
  placeholder?: string;
}

/**
 * Format a decimal string/number for display WITHOUT ever coercing to float.
 * Grouping and padding are done on the decimal string itself.
 */
export function formatDecimal(value: MoneyInput, options: FormatOptions = {}): string {
  const {
    decimals = 2,
    symbol = false,
    grouping = "indian",
    plusSign = false,
    accountingNegatives = false,
    placeholder = "\u2014",
  } = options;

  if (value === null || value === undefined || value === "") return placeholder;

  const decimal = toDecimal(value);
  const negative = decimal.isNegative();
  const fixed = decimal.abs().toFixed(decimals, Decimal.ROUND_HALF_UP);

  const [intPart, fracPart] = fixed.split(".");
  const grouped =
    grouping === "none" ? intPart : groupDigits(intPart, grouping);

  const body = fracPart ? `${grouped}.${fracPart}` : grouped;
  const sign = negative ? "\u2212" : plusSign ? "+" : "";
  const withSymbol = symbol ? `${CURRENCY_SYMBOL}${body}` : body;

  if (negative && accountingNegatives) return `(${symbol ? CURRENCY_SYMBOL : ""}${body})`;
  return `${sign}${withSymbol}`;
}

/** Currency with symbol: ₹1,180.00 */
export function formatMoney(value: MoneyInput, options: FormatOptions = {}): string {
  return formatDecimal(value, { decimals: 2, symbol: true, ...options });
}

/** Bare amount with grouping: 1,180.00 */
export function formatAmount(value: MoneyInput, options: FormatOptions = {}): string {
  return formatDecimal(value, { decimals: 2, symbol: false, ...options });
}

/** Four-decimal precision variant, for audit-style views. */
export function formatMoneyPrecise(value: MoneyInput, options: FormatOptions = {}): string {
  return formatDecimal(value, { decimals: 4, symbol: true, ...options });
}

/** Quantities: trim trailing zeros, keep up to 4 dp. "10.0000" -> "10". */
export function formatQty(value: MoneyInput, options: { placeholder?: string } = {}): string {
  if (value === null || value === undefined || value === "") return options.placeholder ?? "\u2014";
  const decimal = toDecimal(value);
  const negative = decimal.isNegative();
  const fixed = decimal.abs().toFixed(4, Decimal.ROUND_HALF_UP);
  const [intPart, fracRaw] = fixed.split(".");
  const fracPart = (fracRaw ?? "").replace(/0+$/, "");
  const grouped = groupDigits(intPart, "indian");
  const body = fracPart ? `${grouped}.${fracPart}` : grouped;
  return `${negative ? "\u2212" : ""}${body}`;
}

/** A tax rate as a percentage: "18.00%" -> "18%" / "18.5%". */
export function formatRate(value: MoneyInput): string {
  if (value === null || value === undefined || value === "") return "\u2014";
  const decimal = toDecimal(value);
  const fixed = decimal.toFixed(2, Decimal.ROUND_HALF_UP).replace(/\.?0+$/, "");
  return `${fixed === "" || fixed === "-" ? "0" : fixed}%`;
}

/** Sum decimal strings without float drift. */
export function sumDecimals(values: MoneyInput[]): Decimal {
  return values.reduce<Decimal>((acc, v) => acc.plus(toDecimal(v)), new Decimal(0));
}

/** Difference as a decimal string at 4dp — mirrors the API's details.difference. */
export function decimalString(value: MoneyInput, decimals = 4): string {
  return toDecimal(value).toFixed(decimals, Decimal.ROUND_HALF_UP);
}

export { Decimal };
