"""Payments API: receipts, payments and the allocations that settle documents.

Everything the two directions share lives here; ``payment_type`` on the payload chooses
the direction. Views stay thin - every rule lives in :mod:`apps.payments.services`.
Allocation is exposed as a sub-resource of a payment, because that is what it is:
``POST /payments/{id}/allocations/`` applies money, ``DELETE`` on the same path with an
allocation id returns it.
"""

from __future__ import annotations

from typing import Any

from django.http import HttpResponse
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.constants import ORGANIZATION_HEADER
from apps.core.context import get_current_organization
from apps.core.documents import Raw, render_pdf
from apps.core.exceptions import DocumentValidationError, InvalidAllocationError
from apps.core.permissions import HasAccountingAccess
from apps.payments import selectors
from apps.payments.serializers import (
    AllocationWriteSerializer,
    DocumentPostSerializer,
    DocumentVoidSerializer,
    PaymentAllocationSerializer,
    PaymentSerializer,
    PaymentUpdateSerializer,
    PaymentWriteSerializer,
)
from apps.payments.services import (
    allocate,
    create_payment,
    deallocate,
    delete_payment,
    post_payment,
    update_payment,
    void_payment,
)
from apps.purchasing.selectors import get_purchase_bill
from apps.sales.selectors import get_sales_invoice

TENANT_HEADER_PARAM = OpenApiParameter(
    name=ORGANIZATION_HEADER,
    location=OpenApiParameter.HEADER,
    required=False,
    description="Active organization id. Required for tenant-scoped endpoints.",
)


# --- Payload translation ----------------------------------------------------------


def resolve_invoice(invoice_id):
    if not invoice_id:
        return None
    invoice = get_sales_invoice(get_current_organization().pk, invoice_id)
    if invoice is None:
        raise DocumentValidationError(
            "The sales invoice does not exist.", details={"invoice_id": str(invoice_id)}
        )
    return invoice


def resolve_bill(bill_id):
    if not bill_id:
        return None
    bill = get_purchase_bill(get_current_organization().pk, bill_id)
    if bill is None:
        raise DocumentValidationError(
            "The purchase bill does not exist.", details={"bill_id": str(bill_id)}
        )
    return bill


# --- Views ------------------------------------------------------------------------


class PaymentViewSet(viewsets.GenericViewSet):
    """Money in and money out, plus the allocations that settle invoices and bills."""

    permission_classes = [HasAccountingAccess]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        organization = get_current_organization()
        params = self.request.query_params
        return selectors.list_payments(
            organization.pk,
            payment_type=params.get("payment_type"),
            customer_id=params.get("customer"),
            supplier_id=params.get("supplier"),
            status=params.get("status"),
            mode=params.get("mode"),
            date_from=parse_date(params.get("date_from") or ""),
            date_to=parse_date(params.get("date_to") or ""),
            unallocated_only=params.get("unallocated") in {"1", "true", "True"},
            search=params.get("search"),
        )

    # --- Read -------------------------------------------------------------------

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=PaymentSerializer(many=True))
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page is not None else queryset, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=PaymentSerializer)
    def retrieve(self, request, *args, **kwargs):
        return Response(self.get_serializer(self.get_object()).data)

    # --- Write ------------------------------------------------------------------

    @extend_schema(parameters=[TENANT_HEADER_PARAM], request=PaymentWriteSerializer, responses=PaymentSerializer)
    def create(self, request, *args, **kwargs):
        serializer = PaymentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = create_payment(
            organization=get_current_organization(),
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(self.get_serializer(payment).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM], request=PaymentUpdateSerializer, responses=PaymentSerializer
    )
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        payment = self.get_object()
        serializer = PaymentUpdateSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        payment = update_payment(payment, actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(payment).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=None)
    def destroy(self, request, *args, **kwargs):
        delete_payment(self.get_object(), actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=DocumentPostSerializer,
        responses=PaymentSerializer,
        description="Post the payment: the ledger engine creates and posts the voucher.",
    )
    @action(detail=True, methods=["post"])
    def post(self, request, pk=None):
        serializer = DocumentPostSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = post_payment(
            self.get_object(), actor=request.user, **serializer.validated_data
        )
        return Response(self.get_serializer(payment).data)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=DocumentVoidSerializer,
        responses=PaymentSerializer,
        description="Void a posted payment by posting its reversal. The original is untouched.",
    )
    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        serializer = DocumentVoidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = void_payment(
            self.get_object(), actor=request.user, **serializer.validated_data
        )
        return Response(self.get_serializer(payment).data)

    # --- Allocations ------------------------------------------------------------

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=AllocationWriteSerializer,
        responses=PaymentAllocationSerializer,
        description="Apply part of a posted payment to an invoice (receipt) or bill (payment).",
    )
    @action(detail=True, methods=["get", "post"], url_path="allocations")
    def allocations(self, request, pk=None):
        payment = self.get_object()
        if request.method == "GET":
            rows = selectors.list_allocations(payment)
            return Response(PaymentAllocationSerializer(rows, many=True).data)

        serializer = AllocationWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data: dict[str, Any] = dict(serializer.validated_data)
        allocation = allocate(
            payment,
            amount=data["amount"],
            invoice=resolve_invoice(data.get("invoice")),
            bill=resolve_bill(data.get("bill")),
            actor=request.user,
        )
        return Response(
            PaymentAllocationSerializer(allocation).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        responses=None,
        description="Remove an allocation, returning the money to the payment's unallocated pool.",
    )
    @action(
        detail=True,
        methods=["delete"],
        url_path=r"allocations/(?P<allocation_id>[^/.]+)",
    )
    def deallocation(self, request, pk=None, allocation_id=None):
        payment = self.get_object()
        allocation = selectors.get_allocation(payment.organization_id, allocation_id)
        if allocation is None or str(allocation.payment_id) != str(payment.pk):
            raise InvalidAllocationError(
                "The allocation does not exist on this payment.",
                details={"allocation_id": str(allocation_id)},
            )
        deallocate(allocation, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # --- Print ------------------------------------------------------------------

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        responses=None,
        description="Download the payment as a printable receipt voucher PDF.",
    )
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        from xml.sax.saxutils import escape

        payment = self.get_object()
        organization = get_current_organization()
        party = payment.party
        title = f"{'RECEIPT' if payment.is_receipt else 'PAYMENT'} {payment.number}"

        sections: list[tuple[str, Any]] = [
            ("text", Raw(f"<b>{escape(organization.name)}</b>")),
            ("spacer", 3),
            (
                "table",
                (
                    ["Field", "Detail"],
                    [
                        ["Number", payment.number],
                        ["Date", str(payment.payment_date)],
                        ["Type", payment.get_payment_type_display()],
                        ["Party", party.name if party is not None else "-"],
                        ["Mode", payment.get_mode_display()],
                        ["Instrument no", payment.instrument_no or "-"],
                        ["Reference", payment.reference or "-"],
                        ["Amount", str(payment.amount)],
                        ["Unallocated", str(payment.unallocated_amount)],
                    ],
                ),
            ),
        ]

        rows = [
            [
                allocation.document.number if allocation.document is not None else "-",
                str(allocation.document.document_date) if allocation.document is not None else "-",
                str(allocation.amount),
            ]
            for allocation in selectors.list_allocations(payment)
        ]
        sections.append(("table", (["Document", "Date", "Allocated"], rows)))
        if payment.narration:
            sections.append(("text", f"Notes: {payment.narration}"))

        response = HttpResponse(render_pdf(title=title, sections=sections), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{payment.number}.pdf"'
        return response
