"""Daily Diary generation for SoulLog.

Collects a user's entries for one day from SoulLog (including
Think It Through), Thought Capture (DailyTask), Daily Alignment
(DailyPlan/DailyReflection) and Core Healing Path (HealingLog),
then derives themes, a summary, a key insight and a narrative.
Original entries are never modified or deleted.
"""

import re
from collections import Counter
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .models import DailyDiary, SoulLog

THEME_KEYWORDS = {
    "Awareness": ["awareness", "notice", "observe", "attention", "mindful", "present"],
    "Writing": ["write", "writing", "journal", "words", "writing"],
    "Flow": ["flow", "control", "ease", "effortless", "surrender"],
    "Growth": ["growth", "learn", "learning", "improve", "progress", "development"],
    "Healing": ["healing", "heal", "tension", "belief", "emotion", "feelings", "pain"],
    "Fear": ["fear", "afraid", "anxiety", "worry", "uncertainty", "doubt"],
    "Relationships": [
        "relationship",
        "family",
        "friend",
        "partner",
        "mother",
        "father",
    ],
    "Direction": ["direction", "purpose", "path", "future", "decision", "choice"],
    "Programming": ["code", "programming", "bug", "software", "django", "python"],
    "Learning": ["learn", "study", "reading", "book", "understand", "insight"],
    "Trust": ["trust", "confidence", "clarity", "clear"],
    "Resistance": [
        "resistance",
        "resist",
        "avoid",
        "over-analy",
        "overthinking",
        "procrastinat",
    ],
}
INSIGHT_CUES = (
    "realiz",
    "i noticed",
    "i see",
    "understand",
    "learned",
    "insight",
    "truth",
    "clear",
)
STOPWORDS = set(
    "the and was were are been being have has had that this with from your you i me my we it is a an to of in on for at by as or but not they he she them his her their our when then than so if".split()
)


def _snap(source, obj_id, label, text, when):
    text = (text or "").strip()
    if text:
        return {
            "source": source,
            "source_id": obj_id,
            "label": label,
            "text": text,
            "created_at": when.isoformat() if when else "",
        }


def collect_source_entries(user, date):
    """Snapshot all source entries for `user` on `date`, oldest first."""
    start = timezone.make_aware(
        timezone.datetime.combine(date, timezone.datetime.min.time())
    )
    end = start + timedelta(days=1)
    out = []
    for e in SoulLog.objects.filter(
        user=user, created_at__gte=start, created_at__lt=end
    ).order_by("created_at"):
        label = (
            "Think It Through"
            if e.entry_type == "THINK_IT_THROUGH"
            else e.get_entry_type_display()
        )
        if e.tags:
            label += f" · {e.tags}"
        snap = _snap("soullog", e.id, label, e.content, e.created_at)
        if snap:
            snap.update({"past": e.past_influence, "present": e.present_focus, "future": e.future_direction})
        out.append(snap)
    try:
        from Core_healing_path.models import HealingLog

        for log in HealingLog.objects.filter(
            user=user, created_at__gte=start, created_at__lt=end
        ).order_by("created_at"):
            text = "\n".join(
                filter(
                    None,
                    [
                        log.entry,
                        log.clarity_statement,
                        log.understanding,
                        log.perspective_shift,
                    ],
                )
            )
            out.append(
                _snap(
                    "core_healing_path",
                    log.id,
                    log.get_stage_display(),
                    text,
                    log.created_at,
                )
            )
    except Exception:
        pass
    try:
        from daily_alignment.models import DailyPlan, DailyReflection, DailyTask

        for t in DailyTask.objects.filter(
            daily_plan__user=user, created_at__gte=start, created_at__lt=end
        ).order_by("created_at"):
            out.append(
                _snap(
                    "thought_capture",
                    t.id,
                    f"Thought Capture · {t.get_thought_type_display()}",
                    t.title,
                    t.created_at,
                )
            )
        plan = DailyPlan.objects.filter(user=user, date=date).first()
        if plan and (plan.intention or plan.mantra):
            out.append(
                _snap(
                    "daily_alignment",
                    plan.id,
                    "Daily Alignment Plan",
                    "\n".join(filter(None, [plan.intention, plan.mantra])),
                    plan.created_at,
                )
            )
        refl = DailyReflection.objects.filter(user=user, date=date).first()
        if refl:
            text = "\n".join(
                x
                for x in [
                    f"Wins: {refl.wins}" if refl.wins else "",
                    f"Lessons: {refl.lessons}" if refl.lessons else "",
                    f"Gratitude: {refl.gratitude}" if refl.gratitude else "",
                ]
                if x
            )
            out.append(
                _snap("daily_alignment", refl.id, "Daily Reflection", text, None)
            )
    except Exception:
        pass
    return [s for s in out if s]


