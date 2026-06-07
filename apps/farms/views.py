import json
import logging
import os
import uuid
from datetime import date, datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count, Prefetch, Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.utils import send_ws_notification

from .filters import FarmFilter
from .forms import (
    ApprovalForm,
    AssignHarvestInspectorForm,
    AssignInspectorForm,
    ContractManagerApprovalForm,
    ContractExportUploadForm,
    ContractUploadForm,
    FarmCreateForm,
    HarvestLogForm,
    InspectionContractConfirmationForm,
    InspectionForm,
    LabResultForm,
    ProcessingForm,
    SampleSentForm,
    SettlementSheetUploadForm,
    SettlementSignatureUploadForm,
    TransportationForm,
)
from .models import (
    ActivityLog,
    ContractExportBatch,
    ContractExportLine,
    ContractFinishSnapshot,
    ContractInventoryOpening,
    Farm,
    FarmDocument,
    HarvestInspector,
    HarvestInspectorAssignment,
    HarvestLog,
    Inspection,
    LabResult,
    Processing,
    ProcessingExport,
    ProcessingSite,
    Transportation,
)
from .export_tools import EXPORT_CATEGORY_LABELS, build_contract_inventory, parse_contract_export_excel
from .processing_tools import build_processing_record_view, build_processing_site_inventory, parse_processing_excel
from .services import FarmService

logger = logging.getLogger('apps')


PRICE_VIEW_ROLES = {'contract_manager', 'fishery_manager', 'deputy_manager', 'admin'}


def can_view_farm_prices(user, farm):
    if not user.is_authenticated:
        return False
    return user.is_superuser or user.role in PRICE_VIEW_ROLES or farm.created_by_id == user.id


def log_activity(farm, user, action, details='', request=None, field_name='', old_value='', new_value='', metadata=None):
    ip = None
    if request:
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = xff.split(',')[0] if xff else request.META.get('REMOTE_ADDR')
    ActivityLog.objects.create(
        farm=farm,
        user=user,
        action=action,
        details=details,
        field_name=field_name,
        old_value='' if old_value is None else str(old_value),
        new_value='' if new_value is None else str(new_value),
        metadata=metadata or {},
        ip_address=ip,
    )


def record_farm_document(farm, user, category, title, file_obj, notes='', source=None):
    if not file_obj:
        return None
    return FarmDocument.objects.create(
        farm=farm,
        category=category,
        title=title,
        file=file_obj,
        uploaded_by=user if user.is_authenticated else None,
        notes=notes or '',
        source_model=source.__class__.__name__ if source else '',
        source_id=source.pk if source and source.pk else None,
    )


def notify_user(user, farm, title, message, notification_type='action_required'):
    if not user:
        return
    notification = Notification.objects.create(
        user=user,
        farm=farm,
        title=title,
        message=message,
        notification_type=notification_type,
    )
    send_ws_notification(user.id, {
        'id': notification.id,
        'title': notification.title,
        'message': notification.message,
        'type': notification.notification_type,
        'farm_id': farm.pk if farm else None,
        'farm_name': farm.name if farm else '',
    })


def _inspector_is_assigned_to_farm(user, farm):
    if not user.is_authenticated or user.role != 'inspector':
        return False
    return (
        Inspection.objects.filter(farm=farm, inspector=user).exists() or
        HarvestInspector.objects.filter(assignment__farm=farm, inspector=user).exists()
    )


POST_HARVEST_STATUSES = ['harvest_complete', 'processing', 'contract_finished', 'processing_complete', 'completed']


def _harvest_inspector_is_assigned_to_farm(user, farm):
    if not user.is_authenticated or user.role != 'inspector':
        return False
    return HarvestInspector.objects.filter(assignment__farm=farm, inspector=user).exists()


def _settlement_sheet_required_queryset():
    return Farm.objects.filter(
        status__in=POST_HARVEST_STATUSES,
        harvest_logs__isnull=False,
    ).filter(Q(settlement_sheet='') | Q(settlement_sheet__isnull=True)).distinct()


def _settlement_signature_required_queryset(user=None):
    queryset = Farm.objects.filter(
        settlement_sheet__isnull=False,
    ).exclude(settlement_sheet='').filter(Q(settlement_signed_file='') | Q(settlement_signed_file__isnull=True)).distinct()
    if user and user.is_authenticated and user.role == 'inspector' and not user.is_superuser:
        harvest_ids = HarvestInspector.objects.filter(inspector=user).values_list('assignment__farm_id', flat=True)
        queryset = queryset.filter(id__in=harvest_ids)
    return queryset


def _contract_inventory_map():
    return {
        (row['contract_number'], row['category']): row
        for row in build_contract_inventory(Processing, ContractExportLine, ContractInventoryOpening)
    }


def _save_pending_upload(file_obj):
    if not file_obj:
        return ''
    _, ext = os.path.splitext(file_obj.name)
    safe_name = f'tmp_imports/{uuid.uuid4().hex}{ext or ".xlsx"}'
    return default_storage.save(safe_name, file_obj)


def _open_pending_upload(path):
    if not path or not default_storage.exists(path):
        raise ValueError('Pending import file was not found. Please upload the file again.')
    return default_storage.open(path, 'rb')


def _contract_inventory_rows_for(contract_number):
    contract = (contract_number or '').strip()
    if not contract:
        return []
    return [
        row for row in build_contract_inventory(Processing, ContractExportLine, ContractInventoryOpening)
        if row['contract_number'] == contract
    ]


def _build_finish_snapshot(farm, user, notes=''):
    contract_number = farm.contract_number or farm.reference_number
    export_lines = ContractExportLine.objects.filter(contract_number=contract_number).select_related('batch')
    inventory_rows = _contract_inventory_rows_for(contract_number)
    snapshot, _ = ContractFinishSnapshot.objects.update_or_create(
        farm=farm,
        defaults={
            'created_by': user,
            'contract_number': contract_number,
            'total_harvested_kg': farm.harvest_logs.aggregate(total=Sum('quantity_kg'))['total'] or 0,
            'total_processed_kg': farm.processing_records.aggregate(total=Sum('total_tonnage'))['total'] or 0,
            'total_transport_cost': farm.transportations.aggregate(total=Sum('total_cost'))['total'] or 0,
            'processing_batches_count': farm.processing_records.count(),
            'harvest_logs_count': farm.harvest_logs.count(),
            'documents_count': farm.documents.count(),
            'inventory_snapshot': _json_safe(inventory_rows),
            'export_snapshot': _json_safe([
                {
                    'batch': line.batch.reference_code or f'Batch #{line.batch_id}',
                    'export_date': line.batch.export_date,
                    'category': line.get_category_display(),
                    'net_without_glaze_kg': line.net_without_glaze_kg,
                    'boxes': line.boxes,
                    'warning': line.warning,
                }
                for line in export_lines
            ]),
            'notes': notes,
        },
    )
    return snapshot


def _build_mismatch_alerts(limit=8):
    alerts = []
    for farm in Farm.objects.exclude(status__in=['pending', 'rejected']).annotate(
        harvested_total=Sum('harvest_logs__quantity_kg'),
        processed_total=Sum('processing_records__total_tonnage'),
    ):
        harvested = farm.harvested_total or Decimal('0')
        processed = farm.processed_total or Decimal('0')
        if processed > harvested and harvested > 0:
            alerts.append({'level': 'warning', 'title': 'Processing exceeds harvest', 'text': f'{farm.name}: processed {processed} kg vs harvested {harvested} kg', 'url': farm.get_absolute_url()})
        if harvested > 0 and processed == 0 and farm.harvest_locked:
            alerts.append({'level': 'warning', 'title': 'Finished without processing', 'text': f'{farm.name}: contract finished but no processing batch exists', 'url': farm.get_absolute_url()})
    for batch in ContractExportBatch.objects.filter(status='warning')[:5]:
        alerts.append({'level': 'warning', 'title': 'Export inventory warning', 'text': batch.reference_code or f'Export batch #{batch.pk}', 'url': f'/contract-exports/{batch.pk}/'})
    return alerts[:limit]


