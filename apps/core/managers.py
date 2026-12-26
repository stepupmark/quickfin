"""Managers and querysets for tenant scoping and soft deletion."""

from __future__ import annotations

from typing import Any

from django.db import models

from apps.core.context import get_current_organization


def _organization_id(value: Any) -> Any:
    return getattr(value, "id", value)


class SoftDeleteQuerySet(models.QuerySet):
    def alive(self) -> "SoftDeleteQuerySet":
        return self.filter(deleted_at__isnull=True)

    def dead(self) -> "SoftDeleteQuerySet":
        return self.filter(deleted_at__isnull=False)

    def hard_delete(self) -> tuple[int, dict[str, int]]:
        return super().delete()


class AliveManager(models.Manager):
    """Default manager: hides soft-deleted rows and, when enabled, pins the query
    to the request-bound organization.

    Organization scoping happens at the queryset level so that a missing
    ``.filter(organization=...)`` cannot silently leak another tenant's data.
    Code that legitimately needs cross-tenant access uses ``all_objects``.
    """

    scope_to_organization: bool = False

    def get_queryset(self) -> models.QuerySet:
        queryset = super().get_queryset()
        if hasattr(self.model, "deleted_at"):
            queryset = queryset.filter(deleted_at__isnull=True)
        if self.scope_to_organization:
            organization = get_current_organization()
            if organization is not None:
                queryset = queryset.filter(organization_id=_organization_id(organization))
        return queryset


class TenantManager(AliveManager):
    """Tenant-scoped queryset with implicit organization filtering."""

    scope_to_organization = True


class AllObjectsManager(models.Manager):
    """Unfiltered escape hatch: includes soft-deleted rows and every organization.

    Every use of this manager is a deliberate decision and should be justified -
    reporting backfills, audit reads, admin tooling, data migrations.
    """
