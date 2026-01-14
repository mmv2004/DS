from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('studio_api', '0002_seed_data'),
    ]

    operations = [
        migrations.AddField(
            model_name='job',
            name='is_paid',
            field=models.BooleanField(default=False),
        ),
    ]
