import re
import uuid

from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from shop.constants import ROLE_OPERATOR, ROLE_USER, STATUS_NEW
from shop.errors import api_error, api_ok, flatten_errors
from shop.models import Account, OrderItem, Product, ProductCategory
from shop.passwords import hash_password, verify_password
from shop.presenters import (
    account_login,
    account_profile,
    operator_card,
    order_card,
    order_detail,
    order_item,
    order_summary,
    product_brief,
    product_detail,
    product_saved,
)
from shop.serializers import (
    AvailabilitySerializer,
    ContactsSerializer,
    EmailSerializer,
    ErrorResponseSerializer,
    LoginSerializer,
    OperatorCreateSerializer,
    OperatorPatchSerializer,
    OrderAddressSerializer,
    OrderCreateSerializer,
    OrderItemCreateSerializer,
    OrderItemQuantitySerializer,
    OrderStatusSerializer,
    PasswordResetSerializer,
    ProductPatchSerializer,
    ProductWriteSerializer,
    RegisterSerializer,
)
from shop.services import (
    BusinessError,
    add_item,
    cancel_order,
    change_item_quantity,
    change_status,
    create_order,
    delete_item,
    visible_order,
)

UUID_PARAMETER = OpenApiParameter(name='id', location=OpenApiParameter.PATH, type=str)
ERRORS = {400: ErrorResponseSerializer, 401: ErrorResponseSerializer, 403: ErrorResponseSerializer, 404: ErrorResponseSerializer, 409: ErrorResponseSerializer, 429: ErrorResponseSerializer}


def validated(serializer_class, data):
    if not isinstance(data, dict):
        return None, api_error(
            'VALIDATION_ERROR',
            [{'field': 'body', 'message': 'Ожидается JSON-объект'}],
        )
    serializer = serializer_class(data=data)
    if not serializer.is_valid():
        return None, api_error('VALIDATION_ERROR', flatten_errors(serializer.errors))
    return serializer.validated_data, None


def picked(data, allowed):
    if not isinstance(data, dict):
        return None
    return {key: data[key] for key in allowed if key in data}


def parse_uuid(value, field):
    try:
        return uuid.UUID(str(value)), None
    except (ValueError, TypeError, AttributeError):
        return None, api_error(
            'VALIDATION_ERROR',
            [{'field': field, 'message': 'Ожидается идентификатор в формате UUID'}],
        )


def pagination(params):
    details = []
    page_raw = params.get('page', '1')
    limit_raw = params.get('limit', '20')
    page = limit = None
    if isinstance(page_raw, str) and re.fullmatch(r'[1-9]\d*', page_raw):
        page = int(page_raw)
    else:
        details.append({'field': 'page', 'message': 'Номер страницы должен быть целым числом от 1'})
    if isinstance(limit_raw, str) and re.fullmatch(r'\d+', limit_raw) and 1 <= int(limit_raw) <= 100:
        limit = int(limit_raw)
    else:
        details.append({'field': 'limit', 'message': 'Размер страницы должен быть целым числом от 1 до 100'})
    return page, limit, details


def page_of(queryset, page, limit):
    total = queryset.count()
    start = (page - 1) * limit
    rows = list(queryset[start:start + limit])
    return rows, {'page': page, 'limit': limit, 'total': total}


def run(func, *args, **kwargs):
    try:
        return func(*args, **kwargs), None
    except BusinessError as exc:
        return None, api_error(exc.code, exc.details)


