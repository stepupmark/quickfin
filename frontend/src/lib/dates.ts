import { format, formatDistanceToNowStrict, isValid, parseISO } from "date-fns";

/** Parse an ISO date or datetime string defensively. */
export function parseDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const date = parseISO(value);
  return isValid(date) ? date : null;
}

/** "15 Apr 2025" — the house format. */
export function formatDate(value: string | null | undefined, fallback = "\u2014"): string {
  const date = parseDate(value);
  return date ? format(date, "d MMM yyyy") : fallback;
}

/** "15 April 2025" */
export function formatDateLong(value: string | null | undefined, fallback = "\u2014"): string {
  const date = parseDate(value);
  return date ? format(date, "d MMMM yyyy") : fallback;
}

/** "15 Apr 2025, 10:00" */
export function formatDateTime(value: string | null | undefined, fallback = "\u2014"): string {
  const date = parseDate(value);
  return date ? format(date, "d MMM yyyy, HH:mm") : fallback;
}

/** "2025-04-15" — the value an <input type="date"> and the API both want. */
export function toISODate(date: Date): string {
  return format(date, "yyyy-MM-dd");
}

/** "Apr 2025" — period and month labels. */
export function formatMonthYear(value: string | null | undefined, fallback = "\u2014"): string {
  const date = parseDate(value);
  return date ? format(date, "MMM yyyy") : fallback;
}

/** "3 days ago" style relative label. */
export function formatRelative(value: string | null | undefined, fallback = "\u2014"): string {
  const date = parseDate(value);
  if (!date) return fallback;
  return `${formatDistanceToNowStrict(date)} ago`;
}

/** Financial-year label from a start date, e.g. "FY 2025-26". */
export function fiscalYearLabel(startISO: string | null | undefined, fallback = "\u2014"): string {
  const date = parseDate(startISO);
  if (!date) return fallback;
  const startYear = date.getFullYear();
  const endYear = (startYear + 1) % 100;
  return `FY ${startYear}-${String(endYear).padStart(2, "0")}`;
}

/** The API renders dates as plain yyyy-MM-dd; `<input type="date">` reads the same. */
export function inputDateValue(value: string | null | undefined): string {
  const date = parseDate(value);
  return date ? toISODate(date) : "";
}

export function todayISO(): string {
  return toISODate(new Date());
}
