"""Abstract base models shared by every domain model."""

from __future__ import annotations

import uuid

from django.db import models
from django.utils import timezone

from apps.core.managers import AllObjectsManager, AliveManager, TenantManager


class UUIDModel(models.Model):
    """UUID primary keys.

    Sequential integer PKs leak row counts and make enumeration attacks trivial on
    a multi-tenant financial API.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, editable=False, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, editable=False)

    class Meta:
        abstract = True


class SoftDeleteMixin(models.Model):
    """Soft delete: rows are marked, never removed, so the audit trail stays intact."""

    deleted_at = models.DateTimeField(null=True, blank=True, editable=False, db_index=True)

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False):  # type: ignore[override]
        if self.deleted_at is not None:
            return
        self.deleted_at = timezone.now()
        update_fields = ["deleted_at"]
        if any(field.name == "updated_at" for field in self._meta.fields):
            update_fields.append("updated_at")
        self.save(update_fields=update_fields)

    def hard_delete(self, using=None, keep_parents=False):
        """Physically remove the row. Reserved for data repairs and test helpers."""
        return super().delete(using=using, keep_parents=keep_parents)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


class BaseModel(UUIDModel, TimeStampedModel):
    """UUID PK + timestamps + soft delete. Default for tenant-less domain models."""

    objects = AliveManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True


class TenantScopedModel(BaseModel):
    """A model that belongs to exactly one organization.

    ``on_delete=PROTECT`` is deliberate: an organization holding ledger data can
    never be hard-deleted out from under the books. Organizations use soft delete.
    """

    organization = models.ForeignKey(
        "tenants.Organization",
        on_delete=models.PROTECT,
        related_name="+",
        db_index=True,
        editable=False,
    )

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True


class SoftDeleteBaseModel(BaseModel, SoftDeleteMixin):
    """UUID PK + timestamps + soft delete, for tenant-less domain models.

    Used by ``Organization``; tenant-scoped models that need soft delete combine
    ``TenantScopedModel`` with the same ``deleted_at`` convention.
    """

    class Meta:
        abstract = True


class TenantSoftDeleteModel(SoftDeleteMixin, TenantScopedModel):
    """Tenant-scoped and soft-deletable.

    ``objects`` hides soft-deleted rows *and* pins to the active organization.
    """

    class Meta:
        abstract = True


class ImmutableModel(models.Model):
    """A model whose rows are append-only.

    Guards live in the database (triggers) as well; this is the ORM-level half so
    that mistakes surface as a clear exception rather than a silent ledger edit.
    """

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):  # type: ignore[override]
        if not self._state.adding:
            raise PermissionError(
                f"{type(self).__name__} rows are immutable and cannot be updated."
            )
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # type: ignore[override]
        raise PermissionError(f"{type(self).__name__} rows are immutable and cannot be deleted.")


class IdempotencyRecord(models.Model):
    """One claim on an ``Idempotency-Key`` for a given endpoint.

    ``response_status`` stays ``NULL`` while the request is in flight; a stored
    status means the response can be replayed verbatim on retry.
    """

    id = models.BigAutoField(primary_key=True)
    organization_id = models.UUIDField(db_index=True)
    key = models.CharField(max_length=255)
    endpoint = models.CharField(max_length=255)
    request_hash = models.CharField(max_length=64)
    response_status = models.PositiveSmallIntegerField(null=True, blank=True)
    response_body = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "core_idempotency_record"
        constraints = [
            models.UniqueConstraint(
                fields=["organization_id", "key", "endpoint"],
                name="uniq_idempotency_org_key_endpoint",
            )
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        state = "in-flight" if self.response_status is None else self.response_status
        return f"{self.endpoint} [{self.key}] -> {state}"
