from collections import defaultdict
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook

from .processing_tools import PROCESSING_CATEGORY_SPECS


EXPORT_CATEGORY_CHOICES = [(spec['key'], spec['label']) for spec in PROCESSING_CATEGORY_SPECS]
EXPORT_CATEGORY_LABELS = dict(EXPORT_CATEGORY_CHOICES)


def _to_decimal(value, default=Decimal('0')):
    if value in (None, ''):
        return default
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    text = str(value).strip().replace(',', '')
    if not text:
        return default
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return default


def _to_int(value, default=0):
    if value in (None, ''):
        return default
    try:
        return int(Decimal(str(value)))
    except (InvalidOperation, ValueError, TypeError):
        return default


def _normalize_contract(value):
    if value in (None, ''):
        return ''
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _category_key(value):
    text = str(value or '').strip().lower()
    compact = text.replace(' ', '')
    if not text or text == 'sum':
        return None
    if text in ['-900', 'under 900', 'under900'] or value == -900:
        return 'under_900'
    if '0.9' in compact and '1.4' in compact:
        return 'range_900_1400'
    if '900' in compact and '1400' in compact:
        return 'range_900_1400'
    if '1.4' in compact and '1.8' in compact:
        return 'range_1400_1800'
    if '1.8' in compact and '2.7' in compact:
        return 'range_1800_2700'
    if '2.7' in compact and '3.5' in compact:
        return 'range_2700_3500'
    if '3.5' in compact or '3500' in compact:
        return 'range_over_3500'
    if 'grade' in text and 'b' in text:
        return 'grade_b'
    if 'fillet' in text or 'steak' in text:
        return 'fillet_and_steak'
    return None


def parse_contract_export_excel(file_obj):
    file_obj.seek(0)
    workbook = load_workbook(file_obj, data_only=True)
    worksheet = workbook[workbook.sheetnames[0]]
    lines = []
    contract_columns = []
    for column in range(2, worksheet.max_column + 1):
        contract = _normalize_contract(worksheet.cell(row=1, column=column).value)
        if not contract or contract.lower() == 'contract' or contract == '0':
            continue
        contract_columns.append((column, contract))

    for start_column, contract in contract_columns:
        for offset in range(0, 6):
            column = start_column + offset
            category = _category_key(worksheet.cell(row=2, column=column).value)
            if not category:
                continue
            net_with_glaze = _to_decimal(worksheet.cell(row=3, column=column).value)
            net_without_glaze = _to_decimal(worksheet.cell(row=4, column=column).value)
            boxes = _to_int(worksheet.cell(row=5, column=column).value)
            if net_with_glaze <= 0 and net_without_glaze <= 0 and boxes <= 0:
                continue
            lines.append({
                'contract_number': contract,
                'category': category,
                'category_label': EXPORT_CATEGORY_LABELS.get(category, category),
                'net_with_glaze_kg': net_with_glaze,
                'net_without_glaze_kg': net_without_glaze,
                'boxes': boxes,
            })

    file_obj.seek(0)
    if not lines:
        raise ValueError('No contract export lines were found. Expected contracts in row 1, calibers in row 2, weights in rows 3-4, and boxes in row 5.')
    return {
        'sheet_name': worksheet.title,
        'line_count': len(lines),
        'contracts': sorted({line['contract_number'] for line in lines}),
        'lines': lines,
        'total_net_without_glaze_kg': sum((line['net_without_glaze_kg'] for line in lines), Decimal('0')),
        'total_boxes': sum(line['boxes'] for line in lines),
    }


ALL_REMAINS_CATEGORY_HEADERS = {
    '900-1400': 'range_900_1400',
    '1400-1800': 'range_1400_1800',
    '1800-2700': 'range_1800_2700',
    '2700-3500': 'range_2700_3500',
    '3500<': 'range_over_3500',
    '900>': 'under_900',
    'grade b': 'grade_b',
    'fillet': 'fillet_and_steak',
}


def _opening_category_key(value):
    text = str(value or '').strip().lower()
    compact = text.replace(' ', '')
    return ALL_REMAINS_CATEGORY_HEADERS.get(text) or ALL_REMAINS_CATEGORY_HEADERS.get(compact)


def _round_decimal(value):
    return _to_decimal(value).quantize(Decimal('0.01'))


