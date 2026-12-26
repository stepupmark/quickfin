"""Root URL configuration.

Everything the API exposes lives under ``/api/v1``. The OpenAPI schema and its two
interactive front-ends sit alongside it: ``/api/v1/docs/`` (Swagger UI) and
``/api/v1/redoc/``.
"""

from __future__ import annotations

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

api_v1 = [
    path("", include("apps.accounts_rbac.urls")),
    path("", include("apps.tenants.urls")),
    path("parties/", include("apps.parties.urls")),
    # Two router sets share the ``gst/`` prefix: ``taxation`` owns the rate masters,
    # ``reports`` owns the return projections (they read sales + purchasing, so they
    # have to live at the top of the dependency graph).
    path("gst/", include("apps.taxation.urls")),
    path("gst/", include("apps.reports.gst_urls")),
    path("ledger/", include("apps.ledger.urls")),
    path("sales/", include("apps.sales.urls")),
    path("purchases/", include("apps.purchasing.urls")),
    path("payments/", include("apps.payments.urls")),
    path("reports/", include("apps.reports.urls")),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
]