def detect_themes(texts):
    joined = " ".join(texts).lower()
    counts = Counter()
    for theme, words in THEME_KEYWORDS.items():
        counts[theme] = sum(joined.count(w) for w in words)
    # Frequent content words as fallback themes
    words = [w for w in re.findall(r"[a-z]{5,}", joined) if w not in STOPWORDS]
    for w, c in Counter(words).most_common(3):
        counts.setdefault(w.capitalize(), 0)
        counts[w.capitalize()] += c // 2
    return [t for t, c in counts.most_common(5) if c > 0]


def _sentences(texts):
    for t in texts:
        for s in re.split(r"(?<=[.!?])\s+", t.replace("\n", " ")):
            s = s.strip()
            if len(s) >= 40:
                yield s


def pick_key_insight(entries):
    """Prefer a SoulLog INSIGHT entry, else a sentence with an insight cue."""
    for e in entries:
        if e["source"] == "soullog" and "Insight" in e["label"]:
            return e["text"].strip().split("\n")[0][:300]
    cues = [
        s
        for s in _sentences([e["text"] for e in entries])
        if any(c in s.lower() for c in INSIGHT_CUES)
    ]
    if cues:
        return max(cues, key=len)[:300]
    longest = max(entries, key=lambda e: len(e["text"]), default=None)
    return longest["text"].strip()[:200] if longest else ""


def _human_list(items):
    if not items:
        return ""
    if len(items) == 1:
        return items[0].lower()
    return ", ".join(i.lower() for i in items[:-1]) + f" and {items[-1].lower()}"


def build_summary(date, entries, themes):
    if not entries:
        return "No entries were captured on this day."
    sources = Counter(e["label"].split(" · ")[0] for e in entries)
    parts = [
        f"On {date.strftime('%d %B %Y')}, {len(entries)} entr{'y was' if len(entries) == 1 else 'ies were'} captured"
        + (
            f" across {', '.join(f'{n} {s}' for s, n in sources.most_common())}"
            if sources
            else ""
        )
        + "."
    ]
    if themes:
        parts.append(f"The day focused primarily on {_human_list(themes[:3])}.")
    parts.append(
        "Several entries returned to recurring patterns that are worth revisiting."
    )
    return " ".join(parts)


def build_narrative(date, entries, themes, key_insight):
    if not entries:
        return f"{date.strftime('%d %B %Y')}\n\nNo awareness activity was recorded on this day."
    paras = [date.strftime("%d %B %Y")]
    intro = (
        f"Today was heavily centered around {_human_list(themes[:3])}"
        if themes
        else "Today unfolded through a series of small observations"
    )
    paras.append(f"{intro}, with {len(entries)} entries captured throughout the day.")
    # Representative excerpts (first substantial sentence per source group)
    excerpts = []
    seen = set()
    for e in entries:
        if e["source"] in seen:
            continue
        seen.add(e["source"])
        for s in _sentences([e["text"]]):
            excerpts.append(s)
            break
    if excerpts:
        paras.append("Moments that stood out include: " + " ".join(excerpts[:3]))
    if key_insight:
        paras.append(f'A key realization emerged: "{key_insight}"')
    paras.append(
        "The day ended by preserving these observations as part of a continuing record — patterns noticed in real time remain available to revisit long after the moment has passed."
    )
    return "\n\n".join(paras)


