from django.utils import timezone
from django.db import transaction
from .models import Farm, Inspection, HarvestInspectorAssignment, HarvestInspector, ActivityLog
import logging

logger = logging.getLogger('apps')

class FarmService:
    @staticmethod
    def create_farm(user, form_data):
        with transaction.atomic():
            farm = Farm(**form_data)
            farm.created_by = user
            farm.status = 'pending'
            farm.save()
            ActivityLog.objects.create(farm=farm, user=user, action='Farm Registered', details=f'Farm "{farm.name}" registered.')
            return farm

    @staticmethod
    def approve_farm(farm, user, notes, approval_type):
        with transaction.atomic():
            old_status = farm.status
            if approval_type == 'contract_manager':
                farm.status = 'contract_manager_approved'
                farm.contract_manager_approved_by = user
                farm.contract_manager_approved_at = timezone.now()
                farm.contract_manager_notes = notes
            elif approval_type == 'manager':
                farm.status = 'manager_approved'
                farm.manager_approved_by = user
                farm.manager_approved_at = timezone.now()
                farm.manager_notes = notes
            elif approval_type == 'deputy':
                farm.status = 'deputy_approved'
                farm.deputy_approved_by = user
                farm.deputy_approved_at = timezone.now()
                farm.deputy_notes = notes
            farm.save()
            ActivityLog.objects.create(farm=farm, user=user, action=f'{approval_type.title()} Approved', details=notes, field_name='status', old_value=old_status, new_value=farm.status)

    @staticmethod
    def reject_farm(farm, user, reason):
        with transaction.atomic():
            old_status = farm.status
            farm.status = 'rejected'
            farm.rejected_by = user
            farm.rejected_at = timezone.now()
            farm.rejection_reason = reason
            farm.save()
            ActivityLog.objects.create(farm=farm, user=user, action='Farm Rejected', details=reason, field_name='status', old_value=old_status, new_value=farm.status)

    @staticmethod
    def assign_inspector(farm, user, inspector, notes=''):
        with transaction.atomic():
            old_status = farm.status
            inspection = Inspection.objects.create(farm=farm, assigned_by=user, inspector=inspector, notes=notes)
            farm.status = 'inspector_assigned'
            farm.save()
            ActivityLog.objects.create(farm=farm, user=user, action='Inspector Assigned', details=f'Inspector: {inspector.display_name}', field_name='status', old_value=old_status, new_value=farm.status)
            return inspection

    @staticmethod
    def assign_harvest_inspectors(farm, user, inspectors, notes=''):
        with transaction.atomic():
            old_status = farm.status
            a = HarvestInspectorAssignment.objects.create(farm=farm, assigned_by=user, notes=notes)
            for i in inspectors:
                HarvestInspector.objects.create(assignment=a, inspector=i)
            if farm.status == 'lab_approved':
                farm.status = 'harvest_assigned'
                farm.save(update_fields=['status'])
            names = ', '.join([i.display_name for i in inspectors])
            action = 'Harvest Inspectors Assigned' if old_status == 'lab_approved' else 'Harvest Inspector Added'
            ActivityLog.objects.create(farm=farm, user=user, action=action, details=f'Assigned: {names}', field_name='status', old_value=old_status, new_value=farm.status)
            return a