def _build_contract_export_preview(parsed_data):
    inventory = _contract_inventory_map()
    consumed = {}
    preview_lines = []
    warnings = []
    for line_data in parsed_data['lines']:
        key = (line_data['contract_number'], line_data['category'])
        available_row = inventory.get(key)
        already = consumed.setdefault(key, {'kg': Decimal('0'), 'boxes': 0})
        available_kg = (available_row['available_kg'] if available_row else Decimal('0')) - already['kg']
        available_boxes = (available_row['available_boxes'] if available_row else 0) - already['boxes']
        shortage_kg = Decimal('0')
        shortage_boxes = 0
        warning = ''
        if not available_row:
            warning = f'Contract {line_data["contract_number"]} / {line_data["category_label"]} is not available in warehouse inventory.'
            shortage_kg = max(line_data['net_without_glaze_kg'] - available_kg, Decimal('0'))
            shortage_boxes = max(line_data['boxes'] - available_boxes, 0)
        if warning:
            warnings.append(warning)
        preview_lines.append({
            **line_data,
            'available_before_kg': available_kg,
            'available_before_boxes': available_boxes,
            'shortage_kg': shortage_kg,
            'shortage_boxes': shortage_boxes,
            'warning': warning,
        })
        already['kg'] += line_data['net_without_glaze_kg']
        already['boxes'] += line_data['boxes']
    return preview_lines, warnings


def _resolve_processing_site(parsed_site_name, override_site=None):
    if override_site:
        return override_site
    site_name = (parsed_site_name or '').strip()
    if not site_name:
        return None
    existing = ProcessingSite.objects.filter(name__iexact=site_name).first()
    if existing:
        return existing
    return ProcessingSite.objects.create(name=site_name.title())


def _json_safe(value):
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _apply_processing_data(instance, parsed_data):
    metadata = parsed_data['metadata']
    metrics = parsed_data['metrics']
    categories = parsed_data['categories']

    instance.loading_reference = metadata.get('loading_reference', '')
    instance.source_farm_name = metadata.get('farm_name', '')
    instance.contract_number = metadata.get('contract_number', '')
    instance.total_tonnage = parsed_data['total_process_weight']
    instance.input_raw_fish_kg = metrics.get('input_raw_fish_kg', 0)
    instance.fish_casualties_kg = metrics.get('fish_casualties_kg', 0)
    instance.heads_kg = metrics.get('heads_kg', 0)
    instance.gills_kg = metrics.get('gills_kg', 0)
    instance.liver_kg = metrics.get('liver_kg', 0)
    instance.caviar_kg = metrics.get('caviar_kg', 0)
    instance.glaze_ratio = metrics.get('glaze_ratio', 0)
    instance.gross_weight_kg = metrics.get('gross_weight_kg', 0)
    instance.fish_without_box_kg = metrics.get('fish_without_box_kg', 0)
    instance.net_weight_kg = metrics.get('net_weight_kg', 0)
    instance.weight_loss_kg = metrics.get('weight_loss_kg', 0)
    instance.body_loss_percent = metrics.get('body_loss_percent', 0)

    field_map = {
        'range_900_1400': ('range_900_1400_kg', 'range_900_1400_boxes'),
        'range_1400_1800': ('range_1400_1800_kg', 'range_1400_1800_boxes'),
        'range_1800_2700': ('range_1800_2700_kg', 'range_1800_2700_boxes'),
        'range_2700_3500': ('range_2700_3500_kg', 'range_2700_3500_boxes'),
        'range_over_3500': ('range_over_3500_kg', 'range_over_3500_boxes'),
        'grade_b': ('grade_b_kg', 'grade_b_boxes'),
        'under_900': ('under_900_kg', 'under_900_boxes'),
        'fillet_and_steak': ('fillet_and_steak_kg', 'fillet_and_steak_boxes'),
    }
    for key, (weight_field, box_field) in field_map.items():
        category = categories.get(key, {})
        setattr(instance, weight_field, category.get('fish_without_box', 0))
        setattr(instance, box_field, category.get('boxes', 0))

    instance.raw_details = _json_safe({
        'metadata': metadata,
        'metrics': metrics,
        'categories': parsed_data['category_rows'],
        'preview_rows': parsed_data['preview_rows'],
    })


def _evaluate_lab_status(farm):
    approved_types = set(farm.lab_results.filter(result='approved').values_list('lab_type', flat=True))
    has_rejected = farm.lab_results.filter(result='rejected').exists()
    if has_rejected:
        farm.status = 'lab_rejected'
        farm.save(update_fields=['status'])
        return 'rejected'
    if {'microbial', 'antibiotic_residue'}.issubset(approved_types):
        farm.status = 'lab_approved'
        farm.save(update_fields=['status'])
        return 'approved'
    if farm.status != 'sample_sent':
        farm.status = 'sample_sent'
        farm.save(update_fields=['status'])
    return 'pending'