def estimate_boxes_from_weight(weight_kg):
    weight = _to_decimal(weight_kg)
    if not weight:
        return 0
    sign = -1 if weight < 0 else 1
    absolute_weight = abs(weight)
    full_boxes = int(absolute_weight // Decimal('20'))
    remainder = absolute_weight - (Decimal(full_boxes) * Decimal('20'))
    if remainder > Decimal('12'):
        full_boxes += 1
    return sign * full_boxes


def parse_all_remains_inventory_excel(file_obj, sheet_name='All Remains'):
    file_obj.seek(0)
    workbook = load_workbook(file_obj, data_only=True)
    if sheet_name not in workbook.sheetnames:
        raise ValueError(f'Sheet "{sheet_name}" was not found.')
    worksheet = workbook[sheet_name]

    header_row = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True), None)
    if not header_row:
        raise ValueError('All Remains sheet is empty.')

    category_columns = []
    for index, header in enumerate(header_row, start=1):
        category = _opening_category_key(header)
        if category:
            category_columns.append((index, category, EXPORT_CATEGORY_LABELS.get(category, category)))

    if not category_columns:
        raise ValueError('No inventory category columns were found in All Remains sheet.')

    lines = []
    skipped_rows = []
    for row_number in range(2, worksheet.max_row + 1):
        contract = _normalize_contract(worksheet.cell(row=row_number, column=1).value)
        if not contract:
            continue
        if contract.strip().lower() == 'total':
            continue
        farmer_name = str(worksheet.cell(row=row_number, column=2).value or '').strip()
        row_has_value = False
        for column, category, category_label in category_columns:
            weight = _round_decimal(worksheet.cell(row=row_number, column=column).value)
            if not weight:
                continue
            row_has_value = True
            lines.append({
                'contract_number': contract,
                'farmer_name': farmer_name,
                'category': category,
                'category_label': category_label,
                'weight_kg': weight,
                'boxes': estimate_boxes_from_weight(weight),
                'raw_row': row_number,
            })
        if not row_has_value:
            skipped_rows.append(row_number)

    file_obj.seek(0)
    if not lines:
        raise ValueError('No opening inventory lines were found in All Remains sheet.')
    return {
        'sheet_name': worksheet.title,
        'line_count': len(lines),
        'contract_count': len({line['contract_number'] for line in lines}),
        'contracts': sorted({line['contract_number'] for line in lines}),
        'total_weight_kg': sum((line['weight_kg'] for line in lines), Decimal('0')),
        'lines': lines,
        'skipped_rows': skipped_rows,
    }


def build_contract_inventory(Processing, ContractExportLine, ContractInventoryOpening=None):
    inventory = defaultdict(lambda: {
        'contract_number': '',
        'category': '',
        'category_label': '',
        'opening_kg': Decimal('0'),
        'opening_boxes': 0,
        'produced_kg': Decimal('0'),
        'produced_boxes': 0,
        'exported_kg': Decimal('0'),
        'exported_boxes': 0,
    })

    if ContractInventoryOpening is not None:
        for opening in ContractInventoryOpening.objects.all():
            contract = _normalize_contract(opening.contract_number)
            if not contract:
                continue
            key = (contract, opening.category)
            row = inventory[key]
            row['contract_number'] = contract
            row['category'] = opening.category
            row['category_label'] = EXPORT_CATEGORY_LABELS.get(opening.category, opening.category)
            row['opening_kg'] += opening.weight_kg or Decimal('0')
            row['opening_boxes'] += opening.boxes or 0

    for record in Processing.objects.exclude(contract_number=''):
        contract = _normalize_contract(record.contract_number)
        if not contract:
            continue
        for spec in PROCESSING_CATEGORY_SPECS:
            key = (contract, spec['key'])
            row = inventory[key]
            row['contract_number'] = contract
            row['category'] = spec['key']
            row['category_label'] = spec['label']
            row['produced_kg'] += getattr(record, spec['weight_field'], Decimal('0')) or Decimal('0')
            row['produced_boxes'] += getattr(record, spec['box_field'], 0) or 0

    for line in ContractExportLine.objects.select_related('batch').all():
        contract = _normalize_contract(line.contract_number)
        key = (contract, line.category)
        row = inventory[key]
        row['contract_number'] = contract
        row['category'] = line.category
        row['category_label'] = EXPORT_CATEGORY_LABELS.get(line.category, line.category)
        row['exported_kg'] += line.net_without_glaze_kg or Decimal('0')
        row['exported_boxes'] += line.boxes or 0

    rows = []
    for row in inventory.values():
        row['available_kg'] = row['opening_kg'] + row['produced_kg'] - row['exported_kg']
        row['available_boxes'] = row['opening_boxes'] + row['produced_boxes'] - row['exported_boxes']
        if row['opening_kg'] or row['opening_boxes'] or row['produced_kg'] or row['produced_boxes'] or row['exported_kg'] or row['exported_boxes']:
            rows.append(row)
    rows.sort(key=lambda item: (item['contract_number'], item['category_label']))
    return rows
