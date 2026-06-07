from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count
from django.db.models import Q
from django.db.models.functions import TruncMonth
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from apps.farms.models import Farm, HarvestInspector, HarvestLog, Inspection, Processing, ProcessingSite, Transportation
from apps.farms.processing_tools import build_processing_site_inventory

@login_required
def export_farms_excel(request):
    queryset = Farm.objects.all().select_related('created_by')
    if request.user.role == 'fishery_staff':
        queryset = queryset.filter(created_by=request.user)
    elif request.user.role == 'inspector':
        inspection_ids = Inspection.objects.filter(inspector=request.user).values_list('farm_id', flat=True)
        harvest_ids = HarvestInspector.objects.filter(inspector=request.user).values_list('assignment__farm_id', flat=True)
        queryset = queryset.filter(Q(id__in=inspection_ids) | Q(id__in=harvest_ids))
    wb = Workbook(); ws = wb.active; ws.title = 'Farms'
    hf = Font(bold=True, color='FFFFFF', size=11)
    hfill = PatternFill(start_color='667EEA', end_color='667EEA', fill_type='solid')
    border = Border(left=Side(style='thin'),right=Side(style='thin'),top=Side(style='thin'),bottom=Side(style='thin'))
    headers = ['Contract / Ref','Farm','Owner','Location','Fish','Tonnage(kg)','Status','Created']
    for c,h in enumerate(headers,1):
        cell = ws.cell(row=1,column=c,value=h); cell.font=hf; cell.fill=hfill; cell.alignment=Alignment(horizontal='center'); cell.border=border
    for r,farm in enumerate(queryset,2):
        data = [farm.display_reference,farm.name,farm.owner_name,farm.location,farm.get_fish_type_display(),float(farm.estimated_tonnage),farm.get_status_display(),farm.created_at.strftime('%Y-%m-%d')]
        for c,v in enumerate(data,1):
            ws.cell(row=r,column=c,value=v).border = border
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or '')) for c in col)+3,40)
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="farms_report.xlsx"'
    wb.save(response); return response

