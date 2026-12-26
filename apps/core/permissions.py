"""Reusable DRF permission classes built on the request-scoped membership."""

from __future__ import annotations

from typing import Any

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.core.constants import ADMIN_ROLES, ALL_ROLES, WRITE_ROLES
from apps.core.context import get_current_membership


class IsOrganizationMember(BasePermission):
    """Actor must be an active member of the resolved organization."""

    message = "You are not a member of the active organization."

    def has_permission(self, request: Any, view: Any) -> bool:
        return get_current_membership() is not None


class RolePermission(BasePermission):
    """Role gate.

    Read access is granted to every role; writes are restricted to
    ``write_roles`` unless a subclass says otherwise.
    """

    read_roles: tuple[str, ...] = ALL_ROLES
    write_roles: tuple[str, ...] = WRITE_ROLES
    message = "Your role does not permit this action."

    def has_permission(self, request: Any, view: Any) -> bool:
        membership = get_current_membership()
        if membership is None:
            return False
        role = membership.role
        if request.method in SAFE_METHODS:
            return role in self.read_roles
        return role in self.write_roles


class HasAccountingAccess(RolePermission):
    """Default for ledger endpoints: everyone reads, writers write."""


class IsOrganizationAdmin(RolePermission):
    """Members and period locking: reserved for Super Admin and CA/Accountant."""

    read_roles = ALL_ROLES
    write_roles = ADMIN_ROLES


def roles_required(*codes: str) -> type[RolePermission]:
    """Build a permission class allowing only ``codes`` for writes."""

    return type(
        "RolesRequiredPermission",
        (RolePermission,),
        {"write_roles": tuple(codes), "read_roles": tuple(set(codes) | set(ALL_ROLES))},
    )


def read_only() -> type[RolePermission]:
    """Build a permission class that forbids all writes."""

    return type("ReadOnlyPermission", (RolePermission,), {"write_roles": ()})
