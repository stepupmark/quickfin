"""Sales API: invoices and credit notes.

The two documents share one lifecycle, so the plumbing lives in ``_SalesDocumentViewSet``
and each concrete viewset points it at a model, a pair of serializers and the services
that own the writes. Views stay thin: every rule lives in :mod:`apps.sales.services`.
"""

from __future__ import annotations

from typing import Callable

from django.http import HttpResponse
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.constants import ORGANIZATION_HEADER
from apps.core.context import get_current_organization
from apps.core.exceptions import DocumentValidationError, InvalidPartyError
from apps.core.permissions import HasAccountingAccess
from apps.ledger.selectors import get_account
from apps.parties.selectors import get_customer
from apps.sales import selectors
from apps.sales.renderers import render_document_pdf
from apps.sales.serializers import (
    CreditNoteSerializer,
    CreditNoteUpdateSerializer,
    CreditNoteWriteSerializer,
    DocumentPostSerializer,
    DocumentVoidSerializer,
    SalesInvoiceSerializer,
    SalesInvoiceUpdateSerializer,
    SalesInvoiceWriteSerializer,
)
from apps.sales.services import (
    create_credit_note,
    create_sales_invoice,
    delete_credit_note,
    delete_sales_invoice,
    post_credit_note,
    post_sales_invoice,
    update_credit_note,
    update_sales_invoice,
    void_credit_note,
    void_sales_invoice,
)

TENANT_HEADER_PARAM = OpenApiParameter(
    name=ORGANIZATION_HEADER,
    location=OpenApiParameter.HEADER,
    required=False,
    description="Active organization id. Required for tenant-scoped endpoints.",
)


# --- Payload translation ----------------------------------------------------------


def resolve_customer(customer_id):
    customer = get_customer(get_current_organization().pk, customer_id)
    if customer is None:
        raise InvalidPartyError(
            "The customer does not exist.", details={"customer_id": str(customer_id)}
        )
    return customer


def resolve_account(account_id):
    account = get_account(get_current_organization().pk, account_id)
    if account is None:
        raise DocumentValidationError(
            "The revenue account does not exist.", details={"account_id": str(account_id)}
        )
    return account


def resolve_invoice(invoice_id):
    if not invoice_id:
        return None
    invoice = selectors.get_sales_invoice(get_current_organization().pk, invoice_id)
    if invoice is None:
        raise DocumentValidationError(
            "The invoice does not exist.", details={"invoice_id": str(invoice_id)}
        )
    return invoice


def prepare_document_payload(validated: dict, *, link_resolver: Callable | None = None) -> dict:
    """Turn serializer output into the keyword arguments the services expect.

    Serializers carry ids; services want model instances (the customer, a line's revenue
    account, the invoice a credit note corrects). Resolving here keeps the selectors -
    and therefore the tenant checks - on the write path.
    """
    data = dict(validated)

    lines = data.pop("lines", None)
    if lines is not None:
        prepared_lines = []
        for line in lines:
            item = dict(line)
            account_id = item.pop("revenue_account", None)
            item["revenue_account"] = resolve_account(account_id) if account_id else None
            prepared_lines.append(item)
        data["lines"] = prepared_lines

    customer_id = data.pop("customer", None)
    if customer_id is not None:
        data["customer"] = resolve_customer(customer_id)

    if link_resolver is not None and "against_invoice" in data:
        data["against_invoice"] = link_resolver(data.pop("against_invoice"))

    return data


# --- Views ------------------------------------------------------------------------