@login_required
def export_farm_detail_excel(request, pk):
    farm = get_object_or_404(Farm.objects.select_related('created_by', 'contract_uploaded_by'), pk=pk); wb = Workbook()
    if request.user.role == 'inspector':
        assigned = (
            Inspection.objects.filter(farm=farm, inspector=request.user).exists() or
            HarvestInspector.objects.filter(assignment__farm=farm, inspector=request.user).exists()
        )
        if not assigned:
            messages.error(request, 'You can only export farms assigned to you.')
            return HttpResponse(status=403)
    ws1 = wb.active; ws1.title = 'Info'
    for r,(l,v) in enumerate([
        ('Contract / Ref',farm.display_reference),('Original Ref',farm.reference_number),('Name',farm.name),('Owner',farm.owner_name),
        ('Location',farm.location),('Fish',farm.get_fish_type_display()),('Tonnage',float(farm.estimated_tonnage)),('Weight Range',farm.weight_range),
        ('Status',farm.get_status_display()),('Registered By',farm.created_by.display_name if farm.created_by else ''),('Registered At',farm.created_at.strftime('%Y-%m-%d %H:%M')),
        ('Contract Number',farm.contract_number),('Contract Uploaded By',farm.contract_uploaded_by.display_name if farm.contract_uploaded_by else ''),
    ],1):
        ws1.cell(row=r,column=1,value=l).font=Font(bold=True); ws1.cell(row=r,column=2,value=v)
    ws_ins = wb.create_sheet('Inspections')
    ws_ins.append(['Assigned','Inspector','Result','Date','Water Temp','Health','Fillet','Final Tonnage','Approx Range','Sample Sent','Test Code','Labs','Sample Count','Notes'])
    for i in farm.inspections.select_related('inspector').all():
        ws_ins.append([
            i.assigned_at.strftime('%Y-%m-%d'), i.inspector.display_name if i.inspector else '', i.get_result_display(),
            i.inspection_date.strftime('%Y-%m-%d %H:%M') if i.inspection_date else '', float(i.water_temperature) if i.water_temperature is not None else '',
            i.fish_health_status, i.fillet_color, float(i.estimated_final_tonnage) if i.estimated_final_tonnage is not None else '', i.approximate_weight_range,
            'Yes' if i.sample_sent else 'No', i.farm_test_code, i.sent_laboratories, i.sample_count or '', i.notes,
        ])
    ws_lab = wb.create_sheet('Lab Results')
    ws_lab.append(['Uploaded','Type','Result','Lab','Test Date','Uploaded By','Notes'])
    for l in farm.lab_results.select_related('uploaded_by').all():
        ws_lab.append([l.uploaded_at.strftime('%Y-%m-%d %H:%M'), l.get_lab_type_display(), l.get_result_display(), l.lab_name, l.test_date.strftime('%Y-%m-%d') if l.test_date else '', l.uploaded_by.display_name if l.uploaded_by else '', l.notes])
    ws2 = wb.create_sheet('Harvest')
    ws2.append(['Date','Qty(kg)','Fish','Driver','Full Boxes','Notes'])
    for l in farm.harvest_logs.all():
        ws2.append([l.harvest_date.strftime('%Y-%m-%d'),float(l.quantity_kg),l.fish_type,l.driver_name,l.number_of_full_boxes,l.notes])
    ws3 = wb.create_sheet('Processing')
    ws3.append(['Date','Tonnage','Product','Packaging','Batch','Notes'])
    for p in farm.processing_records.all():
        ws3.append([p.processing_date.strftime('%Y-%m-%d'),float(p.total_tonnage),p.product_type,p.packaging_type,p.batch_number,p.notes])
    ws4 = wb.create_sheet('Transport')
    ws4.append(['Date','Type','Destination / Ice Factory','Boxes','Driver Cost','Bill of shipment','Workery cost','Total Cost','Notes'])
    for t in farm.transportations.all():
        ws4.append([
            t.transport_date.strftime('%Y-%m-%d'),
            t.get_transport_type_display(),
            t.destination or t.ice_factory_name,
            t.total_boxes,
            float(t.driver_cost),
            float(t.freight_cost),
            float(t.labor_cost),
            float(t.total_cost),
            t.description,
        ])
    ws5 = wb.create_sheet('Documents')
    ws5.append(['Uploaded','Category','Title','Uploaded By','File','Notes'])
    for d in farm.documents.select_related('uploaded_by').all():
        ws5.append([d.uploaded_at.strftime('%Y-%m-%d %H:%M'), d.get_category_display(), d.title, d.uploaded_by.display_name if d.uploaded_by else '', d.file.name, d.notes])
    ws6 = wb.create_sheet('Audit Log')
    ws6.append(['Time','User','Action','Field','Old','New','Details'])
    for a in farm.activity_logs.select_related('user').all()[:200]:
        ws6.append([a.timestamp.strftime('%Y-%m-%d %H:%M'), a.user.display_name if a.user else 'System', a.action, a.field_name, a.old_value, a.new_value, a.details])
    for ws in wb.worksheets:
        for row in ws.iter_rows(min_row=1, max_row=1):
            for cell in row:
                cell.font = Font(bold=True, color='FFFFFF')
                cell.fill = PatternFill(start_color='111827', end_color='111827', fill_type='solid')
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or '')) for c in col)+3,50)
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    safe_ref = str(farm.display_reference).replace('/', '-').replace('\\', '-')
    response['Content-Disposition'] = f'attachment; filename="farm_{safe_ref}.xlsx"'
    wb.save(response); return response

@login_required
def summary_report(request):
    processing_site_summaries = [build_processing_site_inventory(site) for site in ProcessingSite.objects.filter(is_active=True).prefetch_related('processing_batches', 'export_records')]
    transport_by_contract = Transportation.objects.exclude(farm__contract_number='').values('farm__contract_number').annotate(total=Sum('total_cost'), count=Count('id')).order_by('-total')[:10]
    transport_by_month = Transportation.objects.annotate(month=TruncMonth('transport_date')).values('month').annotate(total=Sum('total_cost')).order_by('month')
    transport_by_driver = Transportation.objects.exclude(description='').values('logged_by__username').annotate(total=Sum('total_cost'), count=Count('id')).order_by('-total')[:10]
    return render(request, 'reports/summary.html', {
        'total_farms': Farm.objects.count(),
        'by_status': Farm.objects.values('status').annotate(count=Count('id')).order_by('-count'),
        'by_fish': Farm.objects.values('fish_type').annotate(count=Count('id'),total_tonnage=Sum('estimated_tonnage')).order_by('-count'),
        'total_harvested': HarvestLog.objects.aggregate(total=Sum('quantity_kg'))['total'] or 0,
        'total_processed': Processing.objects.aggregate(total=Sum('total_tonnage'))['total'] or 0,
        'total_transport_cost': Transportation.objects.aggregate(total=Sum('total_cost'))['total'] or 0,
        'processing_site_summaries': processing_site_summaries,
        'transport_by_contract': transport_by_contract,
        'transport_by_month': transport_by_month,
        'transport_by_driver': transport_by_driver,
    })
