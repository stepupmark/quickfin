"""Request pipeline: request context, tenant resolution, idempotent replay.

Three middlewares run in a fixed order (see ``INSTALLED_APPS``/``MIDDLEWARE``):

1. ``RequestContextMiddleware`` - assigns a request id, records the caller IP and
   owns the ``contextvars`` lifecycle. It is the *only* place context is cleared.
2. ``TenantMiddleware`` - authenticates the caller, resolves the active
   organization from ``X-Organization-Id`` and pins it into the context.
3. ``IdempotencyMiddleware`` - replays the stored response for retried financial
   writes that carry an ``Idempotency-Key``.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Callable

from django.http import JsonResponse
from rest_framework.settings import api_settings

from apps.core.constants import IDEMPOTENCY_HEADER, ORGANIZATION_HEADER, REQUEST_ID_HEADER
from apps.core.context import (
    clear_request_context,
    get_current_organization,
    get_current_user,
    set_request_context,
)
from apps.core.exceptions import DomainError, TenantIsolationError
from apps.core.hooks import resolve_tenant
from apps.core.idempotency import (
    IdempotencyState,
    begin_idempotent_request,
    complete_idempotent_request,
    release_idempotent_request,
    request_fingerprint,
)

logger = logging.getLogger(__name__)

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


def client_ip(request: Any) -> str | None:
    """Best-effort caller IP, honouring the first hop of ``X-Forwarded-For``."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def authenticate_request(request: Any) -> Any:
    """Authenticate a raw Django request ahead of DRF's view dispatch.

    Middleware runs before the view, where DRF has not yet resolved ``request.user``
    from the ``Authorization`` header. Tenant scoping and idempotency both need the
    actor, so the configured authenticators are executed explicitly here. Failures
    are swallowed: the view still produces the canonical 401/403 response.
    """
    existing = getattr(request, "user", None)
    if existing is not None and getattr(existing, "is_authenticated", False):
        return existing

    for authenticator_cls in api_settings.DEFAULT_AUTHENTICATION_CLASSES:
        try:
            result = authenticator_cls().authenticate(request)
        except Exception as exc:  # noqa: BLE001 - delegated to the view for the real error
            logger.debug("Pre-view authentication attempt failed: %s", exc)
            continue
        if result is not None:
            request.user, request.auth = result
            return request.user
    return existing


def domain_error_response(exc: DomainError) -> JsonResponse:
    return JsonResponse(
        {"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        status=exc.status_code,
    )


class RequestContextMiddleware:
    """Assigns a correlation id and owns the context lifecycle."""

    def __init__(self, get_response: Callable[[Any], Any]) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> Any:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        request.request_id = request_id
        set_request_context(
            request_id=request_id,
            client_ip=client_ip(request),
            request=request,
        )
        try:
            response = self.get_response(request)
        finally:
            clear_request_context()
        response[REQUEST_ID_HEADER] = request_id
        return response


class TenantMiddleware:
    """Resolves and pins the active organization for authenticated requests."""

    def __init__(self, get_response: Callable[[Any], Any]) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> Any:
        user = authenticate_request(request)
        organization = None
        membership = None

        if user is not None and getattr(user, "is_authenticated", False):
            requested_org = (
                request.headers.get(ORGANIZATION_HEADER)
                or request.GET.get("organization_id")
                or ""
            )
            try:
                resolved = resolve_tenant(user, str(requested_org))
                if resolved is None and requested_org:
                    raise TenantIsolationError(
                        "You are not a member of the requested organization.",
                        details={"organization_id": requested_org},
                    )
                if resolved is not None:
                    organization, membership = resolved
            except DomainError as exc:
                return domain_error_response(exc)

            request.organization = organization
            request.organization_id = str(organization.id) if organization else ""
            set_request_context(
                user=user, organization=organization, membership=membership
            )

        return self.get_response(request)


class IdempotencyMiddleware:
    """Guards financial writes against duplicate submission on retry.

    A claim row is written before the view executes, so a concurrent duplicate is
    rejected with 409 instead of racing into a second journal entry. Non-2xx
    responses release the claim, letting the client legitimately retry.
    """

    def __init__(self, get_response: Callable[[Any], Any]) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> Any:
        if request.method in _SAFE_METHODS:
            return self.get_response(request)

        key = request.headers.get(IDEMPOTENCY_HEADER)
        organization = get_current_organization()
        user = get_current_user()
        if not key or organization is None or user is None:
            return self.get_response(request)

        result = begin_idempotent_request(
            organization_id=organization.id,
            key=key,
            endpoint=request.path,
            request_hash=request_fingerprint(request),
        )

        if result.state is IdempotencyState.REPLAY:
            record = result.record
            return JsonResponse(
                record.response_body, status=record.response_status, safe=False
            )
        if result.state is IdempotencyState.IN_FLIGHT:
            return JsonResponse(
                {
                    "error": {
                        "code": "idempotent_request_in_flight",
                        "message": "An identical request is still being processed.",
                        "details": {"idempotency_key": key},
                    }
                },
                status=409,
            )
        if result.state is IdempotencyState.CONFLICT:
            return JsonResponse(
                {
                    "error": {
                        "code": "idempotency_conflict",
                        "message": (
                            "This Idempotency-Key was already used with a different payload."
                        ),
                        "details": {"idempotency_key": key},
                    }
                },
                status=409,
            )

        response = self.get_response(request)

        if 200 <= response.status_code < 300:
            complete_idempotent_request(
                result.record,
                status_code=response.status_code,
                body=_decode_body(response),
            )
        else:
            release_idempotent_request(result.record)
        return response


def _decode_body(response: Any) -> Any:
    if getattr(response, "streaming", False):
        return None
    content = getattr(response, "content", b"") or b""
    if not content:
        return None
    try:
        return json.loads(content)
    except (ValueError, TypeError):
        return None
