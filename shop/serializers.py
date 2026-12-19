import re

from rest_framework import serializers

from shop.constants import ORDER_STATUSES

REQUIRED = {'required': 'Поле обязательно', 'null': 'Поле не может быть пустым'}
TEXT = {
    **REQUIRED,
    'blank': 'Поле не может быть пустым',
    'max_length': 'Слишком длинное значение',
    'min_length': 'Слишком короткое значение',
    'invalid': 'Некорректное значение',
}
PHONE_RE = re.compile(r'^\+?[0-9]{7,15}$')


def validate_password_strength(value):
    if not isinstance(value, str) or not (8 <= len(value) <= 128):
        raise serializers.ValidationError('Пароль должен содержать от 8 до 128 символов')
    if not re.search(r'[A-Za-z]', value) or not re.search(r'\d', value):
        raise serializers.ValidationError('Пароль должен содержать хотя бы одну букву и одну цифру')
    return value


def validate_person_name(value):
    value = value.strip()
    if not value or len(value) > 200:
        raise serializers.ValidationError('ФИО должно содержать от 1 до 200 символов')
    return value


class StrictBooleanField(serializers.BooleanField):
    def to_internal_value(self, data):
        if not isinstance(data, bool):
            self.fail('invalid')
        return data


class LowerEmailField(serializers.EmailField):
    def __init__(self, **kwargs):
        kwargs.setdefault('max_length', 320)
        kwargs.setdefault('error_messages', {
            **TEXT,
            'invalid': 'Некорректный формат email',
        })
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        return value.strip().lower()


class RegisterSerializer(serializers.Serializer):
    email = LowerEmailField()
    password = serializers.CharField(
        min_length=8,
        max_length=128,
        trim_whitespace=False,
        error_messages=TEXT,
        validators=[validate_password_strength],
    )
    fullName = serializers.CharField(max_length=200, error_messages=TEXT)

    def validate_fullName(self, value):
        return validate_person_name(value)


class EmailSerializer(serializers.Serializer):
    email = LowerEmailField()


class LoginSerializer(serializers.Serializer):
    email = LowerEmailField()
    password = serializers.CharField(
        allow_blank=False,
        trim_whitespace=False,
        error_messages=TEXT,
    )


class PasswordResetSerializer(serializers.Serializer):
    email = LowerEmailField()
    newPassword = serializers.CharField(
        min_length=8,
        max_length=128,
        trim_whitespace=False,
        error_messages=TEXT,
        validators=[validate_password_strength],
    )


class ProductWriteSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=1, max_length=200, error_messages=TEXT)
    description = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
        error_messages=TEXT,
    )
    categoryId = serializers.UUIDField(error_messages={**TEXT, 'invalid': 'Ожидается UUID'})
    price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        error_messages={**TEXT, 'min_value': 'Цена не может быть отрицательной', 'max_decimal_places': 'Не более 2 знаков после запятой'},
    )
    stockQuantity = serializers.IntegerField(
        min_value=0,
        error_messages={**TEXT, 'invalid': 'Остаток должен быть целым числом', 'min_value': 'Остаток не может быть отрицательным'},
    )

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Название не может быть пустым')
        return value

    def validate_price(self, value):
        exponent = value.as_tuple().exponent
        if isinstance(exponent, int) and exponent < -2:
            raise serializers.ValidationError('Не более 2 знаков после запятой')
        return value


class ProductPatchSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, min_length=1, max_length=200, error_messages=TEXT)
    description = serializers.CharField(required=False, allow_null=True, allow_blank=True, error_messages=TEXT)
    categoryId = serializers.UUIDField(required=False, error_messages={**TEXT, 'invalid': 'Ожидается UUID'})
    price = serializers.DecimalField(
        required=False,
        max_digits=12,
        decimal_places=2,
        min_value=0,
        error_messages={**TEXT, 'min_value': 'Цена не может быть отрицательной'},
    )
    stockQuantity = serializers.IntegerField(
        required=False,
        min_value=0,
        error_messages={**TEXT, 'invalid': 'Остаток должен быть целым числом', 'min_value': 'Остаток не может быть отрицательным'},
    )
    isAvailable = StrictBooleanField(required=False, error_messages={**TEXT, 'invalid': 'Ожидается true или false'})

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Название не может быть пустым')
        return value

    def validate_price(self, value):
        exponent = value.as_tuple().exponent
        if isinstance(exponent, int) and exponent < -2:
            raise serializers.ValidationError('Не более 2 знаков после запятой')
        return value


