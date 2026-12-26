"""Customer and supplier API.

Both kinds share the same shape, so the shared behaviour lives in ``_PartyViewSet``
and each concrete viewset supplies its model, serializers and the control-account
field it accepts. The views stay thin: validation and writes belong to
:mod:`apps.parties.services`.
"""

from __future__ import annotations

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.core.constants import ORGANIZATION_HEADER
from apps.core.context import get_current_organization
from apps.core.exceptions import InvalidPartyError
from apps.core.permissions import HasAccountingAccess
from apps.ledger.selectors import get_account
from apps.parties import selectors
from apps.parties.serializers import (
    CustomerSerializer,
    CustomerUpdateSerializer,
    CustomerWriteSerializer,
    SupplierSerializer,
    SupplierUpdateSerializer,
    SupplierWriteSerializer,
)
from apps.parties.services import create_customer, create_supplier, deactivate_party, update_party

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


class _PartyViewSet(viewsets.GenericViewSet):
    """Shared list/retrieve/create/update/destroy for a party master."""

    permission_classes = [HasAccountingAccess]
    control_field: str = ""
    #: ``list_customers`` / ``list_suppliers`` in the selector module.
    list_selector: str = ""
    create_service = None
    update_serializer_class = None
    write_serializer_class = None

    def get_queryset(self):
        organization = get_current_organization()
        params = self.request.query_params
        return getattr(selectors, self.list_selector)(
            organization.pk,
            is_active=_bool_param(params.get("is_active")),
            state_code=params.get("state_code"),
            search=params.get("search"),
        )

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=None)
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page is not None else queryset, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=None)
    def retrieve(self, request, *args, **kwargs):
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], request=None, responses=None)
    def create(self, request, *args, **kwargs):
        organization = get_current_organization()
        serializer = self.write_serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        party = self.create_service(
            organization=organization,
            actor=request.user,
            **self._resolve_control_account(dict(serializer.validated_data)),
        )
        return Response(self.get_serializer(party).data, status=status.HTTP_201_CREATED)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], request=None, responses=None)
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        party = self.get_object()
        serializer = self.update_serializer_class(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        party = update_party(
            party,
            actor=request.user,
            **self._resolve_control_account(dict(serializer.validated_data)),
        )
        return Response(self.get_serializer(party).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        deactivate_party(self.get_object(), actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _resolve_control_account(self, data: dict) -> dict:
        """Turn the incoming account id into an ``Account`` of the same tenant."""
        if self.control_field not in data:
            return data
        account_id = data.pop(self.control_field)
        if not account_id:
            data[self.control_field] = None
            return data
        account = get_account(get_current_organization().pk, account_id)
        if account is None:
            raise InvalidPartyError(
                "The control account does not exist.", details={"account_id": str(account_id)}
            )
        data[self.control_field] = account
        return data


class CustomerViewSet(_PartyViewSet):
    """Buyers. Invoices debit their receivable control account."""

    serializer_class = CustomerSerializer
    write_serializer_class = CustomerWriteSerializer
    update_serializer_class = CustomerUpdateSerializer
    create_service = staticmethod(create_customer)
    control_field = "receivable_account"
    list_selector = "list_customers"


class SupplierViewSet(_PartyViewSet):
    """Sellers. Bills credit their payable control account."""

    serializer_class = SupplierSerializer
    write_serializer_class = SupplierWriteSerializer
    update_serializer_class = SupplierUpdateSerializer
    create_service = staticmethod(create_supplier)
    control_field = "payable_account"
    list_selector = "list_suppliers"
