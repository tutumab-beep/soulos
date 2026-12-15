from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from .models import HealingLog

# Create your tests here.


class SimplifiedJourneyTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="heal", password="x")
        self.client.force_login(self.user)

    def test_stage_page_has_only_core_and_optional(self):
        r = self.client.get(reverse("core_healing_path:tension_observer"))
        self.assertContains(r, "What feels difficult right now?")
        self.assertContains(r, "What happens when you simply notice it?")
        self.assertContains(r, "Save &amp; Continue")
        for opt in ["Mind", "Body", "Relationships", "Family", "Work", "Career", "Money", "Health", "Future", "Decision", "Habit", "Identity", "Other"]:
            self.assertContains(r, opt)
        # old multi-field clutter is gone from the simplified page
        self.assertNotContains(r, "Where do you feel it?")
        self.assertContains(r, "How intense does this feel right now?")
        r2 = self.client.get(reverse("core_healing_path:awareness_lens"))
        for opt in ["Thought", "Emotion", "Sensation", "Memory", "Urge", "Belief", "Other"]:
            self.assertContains(r2, opt)
        self.assertContains(r2, "How noticeable is this right now?")

    def test_full_flow_to_summary_and_save_to_soullog(self):
        stages = [
            ("tension_observer", "Work feels overwhelming"),
            ("awareness_lens", "My shoulders are tense"),
            ("belief_anchor", "I must handle everything alone"),
            ("thought_analyzer", "I will fail at this"),
            ("alignment_practice", "Ask for help with one task"),
            ("clarity_flow", "Asking is a strength"),
        ]
        for name, answer in stages:
            r = self.client.post(reverse(f"core_healing_path:{name}"),
                                 {"core_answer": answer, "optional_answer": "a note", "quick_option": "Work", "type_value": "Emotion" if name=="awareness_lens" else ("Limiting" if name=="thought_analyzer" else ""), "intensity": "7"})
            self.assertEqual(r.status_code, 302, name)
        r = self.client.post(reverse("core_healing_path:insight_check"),
                             {"core_answer": "Slow down and ask", "optional_answer": "Rest", "intensity": "9"})
        self.assertRedirects(r, reverse("core_healing_path:session_summary"), fetch_redirect_response=False)
        r = self.client.get(reverse("core_healing_path:session_summary"))
        self.assertContains(r, "Work feels overwhelming")
        self.assertContains(r, "I must handle everything alone")
        self.assertContains(r, "Ask for help with one task")
        self.assertContains(r, "Slow down and ask")
        self.assertContains(r, "Save to SoulLog")
        self.client.post(reverse("core_healing_path:save_to_soullog"))
        from soullog.models import SoulLog
        entry = SoulLog.objects.get(user=self.user, source_module="core_healing_path")
        self.assertIn("Core Healing Reflection", entry.content)
        self.assertIn("Tension:", entry.content)
        self.assertIn("Action:", entry.content)
        self.assertIn("Date:", entry.content)
        self.assertIn("Category: Work", entry.content)
        self.assertIn("Awareness Type: emotion", entry.content)
        self.assertEqual(HealingLog.objects.get(user=self.user, stage="tension_observer").intensity, 7)
        self.assertEqual(HealingLog.objects.get(user=self.user, stage="thought_analyzer").thought_value, "Limiting")
        from .models import InsightCheck
        self.assertEqual(InsightCheck.objects.get(user=self.user).meaningfulness, 9)

    def test_core_answer_required(self):
        r = self.client.post(reverse("core_healing_path:awareness_lens"), {"core_answer": ""})
        self.assertEqual(HealingLog.objects.filter(user=self.user, stage="awareness_lens").count(), 0)
        self.assertEqual(r.status_code, 302)