class AvailabilitySerializer(serializers.Serializer):
    isAvailable = StrictBooleanField(error_messages={**TEXT, 'invalid': 'Ожидается true или false'})


class OrderLineSerializer(serializers.Serializer):
    productId = serializers.UUIDField(error_messages={**TEXT, 'invalid': 'Ожидается UUID'})
    quantity = serializers.IntegerField(
        min_value=1,
        error_messages={**TEXT, 'invalid': 'Количество должно быть целым числом', 'min_value': 'Количество не меньше 1'},
    )


class OrderCreateSerializer(serializers.Serializer):
    deliveryAddress = serializers.CharField(min_length=1, max_length=500, error_messages=TEXT)
    items = serializers.ListField(
        child=OrderLineSerializer(),
        min_length=1,
        max_length=50,
        error_messages={
            **TEXT,
            'min_length': 'Нужна хотя бы одна позиция',
            'max_length': 'Не больше 50 позиций',
            'not_a_list': 'Ожидается список позиций',
        },
    )

    def validate_deliveryAddress(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Адрес доставки не может быть пустым')
        return value


class OrderAddressSerializer(serializers.Serializer):
    deliveryAddress = serializers.CharField(min_length=1, max_length=500, error_messages=TEXT)

    def validate_deliveryAddress(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Адрес доставки не может быть пустым')
        return value


class OrderStatusSerializer(serializers.Serializer):
    statusCode = serializers.CharField(error_messages=TEXT)

    def validate_statusCode(self, value):
        if value not in ORDER_STATUSES or value == 'NEW':
            raise serializers.ValidationError(
                'Допустимы PROCESSING, READY, COMPLETED или CANCELLED'
            )
        return value


class OrderItemCreateSerializer(serializers.Serializer):
    productId = serializers.UUIDField(error_messages={**TEXT, 'invalid': 'Ожидается UUID'})
    quantity = serializers.IntegerField(
        min_value=1,
        error_messages={**TEXT, 'invalid': 'Количество должно быть целым числом', 'min_value': 'Количество не меньше 1'},
    )


class OrderItemQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(
        min_value=1,
        error_messages={**TEXT, 'invalid': 'Количество должно быть целым числом', 'min_value': 'Количество не меньше 1'},
    )


class ContactsSerializer(serializers.Serializer):
    phone = serializers.CharField(required=False, allow_null=True, max_length=30, error_messages=TEXT)
    deliveryAddress = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=False,
        max_length=500,
        error_messages=TEXT,
    )

    def validate_phone(self, value):
        if value is None:
            return None
        value = value.strip()
        if not PHONE_RE.fullmatch(value):
            raise serializers.ValidationError('Некорректный формат телефона')
        return value

    def validate_deliveryAddress(self, value):
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Адрес не может быть пустым')
        return value


class OperatorCreateSerializer(serializers.Serializer):
    email = LowerEmailField()
    password = serializers.CharField(
        min_length=8,
        max_length=128,
        trim_whitespace=False,
        error_messages=TEXT,
        validators=[validate_password_strength],
    )
    fullName = serializers.CharField(max_length=200, error_messages=TEXT)

    def validate_fullName(self, value):
        return validate_person_name(value)


class OperatorPatchSerializer(serializers.Serializer):
    fullName = serializers.CharField(required=False, max_length=200, error_messages=TEXT)
    email = LowerEmailField(required=False)
    isBlocked = StrictBooleanField(required=False, error_messages={**TEXT, 'invalid': 'Ожидается true или false'})

    def validate_fullName(self, value):
        return validate_person_name(value)


class ErrorDetailSerializer(serializers.Serializer):
    field = serializers.CharField()
    message = serializers.CharField()


class ErrorBodySerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    details = ErrorDetailSerializer(many=True)


class ErrorResponseSerializer(serializers.Serializer):
    error = ErrorBodySerializer()