class AuthViewSet(ViewSet):
    @extend_schema(tags=['Авторизация'], summary='Регистрация', auth=[], request=RegisterSerializer, responses={201: OpenApiResponse(description='Учётная запись создана'), **ERRORS})
    @action(detail=False, methods=['post'], url_path='register')
    def register(self, request):
        data, error = validated(RegisterSerializer, request.data)
        if error:
            return error
        if Account.objects.filter(email=data['email']).exists():
            return api_error('EMAIL_ALREADY_EXISTS')
        account = Account.objects.create(
            email=data['email'],
            password_hash=hash_password(data['password']),
            full_name=data['fullName'],
            role=ROLE_USER,
            email_confirmed=False,
        )
        return api_ok({'accountId': str(account.id), 'email': account.email}, status=201)

    @extend_schema(tags=['Авторизация'], summary='Подтверждение email', auth=[], request=EmailSerializer, responses={200: OpenApiResponse(description='Email подтверждён'), **ERRORS})
    @action(detail=False, methods=['post'], url_path='confirm-email')
    def confirm_email(self, request):
        data, error = validated(EmailSerializer, request.data)
        if error:
            return error
        account = Account.objects.filter(email=data['email']).first()
        if account is None:
            return api_error('ACCOUNT_NOT_FOUND')
        if account.email_confirmed:
            return api_error('EMAIL_ALREADY_CONFIRMED')
        account.email_confirmed = True
        account.save(update_fields=['email_confirmed', 'updated_at'])
        return api_ok({'emailConfirmed': True})

    @extend_schema(tags=['Авторизация'], summary='Вход', auth=[], request=LoginSerializer, responses={200: OpenApiResponse(description='Флаг входа включён'), **ERRORS})
    @action(detail=False, methods=['post'], url_path='login')
    def login(self, request):
        data, error = validated(LoginSerializer, request.data)
        if error:
            return error
        account = Account.objects.filter(email=data['email']).first()
        if account is None or not verify_password(data['password'], account.password_hash):
            return api_error('INVALID_CREDENTIALS')
        if not account.email_confirmed:
            return api_error('EMAIL_NOT_CONFIRMED')
        if account.is_blocked:
            return api_error('ACCOUNT_BLOCKED')
        account.is_logged_in = True
        account.save(update_fields=['is_logged_in', 'updated_at'])
        return api_ok(account_login(account))

    @extend_schema(tags=['Авторизация'], summary='Восстановление пароля', auth=[], request=PasswordResetSerializer, responses={200: OpenApiResponse(description='Пароль заменён'), **ERRORS})
    @action(detail=False, methods=['post'], url_path='password-reset')
    def password_reset(self, request):
        data, error = validated(PasswordResetSerializer, request.data)
        if error:
            return error
        account = Account.objects.filter(email=data['email']).first()
        if account is None:
            return api_error('ACCOUNT_NOT_FOUND')
        if not account.email_confirmed:
            return api_error('EMAIL_NOT_CONFIRMED')
        account.password_hash = hash_password(data['newPassword'])
        account.is_logged_in = False
        account.save(update_fields=['password_hash', 'is_logged_in', 'updated_at'])
        return api_ok({'passwordChanged': True})

    @extend_schema(tags=['Авторизация'], summary='Выход', responses={200: OpenApiResponse(description='Флаг входа снят'), **ERRORS})
    @action(detail=False, methods=['post'], url_path='logout')
    def logout(self, request):
        request.account.is_logged_in = False
        request.account.save(update_fields=['is_logged_in', 'updated_at'])
        return api_ok({'loggedOut': True})


class AccountViewSet(ViewSet):
    @extend_schema(tags=['Учётная запись'], summary='Своя учётная запись', responses={200: OpenApiResponse(description='Профиль'), **ERRORS})
    def list(self, request):
        return api_ok(account_profile(request.account))


class CategoryViewSet(ViewSet):
    @extend_schema(tags=['Каталог'], summary='Список категорий', auth=[], responses={200: OpenApiResponse(description='Справочник категорий')})
    def list(self, request):
        data = [
            {'id': str(category.id), 'name': category.name}
            for category in ProductCategory.objects.all()
        ]
        return api_ok(data)


