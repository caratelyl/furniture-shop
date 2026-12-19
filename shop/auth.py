from rest_framework.authentication import BaseAuthentication
from drf_spectacular.extensions import OpenApiAuthenticationExtension


class XUserIdAuthentication(BaseAuthentication):
    """Заголовок описан в OpenAPI. Проверка входа выполняется в AccessControlMiddleware."""

    def authenticate(self, request):
        return None


class XUserIdScheme(OpenApiAuthenticationExtension):
    target_class = 'shop.auth.XUserIdAuthentication'
    name = 'XUserId'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'apiKey',
            'in': 'header',
            'name': 'X-User-Id',
            'description': 'UUID учётной записи из ответа входа. Для публичных запросов не нужен.',
        }