@login_required
def dashboard(request):
    user = request.user
    now = timezone.now()
    approved_statuses = [
        'manager_approved',
        'inspector_assigned',
        'awaiting_contract',
        'contract_uploaded',
        'contract_confirmed',
        'sample_sent',
        'lab_approved',
        'harvest_assigned',
        'harvesting',
        'harvest_complete',
        'processing',
        'contract_finished',
        'processing_complete',
        'completed',
    ]
    failed_statuses = ['rejected', 'inspection_failed', 'lab_rejected']
    ctx = {
        'total_farms': Farm.objects.count(),
        'pending_farms': Farm.objects.filter(status='pending').count(),
        'active_farms': Farm.objects.exclude(status__in=['rejected', 'completed']).count(),
        'completed_farms': Farm.objects.filter(status='completed').count(),
        'month_label': now.strftime('%B %Y'),
        'management_dashboard': user.is_superuser or user.role in ['admin', 'fishery_manager', 'deputy_manager', 'qc_manager', 'contract_manager'],
        'mismatch_alerts': _build_mismatch_alerts(),
    }
    if user.role == 'fishery_staff':
        ctx['my_farms'] = Farm.objects.filter(created_by=user).select_related('created_by')[:10]
    elif user.role == 'contract_manager':
        ctx['pending_contract_approvals'] = Farm.objects.filter(status='pending')[:10]
        ctx['pending_contract_uploads'] = Farm.objects.filter(status='awaiting_contract')[:10]
        ctx['pending_settlement_uploads'] = _settlement_sheet_required_queryset().select_related('created_by')[:10]
    elif user.role == 'fishery_manager':
        ctx['pending_approvals'] = Farm.objects.filter(status='contract_manager_approved').select_related('created_by')[:10]
    elif user.role == 'qc_manager':
        ctx['needs_inspector'] = Farm.objects.filter(status__in=['manager_approved', 'deputy_approved'])[:10]
        ctx['needs_harvest_inspector'] = Farm.objects.filter(status='lab_approved')[:10]
    elif user.role == 'inspector':
        ctx['my_inspections'] = Inspection.objects.filter(inspector=user, result='pending').select_related('farm')[:10]
        ctx['pending_contract_confirmations'] = Inspection.objects.filter(
            inspector=user,
            result='approved',
            contract_confirmation_file='',
            farm__status='contract_uploaded',
        ).select_related('farm')[:10]
        harvest_ids = HarvestInspector.objects.filter(inspector=user).values_list('assignment__farm_id', flat=True)
        ctx['my_harvest_farms'] = Farm.objects.filter(id__in=harvest_ids, status__in=['harvest_assigned', 'harvesting'])[:10]
        ctx['pending_settlement_signatures'] = _settlement_signature_required_queryset(user).select_related('created_by')[:10]
    elif user.role == 'lab_controller':
        ctx['pending_lab'] = Farm.objects.filter(status='sample_sent')[:10]
    elif user.role == 'processing_staff':
        ctx['processing_farms'] = Farm.objects.filter(
            Q(status__in=['harvest_complete', 'processing', 'contract_finished']) |
            Q(status='harvesting', harvest_logs__isnull=False)
        ).distinct()[:10]
    elif user.role == 'transport_staff':
        ctx['all_farms'] = Farm.objects.exclude(status__in=['pending', 'rejected'])[:10]
    elif user.role == 'deputy_manager':
        ctx['all_farms'] = Farm.objects.all().select_related('created_by')[:20]
    if user.is_superuser or user.role == 'admin':
        ctx['all_farms'] = Farm.objects.all().select_related('created_by')[:20]

    ctx['recent_activities'] = ActivityLog.objects.all().select_related('user', 'farm')[:15]
    monthly = Farm.objects.filter(created_at__year=now.year).annotate(month=TruncMonth('created_at')).values('month').annotate(count=Count('id')).order_by('month')
    ctx['chart_labels'] = json.dumps([m['month'].strftime('%b') for m in monthly])
    ctx['chart_data'] = json.dumps([m['count'] for m in monthly])
    status_dist = Farm.objects.values('status').annotate(count=Count('id')).order_by('-count')[:6]
    ctx['status_labels'] = json.dumps([dict(Farm.STATUS_CHOICES).get(s['status'], s['status']) for s in status_dist])
    ctx['status_data'] = json.dumps([s['count'] for s in status_dist])

    current_month_farms = Farm.objects.filter(created_at__year=now.year, created_at__month=now.month)
    staff_stats = (
        current_month_farms
        .values('created_by_id', 'created_by__first_name', 'created_by__last_name', 'created_by__username')
        .annotate(
            registered=Count('id'),
            approved=Count('id', filter=Q(status__in=approved_statuses)),
            failed=Count('id', filter=Q(status__in=failed_statuses)),
        )
        .order_by('-registered', '-approved')[:10]
    )
    staff_rows = []
    for row in staff_stats:
        first_name = row.get('created_by__first_name') or ''
        last_name = row.get('created_by__last_name') or ''
        username = row.get('created_by__username') or 'Unknown'
        display_name = f'{first_name} {last_name}'.strip() or username
        registered = row['registered'] or 0
        approved = row['approved'] or 0
        staff_rows.append({
            'name': display_name,
            'registered': registered,
            'approved': approved,
            'failed': row['failed'] or 0,
            'approval_rate': round((approved / registered) * 100, 1) if registered else 0,
        })
    ctx['staff_quality_rows'] = staff_rows
    ctx['staff_quality_labels'] = json.dumps([row['name'] for row in staff_rows])
    ctx['staff_registered_data'] = json.dumps([row['registered'] for row in staff_rows])
    ctx['staff_approved_data'] = json.dumps([row['approved'] for row in staff_rows])

    bottleneck_statuses = [
        'pending',
        'contract_manager_approved',
        'awaiting_contract',
        'contract_uploaded',
        'contract_confirmed',
        'sample_sent',
        'lab_approved',
        'harvest_assigned',
        'harvesting',
        'processing',
        'processing_complete',
    ]
    status_names = dict(Farm.STATUS_CHOICES)
    bottleneck_rows = []
    for status in bottleneck_statuses:
        farms = list(Farm.objects.filter(status=status).only('id', 'status', 'updated_at', 'name').order_by('updated_at')[:5])
        count = Farm.objects.filter(status=status).count()
        if count:
            oldest = farms[0]
            bottleneck_rows.append({
                'status': status,
                'label': status_names.get(status, status),
                'count': count,
                'oldest_farm': oldest,
                'oldest_days': max((now - oldest.updated_at).days, 0),
            })
    ctx['bottleneck_rows'] = bottleneck_rows[:8]
    ctx['bottleneck_labels'] = json.dumps([row['label'] for row in bottleneck_rows[:8]])
    ctx['bottleneck_data'] = json.dumps([row['count'] for row in bottleneck_rows[:8]])

    throughput_monthly = Farm.objects.filter(created_at__year=now.year).annotate(month=TruncMonth('created_at')).values('month').annotate(
        registered=Count('id'),
        approved=Count('id', filter=Q(status__in=approved_statuses)),
        completed=Count('id', filter=Q(status='completed')),
    ).order_by('month')
    ctx['throughput_labels'] = json.dumps([m['month'].strftime('%b') for m in throughput_monthly])
    ctx['throughput_registered'] = json.dumps([m['registered'] for m in throughput_monthly])
    ctx['throughput_approved'] = json.dumps([m['approved'] for m in throughput_monthly])
    ctx['throughput_completed'] = json.dumps([m['completed'] for m in throughput_monthly])
    return render(request, 'farms/dashboard.html', ctx)


@login_required
def farm_list(request):
    user = request.user
    queryset = Farm.objects.all().select_related('created_by')
    if user.role == 'fishery_staff':
        queryset = queryset.filter(created_by=user)
    elif user.role == 'inspector':
        inspection_ids = Inspection.objects.filter(inspector=user).values_list('farm_id', flat=True)
        harvest_ids = HarvestInspector.objects.filter(inspector=user).values_list('assignment__farm_id', flat=True)
        queryset = queryset.filter(Q(id__in=inspection_ids) | Q(id__in=harvest_ids))
    farm_filter = FarmFilter(request.GET, queryset=queryset)
    paginator = Paginator(farm_filter.qs, 20)
    farms = paginator.get_page(request.GET.get('page'))
    return render(request, 'farms/farm_list.html', {'farms': farms, 'filter': farm_filter, 'status_choices': Farm.STATUS_CHOICES, 'total_count': farm_filter.qs.count()})


@login_required
def farm_detail(request, pk):
    farm = get_object_or_404(
        Farm.objects.select_related(
            'created_by', 'contract_manager_approved_by', 'manager_approved_by',
            'deputy_approved_by', 'rejected_by', 'contract_uploaded_by', 'harvest_locked_by'
        ),
        pk=pk,
    )
    if request.user.role == 'inspector' and not _inspector_is_assigned_to_farm(request.user, farm):
        messages.error(request, 'You can only view farms assigned to you.')
        return redirect('farm_list')
    inspections = farm.inspections.select_related('inspector', 'assigned_by').all()
    contract_confirmations = inspections.exclude(contract_confirmation_file='')
    lab_results = farm.lab_results.select_related('uploaded_by').all()
    harvest_assignments = farm.harvest_assignments.prefetch_related(Prefetch('inspectors', queryset=HarvestInspector.objects.select_related('inspector'))).all()
    harvest_logs = farm.harvest_logs.select_related('logged_by').all()
    processing_records = farm.processing_records.select_related('processed_by', 'site').all()
    processing_exports = farm.processing_exports.select_related('recorded_by', 'site').all()
    processing_sites = ProcessingSite.objects.filter(Q(processing_batches__farm=farm) | Q(export_records__farm=farm)).distinct().prefetch_related(
        Prefetch('processing_batches', queryset=Processing.objects.select_related('farm', 'processed_by', 'site').order_by('-processing_date', '-created_at')),
        Prefetch('export_records', queryset=ProcessingExport.objects.select_related('farm', 'recorded_by', 'site').order_by('-export_date', '-created_at')),
    )
    documents = farm.documents.select_related('uploaded_by').all()
    transportations = farm.transportations.select_related('logged_by').all()
    activities = farm.activity_logs.select_related('user').all()[:30]
    total_harvested = harvest_logs.aggregate(total=Sum('quantity_kg'))['total'] or 0
    total_processed = processing_records.aggregate(total=Sum('total_tonnage'))['total'] or 0
    total_transport_cost = transportations.aggregate(total=Sum('total_cost'))['total'] or 0
    total_exported = sum(export.total_weight for export in processing_exports)
    approved_lab_types = set(lab_results.filter(result='approved').values_list('lab_type', flat=True))

    processing_batches = [build_processing_record_view(record) for record in processing_records]
    processing_site_summaries = []
    for site in processing_sites:
        summary = build_processing_site_inventory(site)
        summary['recent_exports'] = list(site.export_records.all()[:5])
        processing_site_summaries.append(summary)

    harvest_assigned_to_user = request.user.is_superuser or (
        request.user.role == 'inspector' and HarvestInspector.objects.filter(assignment__farm=farm, inspector=request.user).exists()
    )
    pending_inspections_for_user = [
        inspection for inspection in inspections
        if inspection.result == 'pending' and (request.user.is_superuser or inspection.inspector_id == request.user.id)
    ]
    pending_contract_confirmations_for_user = [
        inspection for inspection in inspections
        if inspection.result == 'approved' and not inspection.contract_confirmation_file and (request.user.is_superuser or inspection.inspector_id == request.user.id)
    ]
    pending_sample_confirmations_for_user = [
        inspection for inspection in inspections
        if inspection.result == 'approved' and not inspection.sample_sent and (request.user.is_superuser or inspection.inspector_id == request.user.id)
    ]
    can_add_processing = (
        (request.user.role == 'processing_staff' or request.user.is_superuser) and
        farm.status in ['harvesting', 'harvest_complete', 'processing', 'contract_finished'] and
        harvest_logs.exists()
    )
    can_finish_contract = (
        (request.user.role == 'deputy_manager' or request.user.is_superuser) and
        farm.status in ['harvesting', 'harvest_complete', 'processing'] and
        harvest_logs.exists() and
        not farm.harvest_locked
    )
    can_upload_settlement = (
        (request.user.role == 'contract_manager' or request.user.is_superuser) and
        farm.status in POST_HARVEST_STATUSES and
        harvest_logs.exists() and
        not farm.settlement_sheet
    )
    can_upload_settlement_signature = (
        (request.user.is_superuser or _harvest_inspector_is_assigned_to_farm(request.user, farm)) and
        bool(farm.settlement_sheet) and
        not farm.settlement_signed_file
    )
    can_add_harvest_inspector = (
        (request.user.role == 'qc_manager' or request.user.is_superuser) and
        farm.status in ['lab_approved', 'harvest_assigned', 'harvesting'] and
        not farm.harvest_locked
    )

    return render(request, 'farms/farm_detail.html', {
        'farm': farm,
        'inspections': inspections,
        'contract_confirmations': contract_confirmations,
        'lab_results': lab_results,
        'approved_lab_types': approved_lab_types,
        'harvest_assignments': harvest_assignments,
        'harvest_logs': harvest_logs,
        'processing_records': processing_records,
        'processing_batches': processing_batches,
        'processing_exports': processing_exports,
        'processing_site_summaries': processing_site_summaries,
        'documents': documents,
        'transportations': transportations,
        'activities': activities,
        'total_harvested': total_harvested,
        'total_processed': total_processed,
        'total_exported': total_exported,
        'total_transport_cost': total_transport_cost,
        'can_add_processing_export': processing_records.filter(site__isnull=False).exists(),
        'can_record_harvest': (not farm.harvest_locked) and farm.status in ['harvest_assigned', 'harvesting'] and harvest_assigned_to_user,
        'can_complete_harvest': (not farm.harvest_locked) and farm.status == 'harvesting' and (harvest_assigned_to_user or request.user.role == 'qc_manager'),
        'can_finish_contract': can_finish_contract,
        'can_add_processing': can_add_processing,
        'can_upload_settlement': can_upload_settlement,
        'can_upload_settlement_signature': can_upload_settlement_signature,
        'can_add_harvest_inspector': can_add_harvest_inspector,
        'can_view_prices': can_view_farm_prices(request.user, farm),
        'pending_inspections_for_user': pending_inspections_for_user,
        'pending_contract_confirmations_for_user': pending_contract_confirmations_for_user,
        'pending_sample_confirmations_for_user': pending_sample_confirmations_for_user,
        'active_tab': request.GET.get('tab', 'overview'),
    })