class ProductViewSet(ViewSet):
    lookup_value_regex = r'[^/.]+'

    @extend_schema(
        tags=['Каталог'],
        summary='Список товаров',
        auth=[],
        parameters=[
            OpenApiParameter(name='query', type=str, required=False, description='Подстрока названия'),
            OpenApiParameter(name='available', type=bool, required=False),
            OpenApiParameter(name='categoryId', type=str, required=False),
            OpenApiParameter(name='page', type=int, required=False),
            OpenApiParameter(name='limit', type=int, required=False),
        ],
        responses={200: OpenApiResponse(description='Страница каталога'), **ERRORS},
    )
    def list(self, request):
        page, limit, details = pagination(request.query_params)
        query = request.query_params.get('query')
        if query is not None and len(query) > 200:
            details.append({'field': 'query', 'message': 'Не длиннее 200 символов'})

        available = None
        if 'available' in request.query_params:
            raw = request.query_params.get('available', '')
            if raw.lower() == 'true':
                available = True
            elif raw.lower() == 'false':
                available = False
            else:
                details.append({'field': 'available', 'message': 'Ожидается true или false'})

        category_id = None
        unknown_category = False
        if 'categoryId' in request.query_params:
            category_id, error = parse_uuid(request.query_params.get('categoryId'), 'categoryId')
            if error:
                details.extend(error.data['error']['details'])
            elif not ProductCategory.objects.filter(id=category_id).exists():
                unknown_category = True

        if details:
            return api_error('VALIDATION_ERROR', details)

        if unknown_category:
            return api_ok([], meta={'page': page, 'limit': limit, 'total': 0})

        queryset = Product.objects.select_related('category').order_by('name', 'id')
        if query:
            queryset = queryset.annotate(_search_name=Lower('name')).filter(
                _search_name__contains=query.lower(),
            )
        if available is not None:
            queryset = queryset.filter(is_available=available)
        if category_id is not None:
            queryset = queryset.filter(category_id=category_id)
        rows, meta = page_of(queryset, page, limit)
        return api_ok([product_brief(product) for product in rows], meta=meta)

    @extend_schema(tags=['Каталог'], summary='Карточка товара', auth=[], responses={200: OpenApiResponse(description='Товар'), **ERRORS})
    def retrieve(self, request, pk=None):
        product_id, error = parse_uuid(pk, 'productId')
        if error:
            return error
        product = Product.objects.select_related('category').filter(id=product_id).first()
        if product is None:
            return api_error('PRODUCT_NOT_FOUND')
        return api_ok(product_detail(product))

    @extend_schema(tags=['Каталог'], summary='Создание товара', request=ProductWriteSerializer, responses={201: OpenApiResponse(description='Товар создан'), **ERRORS})
    def create(self, request):
        data, error = validated(ProductWriteSerializer, request.data)
        if error:
            return error
        category = ProductCategory.objects.filter(id=data['categoryId']).first()
        if category is None:
            return api_error('CATEGORY_NOT_FOUND')
        description = data.get('description')
        if isinstance(description, str):
            description = description.strip() or None
        product = Product.objects.create(
            name=data['name'],
            description=description,
            category=category,
            price=data['price'],
            stock_quantity=data['stockQuantity'],
            is_available=True,
        )
        product.category = category
        return api_ok(product_saved(product), status=201)

    @extend_schema(tags=['Каталог'], summary='Редактирование товара', request=ProductPatchSerializer, responses={200: OpenApiResponse(description='Товар обновлён'), **ERRORS})
    def partial_update(self, request, pk=None):
        product_id, error = parse_uuid(pk, 'productId')
        if error:
            return error
        payload = picked(request.data, {'name', 'description', 'categoryId', 'price', 'stockQuantity', 'isAvailable'})
        if not payload:
            return api_error('VALIDATION_ERROR', [{'field': 'body', 'message': 'Нужно передать хотя бы одно поле'}])
        data, error = validated(ProductPatchSerializer, payload)
        if error:
            return error
        product = Product.objects.select_related('category').filter(id=product_id).first()
        if product is None:
            return api_error('PRODUCT_NOT_FOUND')
        if 'categoryId' in data:
            category = ProductCategory.objects.filter(id=data['categoryId']).first()
            if category is None:
                return api_error('CATEGORY_NOT_FOUND')
            product.category = category
        if 'name' in data:
            product.name = data['name']
        if 'description' in data:
            description = data['description']
            product.description = description.strip() if isinstance(description, str) and description.strip() else None
        if 'price' in data:
            product.price = data['price']
        if 'stockQuantity' in data:
            product.stock_quantity = data['stockQuantity']
        if 'isAvailable' in data:
            product.is_available = data['isAvailable']
        product.save()
        return api_ok(product_saved(product))

    @extend_schema(tags=['Каталог'], summary='Удаление товара', responses={204: OpenApiResponse(description='Товар удалён'), **ERRORS})
    def destroy(self, request, pk=None):
        product_id, error = parse_uuid(pk, 'productId')
        if error:
            return error
        product = Product.objects.filter(id=product_id).first()
        if product is None:
            return api_error('PRODUCT_NOT_FOUND')
        if OrderItem.objects.filter(product=product).exists():
            return api_error('PRODUCT_IN_USE')
        product.delete()
        return Response(status=204)

    @extend_schema(tags=['Каталог'], summary='Изменение наличия', request=AvailabilitySerializer, responses={200: OpenApiResponse(description='Признак изменён'), **ERRORS})
    @action(detail=True, methods=['patch'], url_path='availability')
    def availability(self, request, pk=None):
        product_id, error = parse_uuid(pk, 'productId')
        if error:
            return error
        data, error = validated(AvailabilitySerializer, request.data)
        if error:
            return error
        product = Product.objects.filter(id=product_id).first()
        if product is None:
            return api_error('PRODUCT_NOT_FOUND')
        product.is_available = data['isAvailable']
        product.save(update_fields=['is_available', 'updated_at'])
        return api_ok({'productId': str(product.id), 'isAvailable': product.is_available})


