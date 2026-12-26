"""Authentication and membership endpoints."""

from __future__ import annotations

from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView as SimpleJWTRefreshView

from apps.accounts_rbac.models import OrganizationMembership
from apps.accounts_rbac.selectors import get_membership, list_memberships_for_user
from apps.accounts_rbac.serializers import (
    AddMemberSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    MembershipSerializer,
    RegisterSerializer,
    SwitchOrganizationSerializer,
    UserSerializer,
)
from apps.accounts_rbac.services import (
    add_membership,
    authenticate_user,
    change_membership_role,
    change_password,
    issue_tokens,
    register_user,
    revoke_refresh_token,
    switch_organization,
)
from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction
from apps.core.context import get_current_organization, require_current_organization
from apps.core.exceptions import TenantIsolationError
from apps.core.middleware import client_ip
from apps.core.permissions import IsOrganizationAdmin


@extend_schema(
    tags=["auth"],
    request=RegisterSerializer,
    responses={201: None},
    description=(
        "Self-service signup. Creates the user, their organization and a Super Admin "
        "membership, then returns a token pair."
    ),
)
class RegisterView(APIView):
    """Bootstraps the first user of a brand new workspace."""

    permission_classes = [AllowAny]
    authentication_classes: tuple = ()

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        from apps.tenants.services import create_organization

        with transaction.atomic():
            user = register_user(
                email=data["email"],
                password=data["password"],
                full_name=data["full_name"],
            )
            organization = create_organization(
                name=data["organization_name"],
                organization_type=data["organization_type"],
                owner=user,
                state_code=data.get("state_code", ""),
                gstin=data.get("gstin") or None,
            )
            user.default_organization = organization
            user.save(update_fields=["default_organization", "updated_at"])

        record_audit(
            action=AuditAction.LOGIN,
            entity_type="accounts_rbac.user",
            entity_id=user.pk,
            organization_id=organization.pk,
            entity_label=user.email,
            after={"registered": True},
        )
        memberships = list_memberships_for_user(user)
        return Response(
            {
                **issue_tokens(user),
                "user": UserSerializer(user).data,
                "organizations": MembershipSerializer(memberships, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=["auth"],
    request=LoginSerializer,
    responses={200: None},
    description="Exchange email and password for an access/refresh token pair.",
)
class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: tuple = ()

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            request=request,
        )
        user.last_login_ip = client_ip(request)
        user.save(update_fields=["last_login_ip", "updated_at"])

        memberships = list_memberships_for_user(user)
        record_audit(
            action=AuditAction.LOGIN,
            entity_type="accounts_rbac.user",
            entity_id=user.pk,
            organization_id=getattr(user.default_organization, "pk", None),
            entity_label=user.email,
        )
        return Response(
            {
                **issue_tokens(user),
                "user": UserSerializer(user).data,
                "organizations": MembershipSerializer(memberships, many=True).data,
            }
        )


class TokenRefreshView(SimpleJWTRefreshView):
    """Rotates the refresh token and blacklists the previous one."""


@extend_schema(
    tags=["auth"],
    request=LogoutSerializer,
    responses={204: None},
    description="Blacklist a refresh token so it can never be exchanged again.",
)
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        revoke_refresh_token(serializer.validated_data["refresh"])
        record_audit(
            action=AuditAction.LOGOUT,
            entity_type="accounts_rbac.user",
            entity_id=request.user.pk,
            organization_id=getattr(get_current_organization(), "id", None),
            entity_label=request.user.email,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(
    tags=["auth"],
    responses={200: None},
    description="Current user plus every organization they can switch into.",
)
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        memberships = list_memberships_for_user(request.user)
        active = get_current_organization()
        return Response(
            {
                "user": UserSerializer(request.user).data,
                "organizations": MembershipSerializer(memberships, many=True).data,
                "active_organization": str(active.id) if active else None,
            }
        )


@extend_schema(
    tags=["auth"],
    request=SwitchOrganizationSerializer,
    responses={200: None},
    description="Set the caller's default organization (used when no header is sent).",
)
class SwitchOrganizationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SwitchOrganizationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = get_membership(request.user, serializer.validated_data["organization"])
        if membership is None:
            raise TenantIsolationError("You are not a member of that organization.")
        switch_organization(request.user, membership.organization, membership)
        return Response(
            {
                "active_organization": str(membership.organization_id),
                "role": membership.role,
            }
        )


@extend_schema(
    tags=["auth"],
    request=ChangePasswordSerializer,
    responses={204: None},
    description="Change the authenticated user's own password.",
)
class ChangePasswordView(APIView):
    """Lets a member replace the temporary password an admin issued for them."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        change_password(
            request.user, new_password=serializer.validated_data["new_password"]
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MembershipViewSet(viewsets.ModelViewSet):
    """Members of the active organization. Mutations require an admin role."""

    serializer_class = MembershipSerializer
    permission_classes = [IsOrganizationAdmin]
    filterset_fields = ["role", "is_active"]

    def get_queryset(self):
        organization = get_current_organization()
        if organization is None:
            return OrganizationMembership.all_objects.none()
        return OrganizationMembership.all_objects.filter(
            organization=organization
        ).select_related("user", "organization")

    @extend_schema(request=AddMemberSerializer, responses=MembershipSerializer)
    def create(self, request, *args, **kwargs):
        organization = require_current_organization()
        serializer = AddMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        from apps.accounts_rbac.selectors import get_user_by_email

        user = get_user_by_email(data["email"])
        if user is None:
            user = register_user(
                email=data["email"],
                password=data.get("password") or _random_password(),
                full_name=data.get("full_name", ""),
            )
        membership = add_membership(
            organization=organization, user=user, role=data["role"], actor=request.user
        )
        return Response(
            MembershipSerializer(membership).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(request=AddMemberSerializer, responses=MembershipSerializer)
    def update(self, request, *args, **kwargs):
        membership = self.get_object()
        role = request.data.get("role")
        if not role:
            return Response(
                {"error": {"code": "role_required", "message": "role is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        membership = change_membership_role(membership, role=role)
        return Response(MembershipSerializer(membership).data)

    def perform_destroy(self, instance):
        """Deactivate rather than delete: the audit trail keeps referring to them."""
        before = snapshot(instance, fields=["role", "is_active"])
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])
        record_audit(
            action=AuditAction.DELETE,
            entity_type="accounts_rbac.organizationmembership",
            entity_id=instance.pk,
            organization_id=instance.organization_id,
            entity_label=str(instance),
            before=before,
            after=snapshot(instance, fields=["role", "is_active"]),
        )


def _random_password() -> str:
    import secrets

    return secrets.token_urlsafe(24)
