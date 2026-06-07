from django.conf import settings
from django.db import models
from django.urls import reverse

from apps.core.utils import generate_reference_number
from apps.core.validators import validate_document
from .export_tools import EXPORT_CATEGORY_CHOICES


class Farm(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Contract Approval'),
        ('contract_manager_approved', 'Contracts Manager Approved'),
        ('manager_approved', 'Manager Approved'),
        ('inspector_assigned', 'Inspector Assigned'),
        ('awaiting_contract', 'Awaiting Contract Details'),
        ('contract_uploaded', 'Contract Uploaded'),
        ('contract_confirmed', 'Inspector Confirmation Uploaded'),
        ('inspection_failed', 'Inspection Failed'),
        ('sample_sent', 'Sample Sent to Lab'),
        ('lab_rejected', 'Lab Rejected'),
        ('lab_approved', 'Lab Approved'),
        ('harvest_assigned', 'Harvest Inspector Assigned'),
        ('harvesting', 'Harvesting in Progress'),
        ('harvest_complete', 'Harvest Complete'),
        ('processing', 'Processing'),
        ('contract_finished', 'Contract Finished'),
        ('processing_complete', 'Processing Complete'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
        ('deputy_approved', 'Legacy Deputy Approved'),
    ]
    FISH_TYPE_CHOICES = [
        ('salmon', 'Salmon'),
        ('trout', 'Trout'),
        ('tilapia', 'Tilapia'),
        ('catfish', 'Catfish'),
        ('carp', 'Carp'),
        ('shrimp', 'Shrimp'),
        ('other', 'Other'),
    ]

    reference_number = models.CharField(max_length=30, unique=True, editable=False, db_index=True)
    name = models.CharField(max_length=200, db_index=True)
    owner_name = models.CharField(max_length=200, db_index=True)
    owner_phone = models.CharField(max_length=20, blank=True)
    owner_national_id = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=300)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, blank=True, null=True)
    fish_type = models.CharField(max_length=50, choices=FISH_TYPE_CHOICES, db_index=True)
    estimated_tonnage = models.DecimalField(max_digits=10, decimal_places=2)
    weight_range = models.CharField(max_length=100, blank=True)
    farm_area = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    number_of_ponds = models.IntegerField(blank=True, null=True)
    water_source = models.CharField(max_length=200, blank=True)
    proposed_price_toman = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    final_price_toman = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    contractor_national_id = models.CharField(max_length=20, blank=True)
    contractor_birth_certificate_no = models.CharField(max_length=30, blank=True)
    contractor_farm_address = models.CharField(max_length=500, blank=True)
    contractor_home_address = models.CharField(max_length=500, blank=True)
    contractor_phone = models.CharField(max_length=20, blank=True)
    contractor_sheba = models.CharField(max_length=34, blank=True)
    contractor_bank_name = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending', db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='created_farms')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    contract_manager_approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='contract_mgr_approved')
    contract_manager_approved_at = models.DateTimeField(null=True, blank=True)
    contract_manager_notes = models.TextField(blank=True)
    manager_approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='mgr_approved')
    manager_approved_at = models.DateTimeField(null=True, blank=True)
    manager_notes = models.TextField(blank=True)
    deputy_approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='dep_approved')
    deputy_approved_at = models.DateTimeField(null=True, blank=True)
    deputy_notes = models.TextField(blank=True)
    rejected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='rejected_farms')
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    contract_number = models.CharField(max_length=100, blank=True, db_index=True)
    contract_document = models.FileField(upload_to='contracts/', blank=True, null=True, validators=[validate_document])
    contract_uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_contracts')
    contract_uploaded_at = models.DateTimeField(null=True, blank=True)
    contract_notes = models.TextField(blank=True)
    harvest_locked = models.BooleanField(default=False, db_index=True)
    harvest_locked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='locked_harvest_contracts')
    harvest_locked_at = models.DateTimeField(null=True, blank=True)
    harvest_lock_notes = models.TextField(blank=True)
    settlement_sheet = models.FileField(upload_to='settlements/', blank=True, null=True, validators=[validate_document])
    settlement_uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_settlement_sheets')
    settlement_uploaded_at = models.DateTimeField(null=True, blank=True)
    settlement_notes = models.TextField(blank=True)
    settlement_signed_file = models.FileField(upload_to='settlements/signed/', blank=True, null=True, validators=[validate_document])
    settlement_signed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='signed_settlement_sheets')
    settlement_signed_at = models.DateTimeField(null=True, blank=True)
    settlement_signature_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status', 'created_at']), models.Index(fields=['fish_type', 'status'])]

    def __str__(self):
        return f'{self.display_reference} - {self.name}'

    def save(self, *args, **kwargs):
        if not self.reference_number:
            self.reference_number = generate_reference_number('FRM')
        super().save(*args, **kwargs)

    @property
    def display_reference(self):
        return self.contract_number or self.reference_number

    def get_absolute_url(self):
        return reverse('farm_detail', kwargs={'pk': self.pk})

    @property
    def progress_percentage(self):
        order = [
            'pending',
            'contract_manager_approved',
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
        if self.status == 'contract_finished':
            return 100
        if self.status in ['rejected', 'inspection_failed', 'lab_rejected']:
            return 0
        try:
            return int((order.index(self.status) / (len(order) - 1)) * 100)
        except ValueError:
            return 0

    @property
    def is_active(self):
        return self.status not in ['rejected', 'completed', 'inspection_failed', 'lab_rejected']


class Inspection(models.Model):
    RESULT_CHOICES = [('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')]

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='inspections')
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='assigned_inspections')
    inspector = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='inspections')
    assigned_at = models.DateTimeField(auto_now_add=True)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES, default='pending')
    inspection_date = models.DateTimeField(null=True, blank=True)
    water_quality = models.CharField(max_length=50, blank=True)
    water_temperature = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    fish_health_status = models.CharField(max_length=50, blank=True)
    fillet_color = models.CharField(max_length=100, blank=True)
    hygiene_rating = models.IntegerField(null=True, blank=True)
    estimated_final_tonnage = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    approximate_weight_range = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    report_file = models.FileField(upload_to='inspection_reports/', blank=True, null=True, validators=[validate_document])
    sample_sent = models.BooleanField(default=False)
    sample_sent_at = models.DateTimeField(null=True, blank=True)
    farm_test_code = models.CharField(max_length=100, blank=True)
    technical_manager_phone = models.CharField(max_length=20, blank=True)
    sent_laboratories = models.TextField(blank=True)
    sample_count = models.PositiveIntegerField(null=True, blank=True)
    sample_description = models.TextField(blank=True)
    contract_confirmation_file = models.FileField(upload_to='inspection_approvals/', blank=True, null=True, validators=[validate_document])
    contract_confirmation_notes = models.TextField(blank=True)
    contract_confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-assigned_at']
        indexes = [models.Index(fields=['inspector', 'result'])]


