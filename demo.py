"""Loopback-only showcase on an isolated, temporary database."""

import csv
import os
import secrets
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
import django
from django.conf import settings

BASE = Path(__file__).parent
tmp = tempfile.TemporaryDirectory()
settings.configure(
    SECRET_KEY=secrets.token_urlsafe(),
    ROOT_URLCONF=__name__,
    ALLOWED_HOSTS=["127.0.0.1", "localhost"],
    INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes", "studio_api"],
    DATABASES={
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(Path(tmp.name) / "sample.db"),
        }
    },
    MIGRATION_MODULES={"studio_api": None},
    DEFAULT_AUTO_FIELD="django.db.models.AutoField",
    MIDDLEWARE=["django.middleware.csrf.CsrfViewMiddleware"],
    TEMPLATES=[
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [BASE / "showcase"],
        }
    ],
    TIME_ZONE="Asia/Yekaterinburg",
    USE_TZ=True,
)
django.setup()
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_POST
from studio_api.models import Car, Service, Job, UserProfile

NEXT = {
    "scheduled": ("in_progress", "Начать"),
    "in_progress": ("completed", "Завершить"),
}


def seed():
    masters = []
    for i, name in enumerate(["Артём М.", "Ирина К.", "Максим Л."]):
        master = User.objects.create_user(username=f"demo{i}")
        UserProfile.objects.create(user=master, full_name=name)
        masters.append(master)
    services = [
        Service.objects.create(name=label, base_price=price)
        for label, price in [
            ("Химчистка салона", 8900),
            ("Полировка кузова", 14500),
            ("Защитное покрытие", 18900),
            ("Комплексная мойка", 2500),
        ]
    ]
    now = timezone.localtime().replace(hour=8, minute=0, second=0, microsecond=0)
    for i, model in enumerate(
        [
            "Mazda CX-5",
            "Audi A6",
            "BMW X3",
            "Kia K5",
            "Volvo XC60",
            "Toyota Camry",
            "Skoda Octavia",
            "Audi Q5",
            "Lexus RX",
        ]
    ):
        car = Car.objects.create(model=model, plate_number=f"DEMO-{i+1:02}")
        service = services[[3, 0, 3, 1, 2, 0, 1, 3, 2][i]]
        status = "completed" if i < 3 else "in_progress" if i < 6 else "scheduled"
        slot = now + timedelta(minutes=i * 60)
        Job.objects.create(
            car=car,
            master=masters[i % 3],
            service=service,
            actual_price=service.base_price,
            status=status,
            scheduled_date=slot,
            completion_date=slot if i < 3 else None,
        )


def rows():
    return Job.objects.select_related("car", "service", "master__profile").order_by(
        "scheduled_date"
    )


def board(request):
    jobs = list(rows())
    groups = []
    for key, label in Job.STATUS_CHOICES[:3]:
        subset = [j for j in jobs if j.status == key]
        groups.append(
            dict(
                key=key,
                label=label,
                jobs=subset,
                amount=sum(j.actual_price for j in subset),
                action=NEXT.get(key, ("", ""))[1],
            )
        )
    return render(
        request,
        "board.html",
        {
            "groups": groups,
            "jobs": jobs,
            "total": sum(j.actual_price for j in jobs),
            "done": groups[-1]["amount"],
        },
    )


@require_POST
def advance(request, pk):
    status = request.POST.get("status")
    if status not in NEXT:
        return HttpResponseBadRequest("Неверный этап")
    new = NEXT[status][0]
    with transaction.atomic():
        count = Job.objects.filter(pk=pk, status=status).update(
            status=new, completion_date=timezone.now() if new == "completed" else None
        )
    if not count:
        return HttpResponse("Карточка уже изменилась. Обновите доску.", status=409)
    return redirect("/")


def export(request):
    response = HttpResponse(
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=jobs.csv"},
    )
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["Автомобиль", "Услуга", "Мастер", "Статус", "Сумма"])
    for j in rows():
        writer.writerow(
            [
                j.car.model,
                j.service.name,
                j.master.profile.full_name,
                j.get_status_display(),
                j.actual_price,
            ]
        )
    return response


urlpatterns = [
    path("", board),
    path("advance/<int:pk>/", advance),
    path("jobs.csv", export),
]
if __name__ == "__main__":
    call_command("migrate", run_syncdb=True, verbosity=0)
    seed()
    if "--test" in sys.argv:
        from django.test import Client

        c = Client(HTTP_HOST="localhost")
        assert c.get("/").status_code == 200
        assert c.get("/jobs.csv").content.count(b"\n") == 10
        job = Job.objects.filter(status="scheduled").first()
        url = f"/advance/{job.pk}/"
        assert c.get(url).status_code == 405
        assert c.post(url, {"status": "scheduled"}).status_code == 302
        assert c.post(url, {"status": "scheduled"}).status_code == 409
        assert c.post(url, {"status": "in_progress"}).status_code == 302
        job.refresh_from_db()
        assert job.status == "completed" and job.completion_date
        print("Demo checks passed")
    else:
        call_command("runserver", "127.0.0.1:8010", use_reloader=False)
