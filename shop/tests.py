from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from shop.middleware import RateLimitMiddleware
from shop.models import Account, Product
from shop.seed import (
    ADMIN_PASSWORD,
    CHAIR_ID,
    CLIENT_ID,
    OPERATOR_PASSWORD,
    ORDER_NEW_ID,
    SOFA_ID,
    SOFAS_ID,
    USER_PASSWORD,
    WARDROBE_ID,
    seed_database,
)


@override_settings(RATE_LIMIT_MAX=10000)
class FurnitureApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_database()

    def setUp(self):
        RateLimitMiddleware.hits.clear()
        self.client = APIClient()

    def login(self, email, password):
        response = self.client.post(
            '/api/v1/auth/login',
            {'email': email, 'password': password},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()['data']['id']

    def test_guest_sees_catalog_and_cannot_open_orders(self):
        products = self.client.get('/api/v1/products')
        self.assertEqual(products.status_code, 200)
        self.assertEqual(products.json()['meta']['total'], 4)
        self.assertEqual(self.client.get('/api/v1/categories').status_code, 200)
        orders = self.client.get('/api/v1/orders')
        self.assertEqual(orders.status_code, 401)
        self.assertEqual(orders.json()['error']['code'], 'UNAUTHORIZED')

    def test_catalog_filters(self):
        response = self.client.get('/api/v1/products', {'categoryId': SOFAS_ID, 'available': 'true'})
        self.assertEqual(response.status_code, 200)
        names = [item['name'] for item in response.json()['data']]
        self.assertEqual(names, ['Диван «Комфорт»'])
        hidden = self.client.get('/api/v1/products', {'available': 'false'})
        self.assertEqual(hidden.json()['data'][0]['id'], WARDROBE_ID)
        found = self.client.get('/api/v1/products', {'query': 'диван'})
        self.assertEqual(found.status_code, 200)
        self.assertEqual(found.json()['meta']['total'], 1)
        self.assertEqual(found.json()['data'][0]['name'], 'Диван «Комфорт»')

    def test_register_confirm_and_login(self):
        created = self.client.post('/api/v1/auth/register', {
            'email': 'New.User@example.com',
            'password': 'User12345!',
            'fullName': 'Новиков Павел Андреевич',
        }, format='json')
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()['data']['email'], 'new.user@example.com')

        denied = self.client.post('/api/v1/auth/login', {
            'email': 'new.user@example.com',
            'password': 'User12345!',
        }, format='json')
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()['error']['code'], 'EMAIL_NOT_CONFIRMED')

        confirmed = self.client.post('/api/v1/auth/confirm-email', {'email': 'new.user@example.com'}, format='json')
        self.assertEqual(confirmed.status_code, 200)
        self.assertTrue(self.login('new.user@example.com', 'User12345!'))

        duplicate = self.client.post('/api/v1/auth/register', {
            'email': 'new.user@example.com',
            'password': 'User12345!',
            'fullName': 'Новиков Павел Андреевич',
        }, format='json')
        self.assertEqual(duplicate.status_code, 409)

    def test_blocked_and_bad_password(self):
        blocked = self.client.post('/api/v1/auth/login', {
            'email': 'blocked@example.com',
            'password': USER_PASSWORD,
        }, format='json')
        self.assertEqual(blocked.json()['error']['code'], 'ACCOUNT_BLOCKED')

        wrong = self.client.post('/api/v1/auth/login', {
            'email': 'client@example.com',
            'password': 'Wrong12345!',
        }, format='json')
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(wrong.json()['error']['code'], 'INVALID_CREDENTIALS')

    def test_profile_logout_and_blocked_session(self):
        user_id = self.login('client@example.com', USER_PASSWORD)
        profile = self.client.get('/api/v1/account', HTTP_X_USER_ID=user_id)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()['data']['fullName'], 'Иванов Иван Иванович')
        self.assertNotIn('password', profile.json()['data'])

        logged_out = self.client.post('/api/v1/auth/logout', HTTP_X_USER_ID=user_id)
        self.assertEqual(logged_out.status_code, 200)
        again = self.client.get('/api/v1/account', HTTP_X_USER_ID=user_id)
        self.assertEqual(again.status_code, 401)

        blocked = Account.objects.get(email='blocked@example.com')
        blocked.is_logged_in = True
        blocked.save(update_fields=['is_logged_in'])
        forbidden = self.client.get('/api/v1/account', HTTP_X_USER_ID=str(blocked.id))
        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(forbidden.json()['error']['code'], 'ACCOUNT_BLOCKED')

    def test_discount_matches_specification(self):
        user_id = self.login('client@example.com', USER_PASSWORD)
        response = self.client.post('/api/v1/orders', {
            'deliveryAddress': 'Минск, ул. Ленина, 10',
            'items': [{'productId': SOFA_ID, 'quantity': 1}],
        }, format='json', HTTP_X_USER_ID=user_id)
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()['data']
        self.assertEqual(data['subtotal'], 1250.0)
        self.assertEqual(data['discountPercent'], 4.0)
        self.assertEqual(data['discountAmount'], 50.0)
        self.assertEqual(data['totalAmount'], 1200.0)
        self.assertEqual(data['status'], 'NEW')
        self.assertEqual(Product.objects.get(id=SOFA_ID).stock_quantity, 4)

        denied = self.client.post('/api/v1/orders', {
            'deliveryAddress': 'Минск, ул. Ленина, 10',
            'items': [{'productId': WARDROBE_ID, 'quantity': 1}],
        }, format='json', HTTP_X_USER_ID=user_id)
        self.assertEqual(denied.status_code, 409)
        self.assertEqual(denied.json()['error']['code'], 'INSUFFICIENT_STOCK')

    def test_roles_products_and_contacts(self):
        user_id = self.login('client@example.com', USER_PASSWORD)
        operator_id = self.login('operator@example.com', OPERATOR_PASSWORD)
        admin_id = self.login('admin@example.com', ADMIN_PASSWORD)

        forbidden = self.client.post('/api/v1/products', {
            'name': 'Тумба',
            'categoryId': SOFAS_ID,
            'price': '100.00',
            'stockQuantity': 1,
        }, format='json', HTTP_X_USER_ID=user_id)
        self.assertEqual(forbidden.status_code, 403)

        created = self.client.post('/api/v1/products', {
            'name': 'Тумба «Лофт»',
            'description': 'Прикроватная тумба',
            'categoryId': SOFAS_ID,
            'price': '100.50',
            'stockQuantity': 2,
        }, format='json', HTTP_X_USER_ID=admin_id)
        self.assertEqual(created.status_code, 201, created.content)
        product_id = created.json()['data']['id']
        self.assertTrue(created.json()['data']['isAvailable'])

        availability = self.client.patch(
            f'/api/v1/products/{product_id}/availability',
            {'isAvailable': False},
            format='json',
            HTTP_X_USER_ID=operator_id,
        )
        self.assertEqual(availability.status_code, 200)
        self.assertFalse(availability.json()['data']['isAvailable'])

        removed = self.client.delete(f'/api/v1/products/{product_id}', HTTP_X_USER_ID=admin_id)
        self.assertEqual(removed.status_code, 204)
        in_use = self.client.delete(f'/api/v1/products/{SOFA_ID}', HTTP_X_USER_ID=admin_id)
        self.assertEqual(in_use.status_code, 409)
        self.assertEqual(in_use.json()['error']['code'], 'PRODUCT_IN_USE')

        contacts = self.client.patch(
            f'/api/v1/accounts/{CLIENT_ID}/contacts',
            {'phone': '+375291110000'},
            format='json',
            HTTP_X_USER_ID=operator_id,
        )
        self.assertEqual(contacts.status_code, 200)
        self.assertEqual(contacts.json()['data']['phone'], '+375291110000')

    def test_order_status_items_and_cancel(self):
        user_id = self.login('client@example.com', USER_PASSWORD)
        operator_id = self.login('operator@example.com', OPERATOR_PASSWORD)

        own = self.client.get(f'/api/v1/orders/{ORDER_NEW_ID}', HTTP_X_USER_ID=user_id)
        self.assertEqual(own.status_code, 200)
        self.assertEqual(len(own.json()['data']['items']), 2)

        user_status = self.client.patch(
            f'/api/v1/orders/{ORDER_NEW_ID}/status',
            {'statusCode': 'PROCESSING'},
            format='json',
            HTTP_X_USER_ID=user_id,
        )
        self.assertEqual(user_status.status_code, 403)

        changed = self.client.patch(
            f'/api/v1/orders/{ORDER_NEW_ID}/status',
            {'statusCode': 'COMPLETED'},
            format='json',
            HTTP_X_USER_ID=operator_id,
        )
        self.assertEqual(changed.status_code, 409)

        moved = self.client.patch(
            f'/api/v1/orders/{ORDER_NEW_ID}/status',
            {'statusCode': 'PROCESSING'},
            format='json',
            HTTP_X_USER_ID=operator_id,
        )
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.json()['data']['status'], 'PROCESSING')

        operator_cancel = self.client.delete(f'/api/v1/orders/{ORDER_NEW_ID}', HTTP_X_USER_ID=operator_id)
        self.assertEqual(operator_cancel.status_code, 403)

        added = self.client.post(
            f'/api/v1/orders/{ORDER_NEW_ID}/items',
            {'productId': SOFA_ID, 'quantity': 1},
            format='json',
            HTTP_X_USER_ID=user_id,
        )
        self.assertEqual(added.status_code, 409)

        chair = self.client.patch(
            f'/api/v1/orders/{ORDER_NEW_ID}/items/55555555-5555-4555-8555-555555555504',
            {'quantity': 1},
            format='json',
            HTTP_X_USER_ID=operator_id,
        )
        self.assertEqual(chair.status_code, 200, chair.content)
        self.assertEqual(chair.json()['data']['lineTotal'], 420.0)
        self.assertEqual(Product.objects.get(id=CHAIR_ID).stock_quantity, 13)

    def test_operator_management(self):
        admin_id = self.login('admin@example.com', ADMIN_PASSWORD)
        created = self.client.post('/api/v1/operators', {
            'email': 'new.operator@example.com',
            'password': 'Operator123!',
            'fullName': 'Орлова Мария Игоревна',
        }, format='json', HTTP_X_USER_ID=admin_id)
        self.assertEqual(created.status_code, 201, created.content)
        operator_id = created.json()['data']['id']
        blocked = self.client.patch(
            f'/api/v1/operators/{operator_id}',
            {'isBlocked': True},
            format='json',
            HTTP_X_USER_ID=admin_id,
        )
        self.assertEqual(blocked.status_code, 200)
        self.assertTrue(blocked.json()['data']['isBlocked'])
        self.assertFalse(Account.objects.get(id=operator_id).is_logged_in)

    @override_settings(RATE_LIMIT_MAX=2)
    def test_too_many_requests(self):
        RateLimitMiddleware.hits.clear()
        self.assertEqual(self.client.get('/api/v1/categories').status_code, 200)
        self.assertEqual(self.client.get('/api/v1/categories').status_code, 200)
        limited = self.client.get('/api/v1/categories')
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.json()['error']['code'], 'TOO_MANY_REQUESTS')
