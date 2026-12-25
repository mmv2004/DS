"""Isolated regression tests. No production settings, migrations or external services."""

from unittest.mock import patch
import django
from django.conf import settings

APPS = ["studio_api"]
settings.configure(
    INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes", *APPS],
    DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
    MIGRATION_MODULES={name: None for name in APPS},
    SECRET_KEY="isolated-tests-only",
    USE_TZ=True,
    TIME_ZONE="UTC",
    DEFAULT_AUTO_FIELD="django.db.models.AutoField",
)
django.setup()
from django.test import TestCase, RequestFactory
from django.test.runner import DiscoverRunner
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

from studio_api import views
from studio_api.models import Job, Car, UserProfile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from datetime import datetime, UTC


class Earnings(TestCase):
    def setUp(self):
        self.req = RequestFactory().get("/", {"period": "week"})
        self.req.user = User.objects.create(username="manager")
        UserProfile.objects.create(user=self.req.user, role="admin")
        self.car = Car.objects.create(plate_number="DEMO")
        self.now = datetime(2026, 12, 23, 16, tzinfo=UTC)

    def master(self, i):
        user = User.objects.create(username=f"m{i}")
        UserProfile.objects.create(user=user, commission_rate=25)
        return user

    def report(self):
        with patch.object(views, "render", side_effect=lambda r, t, c: c), patch.object(
            timezone, "now", return_value=self.now
        ):
            return views.earnings_view(self.req)

    def test_scaling(self):
        self.req.user.profile
        counts = []
        for i in range(10):
            self.master(i)
            if i in (0, 9):
                with CaptureQueriesContext(connection) as queries:
                    rows = self.report()["master_stats"]
                self.assertEqual(len(rows), i + 1)
                self.assertEqual(rows[0]["revenue"], 0)
                counts.append(len(queries))
        print("SQL (1 and 10 masters):", counts)
        self.assertEqual(counts, [1, 1])

    def test_week(self):
        m = self.master(1)
        monday = self.now.replace(day=21, hour=0)
        for minutes, status, paid in [
            (0, "completed", False),
            (-1, "completed", False),
            (1, "cancelled", False),
            (2, "completed", True),
        ]:
            Job.objects.create(
                master=m,
                car=self.car,
                actual_price=400,
                status=status,
                is_paid=paid,
                scheduled_date=monday + timedelta(minutes=minutes),
            )
        row = self.report()["master_stats"][0]
        self.assertEqual((row["count"], row["revenue"], row["earnings"]), (1, 400, 100))

    def test_missing_completion(self):
        self.req.user = self.master(2)
        Job.objects.create(
            master=self.req.user,
            car=self.car,
            actual_price=700,
            status="completed",
            scheduled_date=self.now,
        )
        self.assertEqual(self.report()["chart_data"][0]["label"], "23.12")


if __name__ == "__main__":
    print("Django", django.get_version())
    raise SystemExit(bool(DiscoverRunner(verbosity=1).run_tests(["__main__"])))
