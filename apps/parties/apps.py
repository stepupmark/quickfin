"""Parties app configuration."""

from __future__ import annotations

from django.apps import AppConfig


class PartiesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.parties"
    label = "parties"
    verbose_name = "Customers & Suppliers"
