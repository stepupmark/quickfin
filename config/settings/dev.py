"""Local development settings."""

from __future__ import annotations

from .base import *  # noqa: F401,F403
from .base import DEBUG, REST_FRAMEWORK

DEBUG = True
ALLOWED_HOSTS = ["*"]

# Browseable API is handy locally; production only ever returns JSON.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ),
}
