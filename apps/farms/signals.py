from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from .models import Farm, HarvestInspector
from apps.notifications.models import Notification
from apps.notifications.utils import send_ws_notification
from apps.accounts.models import User

@receiver(pre_save, sender=Farm)
def remember_previous_status(sender, instance, **kwargs):
    if not instance.pk:
        instance._previous_status = None
        return
    instance._previous_status = Farm.objects.filter(pk=instance.pk).values_list('status', flat=True).first()


@receiver(post_save, sender=Farm)
def farm_status_changed(sender, instance, created, **kwargs):
    if created:
        return
    if getattr(instance, '_previous_status', None) == instance.status:
        return
    status_map = {
        'pending': ('contract_manager', 'New farm needs contracts manager approval'),
        'contract_manager_approved': ('fishery_manager', f'Farm "{instance.name}" needs fishery manager approval'),
        'manager_approved': ('qc_manager', f'Farm "{instance.name}" needs inspector assignment'),
        'deputy_approved': ('qc_manager', f'Farm "{instance.name}" needs inspector assignment'),
        'awaiting_contract': ('contract_manager', f'Farm "{instance.name}" needs contract details'),
        'contract_uploaded': ('inspector', f'Contract was uploaded for "{instance.name}". Inspector confirmation is required.'),
        'contract_confirmed': ('inspector', f'Signed confirmation is uploaded for "{instance.name}". Sample dispatch is now available.'),
        'sample_sent': ('lab_controller', f'Lab sample received for "{instance.name}"'),
        'lab_approved': ('qc_manager', f'Lab approved for "{instance.name}" - assign harvest team'),
        'harvest_assigned': ('inspector', f'Harvest inspection assigned for "{instance.name}"'),
        'harvesting': ('processing_staff', f'First harvest log is available for "{instance.name}". Processing can start.'),
        'harvest_complete': ('processing_staff', f'Farm "{instance.name}" ready for processing'),
        'contract_finished': ('processing_staff', f'Contract finished for "{instance.name}". Processing remains open.'),
        'processing_complete': ('qc_manager', f'Processing completed for "{instance.name}". Final review is available.'),
    }
    if instance.status in status_map:
        role, msg = status_map[instance.status]
        if instance.status in ['contract_uploaded', 'contract_confirmed']:
            latest_inspection = instance.inspections.filter(result='approved').select_related('inspector').first()
            recipients = [latest_inspection.inspector] if latest_inspection and latest_inspection.inspector else []
        elif instance.status == 'harvest_assigned':
            recipients = [
                item.inspector for item in HarvestInspector.objects.filter(assignment__farm=instance).select_related('inspector')
                if item.inspector and item.inspector.is_active
            ]
        else:
            recipients = list(User.objects.filter(role=role, is_active=True))
        for user in recipients:
            notif = Notification.objects.create(
                user=user, farm=instance,
                title=f'Action Required: {instance.get_status_display()}',
                message=msg, notification_type='action_required'
            )
            send_ws_notification(user.id, {
                'id': notif.id,
                'title': notif.title,
                'message': notif.message,
                'type': notif.notification_type,
                'farm_id': instance.pk,
                'farm_name': instance.name,
            })
