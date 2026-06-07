from datetime import date
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from openpyxl import Workbook

from .export_tools import build_contract_inventory, estimate_boxes_from_weight, parse_all_remains_inventory_excel
from .models import ContractExportBatch, ContractExportLine, ContractInventoryOpening, Farm, Processing, ProcessingExport, ProcessingSite
from .processing_tools import build_processing_site_inventory, parse_processing_excel


class ProcessingExcelParserTest(TestCase):
    def test_parse_processing_excel_extracts_header_metrics_and_categories(self):
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = 'premium'
        worksheet.cell(row=1, column=2).value = 'loading : 153 Farm: sabah mohammadi date: 2026-march-18 contract NO° : 1015 processing sire: bagheri'
        worksheet.cell(row=1, column=11).value = 'Input raw fish(kg)'
        worksheet.cell(row=1, column=12).value = 7008
        worksheet.cell(row=2, column=11).value = 'Fish casualties(kg)'
        worksheet.cell(row=2, column=12).value = 10
        worksheet.cell(row=3, column=11).value = 'heads(kg)'
        worksheet.cell(row=3, column=12).value = 125
        worksheet.cell(row=4, column=11).value = 'Gross weight(kg)'
        worksheet.cell(row=5, column=11).value = 'Fish W without box(kg)'
        worksheet.cell(row=6, column=11).value = 'Net weight(kg)'
        worksheet.cell(row=7, column=11).value = 'Amount of W loss(kg)'
        worksheet.cell(row=8, column=11).value = 'Body loss(%)'
        worksheet.cell(row=9, column=11).value = 'liver(kg)'
        worksheet.cell(row=9, column=12).value = 11
        worksheet.cell(row=10, column=11).value = 'Caviar(kg)'
        worksheet.cell(row=10, column=12).value = 9

        categories = [
            ('0.9  -  1.4', 1200.5, 1100.5, 1067.485, 66),
            ('1.4  -  1.8', 800.2, 760.2, 737.394, 40),
            ('1.8   -   2.7', 400.7, 380.7, 369.279, 20),
            ('2.7   -  3.5', 100.6, 95.6, 92.732, 5),
            ('grade B', 50.0, 48.0, 46.56, 2),
            ('-900', 30.5, 29.5, 28.615, 1),
            ('uncomplet', 25.5, 24.5, 23.765, 1),
            ('3.5<', 75.0, 72.0, 69.84, 3),
        ]
        for index, (label, gross_weight, fish_without_box, net_weight, boxes) in enumerate(categories, start=2):
            worksheet.cell(row=index, column=14).value = label
            worksheet.cell(row=index, column=15).value = gross_weight
            worksheet.cell(row=index, column=16).value = fish_without_box
            worksheet.cell(row=index, column=18).value = net_weight
            worksheet.cell(row=index, column=19).value = boxes

        content = BytesIO()
        workbook.save(content)
        parsed = parse_processing_excel(content)

        self.assertEqual(parsed['metadata']['loading_reference'], '153')
        self.assertEqual(parsed['metadata']['farm_name'], 'sabah mohammadi')
        self.assertEqual(parsed['metadata']['contract_number'], '1015')
        self.assertEqual(parsed['metadata']['processing_site'], 'bagheri')
        self.assertEqual(parsed['metadata']['processing_date_value'], date(2026, 3, 18))
        self.assertEqual(parsed['metrics']['input_raw_fish_kg'], Decimal('7008'))
        self.assertEqual(parsed['metrics']['fish_casualties_kg'], Decimal('10'))
        self.assertEqual(parsed['categories']['range_900_1400']['gross_weight'], Decimal('1200.5'))
        self.assertEqual(parsed['categories']['range_900_1400']['fish_without_box'], Decimal('1100.5'))
        self.assertEqual(parsed['categories']['range_over_3500']['boxes'], 3)
        self.assertEqual(parsed['metrics']['gross_weight_kg'], Decimal('2683.0'))
        self.assertEqual(parsed['metrics']['fish_without_box_kg'], Decimal('2511.0'))
        self.assertEqual(parsed['metrics']['net_weight_kg'], Decimal('2435.67'))
        self.assertEqual(parsed['total_process_weight'], Decimal('2511.0'))


