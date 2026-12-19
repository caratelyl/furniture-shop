from django.core.management.base import BaseCommand

from shop.models import Account
from shop.seed import seed_database


class Command(BaseCommand):
    help = 'Заполняет базу учебными данными мебельного магазина. Повторный запуск перезаписывает их.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--if-empty',
            action='store_true',
            help='Ничего не делать, если учётные записи уже есть',
        )

    def handle(self, *args, **options):
        if options['if_empty'] and Account.objects.exists():
            self.stdout.write('База уже заполнена, начальные данные не перезаписывались.')
            return
        seed_database()
        self.stdout.write(self.style.SUCCESS('Учебные данные мебельного магазина записаны.'))
