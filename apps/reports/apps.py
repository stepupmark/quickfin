"""Reports app configuration.

Reports own no tables: they are pure projections over the posted ledger, which is
why this app sits above ``ledger`` in the dependency graph and defines no models.
"""

from __future__ import annotations

from django.apps import AppConfig


class ReportsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.reports"
    label = "reports"
    verbose_name = "Financial Reports"
