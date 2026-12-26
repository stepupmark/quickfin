"""GST master API: tax rates and HSN/SAC codes.

Reads are open to every role; writes are restricted to Super Admin and CA/Accountant
because a change here re-prices every future document.
"""

from __future__ import annotations

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.constants import ORGANIZATION_HEADER
from apps.core.context import get_current_organization
from apps.core.exceptions import TaxConfigurationError
from apps.core.permissions import IsOrganizationAdmin
from apps.taxation import selectors
from apps.taxation.serializers import (
    HSNCodeSerializer,
    HSNCodeUpdateSerializer,
    HSNCodeWriteSerializer,
    TaxRateSerializer,
    TaxRateUpdateSerializer,
    TaxRateWriteSerializer,
)
from apps.taxation.services import (
    create_hsn_code,
    create_tax_rate,
    deactivate_hsn_code,
    deactivate_tax_rate,
    seed_default_tax_rates,
    update_hsn_code,
    update_tax_rate,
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


class TaxRateViewSet(viewsets.GenericViewSet):
    """GST rates, with their CGST/SGST/IGST splits."""

    serializer_class = TaxRateSerializer
    permission_classes = [IsOrganizationAdmin]

    def get_queryset(self):
        return selectors.list_tax_rates(
            get_current_organization().pk,
            is_active=_bool_param(self.request.query_params.get("is_active")),
            search=self.request.query_params.get("search"),
        )

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page is not None else queryset, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=TaxRateWriteSerializer, responses=TaxRateSerializer)
    def create(self, request, *args, **kwargs):
        serializer = TaxRateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rate = create_tax_rate(
            organization=get_current_organization(),
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(TaxRateSerializer(rate).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=TaxRateUpdateSerializer, responses=TaxRateSerializer)
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        rate = self.get_object()
        serializer = TaxRateUpdateSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        rate = update_tax_rate(rate, actor=request.user, **serializer.validated_data)
        return Response(TaxRateSerializer(rate).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        deactivate_tax_rate(self.get_object(), actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        request=None,
        responses=TaxRateSerializer(many=True),
        description="Seed the standard slabs (0/5/12/18/28%). Existing rates are left alone.",
    )
    @action(detail=False, methods=["post"], url_path="seed-defaults")
    def seed_defaults(self, request):
        created = seed_default_tax_rates(get_current_organization(), actor=request.user)
        return Response(
            {"created": len(created), "tax_rates": TaxRateSerializer(created, many=True).data}
        )


class HSNCodeViewSet(viewsets.GenericViewSet):
    """HSN (goods) and SAC (services) codes."""

    serializer_class = HSNCodeSerializer
    permission_classes = [IsOrganizationAdmin]

    def get_queryset(self):
        params = self.request.query_params
        return selectors.list_hsn_codes(
            get_current_organization().pk,
            code_type=params.get("code_type"),
            is_active=_bool_param(params.get("is_active")),
            search=params.get("search"),
        )

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page is not None else queryset, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=HSNCodeWriteSerializer, responses=HSNCodeSerializer)
    def create(self, request, *args, **kwargs):
        serializer = HSNCodeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data["default_tax_rate"] = self._resolve_rate(data.get("default_tax_rate"))
        hsn = create_hsn_code(
            organization=get_current_organization(), actor=request.user, **data
        )
        return Response(HSNCodeSerializer(hsn).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=HSNCodeUpdateSerializer, responses=HSNCodeSerializer)
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        hsn = self.get_object()
        serializer = HSNCodeUpdateSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if "default_tax_rate" in data:
            data["default_tax_rate"] = self._resolve_rate(data["default_tax_rate"])
        hsn = update_hsn_code(hsn, actor=request.user, **data)
        return Response(HSNCodeSerializer(hsn).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        deactivate_hsn_code(self.get_object(), actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _resolve_rate(rate_id):
        if not rate_id:
            return None
        rate = selectors.get_tax_rate(get_current_organization().pk, rate_id)
        if rate is None:
            raise TaxConfigurationError(
                "The default tax rate does not exist.", details={"tax_rate_id": str(rate_id)}
            )
        return rate