def generate_daily_diary(user, date, regenerate=False):
    """Create (or optionally regenerate) the DailyDiary for user+date. Returns None if no entries."""
    entries = collect_source_entries(user, date)
    if not entries:
        return None
    texts = [e["text"] for e in entries]
    themes = detect_themes(texts)
    insight = pick_key_insight(entries)
    diary, created = DailyDiary.objects.get_or_create(user=user, date=date)
    if created or regenerate:
        diary.entry_count = len(entries)
        diary.source_entries = entries
        diary.themes = themes
        diary.key_insight = insight
        diary.summary = build_summary(date, entries, themes)
        diary.narrative = build_narrative(date, entries, themes, insight)
        diary.save()
    return diary


def ensure_missing_diaries(user, upto=None):
    """Option B trigger: on first launch after midnight, create diaries for
    past days that have entries but no diary yet. Returns count created."""
    upto = upto or (timezone.localdate() - timedelta(days=1))
    dates = set()
    q = Q(user=user, created_at__date__lte=upto)
    dates.update(SoulLog.objects.filter(q).values_list("created_at__date", flat=True))
    try:
        from Core_healing_path.models import HealingLog

        dates.update(
            HealingLog.objects.filter(
                user=user, created_at__date__lte=upto
            ).values_list("created_at__date", flat=True)
        )
    except Exception:
        pass
    try:
        from daily_alignment.models import DailyTask

        dates.update(
            DailyTask.objects.filter(
                daily_plan__user=user, created_at__date__lte=upto
            ).values_list("created_at__date", flat=True)
        )
    except Exception:
        pass
    existing = set(DailyDiary.objects.filter(user=user).values_list("date", flat=True))
    created = 0
    for d in sorted(dates - existing):
        if d and generate_daily_diary(user, d):
            created += 1
    return created


def diary_to_export_text(diary, fmt="txt"):
    if fmt == "md":
        themes = "\n".join(f"- {t}" for t in diary.themes)
        return (
            f"# Daily Diary — {diary.date.strftime('%d %B %Y')}\n\n"
            f"**Entries:** {diary.entry_count}\n\n## Themes\n{themes}\n\n"
            f"## Summary\n{diary.summary}\n\n## Key Insight\n> {diary.key_insight}\n\n"
            f"## Narrative\n{diary.narrative}\n\n## Source Entries ({len(diary.source_entries)})\n"
            + "\n".join(
                f"- **{s['label']}**: {s['text']}" for s in diary.source_entries
            )
        )
    src = "\n\n".join(f"[{s['label']}] {s['text']}" for s in diary.source_entries)
    return (
        f"DAILY DIARY — {diary.date.strftime('%d %B %Y')}\nEntries: {diary.entry_count}\n"
        f"Themes: {', '.join(diary.themes)}\n\nSUMMARY\n{diary.summary}\n\n"
        f"KEY INSIGHT\n{diary.key_insight}\n\nNARRATIVE\n{diary.narrative}\n\nSOURCE ENTRIES\n{src}\n"
    )


def diary_ppf(diary):
    """Past/Present/Future connection lines for the bottom of a diary.

    Prefers explicit Past/Present/Future answers snapshotted from SoulLog
    entries; falls back to themes/insight so every diary reads as
    What influenced today -> What emerged -> What this may lead to.
    """
    past = next((s.get("past") for s in diary.source_entries if s.get("past")), "")
    present = next((s.get("present") for s in diary.source_entries if s.get("present")), "")
    future = next((s.get("future") for s in diary.source_entries if s.get("future")), "")
    themes = ", ".join(diary.themes or [])
    return {
        "influenced": past or (f"This day echoes themes from your recent entries: {themes}." if themes else ""),
        "emerged": present or diary.key_insight or diary.summary,
        "lead_to": future or (f"Keep following: {themes}." if themes else ""),
    }
