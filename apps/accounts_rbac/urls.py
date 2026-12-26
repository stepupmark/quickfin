"""Auth and membership routes."""

from __future__ import annotations

from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.accounts_rbac.views import (
    ChangePasswordView,
    LoginView,
    LogoutView,
    MeView,
    MembershipViewSet,
    RegisterView,
    SwitchOrganizationView,
    TokenRefreshView,
)

router = DefaultRouter()
router.register("members", MembershipViewSet, basename="member")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/token/", LoginView.as_view(), name="auth-token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path(
        "auth/change-password/",
        ChangePasswordView.as_view(),
        name="auth-change-password",
    ),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path(
        "auth/switch-organization/",
        SwitchOrganizationView.as_view(),
        name="auth-switch-organization",
    ),
    *router.urls,
]