class ProcessingInventoryTest(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='processor', password='pass123', role='processing_staff')
        self.farm = Farm.objects.create(
            name='Demo Farm',
            owner_name='Owner',
            location='Somewhere',
            fish_type='salmon',
            estimated_tonnage=1000,
            created_by=self.user,
        )
        self.site = ProcessingSite.objects.create(name='Bagheri')

    def test_site_inventory_subtracts_manual_exports(self):
        Processing.objects.create(
            farm=self.farm,
            site=self.site,
            processed_by=self.user,
            processing_date=date(2026, 3, 18),
            total_tonnage=300,
            range_900_1400_kg=Decimal('120'),
            range_900_1400_boxes=10,
            range_1400_1800_kg=Decimal('180'),
            range_1400_1800_boxes=12,
        )
        ProcessingExport.objects.create(
            farm=self.farm,
            site=self.site,
            recorded_by=self.user,
            export_date=date(2026, 3, 19),
            reference_code='export-1',
            range_900_1400_kg=Decimal('20'),
            range_900_1400_boxes=2,
        )

        summary = build_processing_site_inventory(self.site)
        first_row = summary['rows'][0]

        self.assertEqual(first_row['produced_weight'], Decimal('120'))
        self.assertEqual(first_row['exported_weight'], Decimal('20'))
        self.assertEqual(first_row['current_weight'], Decimal('100'))
        self.assertEqual(summary['total_current_weight'], Decimal('280'))


class ContractInventoryTest(TestCase):
    def test_estimate_boxes_from_weight_uses_twenty_kg_and_remainder_threshold(self):
        self.assertEqual(estimate_boxes_from_weight(Decimal('69')), 3)
        self.assertEqual(estimate_boxes_from_weight(Decimal('74')), 4)
        self.assertEqual(estimate_boxes_from_weight(Decimal('100')), 5)
        self.assertEqual(estimate_boxes_from_weight(Decimal('-34.36')), -2)

    def test_parse_all_remains_extracts_opening_inventory_and_boxes(self):
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = 'All Remains'
        headers = ['Contract Code', 'Farmer', ' 900-1400', ' 1400-1800', ' 1800-2700', ' 2700-3500', ' 3500<', ' 900>', ' Grade B', ' Fillet', 'Total Processing Remains']
        for column, header in enumerate(headers, start=1):
            worksheet.cell(row=1, column=column).value = header
        worksheet.cell(row=2, column=1).value = '10281'
        worksheet.cell(row=2, column=2).value = 'Amiri'
        worksheet.cell(row=2, column=3).value = 74
        worksheet.cell(row=2, column=4).value = -34.36
        worksheet.cell(row=3, column=1).value = 'Total'
        worksheet.cell(row=3, column=3).value = 39.64

        content = BytesIO()
        workbook.save(content)
        parsed = parse_all_remains_inventory_excel(content)

        self.assertEqual(parsed['line_count'], 2)
        self.assertEqual(parsed['contract_count'], 1)
        self.assertEqual(parsed['lines'][0]['category'], 'range_900_1400')
        self.assertEqual(parsed['lines'][0]['boxes'], 4)
        self.assertEqual(parsed['lines'][1]['boxes'], -2)

    def test_contract_inventory_uses_opening_balance_and_exports(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(username='processor2', password='pass123', role='processing_staff')
        batch = ContractExportBatch.objects.create(uploaded_by=user, export_date=date(2026, 5, 12), excel_file='contract_exports/demo.xlsx')
        ContractInventoryOpening.objects.create(
            contract_number='10281',
            farmer_name='Amiri',
            category='range_900_1400',
            weight_kg=Decimal('74'),
            boxes=4,
        )
        ContractExportLine.objects.create(
            batch=batch,
            contract_number='10281',
            category='range_900_1400',
            net_without_glaze_kg=Decimal('20'),
            boxes=1,
        )

        rows = build_contract_inventory(Processing, ContractExportLine, ContractInventoryOpening)
        row = rows[0]

        self.assertEqual(row['opening_kg'], Decimal('74'))
        self.assertEqual(row['opening_boxes'], 4)
        self.assertEqual(row['available_kg'], Decimal('54'))
        self.assertEqual(row['available_boxes'], 3)