@login_required
def farm_print_report(request, pk):
    farm = get_object_or_404(Farm.objects.select_related('created_by', 'contract_uploaded_by'), pk=pk)
    if request.user.role == 'inspector' and not _inspector_is_assigned_to_farm(request.user, farm):
        messages.error(request, 'You can only print reports for farms assigned to you.')
        return redirect('farm_list')
    return render(request, 'farms/print_report.html', {
        'farm': farm,
        'inspections': farm.inspections.select_related('inspector', 'assigned_by').all(),
        'lab_results': farm.lab_results.select_related('uploaded_by').all(),
        'harvest_logs': farm.harvest_logs.select_related('logged_by').all(),
        'processing_records': farm.processing_records.select_related('processed_by', 'site').all(),
        'processing_exports': farm.processing_exports.select_related('recorded_by', 'site').all(),
        'transportations': farm.transportations.select_related('logged_by').all(),
        'documents': farm.documents.select_related('uploaded_by').all(),
        'activities': farm.activity_logs.select_related('user').all()[:100],
    })


@login_required
def farm_create(request):
    if request.method == 'POST':
        form = FarmCreateForm(request.POST)
        if form.is_valid():
            farm = form.save(commit=False)
            farm.created_by = request.user
            farm.status = 'pending'
            farm.save()
            log_activity(farm, request.user, 'Farm Registered', f'Farm "{farm.name}" registered.', request)
            messages.success(request, f'Farm "{farm.name}" registered! Ref: {farm.reference_number}')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = FarmCreateForm()
    return render(request, 'farms/farm_create.html', {'form': form})


