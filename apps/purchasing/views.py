"""Purchasing API: bills and debit notes.

The two documents share one lifecycle, so the plumbing lives in ``_PurchaseDocumentViewSet``
and each concrete viewset points it at a model, a pair of serializers and the services
that own the writes. Views stay thin: every rule lives in :mod:`apps.purchasing.services`.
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
from apps.parties.selectors import get_supplier
from apps.purchasing import selectors
from apps.purchasing.serializers import (
    DebitNoteSerializer,
    DebitNoteUpdateSerializer,
    DebitNoteWriteSerializer,
    DocumentPostSerializer,
    DocumentVoidSerializer,
    PurchaseBillSerializer,
    PurchaseBillUpdateSerializer,
    PurchaseBillWriteSerializer,
)
from apps.purchasing.services import (
    create_debit_note,
    create_purchase_bill,
    delete_debit_note,
    delete_purchase_bill,
    post_debit_note,
    post_purchase_bill,
    update_debit_note,
    update_purchase_bill,
    void_debit_note,
    void_purchase_bill,
)
from apps.sales.renderers import render_document_pdf

TENANT_HEADER_PARAM = OpenApiParameter(
    name=ORGANIZATION_HEADER,
    location=OpenApiParameter.HEADER,
    required=False,
    description="Active organization id. Required for tenant-scoped endpoints.",
)


# --- Payload translation ----------------------------------------------------------


def resolve_supplier(supplier_id):
    supplier = get_supplier(get_current_organization().pk, supplier_id)
    if supplier is None:
        raise InvalidPartyError(
            "The supplier does not exist.", details={"supplier_id": str(supplier_id)}
        )
    return supplier


def resolve_account(account_id):
    account = get_account(get_current_organization().pk, account_id)
    if account is None:
        raise DocumentValidationError(
            "The expense account does not exist.", details={"account_id": str(account_id)}
        )
    return account


def resolve_bill(bill_id):
    if not bill_id:
        return None
    bill = selectors.get_purchase_bill(get_current_organization().pk, bill_id)
    if bill is None:
        raise DocumentValidationError(
            "The bill does not exist.", details={"bill_id": str(bill_id)}
        )
    return bill


def prepare_document_payload(validated: dict, *, link_resolver: Callable | None = None) -> dict:
    """Turn serializer output into the keyword arguments the services expect.

    Serializers carry ids; services want model instances (the supplier, a line's expense
    account, the bill a debit note corrects). Resolving here keeps the selectors - and
    therefore the tenant checks - on the write path.
    """
    data = dict(validated)

    lines = data.pop("lines", None)
    if lines is not None:
        prepared_lines = []
        for line in lines:
            item = dict(line)
            account_id = item.pop("expense_account", None)
            item["expense_account"] = resolve_account(account_id) if account_id else None
            prepared_lines.append(item)
        data["lines"] = prepared_lines

    supplier_id = data.pop("supplier", None)
    if supplier_id is not None:
        data["supplier"] = resolve_supplier(supplier_id)

    if link_resolver is not None and "against_bill" in data:
        data["against_bill"] = link_resolver(data.pop("against_bill"))

    return data


# --- Views ------------------------------------------------------------------------


class _PurchaseDocumentViewSet(viewsets.GenericViewSet):
    """The shared lifecycle of a bill and a debit note."""

    permission_classes = [HasAccountingAccess]

    serializer_class = None
    write_serializer_class = None
    update_serializer_class = None

    create_service = None
    update_service = None
    delete_service = None
    post_service = None
    void_service = None

    #: Selector name in :mod:`apps.purchasing.selectors`.
    list_selector: str = ""

    def get_queryset(self):
        organization = get_current_organization()
        params = self.request.query_params
        return getattr(selectors, self.list_selector)(
            organization.pk,
            status=params.get("status"),
            supplier_id=params.get("supplier"),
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
            party=document.supplier,
            document=document,
            extra_rows=self.pdf_extra_rows(document),
        )
        response = HttpResponse(payload, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{document.number}.pdf"'
        return response

    def pdf_title(self, organization) -> str:
        return "BILL"

    def pdf_extra_rows(self, document):
        return ()


class PurchaseBillViewSet(_PurchaseDocumentViewSet):
    """Supplier bills that create payables and claim input tax credit."""

    serializer_class = PurchaseBillSerializer
    write_serializer_class = PurchaseBillWriteSerializer
    update_serializer_class = PurchaseBillUpdateSerializer

    create_service = staticmethod(create_purchase_bill)
    update_service = staticmethod(update_purchase_bill)
    delete_service = staticmethod(delete_purchase_bill)
    post_service = staticmethod(post_purchase_bill)
    void_service = staticmethod(void_purchase_bill)

    list_selector = "list_purchase_bills"

    def pdf_title(self, organization) -> str:
        return "PURCHASE BILL"

    def pdf_extra_rows(self, document):
        rows = []
        if document.supplier_bill_no:
            rows.append(("Supplier bill no", document.supplier_bill_no))
        if document.supplier_bill_date:
            rows.append(("Supplier bill date", document.supplier_bill_date))
        return rows

    @extend_schema(
        parameters=[TENANT_HEADER_PARAM],
        request=DebitNoteWriteSerializer,
        responses=DebitNoteSerializer,
        description="Raise a debit note against this bill.",
    )
    @action(detail=True, methods=["post"], url_path="debit-note")
    def debit_note(self, request, pk=None):
        bill = self.get_object()
        serializer = DebitNoteWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = dict(serializer.validated_data)
        data["supplier"] = data.get("supplier") or bill.supplier.pk
        data["against_bill"] = bill.pk

        note = create_debit_note(
            organization=get_current_organization(),
            actor=request.user,
            **prepare_document_payload(data, link_resolver=resolve_bill),
        )
        return Response(DebitNoteSerializer(note).data, status=status.HTTP_201_CREATED)


class DebitNoteViewSet(_PurchaseDocumentViewSet):
    """Purchase returns and rate revisions."""

    serializer_class = DebitNoteSerializer
    write_serializer_class = DebitNoteWriteSerializer
    update_serializer_class = DebitNoteUpdateSerializer

    create_service = staticmethod(create_debit_note)
    update_service = staticmethod(update_debit_note)
    delete_service = staticmethod(delete_debit_note)
    post_service = staticmethod(post_debit_note)
    void_service = staticmethod(void_debit_note)

    list_selector = "list_debit_notes"

    def pdf_title(self, organization) -> str:
        return "DEBIT NOTE"

    def prepare(self, validated: dict) -> dict:
        return prepare_document_payload(validated, link_resolver=resolve_bill)
