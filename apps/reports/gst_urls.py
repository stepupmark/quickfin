"""GST return routes.

These live in ``reports`` rather than ``taxation`` because a return *reads* the sales and
purchasing documents; ``taxation`` owns the rate masters, which sit lower in the dependency
graph. Both are mounted under the same ``/api/v1/gst/`` prefix.
"""

from __future__ import annotations

from django.urls import path

from apps.reports.views import GstSummaryView, Gstr1View, Gstr3bView

urlpatterns = [
    path("summary/", GstSummaryView.as_view(), name="gst-summary"),
    path("gstr-1/", Gstr1View.as_view(), name="gst-gstr1"),
    path("gstr-3b/", Gstr3bView.as_view(), name="gst-gstr3b"),
]
