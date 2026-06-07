from django import forms

from apps.accounts.models import User

from .models import (
    Farm,
    ContractExportBatch,
    HarvestInspector,
    HarvestLog,
    Inspection,
    LabResult,
    Processing,
    ProcessingExport,
    ProcessingSite,
    Transportation,
)
from .export_tools import parse_contract_export_excel
from .processing_tools import PROCESSING_CATEGORY_SPECS, parse_processing_excel


class TomanMoneyField(forms.DecimalField):
    def to_python(self, value):
        if isinstance(value, str):
            value = value.replace(',', '').strip()
        return super().to_python(value)


class FarmCreateForm(forms.ModelForm):
    proposed_price_toman = TomanMoneyField(
        label='Proposed Price (T)',
        required=False,
        max_digits=18,
        decimal_places=2,
        widget=forms.TextInput(attrs={'class': 'form-control money-input', 'placeholder': 'e.g. 1,500,000,000'}),
    )

    class Meta:
        model = Farm
        fields = [
            'name', 'owner_name', 'owner_phone', 'owner_national_id', 'location', 'latitude', 'longitude',
            'fish_type', 'estimated_tonnage', 'weight_range', 'proposed_price_toman',
            'farm_area', 'number_of_ponds', 'water_source', 'description',
        ]
        labels = {
            'owner_name': 'Owner Full Name',
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Farm name'}),
            'owner_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Owner full name'}),
            'owner_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone'}),
            'owner_national_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'National ID'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Address'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.0000001', 'placeholder': 'Latitude'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.0000001', 'placeholder': 'Longitude'}),
            'fish_type': forms.Select(attrs={'class': 'form-select'}),
            'estimated_tonnage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'kg'}),
            'weight_range': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 900-1500 g'}),
            'farm_area': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'sq m'}),
            'number_of_ponds': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Count'}),
            'water_source': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'River, well...'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Notes...'}),
        }

    def clean_estimated_tonnage(self):
        value = self.cleaned_data.get('estimated_tonnage')
        if value and value <= 0:
            raise forms.ValidationError('Must be positive.')
        return value


class ApprovalForm(forms.Form):
    action = forms.ChoiceField(choices=[('approve', 'Approve'), ('reject', 'Reject')], widget=forms.Select(attrs={'class': 'form-select'}))
    notes = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}), required=False)


class ContractManagerApprovalForm(ApprovalForm):
    final_price_toman = TomanMoneyField(
        label='Final Price (T)',
        required=False,
        max_digits=18,
        decimal_places=2,
        widget=forms.TextInput(attrs={'class': 'form-control money-input', 'placeholder': 'e.g. 1,500,000,000'}),
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('action') == 'approve' and not cleaned_data.get('final_price_toman'):
            self.add_error('final_price_toman', 'Final price is required for approval.')
        return cleaned_data


class AssignInspectorForm(forms.Form):
    inspector = forms.ModelChoiceField(
        queryset=User.objects.filter(role='inspector', is_available=True, is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    notes = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}), required=False)


class InspectionForm(forms.ModelForm):
    contractor_national_id = forms.CharField(label='Contractor National ID', required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    contractor_birth_certificate_no = forms.CharField(label='Contractor Birth Certificate No.', required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    contractor_farm_address = forms.CharField(label='Contractor Farm Exact Address', required=False, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}))
    contractor_home_address = forms.CharField(label='Contractor Home Address', required=False, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}))
    contractor_phone = forms.CharField(label='Contractor Phone', required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    contractor_sheba = forms.CharField(label='Contractor SHEBA', required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'IR...'}))
    contractor_bank_name = forms.CharField(label='Contractor Bank Name', required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))

    class Meta:
        model = Inspection
        fields = [
            'result', 'water_temperature', 'fish_health_status', 'fillet_color',
            'estimated_final_tonnage', 'approximate_weight_range', 'notes', 'report_file',
        ]
        widgets = {
            'result': forms.Select(attrs={'class': 'form-select'}),
            'water_temperature': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'fish_health_status': forms.TextInput(attrs={'class': 'form-control'}),
            'fillet_color': forms.TextInput(attrs={'class': 'form-control'}),
            'estimated_final_tonnage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'approximate_weight_range': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 900-1500 g'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'report_file': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        self.farm = kwargs.pop('farm', None)
        super().__init__(*args, **kwargs)
        if self.farm:
            for field_name in [
                'contractor_national_id',
                'contractor_birth_certificate_no',
                'contractor_farm_address',
                'contractor_home_address',
                'contractor_phone',
                'contractor_sheba',
                'contractor_bank_name',
            ]:
                self.fields[field_name].initial = getattr(self.farm, field_name)


class SampleSentForm(forms.Form):
    farm_test_code = forms.CharField(
        label='Farm test code',
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        required=True,
    )
    technical_manager_phone = forms.CharField(
        label='Technical manager phone',
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        required=True,
    )
    sent_laboratories = forms.CharField(
        label='Labs sent to',
        help_text='Enter lab names separated by commas or one per line.',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        required=True,
    )
    sample_count = forms.IntegerField(
        label='Sample count',
        min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
        required=True,
    )
    sample_description = forms.CharField(
        label='Sample description',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        required=False,
    )


class ContractUploadForm(forms.ModelForm):
    class Meta:
        model = Farm
        fields = ['contract_number', 'contract_document', 'contract_notes']
        widgets = {
            'contract_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Contract number'}),
            'contract_document': forms.FileInput(attrs={'class': 'form-control'}),
            'contract_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['contract_number'].required = True


