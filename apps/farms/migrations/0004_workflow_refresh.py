from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def seed_transport_totals(apps, schema_editor):
    Transportation = apps.get_model('farms', 'Transportation')
    for transport in Transportation.objects.all():
        old_cost = getattr(transport, 'cost', None)
        if old_cost is not None:
            transport.transport_type = 'factory_transfer'
            transport.total_cost = old_cost
            transport.save(update_fields=['transport_type', 'total_cost'])


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('farms', '0003_farm_contract_document_farm_contract_notes_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='farm',
            name='contract_manager_approved_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='farm',
            name='contract_manager_approved_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='contract_mgr_approved', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='farm',
            name='contract_manager_notes',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='farm',
            name='weight_range',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='inspection',
            name='approximate_weight_range',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='inspection',
            name='estimated_final_tonnage',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True),
        ),
        migrations.AddField(
            model_name='inspection',
            name='fillet_color',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='inspection',
            name='water_temperature',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True),
        ),
        migrations.AddField(
            model_name='labresult',
            name='lab_type',
            field=models.CharField(choices=[('microbial', 'Microbial'), ('antibiotic_residue', 'Antibiotic Residue')], default='microbial', max_length=30),
            preserve_default=False,
        ),
        migrations.RemoveField(
            model_name='labresult',
            name='report_number',
        ),
        migrations.AddField(
            model_name='harvestlog',
            name='driver_name',
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name='harvestlog',
            name='number_of_full_boxes',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.RemoveField(
            model_name='harvestlog',
            name='pond_number',
        ),
        migrations.RemoveField(
            model_name='harvestlog',
            name='water_temperature',
        ),
        migrations.AddField(
            model_name='transportation',
            name='block_ice_quantity',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='transportation',
            name='block_ice_unit_price',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name='transportation',
            name='driver_cost',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name='transportation',
            name='freight_cost',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name='transportation',
            name='ice_factory_name',
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name='transportation',
            name='labor_cost',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name='transportation',
            name='powder_ice_quantity',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='transportation',
            name='powder_ice_unit_price',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name='transportation',
            name='total_boxes',
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='transportation',
            name='total_cost',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name='transportation',
            name='transport_type',
            field=models.CharField(choices=[('factory_transfer', 'Inter-factory Transfer'), ('ice_supply', 'Ice Supply')], default='factory_transfer', max_length=30),
        ),
        migrations.RunPython(seed_transport_totals, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='transportation',
            name='cargo_weight',
        ),
        migrations.RemoveField(
            model_name='transportation',
            name='cost',
        ),
        migrations.RemoveField(
            model_name='transportation',
            name='currency',
        ),
        migrations.RemoveField(
            model_name='transportation',
            name='driver_name',
        ),
        migrations.RemoveField(
            model_name='transportation',
            name='driver_phone',
        ),
        migrations.RemoveField(
            model_name='transportation',
            name='origin',
        ),
        migrations.RemoveField(
            model_name='transportation',
            name='truck_plate_number',
        ),
        migrations.AlterField(
            model_name='farm',
            name='status',
            field=models.CharField(choices=[('pending', 'Pending Contract Approval'), ('contract_manager_approved', 'Contracts Manager Approved'), ('manager_approved', 'Manager Approved'), ('inspector_assigned', 'Inspector Assigned'), ('awaiting_contract', 'Awaiting Contract Details'), ('contract_uploaded', 'Contract Uploaded'), ('contract_confirmed', 'Inspector Confirmation Uploaded'), ('inspection_failed', 'Inspection Failed'), ('sample_sent', 'Sample Sent to Lab'), ('lab_rejected', 'Lab Rejected'), ('lab_approved', 'Lab Approved'), ('harvest_assigned', 'Harvest Inspector Assigned'), ('harvesting', 'Harvesting in Progress'), ('harvest_complete', 'Harvest Complete'), ('processing', 'Processing'), ('processing_complete', 'Processing Complete'), ('completed', 'Completed'), ('rejected', 'Rejected'), ('deputy_approved', 'Legacy Deputy Approved')], db_index=True, default='pending', max_length=30),
        ),
    ]
