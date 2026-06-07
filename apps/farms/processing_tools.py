from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re

from openpyxl import load_workbook


PROCESSING_CATEGORY_SPECS = [
    {
        'key': 'range_900_1400',
        'label': '900-1.4 kg',
        'weight_field': 'range_900_1400_kg',
        'box_field': 'range_900_1400_boxes',
        'summary_label': '900-1.4gr',
    },
    {
        'key': 'range_1400_1800',
        'label': '1.4-1.8 kg',
        'weight_field': 'range_1400_1800_kg',
        'box_field': 'range_1400_1800_boxes',
        'summary_label': '1.4-1.8gr',
    },
    {
        'key': 'range_1800_2700',
        'label': '1.8-2.7 kg',
        'weight_field': 'range_1800_2700_kg',
        'box_field': 'range_1800_2700_boxes',
        'summary_label': '1.8-2.7gr',
    },
    {
        'key': 'range_2700_3500',
        'label': '2.7-3.5 kg',
        'weight_field': 'range_2700_3500_kg',
        'box_field': 'range_2700_3500_boxes',
        'summary_label': '2.7-3.5gr',
    },
    {
        'key': 'range_over_3500',
        'label': '3.5+ kg',
        'weight_field': 'range_over_3500_kg',
        'box_field': 'range_over_3500_boxes',
        'summary_label': '3.5<',
    },
    {
        'key': 'grade_b',
        'label': 'Grade B',
        'weight_field': 'grade_b_kg',
        'box_field': 'grade_b_boxes',
        'summary_label': 'Grade B',
    },
    {
        'key': 'under_900',
        'label': 'Under 900 g',
        'weight_field': 'under_900_kg',
        'box_field': 'under_900_boxes',
        'summary_label': 'under 900 gr',
    },
    {
        'key': 'fillet_and_steak',
        'label': 'Fillet and steak',
        'weight_field': 'fillet_and_steak_kg',
        'box_field': 'fillet_and_steak_boxes',
        'summary_label': 'fillet and steak',
    },
]


RAW_METRIC_SPECS = [
    ('input_raw_fish_kg', 'Input raw fish'),
    ('fish_casualties_kg', 'Fish casualties'),
    ('heads_kg', 'Heads'),
    ('gills_kg', 'Gills'),
    ('liver_kg', 'Liver'),
    ('caviar_kg', 'Caviar'),
    ('glaze_ratio', 'Glaze'),
    ('gross_weight_kg', 'Gross weight'),
    ('fish_without_box_kg', 'Fish without box'),
    ('net_weight_kg', 'Net weight'),
    ('weight_loss_kg', 'Weight loss'),
    ('body_loss_percent', 'Body loss %'),
]


_HEADER_PATTERNS = {
    'loading_reference': r'loading\s*:\s*(.+?)(?=\s+farm\s*:|\s+date\s*:|$)',
    'farm_name': r'farm\s*:\s*(.+?)(?=\s+date\s*:|\s+contract\s*no|$)',
    'processing_date': r'date\s*:\s*(.+?)(?=\s+contract\s*no|\s+processing\s+\w+\s*:|$)',
    'contract_number': r'contract\s*no[^:]*:\s*(.+?)(?=\s+processing\s+\w+\s*:|$)',
    'processing_site': r'processing\s+\w+\s*:\s*(.+)$',
}


def _normalize_text(value):
    if value is None:
        return ''
    return str(value).strip()


def _normalize_token(value):
    text = _normalize_text(value).lower()
    return re.sub(r'[^a-z0-9]+', '', text)


def _to_decimal(value, default=Decimal('0')):
    if value in (None, ''):
        return default
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    text = _normalize_text(value).replace(',', '')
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


def _parse_date(value):
    if not value:
        return None
    if hasattr(value, 'date'):
        return value.date()
    text = _normalize_text(value)
    for candidate in (text, text.title()):
        for fmt in ('%Y-%B-%d', '%Y-%b-%d', '%Y-%m-%d', '%d-%b-%y', '%d-%B-%Y'):
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    return None


def _map_category_key(label):
    text = _normalize_text(label).lower()
    compact = _normalize_token(label)
    if not text:
        return None
    if 'grade' in text and 'b' in text:
        return 'grade_b'
    if 'uncom' in text or 'fillet' in text or 'steak' in text:
        return 'fillet_and_steak'
    if '2.7' in text and '3.5' in text:
        return 'range_2700_3500'
    if '1.8' in text and '2.7' in text:
        return 'range_1800_2700'
    if '1.4' in text and '1.8' in text:
        return 'range_1400_1800'
    if ('0.9' in text and '1.4' in text) or ('900' in text and '1400' in text):
        return 'range_900_1400'
    if '3.5<' in text or compact == '35' or '>35' in compact or '35plus' in compact:
        return 'range_over_3500'
    if text.startswith('-900') or 'under900' in compact or ('900' in compact and '1400' not in compact and 'under' in text):
        return 'under_900'
    return None


