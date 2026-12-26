"""Users, organization memberships and roles."""

from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

from apps.core.constants import RoleCode
from apps.core.models import BaseModel, TimeStampedModel, UUIDModel


class UserManager(BaseUserManager):
    """Email-identified users. Email is the natural key, not a username."""

    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email: str, password: str, **extra):
        extra.update(is_staff=True, is_superuser=True, is_active=True)
        return self._create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, UUIDModel, TimeStampedModel):
    """An authenticated actor.

    Users are global identities; what they may do is decided per organization by
    ``OrganizationMembership``. That is what allows one CA to serve many clients.
    """

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True, default="")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    default_organization = models.ForeignKey(
        "tenants.Organization",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "accounts_rbac_user"
        ordering = ["full_name"]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.email

    @property
    def display_name(self) -> str:
        return self.full_name or self.email


class OrganizationMembership(BaseModel):
    """Grants one user one role inside one organization."""

    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(
        max_length=32, choices=RoleCode.choices, default=RoleCode.BUSINESS_OWNER
    )
    is_active = models.BooleanField(default=True)
    invited_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_rbac_membership"
        ordering = ["organization__name", "user__full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"], name="uniq_membership_org_user"
            )
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.user_id} @ {self.organization_id} as {self.role}"

    @property
    def can_write(self) -> bool:
        from apps.core.constants import WRITE_ROLES

        return self.role in WRITE_ROLES

    @property
    def can_administer(self) -> bool:
        from apps.core.constants import ADMIN_ROLES

        return self.role in ADMIN_ROLES