class _SalesDocumentViewSet(viewsets.GenericViewSet):
    """The shared lifecycle of an invoice and a credit note."""

    permission_classes = [HasAccountingAccess]

    serializer_class = None
    write_serializer_class = None
    update_serializer_class = None

    create_service = None
    update_service = None
    delete_service = None
    post_service = None
    void_service = None

    #: Selector name in :mod:`apps.sales.selectors`.
    list_selector: str = ""

    def get_queryset(self):
        organization = get_current_organization()
        params = self.request.query_params
        return getattr(selectors, self.list_selector)(
            organization.pk,
            status=params.get("status"),
            customer_id=params.get("customer"),
            date_from=parse_date(params.get("date_from") or ""),
            date_to=parse_date(params.get("date_to") or ""),
            supply_type=params.get("supply_type"),
            search=params.get("search"),
        )

    def prepare(self, validated: dict) -> dict:
        return prepare_document_payload(validated)

    # --- Read -------------------------------------------------------------------

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=None)
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page is not None else queryset, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=None)
    def retrieve(self, request, *args, **kwargs):
        return Response(self.get_serializer(self.get_object()).data)

    # --- Write ------------------------------------------------------------------

    @extend_schema(parameters=[TENANT_HEADER_PARAM], request=None, responses=None)
    def create(self, request, *args, **kwargs):
        serializer = self.write_serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = self.create_service(
            organization=get_current_organization(),
            actor=request.user,
            **self.prepare(serializer.validated_data),
        )
        return Response(self.get_serializer(document).data, status=status.HTTP_201_CREATED)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], request=None, responses=None)
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        document = self.get_object()
        serializer = self.update_serializer_class(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        document = self.update_service(
            document, actor=request.user, **self.prepare(serializer.validated_data)
        )
        return Response(self.get_serializer(document).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    @extend_schema(parameters=[TENANT_HEADER_PARAM], responses=None)
    def destroy(self, request, *args, **kwargs):
        self.delete_service(self.get_object(), actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=DocumentPostSerializer,
        responses=None,
        description="Post the document: the ledger engine creates and posts the voucher.",
    )
    @action(detail=True, methods=["post"])
    def post(self, request, pk=None):
        serializer = DocumentPostSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = self.post_service(
            self.get_object(), actor=request.user, **serializer.validated_data
        )
        return Response(self.get_serializer(document).data)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=DocumentVoidSerializer,
        responses=None,
        description="Void a posted document by posting its reversal. The original is untouched.",
    )
    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        serializer = DocumentVoidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = self.void_service(
            self.get_object(), actor=request.user, **serializer.validated_data
        )
        return Response(self.get_serializer(document).data)

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        responses=None,
        description="Download the document as a PDF.",
    )
    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        document = self.get_object()
        organization = get_current_organization()
        payload = render_document_pdf(
            title=f"{self.pdf_title(organization)} {document.number}",
            organization=organization,
            party=document.customer,
            document=document,
            extra_rows=self.pdf_extra_rows(document),
        )
        response = HttpResponse(payload, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{document.number}.pdf"'
        return response

    def pdf_title(self, organization) -> str:
        return organization.name

    def pdf_extra_rows(self, document):
        return ()


class SalesInvoiceViewSet(_SalesDocumentViewSet):
    """Tax invoices raised on customers."""

    serializer_class = SalesInvoiceSerializer
    write_serializer_class = SalesInvoiceWriteSerializer
    update_serializer_class = SalesInvoiceUpdateSerializer

    create_service = staticmethod(create_sales_invoice)
    update_service = staticmethod(update_sales_invoice)
    delete_service = staticmethod(delete_sales_invoice)
    post_service = staticmethod(post_sales_invoice)
    void_service = staticmethod(void_sales_invoice)

    list_selector = "list_sales_invoices"

    def pdf_title(self, organization) -> str:
        settings = getattr(organization, "settings", None)
        return getattr(settings, "invoice_title", "") or "TAX INVOICE"

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=CreditNoteWriteSerializer,
        responses=CreditNoteSerializer,
        description="Raise a credit note against this invoice.",
    )
    @action(detail=True, methods=["post"], url_path="credit-note")
    def credit_note(self, request, pk=None):
        invoice = self.get_object()
        serializer = CreditNoteWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = dict(serializer.validated_data)
        data["customer"] = data.get("customer") or invoice.customer.pk
        data["against_invoice"] = invoice.pk

        note = create_credit_note(
            organization=get_current_organization(),
            actor=request.user,
            **prepare_document_payload(data, link_resolver=resolve_invoice),
        )
        return Response(CreditNoteSerializer(note).data, status=status.HTTP_201_CREATED)


class CreditNoteViewSet(_SalesDocumentViewSet):
    """Sales returns and rate revisions."""

    serializer_class = CreditNoteSerializer
    write_serializer_class = CreditNoteWriteSerializer
    update_serializer_class = CreditNoteUpdateSerializer

    create_service = staticmethod(create_credit_note)
    update_service = staticmethod(update_credit_note)
    delete_service = staticmethod(delete_credit_note)
    post_service = staticmethod(post_credit_note)
    void_service = staticmethod(void_credit_note)

    list_selector = "list_credit_notes"

    def prepare(self, validated: dict) -> dict:
        return prepare_document_payload(validated, link_resolver=resolve_invoice)
