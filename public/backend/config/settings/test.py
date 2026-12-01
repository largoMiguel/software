"""Settings para tests locales: SQLite en memoria y sin migraciones (modelos → tablas)."""
import os

os.environ.setdefault("USE_SQLITE", "1")

from .dev import *  # noqa: F401, F403,E402


class _DisableMigrations(dict):
    def __contains__(self, item):
        return True

    def __getitem__(self, item):
        return None


MIGRATION_MODULES = _DisableMigrations()
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
TEST_RUNNER = "config.test_runner.SqliteSafeRunner"
