"""Extension points that let lower layers call into upper layers without importing them.

``core`` sits at the bottom of the dependency graph. When it, or a sibling app,
needs behavior owned by another app (resolving the active organization, seeding an
organization's owner membership), that app registers a callable here during
``AppConfig.ready()``. This keeps the app graph acyclic and makes extraction of an
app into a service a wiring change rather than a rewrite.
"""

from __future__ import annotations

from typing import Any, Callable

#: ``(user, organization_id) -> (organization, membership) | None``
TenantResolver = Callable[[Any, str], tuple[Any, Any] | None]

#: ``(organization, owner_user, role_code) -> membership``
OrganizationProvisioner = Callable[[Any, Any, str], Any]

_tenant_resolver: TenantResolver | None = None
_organization_provisioner: OrganizationProvisioner | None = None


def register_tenant_resolver(resolver: TenantResolver) -> None:
    global _tenant_resolver
    _tenant_resolver = resolver


def resolve_tenant(user: Any, organization_id: str) -> tuple[Any, Any] | None:
    """Return ``(organization, membership)`` or ``None`` when it cannot be resolved."""
    if _tenant_resolver is None:
        return None
    return _tenant_resolver(user, organization_id)


def register_organization_provisioner(provisioner: OrganizationProvisioner) -> None:
    global _organization_provisioner
    _organization_provisioner = provisioner


def provision_organization(organization: Any, owner: Any, role_code: str) -> Any:
    """Grant ``owner`` a membership on a freshly created organization."""
    if _organization_provisioner is None:  # pragma: no cover - misconfiguration guard
        raise RuntimeError(
            "No organization provisioner registered. Is apps.accounts_rbac installed?"
        )
    return _organization_provisioner(organization, owner, role_code)