class OrderViewSet(ViewSet):
    lookup_value_regex = r'[^/.]+'

    def _order(self, request, pk):
        order_id, error = parse_uuid(pk, 'orderId')
        if error:
            return None, error
        order = visible_order(request.account, order_id)
        if order is None:
            return None, api_error('ORDER_NOT_FOUND')
        return order, None

    @extend_schema(
        tags=['Заказы'],
        summary='Список заказов',
        parameters=[
            OpenApiParameter(name='status', type=str, required=False),
            OpenApiParameter(name='page', type=int, required=False),
            OpenApiParameter(name='limit', type=int, required=False),
        ],
        responses={200: OpenApiResponse(description='Страница заказов'), **ERRORS},
    )
    def list(self, request):
        page, limit, details = pagination(request.query_params)
        status_code = request.query_params.get('status')
        if status_code is not None and status_code not in {'NEW', 'PROCESSING', 'READY', 'COMPLETED', 'CANCELLED'}:
            details.append({'field': 'status', 'message': 'Неизвестный статус заказа'})
        if details:
            return api_error('VALIDATION_ERROR', details)
        queryset = request.account.orders.select_related('status').order_by('-created_at', 'id')
        if request.account.role == ROLE_USER:
            queryset = queryset.filter(account=request.account)
        else:
            from shop.models import Order
            queryset = Order.objects.select_related('status').order_by('-created_at', 'id')
        if status_code:
            queryset = queryset.filter(status_id=status_code)
        rows, meta = page_of(queryset, page, limit)
        return api_ok([order_summary(order) for order in rows], meta=meta)

    @extend_schema(tags=['Заказы'], summary='Один заказ', responses={200: OpenApiResponse(description='Заказ'), **ERRORS})
    def retrieve(self, request, pk=None):
        order, error = self._order(request, pk)
        if error:
            return error
        return api_ok(order_detail(order))

    @extend_schema(tags=['Заказы'], summary='Создание заказа', request=OrderCreateSerializer, responses={201: OpenApiResponse(description='Заказ создан'), **ERRORS})
    def create(self, request):
        data, error = validated(OrderCreateSerializer, request.data)
        if error:
            return error
        product_ids = [item['productId'] for item in data['items']]
        if len(product_ids) != len(set(product_ids)):
            return api_error('VALIDATION_ERROR', [{'field': 'items', 'message': 'Товар не должен повторяться в заказе'}])
        order, error = run(create_order, request.account, data['deliveryAddress'], data['items'])
        if error:
            return error
        return api_ok({
            'orderId': str(order.id),
            'subtotal': order_card(order)['subtotal'],
            'discountPercent': order_card(order)['discountPercent'],
            'discountAmount': order_card(order)['discountAmount'],
            'totalAmount': order_card(order)['totalAmount'],
            'status': order.status_id,
        }, status=201)

    @extend_schema(tags=['Заказы'], summary='Смена адреса доставки', request=OrderAddressSerializer, responses={200: OpenApiResponse(description='Заказ обновлён'), **ERRORS})
    def partial_update(self, request, pk=None):
        order, error = self._order(request, pk)
        if error:
            return error
        data, error = validated(OrderAddressSerializer, request.data)
        if error:
            return error
        from shop.services import assert_editable
        try:
            assert_editable(request.account, order)
        except BusinessError as exc:
            return api_error(exc.code, exc.details)
        order.delivery_address = data['deliveryAddress']
        order.save(update_fields=['delivery_address', 'updated_at'])
        return api_ok(order_card(order))

    @extend_schema(tags=['Заказы'], summary='Отмена заказа', responses={200: OpenApiResponse(description='Заказ отменён'), **ERRORS})
    def destroy(self, request, pk=None):
        order, error = self._order(request, pk)
        if error:
            return error
        if request.account.role == ROLE_USER and order.status_id != STATUS_NEW:
            return api_error('ORDER_NOT_CANCELLABLE')
        _, error = run(cancel_order, order)
        if error:
            return error
        return api_ok({'cancelled': True})

    @extend_schema(tags=['Заказы'], summary='Смена статуса', request=OrderStatusSerializer, responses={200: OpenApiResponse(description='Статус изменён'), **ERRORS})
    @action(detail=True, methods=['patch'], url_path='status')
    def status(self, request, pk=None):
        order_id, error = parse_uuid(pk, 'orderId')
        if error:
            return error
        data, error = validated(OrderStatusSerializer, request.data)
        if error:
            return error
        from shop.models import Order
        order = Order.objects.filter(id=order_id).first()
        if order is None:
            return api_error('ORDER_NOT_FOUND')
        updated, error = run(change_status, order, data['statusCode'])
        if error:
            return error
        return api_ok({'orderId': str(updated.id), 'status': updated.status_id})

    @extend_schema(tags=['Позиции заказа'], summary='Список позиций или добавление', request=OrderItemCreateSerializer, responses={200: OpenApiResponse(description='Список'), 201: OpenApiResponse(description='Позиция добавлена'), **ERRORS})
    @action(detail=True, methods=['get', 'post'], url_path='items')
    def items(self, request, pk=None):
        order, error = self._order(request, pk)
        if error:
            return error
        if request.method == 'GET':
            return api_ok([order_item(item) for item in order.items.all()])
        data, error = validated(OrderItemCreateSerializer, request.data)
        if error:
            return error
        item, error = run(add_item, request.account, order, data['productId'], data['quantity'])
        if error:
            return error
        return api_ok(order_item(item), status=201)

    @extend_schema(tags=['Позиции заказа'], summary='Одна позиция', request=OrderItemQuantitySerializer, responses={200: OpenApiResponse(description='Позиция'), 204: OpenApiResponse(description='Позиция удалена'), **ERRORS})
    @action(detail=True, methods=['get', 'patch', 'delete'], url_path=r'items/(?P<item_id>[^/.]+)')
    def item_detail(self, request, pk=None, item_id=None):
        order, error = self._order(request, pk)
        if error:
            return error
        parsed_item_id, error = parse_uuid(item_id, 'itemId')
        if error:
            return error
        item = order.items.filter(id=parsed_item_id).first()
        if request.method == 'GET':
            if item is None:
                return api_error('ORDER_ITEM_NOT_FOUND')
            return api_ok(order_item(item))
        if request.method == 'PATCH':
            data, error = validated(OrderItemQuantitySerializer, request.data)
            if error:
                return error
            updated, error = run(change_item_quantity, request.account, order, parsed_item_id, data['quantity'])
            if error:
                return error
            return api_ok(order_item(updated))
        _, error = run(delete_item, request.account, order, parsed_item_id)
        if error:
            return error
        return Response(status=204)