class SettlementSheetUploadForm(forms.ModelForm):
    class Meta:
        model = Farm
        fields = ['settlement_sheet', 'settlement_notes']
        labels = {
            'settlement_sheet': 'Settlement Sheet File',
            'settlement_notes': 'Notes',
        }
        widgets = {
            'settlement_sheet': forms.FileInput(attrs={'class': 'form-control'}),
            'settlement_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['settlement_sheet'].required = True


class SettlementSignatureUploadForm(forms.ModelForm):
    class Meta:
        model = Farm
        fields = ['settlement_signed_file', 'settlement_signature_notes']
        labels = {
            'settlement_signed_file': 'Signed Settlement File',
            'settlement_signature_notes': 'Notes',
        }
        widgets = {
            'settlement_signed_file': forms.FileInput(attrs={'class': 'form-control'}),
            'settlement_signature_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['settlement_signed_file'].required = True


class InspectionContractConfirmationForm(forms.ModelForm):
    class Meta:
        model = Inspection
        fields = ['contract_confirmation_file', 'contract_confirmation_notes']
        widgets = {
            'contract_confirmation_file': forms.FileInput(attrs={'class': 'form-control'}),
            'contract_confirmation_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class LabResultForm(forms.ModelForm):
    class Meta:
        model = LabResult
        fields = ['lab_type', 'result', 'result_document', 'additional_document', 'lab_name', 'test_date', 'notes']
        widgets = {
            'lab_type': forms.Select(attrs={'class': 'form-select'}),
            'result': forms.Select(attrs={'class': 'form-select'}),
            'result_document': forms.FileInput(attrs={'class': 'form-control'}),
            'additional_document': forms.FileInput(attrs={'class': 'form-control'}),
            'lab_name': forms.TextInput(attrs={'class': 'form-control'}),
            'test_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class AssignHarvestInspectorForm(forms.Form):
    inspectors = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role='inspector', is_active=True),
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '5'}),
    )
    notes = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}), required=False)

    def __init__(self, *args, **kwargs):
        farm = kwargs.pop('farm', None)
        super().__init__(*args, **kwargs)
        queryset = User.objects.filter(role='inspector', is_active=True)
        if farm:
            assigned_ids = HarvestInspector.objects.filter(assignment__farm=farm).values_list('inspector_id', flat=True)
            queryset = queryset.exclude(id__in=assigned_ids)
        self.fields['inspectors'].queryset = queryset


