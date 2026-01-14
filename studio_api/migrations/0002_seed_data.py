from django.db import migrations
from django.contrib.auth.hashers import make_password

def create_initial_data(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    UserProfile = apps.get_model('studio_api', 'UserProfile')
    Service = apps.get_model('studio_api', 'Service')
    Car = apps.get_model('studio_api', 'Car')
    Job = apps.get_model('studio_api', 'Job')

    # Create Admin
    admin_user = User.objects.create(
        username='admin',
        password=make_password('admin123'),
        is_staff=True,
        is_superuser=True
    )
    UserProfile.objects.create(
        user=admin_user,
        role='admin',
        full_name='Главный Администратор',
        commission_rate=0
    )

    # Create Master
    master_user = User.objects.create(
        username='master',
        password=make_password('master123')
    )
    UserProfile.objects.create(
        user=master_user,
        role='master',
        full_name='Иван Мастер',
        commission_rate=35
    )

    # Create Services
    s1 = Service.objects.create(name="Мойка Люкс", base_price=1500)
    s2 = Service.objects.create(name="Химчистка салона", base_price=5000)
    s3 = Service.objects.create(name="Полировка", base_price=10000)

    # Create Car
    car = Car.objects.create(plate_number="A777AA77", model="BMW M5")

    # Create Job
    import datetime
    Job.objects.create(
        car=car,
        service=s2,
        master=master_user,
        status='completed',
        scheduled_date=datetime.datetime.now() - datetime.timedelta(days=1),
        completion_date=datetime.datetime.now() - datetime.timedelta(days=1),
        actual_price=5000,
        comments="Грязный салон"
    )

class Migration(migrations.Migration):
    dependencies = [
        ('studio_api', '0001_initial'),
    ]
    operations = [
        migrations.RunPython(create_initial_data),
    ]
