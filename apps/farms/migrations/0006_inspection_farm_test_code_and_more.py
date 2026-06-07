from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('farms', '0005_alter_transportation_options_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='inspection',
            name='farm_test_code',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='inspection',
            name='sample_count',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='inspection',
            name='sent_laboratories',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='inspection',
            name='technical_manager_phone',
            field=models.CharField(blank=True, max_length=20),
        ),
    ]
