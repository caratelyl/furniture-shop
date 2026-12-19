from rest_framework.routers import DefaultRouter

from shop.views import (
    AccountViewSet,
    AuthViewSet,
    CategoryViewSet,
    OperatorViewSet,
    OrderViewSet,
    ProductViewSet,
    UserContactViewSet,
)


class OptionalSlashRouter(DefaultRouter):
    """В этой версии DRF флаг trailing_slash только включает или выключает слэш.
    Для ТЗ нужны оба варианта: /api/v1/products и /api/v1/products/.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.trailing_slash = '/?'


# Бизнес-адреса API собраны здесь. Swagger — отдельные пути в config/urls.py.
router = OptionalSlashRouter()
router.include_format_suffixes = False
router.register('auth', AuthViewSet, basename='auth')
router.register('account', AccountViewSet, basename='account')
router.register('accounts', UserContactViewSet, basename='accounts')
router.register('categories', CategoryViewSet, basename='categories')
router.register('products', ProductViewSet, basename='products')
router.register('orders', OrderViewSet, basename='orders')
router.register('operators', OperatorViewSet, basename='operators')

urlpatterns = router.urls
