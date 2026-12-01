"""Runner para tests locales en SQLite: quita índices pgvector (HNSW) no soportados."""
from django.apps import apps
from django.test.runner import DiscoverRunner


class SqliteSafeRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        for model in apps.get_models():
            keep = [i for i in model._meta.indexes if type(i).__name__ != "HnswIndex"]
            model._meta.indexes[:] = keep
        return super().setup_databases(**kwargs)