class UserContactViewSet(ViewSet):
    lookup_value_regex = r'[^/.]+'

    @extend_schema(tags=['Учётные записи'], summary='Контакты пользователя', request=ContactsSerializer, responses={200: OpenApiResponse(description='Контакты обновлены'), **ERRORS})
    @action(detail=True, methods=['patch'], url_path='contacts')
    def contacts(self, request, pk=None):
        account_id, error = parse_uuid(pk, 'accountId')
        if error:
            return error
        payload = picked(request.data, {'phone', 'deliveryAddress'})
        if not payload:
            return api_error('VALIDATION_ERROR', [{'field': 'body', 'message': 'Нужно передать хотя бы одно поле'}])
        data, error = validated(ContactsSerializer, payload)
        if error:
            return error
        account = Account.objects.filter(id=account_id, role=ROLE_USER).first()
        if account is None:
            return api_error('ACCOUNT_NOT_FOUND')
        if 'phone' in data:
            account.phone = data['phone']
        if 'deliveryAddress' in data:
            account.delivery_address = data['deliveryAddress']
        account.save(update_fields=['phone', 'delivery_address', 'updated_at'])
        return api_ok({
            'accountId': str(account.id),
            'phone': account.phone,
            'deliveryAddress': account.delivery_address,
        })


