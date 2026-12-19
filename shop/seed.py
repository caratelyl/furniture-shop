from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import transaction

from shop.constants import ROLE_ADMIN, ROLE_OPERATOR, ROLE_USER
from shop.models import Account, Order, OrderItem, OrderStatus, Product, ProductCategory
from shop.passwords import hash_password

MSK = ZoneInfo('Europe/Minsk')

USER_PASSWORD = 'User12345!'
OPERATOR_PASSWORD = 'Operator123!'
ADMIN_PASSWORD = 'Admin12345!'

CLIENT_ID = '11111111-1111-4111-8111-111111111101'
OPERATOR_ID = '11111111-1111-4111-8111-111111111102'
ADMIN_ID = '11111111-1111-4111-8111-111111111103'
BLOCKED_ID = '11111111-1111-4111-8111-111111111104'
UNCONFIRMED_ID = '11111111-1111-4111-8111-111111111105'

SOFAS_ID = '22222222-2222-4222-8222-222222222201'
TABLES_ID = '22222222-2222-4222-8222-222222222202'
WARDROBES_ID = '22222222-2222-4222-8222-222222222203'
CHAIRS_ID = '22222222-2222-4222-8222-222222222204'

SOFA_ID = '33333333-3333-4333-8333-333333333301'
TABLE_ID = '33333333-3333-4333-8333-333333333302'
WARDROBE_ID = '33333333-3333-4333-8333-333333333303'
CHAIR_ID = '33333333-3333-4333-8333-333333333304'

ORDER_COMPLETED_ID = '44444444-4444-4444-8444-444444444401'
ORDER_CANCELLED_ID = '44444444-4444-4444-8444-444444444402'
ORDER_NEW_ID = '44444444-4444-4444-8444-444444444403'
ORDER_PROCESSING_ID = '44444444-4444-4444-8444-444444444404'


def _moment(year, month, day, hour, minute):
    return datetime(year, month, day, hour, minute, tzinfo=MSK)


def seed_database():
    with transaction.atomic():
        OrderItem.objects.all().delete()
        Order.objects.all().delete()
        Product.objects.all().delete()
        ProductCategory.objects.all().delete()
        Account.objects.all().delete()
        OrderStatus.objects.all().delete()

        for code, title, sort_order in (
            ('NEW', 'Новый', 1),
            ('PROCESSING', 'В обработке', 2),
            ('READY', 'Готов к выдаче', 3),
            ('COMPLETED', 'Выполнен', 4),
            ('CANCELLED', 'Отменён', 5),
        ):
            OrderStatus.objects.create(code=code, title=title, sort_order=sort_order)

        user_hash = hash_password(USER_PASSWORD)
        Account.objects.create(
            id=CLIENT_ID,
            email='client@example.com',
            password_hash=user_hash,
            full_name='Иванов Иван Иванович',
            role=ROLE_USER,
            phone='+375291112233',
            delivery_address='Минск, ул. Ленина, 10',
            email_confirmed=True,
        )
        Account.objects.create(
            id=OPERATOR_ID,
            email='operator@example.com',
            password_hash=hash_password(OPERATOR_PASSWORD),
            full_name='Петрова Анна Сергеевна',
            role=ROLE_OPERATOR,
            phone='+375291234567',
            email_confirmed=True,
        )
        Account.objects.create(
            id=ADMIN_ID,
            email='admin@example.com',
            password_hash=hash_password(ADMIN_PASSWORD),
            full_name='Сидоров Павел Олегович',
            role=ROLE_ADMIN,
            email_confirmed=True,
        )
        Account.objects.create(
            id=BLOCKED_ID,
            email='blocked@example.com',
            password_hash=user_hash,
            full_name='Кузнецов Пётр Николаевич',
            role=ROLE_USER,
            email_confirmed=True,
            is_blocked=True,
        )
        Account.objects.create(
            id=UNCONFIRMED_ID,
            email='unconfirmed@example.com',
            password_hash=user_hash,
            full_name='Соколова Мария Игоревна',
            role=ROLE_USER,
            email_confirmed=False,
        )

        categories = {
            SOFAS_ID: 'Диваны',
            TABLES_ID: 'Столы',
            WARDROBES_ID: 'Шкафы',
            CHAIRS_ID: 'Кресла',
        }
        for category_id, name in categories.items():
            ProductCategory.objects.create(id=category_id, name=name)

        Product.objects.create(
            id=SOFA_ID, category_id=SOFAS_ID, name='Диван «Комфорт»',
            description='Трёхместный диван', price='1250.00', stock_quantity=5, is_available=True,
        )
        Product.objects.create(
            id=TABLE_ID, category_id=TABLES_ID, name='Стол обеденный «Лофт»',
            description='Обеденный стол из дуба', price='780.00', stock_quantity=8, is_available=True,
        )
        Product.objects.create(
            id=WARDROBE_ID, category_id=WARDROBES_ID, name='Шкаф-купе «Модерн»',
            description='Двухдверный шкаф купе', price='2100.00', stock_quantity=0, is_available=False,
        )
        Product.objects.create(
            id=CHAIR_ID, category_id=CHAIRS_ID, name='Кресло «Релакс»',
            description='Кресло с мягкой обивкой', price='420.00', stock_quantity=12, is_available=True,
        )

        orders = (
            (ORDER_COMPLETED_ID, 'COMPLETED', '1250.00', '0.00', '0.00', '1250.00', _moment(2026, 10, 5, 11, 20)),
            (ORDER_CANCELLED_ID, 'CANCELLED', '420.00', '1.00', '4.20', '415.80', _moment(2026, 10, 20, 15, 5)),
            (ORDER_NEW_ID, 'NEW', '1620.00', '1.00', '16.20', '1603.80', _moment(2026, 11, 10, 11, 20)),
            (ORDER_PROCESSING_ID, 'PROCESSING', '2100.00', '2.00', '42.00', '2058.00', _moment(2026, 11, 25, 9, 40)),
        )
        for order_id, status, subtotal, percent, discount, total, created_at in orders:
            Order.objects.create(
                id=order_id,
                account_id=CLIENT_ID,
                status_id=status,
                delivery_address='Минск, ул. Ленина, 10',
                subtotal=subtotal,
                discount_percent=percent,
                discount_amount=discount,
                total_amount=total,
                created_at=created_at,
            )

        OrderItem.objects.create(
            id='55555555-5555-4555-8555-555555555501',
            order_id=ORDER_COMPLETED_ID, product_id=SOFA_ID,
            quantity=1, unit_price='1250.00', line_total='1250.00',
        )
        OrderItem.objects.create(
            id='55555555-5555-4555-8555-555555555502',
            order_id=ORDER_CANCELLED_ID, product_id=CHAIR_ID,
            quantity=1, unit_price='420.00', line_total='420.00',
        )
        OrderItem.objects.create(
            id='55555555-5555-4555-8555-555555555503',
            order_id=ORDER_NEW_ID, product_id=TABLE_ID,
            quantity=1, unit_price='780.00', line_total='780.00',
        )
        OrderItem.objects.create(
            id='55555555-5555-4555-8555-555555555504',
            order_id=ORDER_NEW_ID, product_id=CHAIR_ID,
            quantity=2, unit_price='420.00', line_total='840.00',
        )
        OrderItem.objects.create(
            id='55555555-5555-4555-8555-555555555505',
            order_id=ORDER_PROCESSING_ID, product_id=WARDROBE_ID,
            quantity=1, unit_price='2100.00', line_total='2100.00',
        )
