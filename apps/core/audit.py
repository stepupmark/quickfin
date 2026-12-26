"""Audit logging model and helpers.

``AuditLog`` is append-only by construction: the ``save``/``delete`` overrides make
any mutation attempt explode, and the table is intended to be granted INSERT-only
to the application role in production.
"""

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from typing import Any, Iterable

from django.db import models

from apps.core.constants import AuditAction
from apps.core.context import (
    get_client_ip,
    get_current_organization,
    get_current_user,
    get_request_id,
)

#: Never worth storing in a diff - they change on every save or are secret.
_IGNORED_FIELDS = frozenset({"created_at", "updated_at", "deleted_at", "password"})


class AuditLog(models.Model):
    """An immutable record of one state-changing action."""

    id = models.BigAutoField(primary_key=True)
    # Nullable because authentication events (login, organization switch) can
    # occur before, or without, an organization context.
    organization_id = models.UUIDField(null=True, blank=True, db_index=True)
    actor_user_id = models.UUIDField(null=True, blank=True, db_index=True)
    actor_email = models.EmailField(blank=True, default="")
    actor_ip = models.GenericIPAddressField(null=True, blank=True)
    actor_user_agent = models.TextField(blank=True, default="")
    action = models.CharField(max_length=32, choices=AuditAction.choices)
    entity_type = models.CharField(max_length=64)
    entity_id = models.CharField(max_length=64)
    entity_label = models.CharField(max_length=255, blank=True, default="")
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    diff = models.JSONField(null=True, blank=True)
    request_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    idempotency_key = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "core_audit_log"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["organization_id", "entity_type", "entity_id"],
                name="audit_org_entity_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"], name="audit_org_created_idx"
            ),
            models.Index(
                fields=["organization_id", "actor_user_id"], name="audit_org_actor_idx"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.action} {self.entity_type}:{self.entity_id}"

    def save(self, *args, **kwargs):  # type: ignore[override]
        if not self._state.adding:
            raise PermissionError("AuditLog rows are immutable and cannot be updated.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):  # type: ignore[override]
        raise PermissionError("AuditLog rows are immutable and cannot be deleted.")


# --- Serialisation helpers -------------------------------------------------------


def json_safe(value: Any) -> Any:
    """Convert a Python value into something ``JSONField`` accepts."""
    if isinstance(value, decimal.Decimal):
        return format(value, "f")
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, dt.timedelta):
        return value.total_seconds()
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    if isinstance(value, models.Model):
        return str(value.pk)
    return value


def snapshot(instance: models.Model, fields: Iterable[str] | None = None) -> dict[str, Any]:
    """Capture a JSON-safe dict of a model instance for before/after comparison."""
    names = fields if fields is not None else [f.name for f in instance._meta.concrete_fields]
    return {
        name: json_safe(getattr(instance, name, None))
        for name in names
        if name not in _IGNORED_FIELDS
    }


def build_diff(
    before: dict[str, Any] | None, after: dict[str, Any] | None
) -> dict[str, Any] | None:
    """Return only changed fields as ``{field: {"from": x, "to": y}}``."""
    if before is None and after is None:
        return None
    if before is None:
        return {"created": after}
    if after is None:
        return {"deleted": before}
    diff = {
        key: {"from": before.get(key), "to": after.get(key)}
        for key in sorted(set(before) | set(after))
        if before.get(key) != after.get(key)
    }
    return diff or None


def record_audit(
    *,
    action: str,
    entity_type: str,
    entity_id: Any,
    organization_id: Any = None,
    entity_label: str = "",
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    actor: Any = None,
    request: Any = None,
    idempotency_key: str = "",
) -> AuditLog:
    """Write one audit row, filling actor/request metadata from the request context."""
    if actor is None:
        actor = get_current_user()
    if organization_id is None:
        organization = get_current_organization()
        organization_id = getattr(organization, "id", None)

    user_agent = ""
    if request is not None:
        user_agent = (request.META.get("HTTP_USER_AGENT") or "")[:500]

    return AuditLog.objects.create(
        organization_id=organization_id,
        actor_user_id=getattr(actor, "id", None),
        actor_email=getattr(actor, "email", "") or "",
        actor_ip=get_client_ip(),
        actor_user_agent=user_agent,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        entity_label=entity_label[:255],
        before=json_safe(before) if before is not None else None,
        after=json_safe(after) if after is not None else None,
        diff=json_safe(build_diff(before, after)),
        request_id=get_request_id() or "",
        idempotency_key=idempotency_key,
    )


def record_audit_for_instance(
    instance: models.Model,
    *,
    action: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    entity_label: str = "",
    organization_id: Any = None,
    idempotency_key: str = "",
) -> AuditLog:
    """Convenience wrapper deriving entity metadata from a model instance."""
    meta = instance._meta
    return record_audit(
        action=action,
        entity_type=f"{meta.app_label}.{meta.model_name}",
        entity_id=instance.pk,
        organization_id=organization_id or getattr(instance, "organization_id", None),
        entity_label=entity_label or str(instance),
        before=before,
        after=after,
        idempotency_key=idempotency_key,
    )
