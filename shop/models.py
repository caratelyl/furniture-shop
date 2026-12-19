import uuid

from django.db import models
from django.utils import timezone

from shop.constants import ALL_ROLES


class ProductCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = 'product_categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.PROTECT,
        related_name='products',
        db_column='category_id',
    )
    name = models.CharField(max_length=200)
    description = models.TextField(null=True, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    stock_quantity = models.IntegerField(default=0)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'products'
        ordering = ['name']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name='product_price_gte_0',
            ),
            models.CheckConstraint(
                condition=models.Q(stock_quantity__gte=0),
                name='product_stock_gte_0',
            ),
        ]


class OrderStatus(models.Model):
    code = models.CharField(max_length=32, primary_key=True)
    title = models.CharField(max_length=100, unique=True)
    sort_order = models.SmallIntegerField(unique=True)

    class Meta:
        db_table = 'order_statuses'
        ordering = ['sort_order']


class Account(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.CharField(max_length=320, unique=True)
    password_hash = models.TextField()
    full_name = models.CharField(max_length=200)
    role = models.CharField(max_length=16)
    phone = models.CharField(max_length=30, null=True, blank=True)
    delivery_address = models.CharField(max_length=500, null=True, blank=True)
    email_confirmed = models.BooleanField(default=False)
    is_logged_in = models.BooleanField(default=False)
    is_blocked = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=list(ALL_ROLES)),
                name='account_role_valid',
            ),
        ]


class Order(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        Account,
        on_delete=models.PROTECT,
        related_name='orders',
        db_column='account_id',
    )
    status = models.ForeignKey(
        OrderStatus,
        on_delete=models.PROTECT,
        db_column='status_code',
    )
    delivery_address = models.CharField(max_length=500)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'orders'
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(subtotal__gte=0),
                name='order_subtotal_gte_0',
            ),
            models.CheckConstraint(
                condition=models.Q(discount_percent__gte=0, discount_percent__lte=15),
                name='order_discount_percent_range',
            ),
            models.CheckConstraint(
                condition=models.Q(discount_amount__gte=0),
                name='order_discount_amount_gte_0',
            ),
            models.CheckConstraint(
                condition=models.Q(total_amount__gte=0),
                name='order_total_gte_0',
            ),
        ]


class OrderItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        db_column='order_id',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='order_items',
        db_column='product_id',
    )
    quantity = models.IntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = 'order_items'
        constraints = [
            models.UniqueConstraint(
                fields=['order', 'product'],
                name='unique_product_per_order',
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='item_quantity_gt_0',
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0),
                name='item_unit_price_gte_0',
            ),
            models.CheckConstraint(
                condition=models.Q(line_total__gte=0),
                name='item_line_total_gte_0',
            ),
        ]
