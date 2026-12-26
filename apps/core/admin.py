"""Admin registrations for the shared core models.

This module also exports ``TenantScopedAdmin``, a base class the domain admins reuse.
Every tenant-scoped model marks ``organization`` as ``editable=False`` so an API
payload can never choose its own tenant. That is exactly what we want at the API
boundary - but it also removes the field from the admin's add form, which would make
tenant-scoped rows impossible to create from the UI. The mixin declares the field on
the generated form so it is editable in the admin only.
"""

from __future__ import annotations

from django import forms
from django.apps import apps as django_apps
from django.contrib import admin

from apps.core.audit import AuditLog
from apps.core.models import IdempotencyRecord

ORGANIZATION_FIELD = "organization"


class TenantScopedAdmin(admin.ModelAdmin):
    """Admin base for models carrying a non-editable ``organization`` FK.

    ``organization`` is re-declared as a form field so the add and change forms can
    set it. Two Django behaviours shape the code below:

    * a nested ``class`` body cannot resolve names from an enclosing function
      scope, so the form is assembled with ``type()``;
    * ``ModelForm`` refuses a non-editable model field that also appears in the
      form's explicit ``fields`` list, and the admin always passes one - so the
      name is stripped there and re-added by the declaration;
    * ``construct_instance`` skips non-editable fields, so ``save_model`` applies
      the picked organization by hand.
    """

    def get_form(self, request, obj=None, change=False, **kwargs):
        model = self.model
        base = kwargs.pop("form", None) or self.form or forms.ModelForm
        organization_model = django_apps.get_model("tenants", "Organization")

        if kwargs.get("fields"):
            kwargs["fields"] = [
                name for name in kwargs["fields"] if name != ORGANIZATION_FIELD
            ]

        meta = type("Meta", (), {"model": model, "fields": "__all__"})
        kwargs["form"] = type(
            "TenantScopedForm",
            (base,),
            {
                "Meta": meta,
                ORGANIZATION_FIELD: forms.ModelChoiceField(
                    queryset=organization_model.all_objects.order_by("name"),
                    label="Organization",
                    required=obj is None,
                    help_text="Tenant that owns this row.",
                ),
            },
        )
        return super().get_form(request, obj, change=change, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj is not None and ORGANIZATION_FIELD not in readonly:
            # Re-homing a saved row would strand its children (e.g. a voucher's
            # lines) in another tenant's ledger, so ownership is fixed on edit.
            readonly.append(ORGANIZATION_FIELD)
        return readonly

    def save_model(self, request, obj, form, change):
        if not change:
            organization = form.cleaned_data.get(ORGANIZATION_FIELD)
            if organization is not None:
                obj.organization = organization
        super().save_model(request, obj, form, change)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "action", "entity_type", "entity_label", "actor_email"]
    list_filter = ["action", "entity_type"]
    search_fields = ["entity_type", "entity_id", "entity_label", "actor_email", "request_id"]
    date_hierarchy = "created_at"
    ordering = ["-created_at"]
    readonly_fields = []


@admin.register(IdempotencyRecord)
class IdempotencyRecordAdmin(admin.ModelAdmin):
    list_display = ["endpoint", "key", "organization_id", "response_status", "created_at"]
    list_filter = ["endpoint", "response_status"]
    search_fields = ["key", "endpoint", "request_hash"]
    date_hierarchy = "created_at"
    ordering = ["-created_at"]