class LabResult(models.Model):
    RESULT_CHOICES = [('approved', 'Approved'), ('rejected', 'Rejected')]
    LAB_TYPE_CHOICES = [
        ('microbial', 'Microbial'),
        ('antibiotic_residue', 'Antibiotic Residue'),
    ]

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='lab_results')
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name='lab_results', null=True, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    lab_type = models.CharField(max_length=30, choices=LAB_TYPE_CHOICES, db_index=True)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES)
    result_document = models.FileField(upload_to='lab_results/', validators=[validate_document])
    additional_document = models.FileField(upload_to='lab_results/', blank=True, null=True, validators=[validate_document])
    notes = models.TextField(blank=True)
    lab_name = models.CharField(max_length=200, blank=True)
    test_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-uploaded_at']


class FarmDocument(models.Model):
    CATEGORY_CHOICES = [
        ('contract', 'Contract'),
        ('contract_confirmation', 'Inspector Signed Confirmation'),
        ('settlement_sheet', 'Settlement Sheet'),
        ('settlement_signed', 'Signed Settlement Sheet'),
        ('inspection_report', 'Inspection Report'),
        ('lab_result', 'Lab Result'),
        ('harvest_excel', 'Harvest Excel'),
        ('processing_excel', 'Processing Excel'),
        ('processing_attachment', 'Processing Attachment'),
        ('other', 'Other'),
    ]

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='documents')
    category = models.CharField(max_length=40, choices=CATEGORY_CHOICES, db_index=True)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to='farm_documents/', validators=[validate_document])
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    notes = models.TextField(blank=True)
    source_model = models.CharField(max_length=80, blank=True)
    source_id = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['-uploaded_at']
        indexes = [models.Index(fields=['farm', 'category', 'uploaded_at'])]


