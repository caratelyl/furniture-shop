from decimal import Decimal

from django.db import connection, transaction
from django.db.models import Sum

from shop.constants import (
    ROLE_USER,
    STATUS_CANCELLED,
    STATUS_NEW,
    STATUS_TRANSITIONS,
    TERMINAL_STATUSES,
)
from shop.models import Order, OrderItem, Product
from shop.presenters import quantize


class BusinessError(Exception):
    def __init__(self, code, details=None):
        self.code = code
        self.details = details or []


def discount_percent_for(account):
    previous = (
        Order.objects.filter(account=account)
        .exclude(status_id=STATUS_CANCELLED)
        .aggregate(total=Sum('total_amount'))
        ['total']
        or Decimal('0')
    )
    return Decimal(min(15, int(previous // Decimal('1000'))))


def discount_amount(subtotal, percent):
    return quantize(subtotal * percent / Decimal('100'))


def _lock_queryset(queryset):
    features = connection.features
    supported = getattr(features, 'has_select_for_update', False)
    if supported is False:
        supported = getattr(features, 'supports_select_for_update', False)
    if supported:
        return queryset.select_for_update()
    return queryset


def lock_products(product_ids):
    queryset = _lock_queryset(
        Product.objects.select_related('category').filter(id__in=product_ids)
    )
    return {product.id: product for product in queryset}


def lock_order(order):
    return _lock_queryset(Order.objects.select_related('status', 'account')).get(pk=order.pk)


def visible_order(account, order_id):
    order = (
        Order.objects.select_related('status', 'account')
        .prefetch_related('items')
        .filter(id=order_id)
        .first()
    )
    if order is None:
        return None
    if account.role == ROLE_USER and order.account_id != account.id:
        return None
    return order


def assert_editable(account, order):
    if account.role == ROLE_USER:
        if order.account_id != account.id:
            raise BusinessError('ORDER_NOT_FOUND')
        if order.status_id != STATUS_NEW:
            raise BusinessError('ORDER_NOT_EDITABLE')
        return
    if order.status_id in TERMINAL_STATUSES:
        raise BusinessError('ORDER_NOT_EDITABLE')


def take_stock(product, quantity):
    if not product.is_available or product.stock_quantity < quantity:
        raise BusinessError('INSUFFICIENT_STOCK')
    product.stock_quantity -= quantity
    product.save(update_fields=['stock_quantity', 'updated_at'])


def return_stock(product, quantity):
    product.stock_quantity += quantity
    product.save(update_fields=['stock_quantity', 'updated_at'])


def recalc_order(order):
    subtotal = Decimal('0')
    for item in order.items.all():
        subtotal += item.line_total
    subtotal = quantize(subtotal)
    discount = discount_amount(subtotal, order.discount_percent)
    order.subtotal = subtotal
    order.discount_amount = discount
    order.total_amount = quantize(subtotal - discount)
    order.save(update_fields=[
        'subtotal', 'discount_amount', 'total_amount', 'updated_at',
    ])


def _restore_items(order):
    for item in order.items.select_related('product'):
        product = lock_products([item.product_id]).get(item.product_id)
        if product is not None:
            return_stock(product, item.quantity)


def create_order(account, delivery_address, items):
    product_ids = [item['productId'] for item in items]
    with transaction.atomic():
        products = lock_products(product_ids)
        for item in items:
            product = products.get(item['productId'])
            if product is None:
                raise BusinessError('PRODUCT_NOT_FOUND')
            if not product.is_available or product.stock_quantity < item['quantity']:
                raise BusinessError('INSUFFICIENT_STOCK')

        percent = discount_percent_for(account)
        prepared = []
        subtotal = Decimal('0')
        for item in items:
            product = products[item['productId']]
            line_total = quantize(product.price * item['quantity'])
            subtotal += line_total
            prepared.append((product, item['quantity'], product.price, line_total))

        subtotal = quantize(subtotal)
        discount = discount_amount(subtotal, percent)
        order = Order.objects.create(
            account=account,
            status_id=STATUS_NEW,
            delivery_address=delivery_address,
            subtotal=subtotal,
            discount_percent=quantize(percent),
            discount_amount=discount,
            total_amount=quantize(subtotal - discount),
        )
        for product, quantity, price, line_total in prepared:
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                unit_price=price,
                line_total=line_total,
            )
            take_stock(product, quantity)
        return order


def add_item(account, order, product_id, quantity):
    with transaction.atomic():
        order = lock_order(order)
        assert_editable(account, order)
        if order.items.filter(product_id=product_id).exists():
            raise BusinessError(
                'VALIDATION_ERROR',
                [{'field': 'productId', 'message': 'Товар уже есть в заказе'}],
            )
        product = lock_products([product_id]).get(product_id)
        if product is None:
            raise BusinessError('PRODUCT_NOT_FOUND')
        line_total = quantize(product.price * quantity)
        item = OrderItem.objects.create(
            order=order,
            product=product,
            quantity=quantity,
            unit_price=product.price,
            line_total=line_total,
        )
        take_stock(product, quantity)
        recalc_order(order)
        return item


def change_item_quantity(account, order, item_id, quantity):
    with transaction.atomic():
        order = lock_order(order)
        assert_editable(account, order)
        item = order.items.select_related('product').filter(id=item_id).first()
        if item is None:
            raise BusinessError('ORDER_ITEM_NOT_FOUND')
        product = lock_products([item.product_id]).get(item.product_id)
        delta = quantity - item.quantity
        if delta > 0:
            take_stock(product, delta)
        elif delta < 0:
            return_stock(product, -delta)
        item.quantity = quantity
        item.line_total = quantize(item.unit_price * quantity)
        item.save(update_fields=['quantity', 'line_total'])
        recalc_order(order)
        return item


def delete_item(account, order, item_id):
    with transaction.atomic():
        order = lock_order(order)
        assert_editable(account, order)
        item = order.items.filter(id=item_id).first()
        if item is None:
            raise BusinessError('ORDER_ITEM_NOT_FOUND')
        product = lock_products([item.product_id]).get(item.product_id)
        return_stock(product, item.quantity)
        item.delete()
        recalc_order(order)


def cancel_order(order):
    with transaction.atomic():
        order = lock_order(order)
        if order.status_id in TERMINAL_STATUSES:
            raise BusinessError('ORDER_NOT_CANCELLABLE')
        _restore_items(order)
        order.status_id = STATUS_CANCELLED
        order.save(update_fields=['status', 'updated_at'])
        return order


def change_status(order, new_status):
    with transaction.atomic():
        order = lock_order(order)
        if new_status not in STATUS_TRANSITIONS.get(order.status_id, set()):
            raise BusinessError('INVALID_STATUS_TRANSITION')
        if new_status == STATUS_CANCELLED:
            _restore_items(order)
        order.status_id = new_status
        order.save(update_fields=['status', 'updated_at'])
        return order
