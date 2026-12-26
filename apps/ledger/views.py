"""Ledger API: chart of accounts and journal entries."""

from __future__ import annotations

from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.constants import ORGANIZATION_HEADER
from apps.core.context import get_current_organization
from apps.core.exceptions import JournalEntryValidationError
from apps.core.permissions import HasAccountingAccess
from apps.ledger.selectors import get_account, list_accounts, list_journal_entries
from apps.ledger.serializers import (
    AccountCreateSerializer,
    AccountSerializer,
    AccountUpdateSerializer,
    JournalEntryCreateSerializer,
    JournalEntryReverseSerializer,
    JournalEntrySerializer,
)
from apps.ledger.services import (
    create_account,
    create_journal_entry,
    deactivate_account,
    post_journal_entry,
    reverse_journal_entry,
    seed_chart_of_accounts,
    update_account,
)

TENANT_HEADER_PARAM = OpenApiParameter(
    name=ORGANIZATION_HEADER,
    location=OpenApiParameter.HEADER,
    required=False,
    description="Active organization id. Required for tenant-scoped endpoints.",
)


def _bool_param(value: str | None) -> bool | None:
    if value is None:
        return None
    return value.strip().lower() in {"1", "true", "yes", "on"}


class AccountViewSet(viewsets.ModelViewSet):
    """The organization's chart of accounts.

    Deleting an account soft-deletes it: posted history must keep resolving the
    account it was booked against.
    """

    serializer_class = AccountSerializer
    permission_classes = [HasAccountingAccess]

    def get_queryset(self):
        organization = get_current_organization()
        params = self.request.query_params
        return list_accounts(
            organization.pk,
            account_type=params.get("account_type"),
            is_group=_bool_param(params.get("is_group")),
            is_active=_bool_param(params.get("is_active")),
            search=params.get("search"),
        )

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=AccountCreateSerializer,
        responses=AccountSerializer,
    )
    def create(self, request, *args, **kwargs):
        organization = get_current_organization()
        serializer = AccountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data["parent"] = self._resolve_account(data.pop("parent", None))
        account = create_account(organization=organization, actor=request.user, **data)
        return Response(AccountSerializer(account).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=AccountUpdateSerializer,
        responses=AccountSerializer,
    )
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        account = self.get_object()
        serializer = AccountUpdateSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if "parent" in data:
            data["parent"] = self._resolve_account(data["parent"])
        account = update_account(account, actor=request.user, **data)
        return Response(AccountSerializer(account).data)

    def destroy(self, request, *args, **kwargs):
        account = self.get_object()
        deactivate_account(account, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=None,
        responses=AccountSerializer(many=True),
        description="Seed the default chart of accounts. Existing codes are left alone.",
    )
    @action(detail=False, methods=["post"], url_path="seed-defaults")
    def seed_defaults(self, request):
        created = seed_chart_of_accounts(get_current_organization(), actor=request.user)
        return Response(
            {
                "created": len(created),
                "accounts": AccountSerializer(created, many=True).data,
            }
        )

    @staticmethod
    def _resolve_account(account_id):
        if not account_id:
            return None
        account = get_account(get_current_organization().pk, account_id)
        if account is None:
            raise JournalEntryValidationError(
                "The parent account does not exist.", details={"parent": str(account_id)}
            )
        return account


class JournalEntryViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Journal entries: create, list, post and reverse.

    There is no update or delete. A posted entry is corrected by reversing it, which
    is the only operation that keeps a double-entry ledger auditable.
    """

    serializer_class = JournalEntrySerializer
    permission_classes = [HasAccountingAccess]

    def get_queryset(self):
        organization = get_current_organization()
        params = self.request.query_params
        return list_journal_entries(
            organization.pk,
            status=params.get("status"),
            voucher_type=params.get("voucher_type"),
            date_from=parse_date(params.get("date_from") or ""),
            date_to=parse_date(params.get("date_to") or ""),
            account_id=params.get("account_id"),
            search=params.get("search"),
        )

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=JournalEntryCreateSerializer,
        responses=JournalEntrySerializer,
        description=(
            "Create a journal entry. Balanced lines are required; posting is atomic "
            "with creation unless ``post`` is false. Send an ``Idempotency-Key`` header "
            "so a retry replays instead of double-posting."
        ),
    )
    def create(self, request, *args, **kwargs):
        serializer = JournalEntryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = create_journal_entry(
            organization=get_current_organization(),
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(JournalEntrySerializer(entry).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=None,
        responses=JournalEntrySerializer,
        description="Post a draft entry. A posted entry can never be edited again.",
    )
    @action(detail=True, methods=["post"])
    def post(self, request, pk=None):
        entry = post_journal_entry(self.get_object(), actor=request.user)
        return Response(JournalEntrySerializer(entry).data)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=JournalEntryReverseSerializer,
        responses=JournalEntrySerializer,
        description="Reverse a posted entry by posting its mirror image.",
    )
    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        serializer = JournalEntryReverseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reversal = reverse_journal_entry(
            self.get_object(), actor=request.user, **serializer.validated_data
        )
        return Response(JournalEntrySerializer(reversal).data, status=status.HTTP_201_CREATED)
