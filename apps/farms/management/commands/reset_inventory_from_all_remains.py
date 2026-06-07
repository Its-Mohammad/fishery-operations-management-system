from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.notifications.models import Notification

from ...export_tools import parse_all_remains_inventory_excel
from ...models import (
    ContractExportBatch,
    ContractInventoryOpening,
    Farm,
    ProcessingSite,
)


class Command(BaseCommand):
    help = 'Clear operational data except users and import All Remains as opening contract inventory.'

    def add_arguments(self, parser):
        parser.add_argument('excel_path')
        parser.add_argument('--source-label', default='All Remains 2024')

    @transaction.atomic
    def handle(self, *args, **options):
        excel_path = Path(options['excel_path'])
        if not excel_path.exists():
            raise CommandError(f'Excel file was not found: {excel_path}')

        with excel_path.open('rb') as file_obj:
            parsed = parse_all_remains_inventory_excel(file_obj)

        # Delete operational data only. Auth users, groups, permissions, and roles remain intact.
        Notification.objects.all().delete()
        ContractExportBatch.objects.all().delete()
        ContractInventoryOpening.objects.all().delete()
        Farm.objects.all().delete()
        ProcessingSite.objects.all().delete()

        openings = [
            ContractInventoryOpening(
                contract_number=line['contract_number'],
                farmer_name=line['farmer_name'],
                category=line['category'],
                weight_kg=line['weight_kg'],
                boxes=line['boxes'],
                source_label=options['source_label'],
                raw_row=line['raw_row'],
            )
            for line in parsed['lines']
        ]
        ContractInventoryOpening.objects.bulk_create(openings)

        self.stdout.write(self.style.SUCCESS(
            f'Imported {len(openings)} opening inventory lines from {parsed["contract_count"]} contracts. '
            f'Total: {parsed["total_weight_kg"]} kg.'
        ))
