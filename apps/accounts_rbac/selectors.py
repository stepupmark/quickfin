"""Read-only queries for accounts and RBAC."""

from __future__ import annotations

import uuid

from apps.accounts_rbac.models import OrganizationMembership, User


def get_user_by_email(email: str) -> User | None:
    return User.objects.filter(email=email.strip().lower()).first()


def list_memberships_for_user(user) -> list[OrganizationMembership]:
    """Active memberships, including those on client organizations of a CA firm."""
    if user is None or not getattr(user, "is_authenticated", False):
        return []
    direct = list(
        OrganizationMembership.all_objects.filter(user=user, is_active=True).select_related(
            "organization"
        )
    )
    firm_ids = {
        m.organization_id for m in direct if m.organization.organization_type == "CA_FIRM"
    }
    if not firm_ids:
        return direct

    client_memberships = OrganizationMembership.all_objects.filter(
        organization__parent_id__in=firm_ids, is_active=True
    ).select_related("organization")
    known = {m.organization_id for m in direct}
    return direct + [m for m in client_memberships if m.organization_id not in known]


def get_membership(user, organization_id) -> OrganizationMembership | None:
    return (
        OrganizationMembership.all_objects.filter(
            user=user, organization_id=_as_uuid(organization_id), is_active=True
        )
        .select_related("organization")
        .first()
    )


def resolve_organization_for_user(user, organization_id: str = "") -> tuple | None:
    """Resolve ``(organization, membership)`` for the tenant middleware.

    With no explicit id, falls back to the user's default organization, then to their
    first membership. Returns ``None`` when the user cannot reach the organization -
    the middleware turns that into a 403 when an id was explicitly requested.
    """
    memberships = list_memberships_for_user(user)
    if not memberships:
        return None

    if not organization_id:
        preferred = getattr(user, "default_organization", None)
        if preferred is not None:
            match = next(
                (m for m in memberships if m.organization_id == preferred.id), None
            )
            if match is not None:
                return match.organization, match
        membership = memberships[0]
        return membership.organization, membership

    target = _as_uuid(organization_id)
    match = next((m for m in memberships if m.organization_id == target), None)
    if match is None:
        return None
    organization = match.organization
    if not organization.is_active or organization.deleted_at is not None:
        return None
    return organization, match


def _as_uuid(value):
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))
