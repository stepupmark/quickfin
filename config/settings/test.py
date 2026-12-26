"""Settings used by the pytest suite.

Tests run against a real PostgreSQL database because the core accounting
invariants (GiST exclusion constraints, deferrable balance triggers) are enforced
by the database engine itself and cannot be exercised on SQLite.
"""

from __future__ import annotations

from .base import *  # noqa: F401,F403
from .base import DEBUG, env

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

DATABASES["default"]["NAME"] = env("TEST_POSTGRES_DB", "test_finledger")  # noqa: F405

# Keep test output clean and deterministic.
LOGGING["root"]["level"] = "WARNING"  # noqa: F405
LOGGING["loggers"]["apps"]["level"] = "WARNING"  # noqa: F405
