/**
 * The backend returns every domain failure in one envelope:
 *   { "error": { "code": "...", "message": "...", "details": { ... } } }
 * This module turns any thrown value into something a component can render,
 * and centralises the human wording for each known code (guide \u00a735).
 */

export interface ApiErrorBody {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
}

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: Record<string, unknown> | null;

  constructor(body: ApiErrorBody, status: number) {
    super(body.message || "Something went wrong.");
    this.name = "ApiError";
    this.code = body.code || "unknown_error";
    this.status = status;
    this.details = body.details ?? null;
  }
}

export function isApiError(value: unknown): value is ApiError {
  return value instanceof ApiError;
}

/**
 * Plain-language phrasing for the codes the API is documented to emit.
 * Falls back to the server's own message, which is always present.
 */
const CODE_COPY: Record<string, string> = {
  organization_context_required: "Pick a company to work on first.",
  invalid_journal_entry: "That entry is not valid.",
  unbalanced_journal_entry: "The entry must balance \u2014 debits must equal credits.",
  invalid_report_parameter: "That report needs a different filter.",
  role_required: "Choose a role.",
  invalid_party: "Check the party details.",
  invalid_document: "That document failed validation.",
  invalid_allocation: "That is more than is owed or available.",
  invalid_tax: "Set a tax rate on the line.",
  missing_account: "Seed the default chart of accounts first.",
  invalid_credentials: "Email or password is incorrect.",
  tenant_isolation_violation: "You do not have access to that company.",
  posted_entry_immutable: "Posted entries cannot be changed \u2014 reverse them instead.",
  invalid_entry_state: "That entry is not in a state that allows this.",
  period_locked: "That accounting period is closed.",
  invalid_document_state: "That document is not editable.",
  document_already_settled: "Remove the payment allocations first.",
  idempotency_conflict: "A different request already used this key.",
  idempotent_request_in_flight: "The first attempt is still processing \u2014 retry shortly.",
  token_not_valid: "Your session expired. Please sign in again.",
  not_authenticated: "Please sign in.",
  permission_denied: "You do not have permission to do that.",
};

export function errorMessage(error: unknown, fallback = "Something went wrong."): string {
  if (isApiError(error)) {
    return CODE_COPY[error.code] || error.message || fallback;
  }
  if (error instanceof Error) return error.message || fallback;
  if (typeof error === "string" && error) return error;
  return fallback;
}

export function errorCode(error: unknown): string | undefined {
  return isApiError(error) ? error.code : undefined;
}

export function errorStatus(error: unknown): number | undefined {
  return isApiError(error) ? error.status : undefined;
}

/** Field-level errors, when the server supplies `details`. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!isApiError(error) || !error.details) return {};
  const out: Record<string, string> = {};
  for (const [key, value] of Object.entries(error.details)) {
    if (typeof value === "string") out[key] = value;
    else if (Array.isArray(value)) out[key] = value.map(String).join(" ");
    else if (value && typeof value === "object") out[key] = JSON.stringify(value);
  }
  return out;
}

/** A short, stable tag for logs / toasts. */
export function errorTag(error: unknown): string {
  return errorCode(error) ?? "error";
}
