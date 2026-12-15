"""Option A trigger: run at 23:59 daily (cron/Task Scheduler):
python manage.py generate_daily_diaries [--date YYYY-MM-DD] [--regenerate]
Generates yesterday's diary for every user with entries."""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta, date as ddate
from soullog.diary_service import generate_daily_diary, ensure_missing_diaries

class Command(BaseCommand):
    help = "Generate Daily Diary records for yesterday (or --date) for all users."
    def add_arguments(self, p):
        p.add_argument("--date", default="")
        p.add_argument("--regenerate", action="store_true")
    def handle(self, *a, **kw):
        try:
            y,m,dd = map(int, kw["date"].split("-")); target = ddate(y,m,dd)
        except Exception:
            target = timezone.localdate() - timedelta(days=1)
        made = 0
        for u in get_user_model().objects.all():
            if generate_daily_diary(u, target, regenerate=kw["regenerate"]): made += 1
            made += ensure_missing_diaries(u)
        self.stdout.write(self.style.SUCCESS(f"Daily diaries ready for {target}: {made}"))