class HarvestLogForm(forms.ModelForm):
    class Meta:
        model = HarvestLog
        fields = ['harvest_date', 'fish_type', 'quantity_kg', 'driver_name', 'number_of_full_boxes', 'notes', 'excel_file']
        widgets = {
            'harvest_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'fish_type': forms.TextInput(attrs={'class': 'form-control', 'readonly': 'readonly'}),
            'quantity_kg': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'driver_name': forms.TextInput(attrs={'class': 'form-control'}),
            'number_of_full_boxes': forms.NumberInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'excel_file': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        farm = kwargs.pop('farm', None)
        super().__init__(*args, **kwargs)
        if farm:
            self.initial['fish_type'] = farm.get_fish_type_display()
            self.fields['fish_type'].disabled = True


class ProcessingForm(forms.ModelForm):
    processing_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))
    site_override = forms.ModelChoiceField(
        label='Processing site (optional override)',
        queryset=ProcessingSite.objects.none(),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = Processing
        fields = ['site_override', 'processing_date', 'batch_number', 'product_type', 'packaging_type', 'storage_temperature', 'notes', 'excel_file', 'additional_file']
        widgets = {
            'batch_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional internal batch code'}),
            'product_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional summary label'}),
            'packaging_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Packaging style'}),
            'storage_temperature': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'excel_file': forms.FileInput(attrs={'class': 'form-control', 'accept': '.xlsx,.xls'}),
            'additional_file': forms.FileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        require_excel = kwargs.pop('require_excel', True)
        super().__init__(*args, **kwargs)
        self.fields['site_override'].queryset = ProcessingSite.objects.filter(is_active=True)
        self.fields['site_override'].help_text = 'If the site in the Excel file is wrong or missing, select the correct site here.'
        self.fields['excel_file'].required = require_excel and self.instance.pk is None
        self.parsed_processing_data = None

    def clean(self):
        cleaned_data = super().clean()
        excel_file = cleaned_data.get('excel_file') or getattr(self.instance, 'excel_file', None)
        if not excel_file:
            return cleaned_data
        try:
            self.parsed_processing_data = parse_processing_excel(excel_file)
        except Exception as exc:
            raise forms.ValidationError(f'Unable to read processing Excel file: {exc}') from exc
        metadata = self.parsed_processing_data['metadata']
        if not self.parsed_processing_data.get('category_rows'):
            raise forms.ValidationError('The uploaded Excel file does not contain the expected processing category table. Check the weight-range columns and upload the original processing sheet.')
        if not cleaned_data.get('processing_date') and not metadata.get('processing_date_value'):
            self.add_error('processing_date', 'Processing date is missing in the file. Please enter it manually.')
        if not cleaned_data.get('site_override') and not metadata.get('processing_site'):
            self.add_error('site_override', 'Processing site could not be read from the Excel file. Select it manually.')
        if self.parsed_processing_data['total_process_weight'] <= 0:
            raise forms.ValidationError('The uploaded file does not contain a valid processing summary.')
        return cleaned_data