def parse_processing_excel(file_obj):
    file_obj.seek(0)
    workbook = load_workbook(file_obj, data_only=True)
    worksheet = workbook[workbook.sheetnames[0]]
    header_text = _normalize_text(worksheet.cell(row=1, column=2).value)
    metadata = {'header_text': header_text, 'sheet_name': worksheet.title}
    for key, pattern in _HEADER_PATTERNS.items():
        match = re.search(pattern, header_text, flags=re.IGNORECASE)
        metadata[key] = match.group(1).strip() if match else ''
    metadata['processing_date_value'] = _parse_date(metadata.get('processing_date'))

    metrics = {
        'input_raw_fish_kg': Decimal('0'),
        'fish_casualties_kg': Decimal('0'),
        'heads_kg': Decimal('0'),
        'gills_kg': Decimal('0'),
        'gills_note': '',
        'liver_kg': Decimal('0'),
        'caviar_kg': Decimal('0'),
        'glaze_ratio': Decimal('0'),
        'gross_weight_kg': Decimal('0'),
        'fish_without_box_kg': Decimal('0'),
        'net_weight_kg': Decimal('0'),
        'weight_loss_kg': Decimal('0'),
        'body_loss_percent': Decimal('0'),
    }
    metric_map = {
        'inputrawfishkg': 'input_raw_fish_kg',
        'fishcasualtieskg': 'fish_casualties_kg',
        'headskg': 'heads_kg',
        'gillskg': 'gills_kg',
        'liverkg': 'liver_kg',
        'caviarkg': 'caviar_kg',
        'glaze': 'glaze_ratio',
        'grossweightkg': 'gross_weight_kg',
        'fishwwithuotwboxkg': 'fish_without_box_kg',
        'fishwwithoutwboxkg': 'fish_without_box_kg',
        'fishwwithoutboxkg': 'fish_without_box_kg',
        'fishwithoutboxkg': 'fish_without_box_kg',
        'netweightkg': 'net_weight_kg',
        'amountofwlosskg': 'weight_loss_kg',
        'bodyloss': 'body_loss_percent',
        'bodylosskg': 'weight_loss_kg',
    }
    for row_index in range(1, min(worksheet.max_row, 30) + 1):
        raw_label = worksheet.cell(row=row_index, column=11).value
        field_name = metric_map.get(_normalize_token(raw_label))
        if not field_name:
            continue
        raw_value = worksheet.cell(row=row_index, column=12).value
        if field_name == 'gills_kg' and not isinstance(raw_value, (int, float, Decimal)):
            metrics['gills_note'] = _normalize_text(raw_value)
        metrics[field_name] = _to_decimal(raw_value)

    categories = {}
    category_rows = []
    for row_index in range(1, min(worksheet.max_row, 40) + 1):
        label = worksheet.cell(row=row_index, column=14).value
        key = _map_category_key(label)
        if not key:
            continue
        category = {
            'key': key,
            'label': next(spec['label'] for spec in PROCESSING_CATEGORY_SPECS if spec['key'] == key),
            'gross_weight': _to_decimal(worksheet.cell(row=row_index, column=15).value),
            'fish_without_box': _to_decimal(worksheet.cell(row=row_index, column=16).value),
            'box_weight': _to_decimal(worksheet.cell(row=row_index, column=17).value),
            'net_weight': _to_decimal(worksheet.cell(row=row_index, column=18).value),
            'boxes': _to_int(worksheet.cell(row=row_index, column=19).value),
            'present_percent': _to_decimal(worksheet.cell(row=row_index, column=20).value),
        }
        categories[key] = category
        category_rows.append(category)

    preview_rows = []
    for row_index in range(4, min(worksheet.max_row, 13) + 1):
        row_values = []
        for column_index in range(1, 11):
            cell_value = worksheet.cell(row=row_index, column=column_index).value
            row_values.append(cell_value if cell_value is not None else '')
        if any(value not in ('', None) for value in row_values):
            preview_rows.append(row_values)

    metrics['gross_weight_kg'] = metrics['gross_weight_kg'] or sum((item['gross_weight'] for item in category_rows), Decimal('0'))
    metrics['fish_without_box_kg'] = metrics['fish_without_box_kg'] or sum((item['fish_without_box'] for item in category_rows), Decimal('0'))
    metrics['net_weight_kg'] = metrics['net_weight_kg'] or sum((item['net_weight'] for item in category_rows), Decimal('0'))
    if not metrics['weight_loss_kg']:
        metrics['weight_loss_kg'] = metrics['input_raw_fish_kg'] - metrics['fish_casualties_kg'] - metrics['fish_without_box_kg']
    if not metrics['body_loss_percent'] and (metrics['input_raw_fish_kg'] - metrics['fish_casualties_kg']) > 0:
        metrics['body_loss_percent'] = (metrics['weight_loss_kg'] / (metrics['input_raw_fish_kg'] - metrics['fish_casualties_kg'])) * Decimal('100')

    total_process_weight = sum((item['fish_without_box'] for item in category_rows), Decimal('0'))
    total_boxes = sum(item['boxes'] for item in category_rows)
    file_obj.seek(0)
    return {
        'metadata': metadata,
        'metrics': metrics,
        'categories': categories,
        'category_rows': category_rows,
        'preview_rows': preview_rows,
        'total_process_weight': total_process_weight,
        'total_boxes': total_boxes,
    }


