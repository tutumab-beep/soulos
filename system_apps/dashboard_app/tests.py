from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone


class LifeTimelineTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="life", password="x")
        self.client.force_login(self.user)

    def test_desired_future_and_alignment_score(self):
        r = self.client.post(
            reverse("daily_alignment:save_desired_future"),
            {
                "direction": "Confident Builder",
                "why_it_matters": "Freedom",
                "future_statement": "I want to become a confident builder.",
            },
        )
        self.assertEqual(r.status_code, 302)
        from system_apps.dashboard_app.life import alignment_gap, get_desired_future

        df = get_desired_future(self.user)
        self.assertEqual(df["direction"], "Confident Builder")
        self.assertIn("Confident Builder", alignment_gap(self.user)["lines"][0])

    def test_timeline_and_dashboard_past_present_future(self):
        from soullog.models import SoulLog, DailyDiary

        SoulLog.objects.create(
            user=self.user,
            content="A major insight about patience.",
            entry_type="INSIGHT",
            past_influence="Childhood pressure",
            present_focus="Learning to pause",
            future_direction="Calm builder",
        )
        r = self.client.get(reverse("dashboard_app:life_timeline"))
        self.assertContains(r, "Past — What shaped me?")
        self.assertContains(r, "Present — What needs attention?")
        self.assertContains(r, "Future — What am I moving toward?")
        self.assertContains(r, "A major insight about patience.")
        r = self.client.get(reverse("dashboard_app:home"))
        self.assertContains(r, "What shaped me?")
        self.assertContains(r, "What am I moving toward?")
        self.assertContains(r, "Life Timeline")

    def test_soullog_ppf_saved_and_diary_ppf(self):
        r = self.client.post(
            reverse("soullog:add_entry"),
            {
                "content": "Today I noticed awareness.",
                "entry_type": "JOURNAL",
                "past_influence": "Yesterday's stress",
                "present_focus": "Breathing",
                "future_direction": "Steady mornings",
            },
        )
        self.assertEqual(r.status_code, 302)
        from soullog.models import SoulLog

        e = SoulLog.objects.get(user=self.user)
        self.assertEqual(e.future_direction, "Steady mornings")
        from soullog.diary_service import diary_ppf, generate_daily_diary

        diary = generate_daily_diary(self.user, timezone.localdate())
        ppf = diary_ppf(diary)
        self.assertEqual(ppf["influenced"], "Yesterday's stress")
        self.assertEqual(ppf["lead_to"], "Steady mornings")

    def test_current_reality_past_influence_and_healing_summary_ppf(self):
        from Core_healing_path.models import HealingLog

        HealingLog.objects.create(
            user=self.user, stage="tension_observer", entry="Work tension"
        )
        r = self.client.get(reverse("current_reality:index"))
        self.assertContains(r, "Past Influence")
        self.assertContains(r, "Work tension")
        r = self.client.get(reverse("core_healing_path:session_summary"))
        self.assertContains(r, "Past Influence:")
        self.assertContains(r, "Future Action:")
