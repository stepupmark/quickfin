"""Request-scoped context.

Middleware writes the authenticated actor and the active organization into
``contextvars``; models, managers and services read them. This is what makes
tenant isolation implicit rather than something every query must remember.
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Any

_organization: ContextVar[Any] = ContextVar("current_organization", default=None)
_membership: ContextVar[Any] = ContextVar("current_membership", default=None)
_user: ContextVar[Any] = ContextVar("current_user", default=None)
_request: ContextVar[Any] = ContextVar("current_request", default=None)
_request_id: ContextVar[str | None] = ContextVar("current_request_id", default=None)
_client_ip: ContextVar[str | None] = ContextVar("current_client_ip", default=None)

_tokens: list[Token] = []


def set_request_context(
    *,
    user: Any = None,
    organization: Any = None,
    membership: Any = None,
    request: Any = None,
    request_id: str | None = None,
    client_ip: str | None = None,
) -> None:
    """Populate the context. ``None`` values are ignored so an inner middleware
    does not wipe values set by an outer one."""
    if user is not None:
        _tokens.append(_user.set(user))
    if organization is not None:
        _tokens.append(_organization.set(organization))
    if membership is not None:
        _tokens.append(_membership.set(membership))
    if request is not None:
        _tokens.append(_request.set(request))
    if request_id is not None:
        _tokens.append(_request_id.set(request_id))
    if client_ip is not None:
        _tokens.append(_client_ip.set(client_ip))


def clear_request_context() -> None:
    """Reset every context variable. Called once, by the outermost middleware."""
    while _tokens:
        token = _tokens.pop()
        try:
            token.var.reset(token)
        except ValueError:
            # Token was created in a different context (thread/async boundary).
            token.var.set(None)


def get_current_organization() -> Any:
    return _organization.get()


def get_current_membership() -> Any:
    return _membership.get()


def get_current_user() -> Any:
    return _user.get()


def get_current_request() -> Any:
    return _request.get()


def get_request_id() -> str | None:
    return _request_id.get()


def get_client_ip() -> str | None:
    return _client_ip.get()


def get_current_role_code() -> str | None:
    membership = _membership.get()
    return getattr(membership, "role", None) if membership is not None else None


def require_current_organization() -> Any:
    """Return the active organization or fail loudly.

    Raising here (rather than silently returning an unscoped queryset) is the
    backstop that prevents a missing header from turning into a cross-tenant read.
    """
    organization = _organization.get()
    if organization is None:
        from apps.core.exceptions import MissingOrganizationContextError

        raise MissingOrganizationContextError(
            "No active organization. Send the X-Organization-Id header."
        )
    return organization
