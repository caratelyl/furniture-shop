import re
import threading
import time
import uuid
from collections import defaultdict, deque

from django.conf import settings
from django.http import JsonResponse

from shop.constants import ALL_ROLES, ROLE_ADMIN, ROLE_OPERATOR, ROLE_USER, STAFF_ROLES
from shop.errors import STATUS_BY_CODE, error_body

PUBLIC = None

# Более конкретные пути стоят выше общих: availability раньше карточки товара,
# items раньше отмены заказа, status раньше смены адреса.
RULES = [
    ('GET', re.compile(r'^/$'), PUBLIC),
    ('POST', re.compile(r'^/auth/register$'), PUBLIC),
    ('POST', re.compile(r'^/auth/confirm-email$'), PUBLIC),
    ('POST', re.compile(r'^/auth/login$'), PUBLIC),
    ('POST', re.compile(r'^/auth/password-reset$'), PUBLIC),
    ('POST', re.compile(r'^/auth/logout$'), ALL_ROLES),
    ('GET', re.compile(r'^/account$'), ALL_ROLES),
    ('GET', re.compile(r'^/categories$'), PUBLIC),
    ('GET', re.compile(r'^/products$'), PUBLIC),
    ('GET', re.compile(r'^/products/[^/]+$'), PUBLIC),
    ('POST', re.compile(r'^/products$'), {ROLE_ADMIN}),
    ('PATCH', re.compile(r'^/products/[^/]+/availability$'), STAFF_ROLES),
    ('PATCH', re.compile(r'^/products/[^/]+$'), {ROLE_ADMIN}),
    ('DELETE', re.compile(r'^/products/[^/]+$'), {ROLE_ADMIN}),
    ('GET', re.compile(r'^/orders$'), ALL_ROLES),
    ('POST', re.compile(r'^/orders$'), {ROLE_USER}),
    ('PATCH', re.compile(r'^/orders/[^/]+/status$'), STAFF_ROLES),
    ('GET', re.compile(r'^/orders/[^/]+/items/[^/]+$'), ALL_ROLES),
    ('PATCH', re.compile(r'^/orders/[^/]+/items/[^/]+$'), ALL_ROLES),
    ('DELETE', re.compile(r'^/orders/[^/]+/items/[^/]+$'), ALL_ROLES),
    ('GET', re.compile(r'^/orders/[^/]+/items$'), ALL_ROLES),
    ('POST', re.compile(r'^/orders/[^/]+/items$'), ALL_ROLES),
    ('GET', re.compile(r'^/orders/[^/]+$'), ALL_ROLES),
    ('PATCH', re.compile(r'^/orders/[^/]+$'), ALL_ROLES),
    ('DELETE', re.compile(r'^/orders/[^/]+$'), {ROLE_USER, ROLE_ADMIN}),
    ('PATCH', re.compile(r'^/accounts/[^/]+/contacts$'), STAFF_ROLES),
    ('GET', re.compile(r'^/operators$'), {ROLE_ADMIN}),
    ('POST', re.compile(r'^/operators$'), {ROLE_ADMIN}),
    ('GET', re.compile(r'^/operators/[^/]+$'), {ROLE_ADMIN}),
    ('PATCH', re.compile(r'^/operators/[^/]+$'), {ROLE_ADMIN}),
]


def json_error(code, details=None):
    return JsonResponse(
        error_body(code, details),
        status=STATUS_BY_CODE[code],
        json_dumps_params={'ensure_ascii': False},
    )


def api_path(path):
    path = path.split('?', 1)[0]
    if len(path) > 1 and path.endswith('/'):
        path = path[:-1]
    prefix = '/api/v1'
    if path != prefix and not path.startswith(prefix + '/'):
        return None
    return path[len(prefix):] or '/'


def match_rule(method, path):
    for rule_method, pattern, roles in RULES:
        if method == rule_method and pattern.fullmatch(path):
            return roles
    return 'UNMATCHED'


class RateLimitMiddleware:
    """429 TOO MANY REQUESTS. Счётчик хранится в памяти процесса, отдельно для каждого IP."""

    hits = defaultdict(deque)
    lock = threading.Lock()

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if api_path(request.path) is None:
            return self.get_response(request)

        limit = int(getattr(settings, 'RATE_LIMIT_MAX', 60))
        window = int(getattr(settings, 'RATE_LIMIT_WINDOW', 60))
        if limit <= 0:
            return self.get_response(request)

        ip = request.META.get('REMOTE_ADDR') or 'unknown'
        now = time.monotonic()
        with self.lock:
            bucket = self.hits[ip]
            while bucket and now - bucket[0] > window:
                bucket.popleft()
            if len(bucket) >= limit:
                return json_error('TOO_MANY_REQUESTS')
            bucket.append(now)
        return self.get_response(request)


class AccessControlMiddleware:
    """403 FORBIDDEN для чужой роли и заблокированной учётной записи.

    Здесь же проверяется заголовок X-User-Id: без входа защищённый запрос
    получает 401, потому что решение о 403 возможно только после идентификации.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = api_path(request.path)
        if path is None:
            return self.get_response(request)

        roles = match_rule(request.method, path)
        if roles == 'UNMATCHED' or roles is PUBLIC:
            request.account = None
            return self.get_response(request)

        account, error = self._account(request)
        if error is not None:
            return error
        if account.role not in roles:
            return json_error('FORBIDDEN')
        request.account = account
        return self.get_response(request)

    def _account(self, request):
        from shop.models import Account

        raw = request.headers.get('X-User-Id', '').strip()
        if not raw:
            return None, json_error('UNAUTHORIZED')
        try:
            account_id = uuid.UUID(raw)
        except ValueError:
            return None, json_error('UNAUTHORIZED')

        account = Account.objects.filter(id=account_id).first()
        if account is None or not account.is_logged_in:
            return None, json_error('UNAUTHORIZED')
        if account.is_blocked:
            return None, json_error('ACCOUNT_BLOCKED')
        return account, None
