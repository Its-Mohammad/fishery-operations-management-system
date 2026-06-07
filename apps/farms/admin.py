from django.contrib import admin
from import_export.admin import ImportExportModelAdmin

from .models import (
    ActivityLog,
    ContractInventoryOpening,
    Farm,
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


@admin.register(Farm)
class FarmAdmin(ImportExportModelAdmin):
    list_display = ['display_reference', 'name', 'owner_name', 'fish_type', 'estimated_tonnage', 'weight_range', 'proposed_price_toman', 'final_price_toman', 'status', 'settlement_uploaded_at', 'settlement_signed_at', 'created_at']
    list_filter = ['status', 'fish_type', 'created_at']
    search_fields = ['reference_number', 'contract_number', 'name', 'owner_name', 'location']
    readonly_fields = ['reference_number', 'created_at', 'updated_at']


@admin.register(Inspection)
class InspectionAdmin(admin.ModelAdmin):
    list_display = ['farm', 'inspector', 'result', 'estimated_final_tonnage', 'approximate_weight_range', 'assigned_at', 'sample_sent']


@admin.register(LabResult)
class LabResultAdmin(admin.ModelAdmin):
    list_display = ['farm', 'lab_type', 'result', 'lab_name', 'uploaded_by', 'uploaded_at']


@admin.register(HarvestLog)
class HarvestLogAdmin(ImportExportModelAdmin):
    list_display = ['farm', 'harvest_date', 'quantity_kg', 'driver_name', 'number_of_full_boxes', 'logged_by']


@admin.register(ProcessingSite)
class ProcessingSiteAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name']


@admin.register(Processing)
class ProcessingAdmin(ImportExportModelAdmin):
    list_display = ['farm', 'site', 'processing_date', 'loading_reference', 'total_tonnage', 'processed_by']
    list_filter = ['site', 'processing_date']
    search_fields = ['farm__name', 'site__name', 'loading_reference', 'contract_number', 'batch_number']


@admin.register(ProcessingExport)
class ProcessingExportAdmin(admin.ModelAdmin):
    list_display = ['reference_code', 'site', 'farm', 'export_date', 'destination', 'recorded_by']
    list_filter = ['site', 'export_date']
    search_fields = ['reference_code', 'destination', 'site__name', 'farm__name']


@admin.register(ContractInventoryOpening)
class ContractInventoryOpeningAdmin(admin.ModelAdmin):
    list_display = ['contract_number', 'farmer_name', 'category', 'weight_kg', 'boxes', 'source_label', 'raw_row', 'imported_at']
    list_filter = ['category', 'source_label', 'imported_at']
    search_fields = ['contract_number', 'farmer_name']


@admin.register(Transportation)
class TransportationAdmin(ImportExportModelAdmin):
    list_display = ['farm', 'transport_type', 'transport_date', 'destination', 'ice_factory_name', 'total_cost', 'logged_by']
    list_filter = ['transport_type', 'transport_date']
    search_fields = ['farm__name', 'destination', 'ice_factory_name', 'description']


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ['farm', 'user', 'action', 'ip_address', 'timestamp']
    readonly_fields = ['timestamp']


admin.site.register(HarvestInspectorAssignment)
admin.site.register(HarvestInspector)
