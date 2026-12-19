import json
from decimal import Decimal

from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser


class DecimalJSONParser(JSONParser):
    """Числа с точкой читаются как Decimal, чтобы цена не теряла знаки из-за float."""

    def parse(self, stream, media_type=None, parser_context=None):
        parser_context = parser_context or {}
        encoding = parser_context.get('encoding', 'utf-8')
        try:
            decoded = stream.read().decode(encoding)
            return json.loads(decoded, parse_float=Decimal)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ParseError('Некорректный JSON') from exc
