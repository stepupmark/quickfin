"""Auth and membership serializers."""

from __future__ import annotations

from rest_framework import serializers

from apps.accounts_rbac.models import OrganizationMembership, User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "is_active",
            "default_organization",
            "last_login",
            "created_at",
        ]
        read_only_fields = fields


class MembershipSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_type = serializers.CharField(
        source="organization.organization_type", read_only=True
    )
    base_currency = serializers.CharField(
        source="organization.base_currency", read_only=True
    )
    state_code = serializers.CharField(source="organization.state_code", read_only=True)

    class Meta:
        model = OrganizationMembership
        fields = [
            "id",
            "organization",
            "organization_name",
            "organization_type",
            "base_currency",
            "state_code",
            "role",
            "is_active",
            "joined_at",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(max_length=255)
    organization_name = serializers.CharField(max_length=255)
    organization_type = serializers.ChoiceField(
        choices=["STANDALONE", "CA_FIRM"], default="STANDALONE"
    )
    state_code = serializers.CharField(max_length=2, required=False, allow_blank=True)
    gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)

    def validate_email(self, value: str) -> str:
        if User.objects.filter(email=value.strip().lower()).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.strip().lower()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class SwitchOrganizationSerializer(serializers.Serializer):
    organization = serializers.UUIDField()


def check_password_strength(value: str) -> str:
    """Run Django's configured password validators, surfacing failures as a 400.

    Without this the validators raise ``django.core.exceptions.ValidationError``,
    which DRF does not translate and would surface as a 500.
    """
    if not value:
        return value
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError

    try:
        validate_password(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages)) from exc
    return value


class AddMemberSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(
        choices=OrganizationMembership._meta.get_field("role").choices
    )
    full_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        min_length=8,
        help_text=(
            "Temporary password for a brand-new account. Ignored when the email "
            "already has an account; omit it and the server generates one."
        ),
    )

    def validate_password(self, value: str) -> str:
        return check_password_strength(value)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("The current password is incorrect.")
        return value

    def validate_new_password(self, value: str) -> str:
        return check_password_strength(value)
