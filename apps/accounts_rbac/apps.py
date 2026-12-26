"""Accounts and RBAC app configuration.

This app registers the two extension points ``core`` exposes: how to resolve the
active organization for a request, and how to grant an ownership membership when an
organization is created. Registering from here (rather than from ``tenants``) keeps
the dependency arrow pointing ``accounts_rbac -> tenants`` and never back.
"""

from __future__ import annotations

from django.apps import AppConfig


class AccountsRbacConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts_rbac"
    label = "accounts_rbac"
    verbose_name = "Accounts & RBAC"

    def ready(self) -> None:
        from apps.core.hooks import (
            register_organization_provisioner,
            register_tenant_resolver,
        )

        from apps.accounts_rbac.selectors import resolve_organization_for_user
        from apps.accounts_rbac.services import provision_organization_owner

        register_tenant_resolver(resolve_organization_for_user)
        register_organization_provisioner(provision_organization_owner)
