from rest_framework.exceptions import ParseError, UnsupportedMediaType
from rest_framework.response import Response
from rest_framework.views import exception_handler

MESSAGES = {
    'VALIDATION_ERROR': 'Переданные данные не прошли проверку',
    'INVALID_CREDENTIALS': 'Неверная пара email и пароль',
    'UNAUTHORIZED': 'Требуется авторизация',
    'FORBIDDEN': 'Недостаточно прав для выполнения операции',
    'EMAIL_NOT_CONFIRMED': 'Email ещё не подтверждён',
    'ACCOUNT_BLOCKED': 'Учётная запись заблокирована',
    'ACCOUNT_NOT_FOUND': 'Учётная запись не найдена',
    'PRODUCT_NOT_FOUND': 'Товар не найден',
    'ORDER_NOT_FOUND': 'Заказ не найден',
    'ORDER_ITEM_NOT_FOUND': 'Позиция заказа не найдена',
    'CATEGORY_NOT_FOUND': 'Категория не найдена',
    'EMAIL_ALREADY_EXISTS': 'Такой email уже зарегистрирован',
    'EMAIL_ALREADY_CONFIRMED': 'Email уже был подтверждён',
    'PRODUCT_IN_USE': 'Товар связан с позициями заказов и не может быть удалён',
    'INSUFFICIENT_STOCK': 'Недостаточный остаток или товар недоступен',
    'ORDER_NOT_EDITABLE': 'Заказ нельзя изменить в текущем статусе',
    'ORDER_NOT_CANCELLABLE': 'Заказ нельзя отменить в текущем статусе',
    'INVALID_STATUS_TRANSITION': 'Недопустимый переход между статусами заказа',
    'TOO_MANY_REQUESTS': 'Слишком много запросов. Повторите попытку позже',
}

STATUS_BY_CODE = {
    'VALIDATION_ERROR': 400,
    'INVALID_CREDENTIALS': 401,
    'UNAUTHORIZED': 401,
    'FORBIDDEN': 403,
    'EMAIL_NOT_CONFIRMED': 403,
    'ACCOUNT_BLOCKED': 403,
    'ACCOUNT_NOT_FOUND': 404,
    'PRODUCT_NOT_FOUND': 404,
    'ORDER_NOT_FOUND': 404,
    'ORDER_ITEM_NOT_FOUND': 404,
    'CATEGORY_NOT_FOUND': 404,
    'EMAIL_ALREADY_EXISTS': 409,
    'EMAIL_ALREADY_CONFIRMED': 409,
    'PRODUCT_IN_USE': 409,
    'INSUFFICIENT_STOCK': 409,
    'ORDER_NOT_EDITABLE': 409,
    'ORDER_NOT_CANCELLABLE': 409,
    'INVALID_STATUS_TRANSITION': 409,
    'TOO_MANY_REQUESTS': 429,
}


def error_body(code, details=None, message=None):
    return {
        'error': {
            'code': code,
            'message': message or MESSAGES[code],
            'details': details or [],
        }
    }


def api_error(code, details=None, message=None, status=None):
    return Response(
        error_body(code, details, message),
        status=status or STATUS_BY_CODE[code],
    )


def api_ok(data, status=200, meta=None):
    body = {'data': data}
    if meta is not None:
        body['meta'] = meta
    return Response(body, status=status)


def flatten_errors(errors, prefix=''):
    details = []
    if isinstance(errors, dict):
        for key, value in errors.items():
            field = f'{prefix}.{key}' if prefix else str(key)
            details.extend(flatten_errors(value, field))
        return details
    if isinstance(errors, list):
        if errors and isinstance(errors[0], (dict, list)):
            for index, item in enumerate(errors):
                details.extend(flatten_errors(item, f'{prefix}[{index}]'))
            return details
        for message in errors:
            details.append({'field': prefix or 'body', 'message': str(message)})
        return details
    details.append({'field': prefix or 'body', 'message': str(errors)})
    return details


def api_exception_handler(exc, context):
    if isinstance(exc, (ParseError, UnsupportedMediaType)):
        return api_error(
            'VALIDATION_ERROR',
            [{'field': 'body', 'message': 'Ожидается JSON в кодировке UTF-8'}],
        )
    return exception_handler(exc, context)