class HarvestInspectorAssignment(models.Model):
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='harvest_assignments')
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    assigned_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-assigned_at']


class HarvestInspector(models.Model):
    assignment = models.ForeignKey(HarvestInspectorAssignment, on_delete=models.CASCADE, related_name='inspectors')
    inspector = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)


class HarvestLog(models.Model):
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='harvest_logs')
    logged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    harvest_date = models.DateField(db_index=True)
    quantity_kg = models.DecimalField(max_digits=10, decimal_places=2)
    fish_type = models.CharField(max_length=100, blank=True)
    driver_name = models.CharField(max_length=200, blank=True)
    number_of_full_boxes = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)
    excel_file = models.FileField(upload_to='harvest_data/', blank=True, null=True, validators=[validate_document])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-harvest_date']


class ProcessingSite(models.Model):
    name = models.CharField(max_length=200, unique=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Processing(models.Model):
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='processing_records')
    site = models.ForeignKey(ProcessingSite, on_delete=models.SET_NULL, null=True, blank=True, related_name='processing_batches')
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    processing_date = models.DateField()
    total_tonnage = models.DecimalField(max_digits=10, decimal_places=2)
    product_type = models.CharField(max_length=200, blank=True)
    packaging_type = models.CharField(max_length=200, blank=True)
    storage_temperature = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    batch_number = models.CharField(max_length=100, blank=True)
    loading_reference = models.CharField(max_length=100, blank=True)
    source_farm_name = models.CharField(max_length=200, blank=True)
    contract_number = models.CharField(max_length=100, blank=True)
    input_raw_fish_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fish_casualties_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    heads_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    gills_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    liver_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    caviar_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    glaze_ratio = models.DecimalField(max_digits=8, decimal_places=4, default=0)
    gross_weight_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fish_without_box_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_weight_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    weight_loss_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    body_loss_percent = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    range_900_1400_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_900_1400_boxes = models.PositiveIntegerField(default=0)
    range_1400_1800_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_1400_1800_boxes = models.PositiveIntegerField(default=0)
    range_1800_2700_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_1800_2700_boxes = models.PositiveIntegerField(default=0)
    range_2700_3500_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_2700_3500_boxes = models.PositiveIntegerField(default=0)
    range_over_3500_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_over_3500_boxes = models.PositiveIntegerField(default=0)
    grade_b_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    grade_b_boxes = models.PositiveIntegerField(default=0)
    under_900_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    under_900_boxes = models.PositiveIntegerField(default=0)
    fillet_and_steak_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fillet_and_steak_boxes = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)
    excel_file = models.FileField(upload_to='processing_data/', blank=True, null=True, validators=[validate_document])
    additional_file = models.FileField(upload_to='processing_data/', blank=True, null=True, validators=[validate_document])
    raw_details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-processing_date', '-created_at']


class ProcessingExport(models.Model):
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='processing_exports', null=True, blank=True)
    site = models.ForeignKey(ProcessingSite, on_delete=models.CASCADE, related_name='export_records')
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    export_date = models.DateField(db_index=True)
    reference_code = models.CharField(max_length=100, blank=True)
    destination = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    range_900_1400_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_900_1400_boxes = models.PositiveIntegerField(default=0)
    range_1400_1800_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_1400_1800_boxes = models.PositiveIntegerField(default=0)
    range_1800_2700_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_1800_2700_boxes = models.PositiveIntegerField(default=0)
    range_2700_3500_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_2700_3500_boxes = models.PositiveIntegerField(default=0)
    range_over_3500_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    range_over_3500_boxes = models.PositiveIntegerField(default=0)
    grade_b_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    grade_b_boxes = models.PositiveIntegerField(default=0)
    under_900_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    under_900_boxes = models.PositiveIntegerField(default=0)
    fillet_and_steak_kg = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fillet_and_steak_boxes = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-export_date', '-created_at']

    @property
    def total_weight(self):
        return sum([
            self.range_900_1400_kg,
            self.range_1400_1800_kg,
            self.range_1800_2700_kg,
            self.range_2700_3500_kg,
            self.range_over_3500_kg,
            self.grade_b_kg,
            self.under_900_kg,
            self.fillet_and_steak_kg,
        ])

    @property
    def total_boxes(self):
        return sum([
            self.range_900_1400_boxes,
            self.range_1400_1800_boxes,
            self.range_1800_2700_boxes,
            self.range_2700_3500_boxes,
            self.range_over_3500_boxes,
            self.grade_b_boxes,
            self.under_900_boxes,
            self.fillet_and_steak_boxes,
        ])


