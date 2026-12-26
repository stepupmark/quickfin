"""Authentication and membership write operations."""

from __future__ import annotations

from django.contrib.auth import authenticate
from django.db import transaction
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction, RoleCode
from apps.core.exceptions import DomainError
from apps.accounts_rbac.models import OrganizationMembership, User


class InvalidCredentialsError(DomainError):
    status_code = 401
    code = "invalid_credentials"
    default_message = "Email or password is incorrect."


def register_user(*, email: str, password: str, full_name: str = "", **extra) -> User:
    """Create a user. Password policy is enforced by Django's validators."""
    from django.contrib.auth.password_validation import validate_password

    email = email.strip().lower()
    validate_password(password)
    return User.objects.create_user(email=email, password=password, full_name=full_name, **extra)


def authenticate_user(*, email: str, password: str, request=None) -> User:
    user = authenticate(request=request, username=email.strip().lower(), password=password)
    if user is None:
        raise InvalidCredentialsError()
    if not user.is_active:
        raise InvalidCredentialsError("This user account is inactive.")
    return user


@transaction.atomic
def change_password(user, *, new_password: str) -> None:
    """Rotate the caller's own password.

    The counterpart to an admin issuing a temporary password when adding a member:
    the member signs in with it and immediately replaces it with one only they know.
    """
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    record_audit(
        action=AuditAction.UPDATE,
        entity_type="accounts_rbac.user",
        entity_id=user.pk,
        organization_id=getattr(user.default_organization, "pk", None),
        entity_label=user.email,
        after={"password_changed": True},
    )


def provision_organization_owner(organization, owner, role_code: str):
    """Extension hook: called by ``tenants.create_organization`` with an owner."""
    return add_membership(
        organization=organization, user=owner, role=role_code, actor=owner
    )


@transaction.atomic
def add_membership(
    *, organization, user, role: str = RoleCode.BUSINESS_OWNER, actor=None
) -> OrganizationMembership:
    membership, created = OrganizationMembership.all_objects.get_or_create(
        organization=organization,
        user=user,
        defaults={"role": role, "invited_by": actor},
    )
    if not created and membership.role != role:
        membership.role = role
        membership.is_active = True
        membership.save(update_fields=["role", "is_active", "updated_at"])

    record_audit(
        action=AuditAction.CREATE if created else AuditAction.UPDATE,
        entity_type="accounts_rbac.organizationmembership",
        entity_id=membership.pk,
        organization_id=organization.pk,
        entity_label=f"{user.email} as {role}",
        after=snapshot(membership, fields=["role", "is_active"]),
    )
    return membership


@transaction.atomic
def change_membership_role(
    membership: OrganizationMembership, *, role: str
) -> OrganizationMembership:
    valid_roles = {choice.value for choice in RoleCode}
    if role not in valid_roles:
        raise DomainError(
            f"'{role}' is not a valid role.",
            details={"valid_roles": sorted(valid_roles)},
        )
    before = snapshot(membership, fields=["role", "is_active"])
    membership.role = role
    membership.save(update_fields=["role", "updated_at"])
    record_audit(
        action=AuditAction.UPDATE,
        entity_type="accounts_rbac.organizationmembership",
        entity_id=membership.pk,
        organization_id=membership.organization_id,
        entity_label=str(membership),
        before=before,
        after=snapshot(membership, fields=["role", "is_active"]),
    )
    return membership


@transaction.atomic
def switch_organization(user, organization, membership) -> None:
    """Remember the user's chosen organization as their default and audit the switch."""
    if user.default_organization_id != organization.pk:
        user.default_organization = organization
        user.save(update_fields=["default_organization", "updated_at"])
    record_audit(
        action=AuditAction.SWITCH_ORGANIZATION,
        entity_type="tenants.organization",
        entity_id=organization.pk,
        organization_id=organization.pk,
        entity_label=organization.name,
        after={"role": membership.role},
    )


def issue_tokens(user) -> dict:
    """Mint an access/refresh pair with the claims the frontend needs up front."""
    refresh = RefreshToken.for_user(user)
    refresh["email"] = user.email
    refresh["full_name"] = user.full_name
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def revoke_refresh_token(raw_token: str) -> None:
    """Blacklist a refresh token on logout. Unknown tokens are ignored."""
    from rest_framework_simplejwt.exceptions import TokenError
    from rest_framework_simplejwt.tokens import RefreshToken as Rt

    try:
        Rt(raw_token).blacklist()
    except TokenError:
        return
