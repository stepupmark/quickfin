/**
 * Idempotency keys for financial writes. The backend replays the original
 * response when the same key and payload arrive again, so a flaky network or a
 * double-click cannot post the same voucher twice.
 */
export function newIdempotencyKey(prefix = "ui"): string {
  const uuid =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  return `${prefix}-${uuid}`;
}