class ContractExportBatch(models.Model):
    STATUS_CHOICES = [
        ('ok', 'Inventory OK'),
        ('warning', 'Inventory Warning'),
    ]

    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    export_date = models.DateField(db_index=True)
    reference_code = models.CharField(max_length=100, blank=True)
    destination = models.CharField(max_length=200, blank=True)
    excel_file = models.FileField(upload_to='contract_exports/', validators=[validate_document])
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ok', db_index=True)
    total_net_without_glaze_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_boxes = models.PositiveIntegerField(default=0)
    warning_summary = models.TextField(blank=True)
    raw_summary = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-export_date', '-created_at']

    def __str__(self):
        return self.reference_code or f'Contract export #{self.pk}'


class ContractExportLine(models.Model):
    batch = models.ForeignKey(ContractExportBatch, on_delete=models.CASCADE, related_name='lines')
    contract_number = models.CharField(max_length=100, db_index=True)
    category = models.CharField(max_length=40, choices=EXPORT_CATEGORY_CHOICES, db_index=True)
    net_with_glaze_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    net_without_glaze_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    boxes = models.PositiveIntegerField(default=0)
    available_before_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    available_before_boxes = models.IntegerField(default=0)
    shortage_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    shortage_boxes = models.IntegerField(default=0)
    warning = models.TextField(blank=True)

    class Meta:
        ordering = ['contract_number', 'category']
        indexes = [models.Index(fields=['contract_number', 'category'])]

    @property
    def has_warning(self):
        return bool(self.warning)


class ContractInventoryOpening(models.Model):
    contract_number = models.CharField(max_length=100, db_index=True)
    farmer_name = models.CharField(max_length=200, blank=True)
    category = models.CharField(max_length=40, choices=EXPORT_CATEGORY_CHOICES, db_index=True)
    weight_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    boxes = models.IntegerField(default=0)
    source_label = models.CharField(max_length=120, default='All Remains')
    raw_row = models.PositiveIntegerField(null=True, blank=True)
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    imported_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['contract_number', 'category']
        indexes = [models.Index(fields=['contract_number', 'category'])]

    def __str__(self):
        return f'{self.contract_number} / {self.get_category_display()}: {self.weight_kg} kg'


class ContractFinishSnapshot(models.Model):
    farm = models.OneToOneField(Farm, on_delete=models.CASCADE, related_name='finish_snapshot')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    contract_number = models.CharField(max_length=100, blank=True, db_index=True)
    total_harvested_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_processed_kg = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_transport_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    processing_batches_count = models.PositiveIntegerField(default=0)
    harvest_logs_count = models.PositiveIntegerField(default=0)
    documents_count = models.PositiveIntegerField(default=0)
    inventory_snapshot = models.JSONField(default=list, blank=True)
    export_snapshot = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']


class Transportation(models.Model):
    TYPE_CHOICES = [
        ('factory_transfer', 'Inter-factory Transfer'),
        ('ice_supply', 'Ice Supply'),
    ]

    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='transportations')
    logged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    transport_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='factory_transfer')
    transport_date = models.DateField()
    destination = models.CharField(max_length=200, blank=True)
    total_boxes = models.PositiveIntegerField(default=0)
    freight_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    driver_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    ice_factory_name = models.CharField(max_length=200, blank=True)
    block_ice_quantity = models.PositiveIntegerField(default=0)
    block_ice_unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    powder_ice_quantity = models.PositiveIntegerField(default=0)
    powder_ice_unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    labor_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-transport_date', '-created_at']

    @property
    def transport_type_display_short(self):
        return dict(self.TYPE_CHOICES).get(self.transport_type, self.transport_type)


class ActivityLog(models.Model):
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='activity_logs')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    field_name = models.CharField(max_length=100, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-timestamp']
