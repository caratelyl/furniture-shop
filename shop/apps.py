from django.apps import AppConfig
from django.db.backends.signals import connection_created
from django.dispatch import receiver


def _unicode_lower(value):
    if value is None:
        return None
    return str(value).lower()


@receiver(connection_created)
def enable_sqlite_unicode_lower(sender, connection, **kwargs):
    # SQLite LOWER() меняет регистр только у латиницы, поэтому кириллический
    # поиск без этой функции остаётся чувствительным к регистру.
    if connection.vendor == 'sqlite':
        connection.connection.create_function('LOWER', 1, _unicode_lower, deterministic=True)


class ShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shop'
    verbose_name = 'Мебельный магазин'
