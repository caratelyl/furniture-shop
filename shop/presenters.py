from decimal import Decimal, ROUND_HALF_UP

TWOPLACES = Decimal('0.01')


def money(value):
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return float(value.quantize(TWOPLACES, rounding=ROUND_HALF_UP))


def quantize(value):
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return value.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def timestamp(value):
    return value.isoformat()


def product_brief(product):
    return {
        'id': str(product.id),
        'name': product.name,
        'categoryId': str(product.category_id),
        'categoryName': product.category.name,
        'price': money(product.price),
        'isAvailable': product.is_available,
    }


def product_detail(product):
    data = product_brief(product)
    data['description'] = product.description
    return data


def product_saved(product):
    data = product_detail(product)
    data['stockQuantity'] = product.stock_quantity
    return data


def order_summary(order):
    return {
        'id': str(order.id),
        'status': order.status_id,
        'subtotal': money(order.subtotal),
        'discountPercent': money(order.discount_percent),
        'totalAmount': money(order.total_amount),
        'createdAt': timestamp(order.created_at),
    }


def order_card(order):
    return {
        'id': str(order.id),
        'accountId': str(order.account_id),
        'status': order.status_id,
        'deliveryAddress': order.delivery_address,
        'subtotal': money(order.subtotal),
        'discountPercent': money(order.discount_percent),
        'discountAmount': money(order.discount_amount),
        'totalAmount': money(order.total_amount),
        'createdAt': timestamp(order.created_at),
    }


def order_item(item):
    return {
        'id': str(item.id),
        'orderId': str(item.order_id),
        'productId': str(item.product_id),
        'quantity': item.quantity,
        'unitPrice': money(item.unit_price),
        'lineTotal': money(item.line_total),
    }


def order_detail(order):
    data = order_card(order)
    data['items'] = [order_item(item) for item in order.items.all()]
    return data


def account_profile(account):
    return {
        'id': str(account.id),
        'email': account.email,
        'fullName': account.full_name,
        'role': account.role,
        'emailConfirmed': account.email_confirmed,
        'phone': account.phone,
        'deliveryAddress': account.delivery_address,
    }


def account_login(account):
    return {
        'id': str(account.id),
        'email': account.email,
        'fullName': account.full_name,
        'role': account.role,
    }


def operator_card(account):
    return {
        'id': str(account.id),
        'email': account.email,
        'fullName': account.full_name,
        'role': account.role,
        'isBlocked': account.is_blocked,
    }