class OperatorViewSet(ViewSet):
    lookup_value_regex = r'[^/.]+'

    @extend_schema(
        tags=['Операторы'],
        summary='Список операторов',
        parameters=[
            OpenApiParameter(name='page', type=int, required=False),
            OpenApiParameter(name='limit', type=int, required=False),
        ],
        responses={200: OpenApiResponse(description='Страница операторов'), **ERRORS},
    )
    def list(self, request):
        page, limit, details = pagination(request.query_params)
        if details:
            return api_error('VALIDATION_ERROR', details)
        queryset = Account.objects.filter(role=ROLE_OPERATOR).order_by('full_name', 'id')
        rows, meta = page_of(queryset, page, limit)
        return api_ok([operator_card(row) for row in rows], meta=meta)

    @extend_schema(tags=['Операторы'], summary='Карточка оператора', responses={200: OpenApiResponse(description='Оператор'), **ERRORS})
    def retrieve(self, request, pk=None):
        operator_id, error = parse_uuid(pk, 'operatorId')
        if error:
            return error
        operator = Account.objects.filter(id=operator_id, role=ROLE_OPERATOR).first()
        if operator is None:
            return api_error('ACCOUNT_NOT_FOUND')
        return api_ok(operator_card(operator))

    @extend_schema(tags=['Операторы'], summary='Создание оператора', request=OperatorCreateSerializer, responses={201: OpenApiResponse(description='Оператор создан'), **ERRORS})
    def create(self, request):
        data, error = validated(OperatorCreateSerializer, request.data)
        if error:
            return error
        if Account.objects.filter(email=data['email']).exists():
            return api_error('EMAIL_ALREADY_EXISTS')
        try:
            with transaction.atomic():
                operator = Account.objects.create(
                    email=data['email'],
                    password_hash=hash_password(data['password']),
                    full_name=data['fullName'],
                    role=ROLE_OPERATOR,
                    email_confirmed=True,
                )
        except IntegrityError:
            return api_error('EMAIL_ALREADY_EXISTS')
        return api_ok({'id': str(operator.id), 'email': operator.email, 'role': operator.role}, status=201)

    @extend_schema(tags=['Операторы'], summary='Редактирование оператора', request=OperatorPatchSerializer, responses={200: OpenApiResponse(description='Оператор обновлён'), **ERRORS})
    def partial_update(self, request, pk=None):
        operator_id, error = parse_uuid(pk, 'operatorId')
        if error:
            return error
        payload = picked(request.data, {'fullName', 'email', 'isBlocked'})
        if not payload:
            return api_error('VALIDATION_ERROR', [{'field': 'body', 'message': 'Нужно передать хотя бы одно поле'}])
        data, error = validated(OperatorPatchSerializer, payload)
        if error:
            return error
        operator = Account.objects.filter(id=operator_id, role=ROLE_OPERATOR).first()
        if operator is None:
            return api_error('ACCOUNT_NOT_FOUND')
        if 'email' in data and Account.objects.exclude(id=operator.id).filter(email=data['email']).exists():
            return api_error('EMAIL_ALREADY_EXISTS')
        if 'fullName' in data:
            operator.full_name = data['fullName']
        if 'email' in data:
            operator.email = data['email']
        if 'isBlocked' in data:
            operator.is_blocked = data['isBlocked']
            if operator.is_blocked:
                operator.is_logged_in = False
        operator.save()
        return api_ok(operator_card(operator))
