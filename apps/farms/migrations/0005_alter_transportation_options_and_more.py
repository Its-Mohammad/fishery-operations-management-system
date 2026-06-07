from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('farms', '0004_workflow_refresh'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='transportation',
            options={'ordering': ['-transport_date', '-created_at']},
        ),
        migrations.AlterField(
            model_name='labresult',
            name='lab_type',
            field=models.CharField(choices=[('microbial', 'Microbial'), ('antibiotic_residue', 'Antibiotic Residue')], db_index=True, max_length=30),
        ),
    ]
