"""JWT authentication for the API."""

from __future__ import annotations

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


class OrganizationAwareJWTAuthentication(JWTAuthentication):
    """JWT authentication that refuses tokens belonging to deactivated users.

    The active organization is *not* read from the token. It is resolved per request
    from ``X-Organization-Id`` against the membership table, so revoking someone's
    access to a client organization takes effect immediately rather than when their
    access token happens to expire.
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not user.is_active:
            raise AuthenticationFailed("This user account is inactive.", code="user_inactive")
        return user