def build_category_rows(instance):
    rows = []
    for spec in PROCESSING_CATEGORY_SPECS:
        rows.append({
            'key': spec['key'],
            'label': spec['label'],
            'weight': getattr(instance, spec['weight_field'], Decimal('0')) or Decimal('0'),
            'boxes': getattr(instance, spec['box_field'], 0) or 0,
        })
    return rows


def build_metric_rows(instance):
    rows = []
    raw_details = getattr(instance, 'raw_details', {}) or {}
    metrics = raw_details.get('metrics', {})
    gills_note = metrics.get('gills_note') or ''
    for field_name, label in RAW_METRIC_SPECS:
        value = getattr(instance, field_name, Decimal('0')) or Decimal('0')
        row = {'label': label, 'value': value}
        if field_name == 'gills_kg' and gills_note:
            row['note'] = gills_note
        rows.append(row)
    return rows


def build_processing_record_view(record):
    raw_details = record.raw_details or {}
    metadata = raw_details.get('metadata', {})
    return {
        'record': record,
        'category_rows': build_category_rows(record),
        'metric_rows': build_metric_rows(record),
        'preview_rows': raw_details.get('preview_rows', []),
        'metadata': metadata,
    }


def build_processing_site_inventory(site):
    produced_weights = defaultdict(lambda: Decimal('0'))
    produced_boxes = defaultdict(int)
    exported_weights = defaultdict(lambda: Decimal('0'))
    exported_boxes = defaultdict(int)

    for batch in site.processing_batches.all():
        for spec in PROCESSING_CATEGORY_SPECS:
            produced_weights[spec['key']] += getattr(batch, spec['weight_field'], Decimal('0')) or Decimal('0')
            produced_boxes[spec['key']] += getattr(batch, spec['box_field'], 0) or 0

    for export in site.export_records.all():
        for spec in PROCESSING_CATEGORY_SPECS:
            exported_weights[spec['key']] += getattr(export, spec['weight_field'], Decimal('0')) or Decimal('0')
            exported_boxes[spec['key']] += getattr(export, spec['box_field'], 0) or 0

    rows = []
    for spec in PROCESSING_CATEGORY_SPECS:
        current_weight = produced_weights[spec['key']] - exported_weights[spec['key']]
        current_boxes = produced_boxes[spec['key']] - exported_boxes[spec['key']]
        rows.append({
            'label': spec['label'],
            'produced_weight': produced_weights[spec['key']],
            'produced_boxes': produced_boxes[spec['key']],
            'exported_weight': exported_weights[spec['key']],
            'exported_boxes': exported_boxes[spec['key']],
            'current_weight': current_weight,
            'current_boxes': current_boxes,
        })

    return {
        'site': site,
        'rows': rows,
        'total_produced_weight': sum((row['produced_weight'] for row in rows), Decimal('0')),
        'total_exported_weight': sum((row['exported_weight'] for row in rows), Decimal('0')),
        'total_current_weight': sum((row['current_weight'] for row in rows), Decimal('0')),
        'total_produced_boxes': sum(row['produced_boxes'] for row in rows),
        'total_exported_boxes': sum(row['exported_boxes'] for row in rows),
        'total_current_boxes': sum(row['current_boxes'] for row in rows),
    }
