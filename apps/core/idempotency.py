"""Idempotency store.

Financial writes that carry an ``Idempotency-Key`` are recorded here together with
their response. A retry with the same key and byte-identical payload replays the
stored response instead of posting a second journal entry.

The row acts as a lock: it is created with a ``NULL`` ``response_status`` before the
view runs, so a concurrent duplicate sees an in-flight marker and is rejected with
409 rather than racing through.
"""

from __future__ import annotations

import dataclasses
import hashlib
from enum import Enum
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.models import IdempotencyRecord


class IdempotencyState(str, Enum):
    NEW = "new"
    IN_FLIGHT = "in_flight"
    REPLAY = "replay"
    CONFLICT = "conflict"


@dataclasses.dataclass(frozen=True)
class IdempotencyResult:
    state: IdempotencyState
    record: IdempotencyRecord | None = None


def request_fingerprint(request: Any) -> str:
    """Stable hash of method + path + query + body.

    Detects key reuse with a *different* payload, which must not silently replay a
    previous response.
    """
    digest = hashlib.sha256()
    digest.update(request.method.encode())
    digest.update(request.get_full_path().encode())
    try:
        body = request.body
    except Exception:  # pragma: no cover - body already consumed by a parser
        body = b""
    digest.update(body)
    return digest.hexdigest()


def begin_idempotent_request(
    *,
    organization_id: Any,
    key: str,
    endpoint: str,
    request_hash: str,
) -> IdempotencyResult:
    """Claim the key, or report what the previous attempt left behind."""
    existing = IdempotencyRecord.objects.filter(
        organization_id=organization_id, key=key, endpoint=endpoint
    ).first()

    if existing is not None:
        return _classify(existing, request_hash)

    try:
        with transaction.atomic():
            record = IdempotencyRecord.objects.create(
                organization_id=organization_id,
                key=key,
                endpoint=endpoint,
                request_hash=request_hash,
            )
    except IntegrityError:
        # Lost a race against a concurrent identical request.
        record = IdempotencyRecord.objects.get(
            organization_id=organization_id, key=key, endpoint=endpoint
        )
        return _classify(record, request_hash)

    return IdempotencyResult(state=IdempotencyState.NEW, record=record)


def _classify(record: IdempotencyRecord, request_hash: str) -> IdempotencyResult:
    if record.request_hash != request_hash:
        return IdempotencyResult(state=IdempotencyState.CONFLICT, record=record)
    if record.response_status is None:
        return IdempotencyResult(state=IdempotencyState.IN_FLIGHT, record=record)
    return IdempotencyResult(state=IdempotencyState.REPLAY, record=record)


def complete_idempotent_request(
    record: IdempotencyRecord, *, status_code: int, body: Any
) -> None:
    record.response_status = status_code
    record.response_body = body
    record.completed_at = timezone.now()
    record.save(update_fields=["response_status", "response_body", "completed_at"])


def release_idempotent_request(record: IdempotencyRecord) -> None:
    """Drop the claim after a failed request so the client can legitimately retry."""
    IdempotencyRecord.objects.filter(pk=record.pk).delete()