class ProcessingExportForm(forms.ModelForm):
    class Meta:
        model = ProcessingExport
        fields = ['site', 'export_date', 'reference_code', 'destination', 'notes']
        widgets = {
            'site': forms.Select(attrs={'class': 'form-select'}),
            'export_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'reference_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. export-4 truck 37'}),
            'destination': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Destination or customer'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        farm = kwargs.pop('farm', None)
        super().__init__(*args, **kwargs)
        site_queryset = ProcessingSite.objects.filter(is_active=True)
        if farm:
            related_site_ids = farm.processing_records.exclude(site__isnull=True).values_list('site_id', flat=True).distinct()
            if related_site_ids:
                site_queryset = site_queryset.filter(id__in=related_site_ids)
        self.fields['site'].queryset = site_queryset
        self.fields['site'].empty_label = 'Select processing site'
        for spec in PROCESSING_CATEGORY_SPECS:
            weight_field = spec['weight_field']
            box_field = spec['box_field']
            self.fields[weight_field] = forms.DecimalField(
                label=f'{spec["label"]} weight (kg)',
                required=False,
                min_value=0,
                decimal_places=2,
                widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            )
            self.fields[box_field] = forms.IntegerField(
                label=f'{spec["label"]} boxes',
                required=False,
                min_value=0,
                widget=forms.NumberInput(attrs={'class': 'form-control'}),
            )
            self.initial.setdefault(weight_field, 0)
            self.initial.setdefault(box_field, 0)

    def clean(self):
        cleaned_data = super().clean()
        total_weight = 0
        total_boxes = 0
        for spec in PROCESSING_CATEGORY_SPECS:
            total_weight += cleaned_data.get(spec['weight_field']) or 0
            total_boxes += cleaned_data.get(spec['box_field']) or 0
        if total_weight <= 0 and total_boxes <= 0:
            raise forms.ValidationError('Enter at least one exported weight or box count.')
        return cleaned_data


class ContractExportUploadForm(forms.ModelForm):
    class Meta:
        model = ContractExportBatch
        fields = ['export_date', 'reference_code', 'destination', 'excel_file', 'notes']
        widgets = {
            'export_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'reference_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. IR-TF-13V'}),
            'destination': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Customer / shipment destination'}),
            'excel_file': forms.FileInput(attrs={'class': 'form-control', 'accept': '.xlsx,.xls'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        require_excel = kwargs.pop('require_excel', True)
        super().__init__(*args, **kwargs)
        self.fields['excel_file'].required = require_excel
        self.parsed_export_data = None

    def clean_excel_file(self):
        excel_file = self.cleaned_data.get('excel_file')
        if not excel_file:
            return excel_file
        try:
            self.parsed_export_data = parse_contract_export_excel(excel_file)
        except Exception as exc:
            raise forms.ValidationError(f'Unable to read contract export Excel file: {exc}') from exc
        return excel_file


class TransportationForm(forms.ModelForm):
    freight_cost = TomanMoneyField(label='Bill of shipment (T)', required=False, max_digits=12, decimal_places=2, widget=forms.TextInput(attrs={'class': 'form-control money-input'}))
    driver_cost = TomanMoneyField(label='Driver cost (T)', required=False, max_digits=12, decimal_places=2, widget=forms.TextInput(attrs={'class': 'form-control money-input'}))
    block_ice_unit_price = TomanMoneyField(label='Cube ice unit price (T)', required=False, max_digits=12, decimal_places=2, widget=forms.TextInput(attrs={'class': 'form-control money-input'}))
    powder_ice_unit_price = TomanMoneyField(label='Powder ice unit price (T)', required=False, max_digits=12, decimal_places=2, widget=forms.TextInput(attrs={'class': 'form-control money-input'}))
    labor_cost = TomanMoneyField(label='Workery cost (T)', required=False, max_digits=12, decimal_places=2, widget=forms.TextInput(attrs={'class': 'form-control money-input'}))

    class Meta:
        model = Transportation
        fields = [
            'transport_type', 'transport_date', 'destination', 'total_boxes', 'freight_cost', 'driver_cost',
            'ice_factory_name', 'block_ice_quantity', 'block_ice_unit_price', 'powder_ice_quantity',
            'powder_ice_unit_price', 'labor_cost', 'description',
        ]
        labels = {
            'freight_cost': 'Bill of shipment (T)',
            'driver_cost': 'Driver cost (T)',
            'labor_cost': 'Workery cost (T)',
            'block_ice_quantity': 'Cube ice quantity',
            'block_ice_unit_price': 'Cube ice unit price (T)',
            'powder_ice_unit_price': 'Powder ice unit price (T)',
        }
        widgets = {
            'transport_type': forms.Select(attrs={'class': 'form-select'}),
            'transport_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'destination': forms.TextInput(attrs={'class': 'form-control'}),
            'total_boxes': forms.NumberInput(attrs={'class': 'form-control'}),
            'freight_cost': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'driver_cost': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'ice_factory_name': forms.TextInput(attrs={'class': 'form-control'}),
            'block_ice_quantity': forms.NumberInput(attrs={'class': 'form-control'}),
            'block_ice_unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'powder_ice_quantity': forms.NumberInput(attrs={'class': 'form-control'}),
            'powder_ice_unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'labor_cost': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        transport_type = cleaned_data.get('transport_type')
        if transport_type == 'factory_transfer':
            if not cleaned_data.get('destination'):
                self.add_error('destination', 'Destination is required for inter-factory transport.')
            total_cost = (cleaned_data.get('freight_cost') or 0) + (cleaned_data.get('driver_cost') or 0)
        elif transport_type == 'ice_supply':
            if not cleaned_data.get('ice_factory_name'):
                self.add_error('ice_factory_name', 'Ice factory name is required for ice supply.')
            total_cost = (
                (cleaned_data.get('block_ice_quantity') or 0) * (cleaned_data.get('block_ice_unit_price') or 0) +
                (cleaned_data.get('powder_ice_quantity') or 0) * (cleaned_data.get('powder_ice_unit_price') or 0) +
                (cleaned_data.get('labor_cost') or 0)
            )
        else:
            total_cost = 0
        cleaned_data['calculated_total_cost'] = total_cost
        return cleaned_data