@login_required
def contract_initial_approval(request, pk):
    if not request.user.has_role('contract_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='pending')
    if request.method == 'POST':
        form = ContractManagerApprovalForm(request.POST)
        if form.is_valid():
            if form.cleaned_data['action'] == 'approve':
                farm.final_price_toman = form.cleaned_data['final_price_toman']
                farm.save(update_fields=['final_price_toman'])
                FarmService.approve_farm(farm, request.user, form.cleaned_data['notes'], 'contract_manager')
                messages.success(request, f'Farm "{farm.name}" approved by contracts manager.')
            else:
                FarmService.reject_farm(farm, request.user, form.cleaned_data['notes'])
                messages.warning(request, f'Farm "{farm.name}" rejected.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = ContractManagerApprovalForm(initial={'final_price_toman': farm.final_price_toman})
    return render(request, 'farms/farm_approval.html', {'farm': farm, 'form': form, 'approval_type': 'Contracts Manager', 'can_view_prices': can_view_farm_prices(request.user, farm)})


@login_required
def manager_approval(request, pk):
    if not request.user.has_role('fishery_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='contract_manager_approved')
    if request.method == 'POST':
        form = ApprovalForm(request.POST)
        if form.is_valid():
            if form.cleaned_data['action'] == 'approve':
                FarmService.approve_farm(farm, request.user, form.cleaned_data['notes'], 'manager')
                messages.success(request, f'Farm "{farm.name}" approved.')
            else:
                FarmService.reject_farm(farm, request.user, form.cleaned_data['notes'])
                messages.warning(request, f'Farm "{farm.name}" rejected.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = ApprovalForm()
    return render(request, 'farms/farm_approval.html', {'farm': farm, 'form': form, 'approval_type': 'Department Manager', 'can_view_prices': can_view_farm_prices(request.user, farm)})


@login_required
def deputy_approval(request, pk):
    messages.info(request, 'Deputy manager is view-only in the current workflow.')
    return redirect('farm_detail', pk=pk)


@login_required
def assign_inspector(request, pk):
    if not request.user.has_role('qc_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status__in=['manager_approved', 'deputy_approved'])
    if request.method == 'POST':
        form = AssignInspectorForm(request.POST)
        if form.is_valid():
            FarmService.assign_inspector(farm, request.user, form.cleaned_data['inspector'], form.cleaned_data['notes'])
            messages.success(request, 'Inspector assigned.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = AssignInspectorForm()
    return render(request, 'farms/assign_inspector.html', {'farm': farm, 'form': form, 'title': 'Assign Farm Inspector'})


@login_required
def inspection_form_view(request, pk, inspection_id):
    if not request.user.has_role('inspector', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk)
    inspection = get_object_or_404(Inspection, pk=inspection_id, farm=farm)
    if not request.user.is_superuser and inspection.inspector != request.user:
        messages.error(request, 'Not your inspection.')
        return redirect('farm_detail', pk=farm.pk)
    if request.method == 'POST':
        form = InspectionForm(request.POST, request.FILES, instance=inspection, farm=farm)
        if form.is_valid():
            old_status = farm.status
            old_tonnage = farm.estimated_tonnage
            old_weight_range = farm.weight_range
            inspection = form.save(commit=False)
            inspection.inspection_date = timezone.now()
            inspection.save()
            if inspection.report_file:
                record_farm_document(farm, request.user, 'inspection_report', f'Inspection report #{inspection.pk}', inspection.report_file, inspection.notes, inspection)
            if inspection.estimated_final_tonnage:
                farm.estimated_tonnage = inspection.estimated_final_tonnage
            if inspection.approximate_weight_range:
                farm.weight_range = inspection.approximate_weight_range
            contractor_fields = [
                'contractor_national_id',
                'contractor_birth_certificate_no',
                'contractor_farm_address',
                'contractor_home_address',
                'contractor_phone',
                'contractor_sheba',
                'contractor_bank_name',
            ]
            for field_name in contractor_fields:
                setattr(farm, field_name, form.cleaned_data.get(field_name, ''))
            if inspection.result == 'approved':
                farm.status = 'awaiting_contract'
                farm.save(update_fields=['estimated_tonnage', 'weight_range', 'status', *contractor_fields])
                for contract_user in request.user.__class__.objects.filter(role='contract_manager', is_active=True):
                    notify_user(
                        contract_user,
                        farm,
                        'Contract details required',
                        f'Farm "{farm.name}" was approved by the inspector and is waiting for contract upload.',
                )
                log_activity(
                    farm,
                    request.user,
                    'Inspection Passed',
                    inspection.notes,
                    request,
                    field_name='status',
                    old_value=old_status,
                    new_value=farm.status,
                    metadata={'old_tonnage': str(old_tonnage), 'new_tonnage': str(farm.estimated_tonnage), 'old_weight_range': old_weight_range, 'new_weight_range': farm.weight_range},
                )
                messages.success(request, 'Inspection approved. Contract details are required before sample dispatch.')
            elif inspection.result == 'rejected':
                farm.status = 'inspection_failed'
                farm.save(update_fields=['estimated_tonnage', 'weight_range', 'status', *contractor_fields])
                log_activity(farm, request.user, 'Inspection Failed', inspection.notes, request, field_name='status', old_value=old_status, new_value=farm.status)
                messages.warning(request, 'Inspection failed.')
            else:
                farm.save(update_fields=['estimated_tonnage', 'weight_range', *contractor_fields])
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = InspectionForm(instance=inspection, farm=farm)
    return render(request, 'farms/inspection_form.html', {'farm': farm, 'inspection': inspection, 'form': form})


@login_required
def upload_contract_info(request, pk):
    if not request.user.has_role('contract_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='awaiting_contract')
    if request.method == 'POST':
        form = ContractUploadForm(request.POST, request.FILES, instance=farm)
        if form.is_valid():
            old_status = farm.status
            farm = form.save(commit=False)
            farm.contract_uploaded_by = request.user
            farm.contract_uploaded_at = timezone.now()
            farm.status = 'contract_uploaded'
            farm.save()
            if farm.contract_document:
                record_farm_document(farm, request.user, 'contract', f'Contract {farm.contract_number}', farm.contract_document, farm.contract_notes, farm)
            latest_inspection = farm.inspections.filter(result='approved').select_related('inspector').first()
            notify_user(
                latest_inspection.inspector if latest_inspection else None,
                farm,
                'Contract uploaded',
                f'Contract {farm.contract_number} is ready. Upload the signed confirmation before sending the sample.',
            )
            log_activity(farm, request.user, 'Contract Uploaded', farm.contract_number, request, field_name='status', old_value=old_status, new_value=farm.status)
            messages.success(request, f'Contract {farm.contract_number} uploaded.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = ContractUploadForm(instance=farm)
    return render(request, 'farms/contract_form.html', {'farm': farm, 'form': form, 'title': 'Upload Contract', 'can_view_prices': can_view_farm_prices(request.user, farm)})


@login_required
def upload_contract_confirmation(request, pk, inspection_id):
    if not request.user.has_role('inspector', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='contract_uploaded')
    inspection = get_object_or_404(Inspection, pk=inspection_id, farm=farm, result='approved')
    if not request.user.is_superuser and inspection.inspector != request.user:
        messages.error(request, 'Not your inspection.')
        return redirect('farm_detail', pk=farm.pk)
    if request.method == 'POST':
        form = InspectionContractConfirmationForm(request.POST, request.FILES, instance=inspection)
        if form.is_valid():
            old_status = farm.status
            inspection = form.save(commit=False)
            inspection.contract_confirmed_at = timezone.now()
            inspection.save()
            farm.status = 'contract_confirmed'
            farm.save(update_fields=['status'])
            if inspection.contract_confirmation_file:
                record_farm_document(farm, request.user, 'contract_confirmation', f'Signed confirmation #{inspection.pk}', inspection.contract_confirmation_file, inspection.contract_confirmation_notes, inspection)
            log_activity(farm, request.user, 'Contract Confirmation Uploaded', farm.contract_number, request, field_name='status', old_value=old_status, new_value=farm.status)
            messages.success(request, 'Signed confirmation uploaded. You can now send the sample to the lab.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = InspectionContractConfirmationForm(instance=inspection)
    return render(request, 'farms/contract_form.html', {'farm': farm, 'form': form, 'title': 'Upload Signed Confirmation', 'inspection': inspection, 'is_confirmation_form': True})


@login_required
def confirm_sample_sent(request, pk, inspection_id):
    if not request.user.has_role('inspector', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='contract_confirmed')
    inspection = get_object_or_404(Inspection, pk=inspection_id, farm=farm, result='approved')
    if not request.user.is_superuser and inspection.inspector != request.user:
        messages.error(request, 'Not your inspection.')
        return redirect('farm_detail', pk=farm.pk)
    if request.method == 'POST':
        form = SampleSentForm(request.POST)
        if form.is_valid():
            old_status = farm.status
            inspection.sample_sent = True
            inspection.sample_sent_at = timezone.now()
            inspection.farm_test_code = form.cleaned_data['farm_test_code']
            inspection.technical_manager_phone = form.cleaned_data['technical_manager_phone']
            inspection.sent_laboratories = form.cleaned_data['sent_laboratories']
            inspection.sample_count = form.cleaned_data['sample_count']
            inspection.sample_description = form.cleaned_data['sample_description']
            inspection.save()
            farm.status = 'sample_sent'
            farm.save(update_fields=['status'])
            log_activity(
                farm,
                request.user,
                'Sample Sent',
                f"Test code: {inspection.farm_test_code} | Labs: {inspection.sent_laboratories} | Count: {inspection.sample_count}",
                request,
                field_name='status',
                old_value=old_status,
                new_value=farm.status,
            )
            messages.success(request, 'Sample confirmed.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = SampleSentForm()
    return render(request, 'farms/inspection_form.html', {'farm': farm, 'inspection': inspection, 'form': form, 'is_sample_form': True})


@login_required
def upload_lab_results(request, pk):
    if not request.user.has_role('lab_controller', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='sample_sent')
    approved_lab_types = set(farm.lab_results.filter(result='approved').values_list('lab_type', flat=True))
    if request.method == 'POST':
        form = LabResultForm(request.POST, request.FILES)
        if form.is_valid():
            old_status = farm.status
            lab_result = form.save(commit=False)
            lab_result.farm = farm
            lab_result.uploaded_by = request.user
            lab_result.inspection = farm.inspections.filter(sample_sent=True).first()
            lab_result.save()
            record_farm_document(farm, request.user, 'lab_result', f'{lab_result.get_lab_type_display()} lab result', lab_result.result_document, lab_result.notes, lab_result)
            if lab_result.additional_document:
                record_farm_document(farm, request.user, 'lab_result', f'{lab_result.get_lab_type_display()} lab attachment', lab_result.additional_document, lab_result.notes, lab_result)
            status = _evaluate_lab_status(farm)
            if status == 'approved':
                log_activity(farm, request.user, f'Lab {lab_result.get_lab_type_display()} Approved', lab_result.notes, request, field_name='status', old_value=old_status, new_value=farm.status)
                messages.success(request, 'Both required lab approvals are complete.')
            elif status == 'rejected':
                log_activity(farm, request.user, f'Lab {lab_result.get_lab_type_display()} Rejected', lab_result.notes, request, field_name='status', old_value=old_status, new_value=farm.status)
                messages.warning(request, 'Lab rejected.')
            else:
                log_activity(farm, request.user, f'Lab {lab_result.get_lab_type_display()} Recorded', lab_result.notes, request)
                remaining = {'microbial', 'antibiotic_residue'} - set(farm.lab_results.filter(result='approved').values_list('lab_type', flat=True))
                messages.info(request, f'Lab result saved. Waiting for: {", ".join(sorted(remaining))}.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = LabResultForm()
    return render(request, 'farms/lab_results.html', {'farm': farm, 'form': form, 'approved_lab_types': approved_lab_types})


@login_required
def assign_harvest_inspector(request, pk):
    if not request.user.has_role('qc_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status__in=['lab_approved', 'harvest_assigned', 'harvesting'])
    if farm.harvest_locked:
        messages.error(request, 'Harvest is locked by Deputy General Manager.')
        return redirect('farm_detail', pk=farm.pk)
    if request.method == 'POST':
        form = AssignHarvestInspectorForm(request.POST, farm=farm)
        if form.is_valid():
            FarmService.assign_harvest_inspectors(farm, request.user, form.cleaned_data['inspectors'], form.cleaned_data['notes'])
            messages.success(request, 'Harvest inspector(s) assigned.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = AssignHarvestInspectorForm(farm=farm)
    return render(request, 'farms/assign_inspector.html', {'farm': farm, 'form': form, 'title': 'Assign Harvest Inspector(s)'})


@login_required
def add_harvest_log(request, pk):
    if not request.user.has_role('inspector', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status__in=['harvest_assigned', 'harvesting'])
    if farm.harvest_locked:
        messages.error(request, 'Harvest is locked by Deputy General Manager. Processing remains available.')
        return redirect('farm_detail', pk=farm.pk)
    if not request.user.is_superuser and not _inspector_is_assigned_to_farm(request.user, farm):
        messages.error(request, 'You can only record harvest for farms assigned to you.')
        return redirect('farm_list')
    if request.method == 'POST':
        form = HarvestLogForm(request.POST, request.FILES, farm=farm)
        if form.is_valid():
            old_status = farm.status
            harvest_log = form.save(commit=False)
            harvest_log.farm = farm
            harvest_log.logged_by = request.user
            harvest_log.fish_type = farm.get_fish_type_display()
            harvest_log.save()
            if harvest_log.excel_file:
                record_farm_document(farm, request.user, 'harvest_excel', f'Harvest Excel {harvest_log.harvest_date}', harvest_log.excel_file, harvest_log.notes, harvest_log)
            if farm.status == 'harvest_assigned':
                farm.status = 'harvesting'
                farm.save(update_fields=['status'])
            log_activity(farm, request.user, 'Harvest Log', f'{harvest_log.quantity_kg}kg', request, field_name='status', old_value=old_status, new_value=farm.status)
            messages.success(request, f'Logged: {harvest_log.quantity_kg}kg')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = HarvestLogForm(farm=farm)
    return render(request, 'farms/harvest_log.html', {'farm': farm, 'form': form})


@login_required
def complete_harvest(request, pk):
    if not request.user.has_role('inspector', 'qc_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='harvesting')
    if farm.harvest_locked:
        messages.error(request, 'Harvest is already locked by Deputy General Manager.')
        return redirect('farm_detail', pk=farm.pk)
    if request.user.role == 'inspector' and not _inspector_is_assigned_to_farm(request.user, farm):
        messages.error(request, 'You can only complete harvest for farms assigned to you.')
        return redirect('farm_list')
    old_status = farm.status
    farm.status = 'processing' if farm.processing_records.exists() else 'harvest_complete'
    farm.save(update_fields=['status'])
    for contract_user in request.user.__class__.objects.filter(role='contract_manager', is_active=True):
        notify_user(
            contract_user,
            farm,
            'Settlement sheet required',
            f'Harvest is complete for "{farm.name}". Upload the settlement sheet for the harvest inspector(s).',
        )
    log_activity(farm, request.user, 'Harvest Completed', '', request, field_name='status', old_value=old_status, new_value=farm.status)
    messages.success(request, 'Harvest complete.')
    return redirect('farm_detail', pk=farm.pk)


@login_required
def upload_settlement_sheet(request, pk):
    if not request.user.has_role('contract_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk)
    if farm.status not in POST_HARVEST_STATUSES or not farm.harvest_logs.exists():
        messages.warning(request, 'Settlement sheet can be uploaded after harvest completion.')
        return redirect('farm_detail', pk=farm.pk)
    if request.method == 'POST':
        form = SettlementSheetUploadForm(request.POST, request.FILES, instance=farm)
        if form.is_valid():
            farm = form.save(commit=False)
            farm.settlement_uploaded_by = request.user
            farm.settlement_uploaded_at = timezone.now()
            farm.save(update_fields=['settlement_sheet', 'settlement_notes', 'settlement_uploaded_by', 'settlement_uploaded_at'])
            if farm.settlement_sheet:
                record_farm_document(farm, request.user, 'settlement_sheet', 'Settlement sheet', farm.settlement_sheet, farm.settlement_notes, farm)
            assigned_users = request.user.__class__.objects.filter(
                id__in=HarvestInspector.objects.filter(assignment__farm=farm).values_list('inspector_id', flat=True),
                is_active=True,
            ).distinct()
            for inspector in assigned_users:
                notify_user(
                    inspector,
                    farm,
                    'Settlement sheet uploaded',
                    f'Settlement sheet for "{farm.name}" is ready. Show it to the farmer and upload the signed file.',
                )
            log_activity(farm, request.user, 'Settlement Sheet Uploaded', farm.settlement_notes, request)
            messages.success(request, 'Settlement sheet uploaded.')
            return redirect(f'{farm.get_absolute_url()}?tab=harvest')
    else:
        form = SettlementSheetUploadForm(instance=farm)
    return render(request, 'farms/contract_form.html', {'farm': farm, 'form': form, 'title': 'Upload Settlement Sheet'})


@login_required
def upload_settlement_signature(request, pk):
    if not request.user.has_role('inspector', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk)
    if not farm.settlement_sheet:
        messages.warning(request, 'Settlement sheet has not been uploaded yet.')
        return redirect('farm_detail', pk=farm.pk)
    if not request.user.is_superuser and not _harvest_inspector_is_assigned_to_farm(request.user, farm):
        messages.error(request, 'You can only upload settlement signatures for harvest farms assigned to you.')
        return redirect('farm_list')
    if request.method == 'POST':
        form = SettlementSignatureUploadForm(request.POST, request.FILES, instance=farm)
        if form.is_valid():
            farm = form.save(commit=False)
            farm.settlement_signed_by = request.user
            farm.settlement_signed_at = timezone.now()
            farm.save(update_fields=['settlement_signed_file', 'settlement_signature_notes', 'settlement_signed_by', 'settlement_signed_at'])
            if farm.settlement_signed_file:
                record_farm_document(farm, request.user, 'settlement_signed', 'Signed settlement sheet', farm.settlement_signed_file, farm.settlement_signature_notes, farm)
            for contract_user in request.user.__class__.objects.filter(role='contract_manager', is_active=True):
                notify_user(
                    contract_user,
                    farm,
                    'Settlement signed',
                    f'Signed settlement sheet for "{farm.name}" was uploaded.',
                    notification_type='info',
                )
            log_activity(farm, request.user, 'Signed Settlement Uploaded', farm.settlement_signature_notes, request)
            messages.success(request, 'Signed settlement uploaded.')
            return redirect(f'{farm.get_absolute_url()}?tab=harvest')
    else:
        form = SettlementSignatureUploadForm(instance=farm)
    return render(request, 'farms/contract_form.html', {'farm': farm, 'form': form, 'title': 'Upload Signed Settlement Sheet'})


@login_required
def finish_farm_contract(request, pk):
    if not request.user.has_role('deputy_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk)
    if farm.harvest_locked:
        messages.info(request, 'Contract is already finished for this farm.')
        return redirect('farm_detail', pk=farm.pk)
    if farm.status not in ['harvesting', 'harvest_complete', 'processing'] or not farm.harvest_logs.exists():
        messages.warning(request, 'Deputy can finish the contract only after at least one harvest log exists.')
        return redirect('farm_detail', pk=farm.pk)
    old_status = farm.status
    farm.harvest_locked = True
    farm.harvest_locked_by = request.user
    farm.harvest_locked_at = timezone.now()
    farm.harvest_lock_notes = request.POST.get('notes', '').strip()
    farm.status = 'contract_finished'
    farm.save(update_fields=['harvest_locked', 'harvest_locked_by', 'harvest_locked_at', 'harvest_lock_notes', 'status'])
    _build_finish_snapshot(farm, request.user, farm.harvest_lock_notes)
    log_activity(
        farm,
        request.user,
        'Contract Finished by Deputy',
        farm.harvest_lock_notes,
        request,
        field_name='status',
        old_value=old_status,
        new_value=farm.status,
        metadata={'contract_finished': True},
    )
    messages.success(request, 'Contract is finished. Progress is 100%, harvest is locked, and processing remains open.')
    return redirect('farm_detail', pk=farm.pk)


@login_required
def add_processing(request, pk):
    if not request.user.has_role('processing_staff', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status__in=['harvesting', 'harvest_complete', 'processing', 'contract_finished'])
    if not farm.harvest_logs.exists():
        messages.warning(request, 'Processing becomes available after the first harvest log is registered.')
        return redirect('farm_detail', pk=farm.pk)
    if request.method == 'POST':
        action = request.POST.get('action')
        pending_excel = request.POST.get('pending_excel_file', '')
        pending_additional = request.POST.get('pending_additional_file', '')
        if action == 'preview':
            form = ProcessingForm(request.POST, request.FILES)
            if form.is_valid():
                form.fields['excel_file'].required = False
                form.fields['additional_file'].required = False
                return render(request, 'farms/processing_form.html', {
                    'farm': farm,
                    'form': form,
                    'preview_data': form.parsed_processing_data,
                    'pending_excel_file': _save_pending_upload(request.FILES.get('excel_file')),
                    'pending_additional_file': _save_pending_upload(request.FILES.get('additional_file')),
                })
        elif action == 'confirm' and pending_excel:
            form = ProcessingForm(request.POST, request.FILES, require_excel=False)
            if form.is_valid():
                with _open_pending_upload(pending_excel) as file_obj:
                    parsed_data = parse_processing_excel(file_obj)
                metadata = parsed_data['metadata']
                if not form.cleaned_data.get('processing_date') and not metadata.get('processing_date_value'):
                    form.add_error('processing_date', 'Processing date is missing in the file. Please enter it manually.')
                if not form.cleaned_data.get('site_override') and not metadata.get('processing_site'):
                    form.add_error('site_override', 'Processing site could not be read from the Excel file. Select it manually.')
                if form.errors:
                    return render(request, 'farms/processing_form.html', {'farm': farm, 'form': form})
                old_status = farm.status
                processing_record = form.save(commit=False)
                processing_record.excel_file.name = pending_excel
                if pending_additional:
                    processing_record.additional_file.name = pending_additional
                processing_record.farm = farm
                processing_record.processed_by = request.user
                processing_record.site = _resolve_processing_site(metadata.get('processing_site'), form.cleaned_data.get('site_override'))
                processing_record.processing_date = form.cleaned_data.get('processing_date') or metadata.get('processing_date_value')
                if not processing_record.batch_number:
                    processing_record.batch_number = metadata.get('loading_reference') or ''
                _apply_processing_data(processing_record, parsed_data)
                processing_record.save()
                record_farm_document(farm, request.user, 'processing_excel', f'Processing Excel {processing_record.processing_date}', processing_record.excel_file, processing_record.notes, processing_record)
                if processing_record.additional_file:
                    record_farm_document(farm, request.user, 'processing_attachment', f'Processing attachment {processing_record.processing_date}', processing_record.additional_file, processing_record.notes, processing_record)
                if farm.status == 'harvest_complete':
                    farm.status = 'processing'
                    farm.save(update_fields=['status'])
                log_activity(farm, request.user, 'Processing Batch Added', f'{processing_record.total_tonnage}kg processed at {processing_record.site or "unknown site"}', request, field_name='status', old_value=old_status, new_value=farm.status)
                messages.success(request, f'Processing batch saved. Extracted {processing_record.total_tonnage}kg for site {processing_record.site}.')
                return redirect('farm_detail', pk=farm.pk)
        else:
            form = ProcessingForm(request.POST, request.FILES)
        if form.is_valid():
            old_status = farm.status
            processing_record = form.save(commit=False)
            parsed_data = form.parsed_processing_data
            processing_record.farm = farm
            processing_record.processed_by = request.user
            processing_record.site = _resolve_processing_site(parsed_data['metadata'].get('processing_site'), form.cleaned_data.get('site_override'))
            processing_record.processing_date = form.cleaned_data.get('processing_date') or parsed_data['metadata'].get('processing_date_value')
            if not processing_record.batch_number:
                processing_record.batch_number = parsed_data['metadata'].get('loading_reference') or ''
            _apply_processing_data(processing_record, parsed_data)
            processing_record.save()
            if processing_record.excel_file:
                record_farm_document(farm, request.user, 'processing_excel', f'Processing Excel {processing_record.processing_date}', processing_record.excel_file, processing_record.notes, processing_record)
            if processing_record.additional_file:
                record_farm_document(farm, request.user, 'processing_attachment', f'Processing attachment {processing_record.processing_date}', processing_record.additional_file, processing_record.notes, processing_record)
            if farm.status == 'harvest_complete':
                farm.status = 'processing'
                farm.save(update_fields=['status'])
            log_activity(farm, request.user, 'Processing Batch Added', f'{processing_record.total_tonnage}kg processed at {processing_record.site or "unknown site"}', request, field_name='status', old_value=old_status, new_value=farm.status)
            messages.success(request, f'Processing batch saved. Extracted {processing_record.total_tonnage}kg for site {processing_record.site}.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = ProcessingForm(initial={'processing_date': timezone.now().date()})
    return render(request, 'farms/processing_form.html', {'farm': farm, 'form': form})


@login_required
def add_processing_export(request, pk):
    if not request.user.has_role('processing_staff', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    messages.info(request, 'Exports are now registered by contract. Upload the contract export Excel file here.')
    return redirect('upload_contract_export')


@login_required
def contract_inventory(request):
    if not request.user.has_role('processing_staff', 'qc_manager', 'fishery_manager', 'deputy_manager', 'contract_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    inventory_rows = build_contract_inventory(Processing, ContractExportLine, ContractInventoryOpening)
    contract_filter = (request.GET.get('contract') or '').strip()
    show_details = request.GET.get('details') == '1'
    if contract_filter:
        inventory_rows = [row for row in inventory_rows if contract_filter.lower() in row['contract_number'].lower()]
    contract_summaries = {}
    for row in inventory_rows:
        summary = contract_summaries.setdefault(row['contract_number'], {'available_kg': Decimal('0'), 'available_boxes': 0})
        summary['available_kg'] += row['available_kg']
        summary['available_boxes'] += row['available_boxes']
    recent_batches = ContractExportBatch.objects.select_related('uploaded_by').prefetch_related('lines').all()[:10]
    warning_batches = ContractExportBatch.objects.filter(status='warning').order_by('-created_at')[:8]
    all_inventory_rows = build_contract_inventory(Processing, ContractExportLine, ContractInventoryOpening)
    total_available_kg = sum((row['available_kg'] for row in all_inventory_rows), Decimal('0'))
    total_available_boxes = sum((row['available_boxes'] for row in all_inventory_rows), 0)
    total_contracts = len({row['contract_number'] for row in all_inventory_rows})
    return render(request, 'farms/contract_inventory.html', {
        'inventory_rows': inventory_rows,
        'contract_summaries': contract_summaries,
        'recent_batches': recent_batches,
        'warning_batches': warning_batches,
        'export_warning_count': warning_batches.count(),
        'total_available_kg': total_available_kg,
        'total_available_boxes': total_available_boxes,
        'total_contracts': total_contracts,
        'contract_filter': contract_filter,
        'show_details': show_details,
    })


@login_required
def contract_detail(request, contract_number):
    if not request.user.has_role('processing_staff', 'qc_manager', 'fishery_manager', 'deputy_manager', 'contract_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    contract = contract_number.strip()
    farms = Farm.objects.filter(contract_number=contract).select_related('created_by')
    processing_records = Processing.objects.filter(contract_number=contract).select_related('farm', 'site', 'processed_by')
    export_lines = ContractExportLine.objects.filter(contract_number=contract).select_related('batch')
    inventory_rows = _contract_inventory_rows_for(contract)
    transport_total = Transportation.objects.filter(farm__contract_number=contract).aggregate(total=Sum('total_cost'))['total'] or 0
    return render(request, 'farms/contract_detail.html', {
        'contract_number': contract,
        'farms': farms,
        'processing_records': processing_records,
        'export_lines': export_lines,
        'inventory_rows': inventory_rows,
        'transport_total': transport_total,
        'total_available_kg': sum((row['available_kg'] for row in inventory_rows), Decimal('0')),
        'total_available_boxes': sum((row['available_boxes'] for row in inventory_rows), 0),
    })


@login_required
def upload_contract_export(request):
    if not request.user.has_role('processing_staff', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    if request.method == 'POST':
        action = request.POST.get('action')
        pending_export_file = request.POST.get('pending_export_file', '')
        if action == 'preview':
            form = ContractExportUploadForm(request.POST, request.FILES)
            if form.is_valid():
                form.fields['excel_file'].required = False
                preview_lines, warnings = _build_contract_export_preview(form.parsed_export_data)
                return render(request, 'farms/contract_export_upload.html', {
                    'form': form,
                    'preview_data': form.parsed_export_data,
                    'preview_lines': preview_lines,
                    'preview_warnings': warnings,
                    'pending_export_file': _save_pending_upload(request.FILES.get('excel_file')),
                })
        elif action == 'confirm' and pending_export_file:
            form = ContractExportUploadForm(request.POST, request.FILES, require_excel=False)
            if form.is_valid():
                with _open_pending_upload(pending_export_file) as file_obj:
                    parsed_data = parse_contract_export_excel(file_obj)
                preview_lines, warnings = _build_contract_export_preview(parsed_data)
                with transaction.atomic():
                    batch = form.save(commit=False)
                    batch.excel_file.name = pending_export_file
                    batch.uploaded_by = request.user
                    batch.total_net_without_glaze_kg = parsed_data['total_net_without_glaze_kg']
                    batch.total_boxes = parsed_data['total_boxes']
                    batch.raw_summary = _json_safe({
                        'sheet_name': parsed_data['sheet_name'],
                        'contracts': parsed_data['contracts'],
                        'line_count': parsed_data['line_count'],
                    })
                    batch.save()
                    for line_data in preview_lines:
                        ContractExportLine.objects.create(
                            batch=batch,
                            contract_number=line_data['contract_number'],
                            category=line_data['category'],
                            net_with_glaze_kg=line_data['net_with_glaze_kg'],
                            net_without_glaze_kg=line_data['net_without_glaze_kg'],
                            boxes=line_data['boxes'],
                            available_before_kg=line_data['available_before_kg'],
                            available_before_boxes=line_data['available_before_boxes'],
                            shortage_kg=line_data['shortage_kg'],
                            shortage_boxes=line_data['shortage_boxes'],
                            warning=line_data['warning'],
                        )
                    if warnings:
                        batch.status = 'warning'
                        batch.warning_summary = '\n'.join(warnings)
                        batch.save(update_fields=['status', 'warning_summary'])
                if warnings:
                    messages.warning(request, f'Export uploaded with {len(warnings)} inventory warning(s). Review the batch details.')
                else:
                    messages.success(request, 'Contract export uploaded and inventory matched successfully.')
                return redirect('contract_export_detail', batch_id=batch.pk)
        else:
            form = ContractExportUploadForm(request.POST, request.FILES)
        if form.is_valid():
            parsed_data = form.parsed_export_data
            preview_lines, warnings = _build_contract_export_preview(parsed_data)
            with transaction.atomic():
                batch = form.save(commit=False)
                batch.uploaded_by = request.user
                batch.total_net_without_glaze_kg = parsed_data['total_net_without_glaze_kg']
                batch.total_boxes = parsed_data['total_boxes']
                batch.raw_summary = _json_safe({
                    'sheet_name': parsed_data['sheet_name'],
                    'contracts': parsed_data['contracts'],
                    'line_count': parsed_data['line_count'],
                })
                batch.save()
                for line_data in preview_lines:
                    ContractExportLine.objects.create(
                        batch=batch,
                        contract_number=line_data['contract_number'],
                        category=line_data['category'],
                        net_with_glaze_kg=line_data['net_with_glaze_kg'],
                        net_without_glaze_kg=line_data['net_without_glaze_kg'],
                        boxes=line_data['boxes'],
                        available_before_kg=line_data['available_before_kg'],
                        available_before_boxes=line_data['available_before_boxes'],
                        shortage_kg=line_data['shortage_kg'],
                        shortage_boxes=line_data['shortage_boxes'],
                        warning=line_data['warning'],
                    )
                if warnings:
                    batch.status = 'warning'
                    batch.warning_summary = '\n'.join(warnings)
                    batch.save(update_fields=['status', 'warning_summary'])
            if warnings:
                messages.warning(request, f'Export uploaded with {len(warnings)} inventory warning(s). Review the batch details.')
            else:
                messages.success(request, 'Contract export uploaded and inventory matched successfully.')
            return redirect('contract_export_detail', batch_id=batch.pk)
    else:
        form = ContractExportUploadForm(initial={'export_date': timezone.now().date()})
    return render(request, 'farms/contract_export_upload.html', {'form': form})


@login_required
def contract_export_detail(request, batch_id):
    if not request.user.has_role('processing_staff', 'qc_manager', 'fishery_manager', 'deputy_manager', 'contract_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    batch = get_object_or_404(ContractExportBatch.objects.select_related('uploaded_by').prefetch_related('lines'), pk=batch_id)
    return render(request, 'farms/contract_export_detail.html', {'batch': batch})


@login_required
def complete_processing(request, pk):
    if not request.user.has_role('processing_staff', 'qc_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status__in=['processing', 'contract_finished'])
    farm.status = 'processing_complete'
    farm.save(update_fields=['status'])
    log_activity(farm, request.user, 'Processing Completed', '', request)
    messages.success(request, 'Processing complete.')
    return redirect('farm_detail', pk=farm.pk)


@login_required
def add_transportation(request, pk):
    if not request.user.has_role('transport_staff', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk)
    if request.method == 'POST':
        form = TransportationForm(request.POST)
        if form.is_valid():
            transportation = form.save(commit=False)
            transportation.farm = farm
            transportation.logged_by = request.user
            transportation.total_cost = form.cleaned_data['calculated_total_cost']
            transportation.save()
            log_activity(
                farm,
                request.user,
                'Transport Logged',
                transportation.transport_type_display_short,
                request,
                field_name='total_cost',
                old_value='',
                new_value=transportation.total_cost,
                metadata={'transport_type': transportation.transport_type, 'destination': transportation.destination or transportation.ice_factory_name},
            )
            messages.success(request, 'Transportation added.')
            return redirect('farm_detail', pk=farm.pk)
    else:
        form = TransportationForm(initial={'transport_date': timezone.now().date()})
    return render(request, 'farms/transportation_form.html', {'farm': farm, 'form': form, 'is_edit': False})


@login_required
def edit_transportation(request, pk, transport_id):
    if not request.user.has_role('transport_staff', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk)
    transportation = get_object_or_404(Transportation, pk=transport_id, farm=farm)
    if request.method == 'POST':
        old_total_cost = transportation.total_cost
        old_type = transportation.transport_type
        form = TransportationForm(request.POST, instance=transportation)
        if form.is_valid():
            transportation = form.save(commit=False)
            transportation.total_cost = form.cleaned_data['calculated_total_cost']
            transportation.save()
            log_activity(
                farm,
                request.user,
                'Transport Updated',
                transportation.transport_type_display_short,
                request,
                field_name='transport',
                old_value=f'{old_type}: {old_total_cost}',
                new_value=f'{transportation.transport_type}: {transportation.total_cost}',
            )
            messages.success(request, 'Transportation updated.')
            return redirect(f'{farm.get_absolute_url()}?tab=transport')
    else:
        form = TransportationForm(instance=transportation)
    return render(request, 'farms/transportation_form.html', {'farm': farm, 'form': form, 'transportation': transportation, 'is_edit': True})


@login_required
def mark_completed(request, pk):
    if not request.user.has_role('qc_manager', 'deputy_manager', 'admin'):
        messages.error(request, 'Permission denied.')
        return redirect('dashboard')
    farm = get_object_or_404(Farm, pk=pk, status='processing_complete')
    farm.status = 'completed'
    farm.save(update_fields=['status'])
    log_activity(farm, request.user, 'Completed', 'Process finalized.', request)
    messages.success(request, f'Farm "{farm.name}" completed!')
    return redirect('farm_detail', pk=farm.pk)
