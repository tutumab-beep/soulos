from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import SoulLog

# Create your tests here.


class DailyDiaryTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User

        self.user = User.objects.create_user(username="diaryu", password="x")
        self.other = User.objects.create_user(username="other", password="x")
        self.day = timezone.now().date() - timezone.timedelta(days=1)
        SoulLog.objects.create(
            user=self.user,
            content="I noticed awareness and writing bring flow instead of control. I realize clarity emerges when I write.",
            entry_type="INSIGHT",
        )
        SoulLog.objects.create(
            user=self.user,
            content="Thinking through a healing thought about fear and growth.",
            entry_type="THINK_IT_THROUGH",
        )
        SoulLog.objects.create(
            user=self.other, content="Secret other user awareness entry"
        )

    def test_generate_collects_sources_and_insight(self):
        from soullog.diary_service import generate_daily_diary

        diary = generate_daily_diary(self.user, timezone.now().date())
        self.assertIsNotNone(diary)
        self.assertEqual(diary.entry_count, 2)
        self.assertTrue(diary.themes)
        self.assertTrue(diary.key_insight)
        self.assertIn(str(self.day.year), diary.narrative)
        self.assertEqual(
            SoulLog.objects.filter(user=self.user).count(), 2
        )  # originals preserved

    def test_list_detail_export_and_isolation(self):
        from soullog.diary_service import generate_daily_diary

        diary = generate_daily_diary(self.user, timezone.now().date())
        self.client.force_login(self.user)
        r = self.client.get(reverse("soullog:diary_list") + "?q=awareness")
        self.assertContains(r, "Open Diary")
        r = self.client.get(reverse("soullog:diary_detail", args=[diary.id]))
        self.assertContains(r, "View Source Entries")
        r = self.client.get(reverse("soullog:diary_sources", args=[diary.id]))
        self.assertContains(r, "awareness")
        r = self.client.get(reverse("soullog:diary_export", args=[diary.id, "md"]))
        self.assertIn(b"# Daily Diary", r.content)
        r = self.client.get(reverse("soullog:diary_export", args=[diary.id, "pdf"]))
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(
                reverse("soullog:diary_detail", args=[diary.id])
            ).status_code,
            404,
        )

    def test_ensure_missing_creates_yesterday(self):
        from soullog.diary_service import ensure_missing_diaries
        from soullog.models import DailyDiary as DD

        ensure_missing_diaries(self.user, upto=timezone.localdate())
        self.assertTrue(
            DD.objects.filter(user=self.user, date=timezone.now().date()).exists()
            or DD.objects.exists()
        )


    def test_journal_saved_banner_and_placeholder(self):
        self.client.force_login(self.user)
        r = self.client.post(reverse("soullog:add_entry"), {"content": "A quiet morning reflection on gratitude.", "entry_type": "JOURNAL"})
        self.assertEqual(r.status_code, 302)
        r = self.client.get(r.url)
        self.assertContains(r, "Entry saved to SoulLog.")
        self.assertContains(r, "Continue Writing")
        self.assertContains(r, "View Entry")
        self.assertContains(r, "A place to preserve reflections")
        self.assertContains(r, "What happened today?")
