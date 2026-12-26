"""Tenant-scoped API views."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.constants import ORGANIZATION_HEADER
from apps.core.context import get_current_organization, get_current_user
from apps.core.permissions import IsOrganizationAdmin, RolePermission
from apps.tenants.models import AccountingPeriod, FinancialYear, Organization
from apps.tenants.selectors import list_organizations_for_user, list_periods
from apps.tenants.serializers import (
    AccountingPeriodSerializer,
    FinancialYearCreateSerializer,
    FinancialYearSerializer,
    OrganizationCreateSerializer,
    OrganizationSerializer,
    PeriodStatusUpdateSerializer,
)
from apps.tenants.services import (
    create_financial_year,
    create_organization,
    set_period_status,
)

TENANT_HEADER_PARAM = OpenApiParameter(
    name=ORGANIZATION_HEADER,
    location=OpenApiParameter.HEADER,
    required=False,
    description="Active organization id. Required for tenant-scoped endpoints.",
)


class OrganizationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Organizations the caller can access.

    ``list`` intentionally spans organizations - it is the workspace picker - while
    every other endpoint operates on one organization. Only list, retrieve and create
    are exposed: renaming or deleting a tenant is not a business operation, and the
    inherited update/destroy would otherwise be reachable but unimplemented.
    """

    serializer_class = OrganizationSerializer
    permission_classes = [RolePermission]

    @extend_schema(responses=OrganizationSerializer(many=True))
    def list(self, request, *args, **kwargs):
        organizations = list_organizations_for_user(get_current_user())
        serializer = OrganizationSerializer(organizations, many=True)
        return Response(serializer.data)

    def retrieve(self, request, pk=None, *args, **kwargs):
        organization = get_object_or_404(
            Organization.objects.filter(pk__in=[o.pk for o in list_organizations_for_user(request.user)]),
            pk=pk,
        )
        return Response(OrganizationSerializer(organization).data)

    @extend_schema(request=OrganizationCreateSerializer, responses=OrganizationSerializer)
    def create(self, request, *args, **kwargs):
        serializer = OrganizationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = dict(serializer.validated_data)
        parent_id = payload.pop("parent", None)
        parent = None
        if parent_id:
            parent = get_object_or_404(Organization.objects, pk=parent_id)
        organization = create_organization(
            owner=request.user, parent=parent, **payload
        )
        return Response(
            OrganizationSerializer(organization).data, status=status.HTTP_201_CREATED
        )


class FinancialYearViewSet(viewsets.ModelViewSet):
    serializer_class = FinancialYearSerializer
    permission_classes = [IsOrganizationAdmin]

    def get_queryset(self):
        organization = get_current_organization()
        return FinancialYear.objects.filter(organization=organization)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=FinancialYearCreateSerializer,
        responses=FinancialYearSerializer,
    )
    def create(self, request, *args, **kwargs):
        serializer = FinancialYearCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        financial_year = create_financial_year(
            organization=get_current_organization(), **serializer.validated_data
        )
        return Response(
            FinancialYearSerializer(financial_year).data, status=status.HTTP_201_CREATED
        )


class AccountingPeriodViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AccountingPeriodSerializer
    permission_classes = [RolePermission]
    filterset_fields = ["financial_year", "status"]

    def get_queryset(self):
        organization = get_current_organization()
        return AccountingPeriod.objects.filter(organization=organization).select_related(
            "financial_year"
        )

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=PeriodStatusUpdateSerializer,
        responses=AccountingPeriodSerializer,
        description="Lock, unlock or close a period. Locked periods reject all postings.",
    )
    @action(detail=True, methods=["post"], url_path="status",
            permission_classes=[IsOrganizationAdmin])
    def set_status(self, request, pk=None):
        period = get_object_or_404(
            AccountingPeriod.objects.filter(
                organization=get_current_organization()
            ),
            pk=pk,
        )
        serializer = PeriodStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        period = set_period_status(
            period, status=serializer.validated_data["status"], actor=request.user
        )
        return Response(AccountingPeriodSerializer(period).data)
