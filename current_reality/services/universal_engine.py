"""SoulOS Universal Awareness Engine.

Six universal human dimensions + universal domain/state trigger tagging.
Every module contributes signals with source provenance; this engine produces:
- Dashboard preview items (capped at 3 sentences with triggers & why)
- Full Reality triggered sentences (all sentences matching >= 1 trigger,
  each with hover source metadata, dimension tags, and click-through entry_url)
- Backward-compatible dimension keys (ATTENTION, MEANING, FRICTION,
  DIRECTION, PATTERNS, CHANGE) with sentence-level anti-duplicate routing,
  per-trigger source maps, and per-dimension buckets for collapsed details.

No AI, no APIs, no ML. Deterministic keyword/phrase matching only.
"""

from datetime import timedelta
import re

from django.urls import NoReverseMatch, reverse
from django.utils import timezone


SCOPES = [
    ("today", "Today"),
    ("7d", "Last 7 Days"),
    ("14d", "Last 14 Days"),
    ("30d", "Last 30 Days"),
    ("60d", "Last 60 Days"),
    ("90d", "Last 90 Days"),
    ("all", "All Time"),
]

SCOPE_DAYS = {
    "7d": 7,
    "14d": 14,
    "30d": 30,
    "60d": 60,
    "90d": 90,
}

DIMENSION_SIGNALS = {
    "ATTENTION": [
        "keep", "keeps", "again", "repeat", "repeating", "always", "often",
        "notice", "noticed", "noticing", "focus", "focused", "distracted",
        "distraction", "scroll", "scrolling", "phone", "pull", "pulled",
        "attention", "present", "here", "now",
    ],
    "MEANING": [
        "matter", "matters", "meaning", "meaningful", "important", "significant",
        "value", "values", "care", "cares", "love", "loved", "want", "wants",
        "hope", "hopes", "dream", "dreams", "purpose", "why", "mattered",
    ],
    "FRICTION": [
        "difficult", "hard", "stuck", "resistance", "resist", "avoid", "avoided",
        "avoiding", "fear", "afraid", "anxious", "anxiety", "worry", "worried",
        "doubt", "doubting", "tired", "tension", "stress", "stressed",
        "overwhelm", "overwhelmed", "procrastinat", "later", "tomorrow",
        "can't", "cannot", "blocked", "blocker", "struggle", "struggling",
        "frustrat", "debt", "no money", "policy", "savings",
    ],
    "DIRECTION": [
        "moving", "move", "toward", "towards", "direction", "goal", "goals",
        "plan", "planning", "future", "next", "step", "steps", "path", "aim",
        "intention", "intentional", "choose", "choosing", "decision", "decide",
        "change my ways", "live with purpose",
    ],
    "PATTERNS": [
        "pattern", "patterns", "repeat", "repeating", "recurring", "cycle",
        "loop", "looping", "habit", "habits", "routine", "again", "same",
        "similar", "whenever", "every time", "always",
    ],
    "CHANGE": [
        "change", "changed", "different", "shift", "shifted", "learned",
        "realized", "discovered", "growth", "growing", "progress", "better",
        "improved", "new", "now", "today", "clearer", "understand",
    ],
}

UNIVERSAL_TRIGGERS = {
    "Finance": [
        "money", "finance", "financial", "budget", "debt", "income", "bank",
        "bill", "bills", "cost", "pay", "invest", "save", "savings", "policy",
        "funeral", "cent", "bread", "baccarat",
    ],
    "Relationships": [
        "relationship", "relationships", "partner", "wife", "husband", "friend",
        "friends", "trust", "conflict", "argument", "lied", "lie", "talk",
    ],
    "Family": [
        "family", "mother", "mom", "father", "dad", "nephew", "aunty", "uncle",
        "home", "household",
    ],
    "Work / Career": [
        "work", "job", "career", "project", "client", "deploy", "code",
        "deadline", "recruiter", "interview", "office",
    ],
    "Health / Body": [
        "health", "sleep", "pain", "body", "workout", "recovery", "energy",
        "sick", "ill",
    ],
    "Rest / Sleep": [
        "tired", "exhausted", "fatigue", "rest", "sleep", "awake", "insomnia",
    ],
    "Learning": [
        "learn", "learned", "learning", "study", "book", "read", "course",
        "understand", "freud",
    ],
    "Identity / Self": [
        "identity", "who i am", "man i want to be", "myself", "character",
        "perception", "humble", "humbled",
    ],
    "Truth / Voice": [
        "truth", "honest", "speak", "speaking", "voice", "lie", "lied", "secret",
    ],
    "Dreams / Subconscious": [
        "dream", "dreams", "nightmare", "symbol", "subconscious",
    ],
    "Stress / Overwhelm": [
        "stress", "stressed", "overwhelm", "overwhelmed", "pressure", "burnout",
        "tension",
    ],
    "Fear / Anxiety": [
        "fear", "fears", "afraid", "anxious", "anxiety", "worry", "worried",
        "dangerous", "demonic",
    ],
    "Healing / Repair": [
        "heal", "healing", "repair", "fixed", "forgive", "relief", "relieved",
        "recover",
    ],
    "Boundaries": [
        "boundary", "boundaries", "say no", "limit", "limits", "crossed",
    ],
    "Grief / Loss": [
        "grief", "loss", "passed away", "funeral", "cry", "cried", "hurt",
        "miss",
    ],
    "Meaning / Insight": [
        "meaning", "meanings", "significant", "insight", "realized",
        "connected", "purpose",
    ],
    "Decision / Choice": [
        "decide", "decision", "choose", "choice", "option", "commit",
    ],
    "Alignment / Drift": [
        "align", "alignment", "drift", "drifting", "off track", "intentional",
    ],
}

DIMENSION_TRIGGER_PREFERENCE = {
    "ATTENTION": ["Dreams / Subconscious", "Stress / Overwhelm", "Meaning / Insight"],
    "MEANING": ["Meaning / Insight", "Identity / Self", "Dreams / Subconscious"],
    "FRICTION": ["Finance", "Fear / Anxiety", "Grief / Loss", "Stress / Overwhelm", "Boundaries"],
    "DIRECTION": ["Alignment / Drift", "Decision / Choice", "Truth / Voice", "Work / Career"],
    "PATTERNS": ["Dreams / Subconscious", "Relationships", "Family", "Healing / Repair"],
    "CHANGE": ["Identity / Self", "Healing / Repair", "Learning", "Truth / Voice"],
}


def _match_keywords(text, keywords):
    t = (text or "").lower()
    if not t:
        return []
    hits = []
    for kw in keywords:
        if " " in kw:
            if kw in t:
                hits.append(kw)
        else:
            if re.search(r"\b" + re.escape(kw) + r"\w*\b", t):
                hits.append(kw)
    return hits


def _match_dimension(text, keywords):
    return bool(_match_keywords(text, keywords))


def _detect_triggers(text):
    matched = []
    reasons = []
    for tag, keywords in UNIVERSAL_TRIGGERS.items():
        hits = _match_keywords(text, keywords)
        if hits:
            matched.append(tag)
            reasons.append(f"{tag} ({', '.join(hits[:2])})")
    return matched, reasons


def _detect_dimensions(text, triggers=None):
    matched = [
        dim for dim, keywords in DIMENSION_SIGNALS.items()
        if _match_dimension(text, keywords)
    ]
    trig_list = triggers if triggers is not None else _detect_triggers(text)[0]
    for dim, pref_tags in DIMENSION_TRIGGER_PREFERENCE.items():
        if any(tag in trig_list for tag in pref_tags) and dim not in matched:
            matched.append(dim)
    return matched


def _strip_metadata_prefix(text):
    cleaned = re.sub(
        r"^\s*(time|date)\s*:\s*[^\n]+(\n|$)",
        "",
        str(text or "").strip(),
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", cleaned).strip()


def _split_sentences(text):
    cleaned = _strip_metadata_prefix(text)
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+", cleaned)
    return [p.strip() for p in parts if len(p.strip()) >= 3]


def _safe_reverse(name, fallback, **kwargs):
    try:
        return reverse(name, kwargs=kwargs) if kwargs else reverse(name)
    except NoReverseMatch:
        return fallback


def _scope_cutoff(scope):
    if scope == "all":
        return None
    if scope == "today":
        return timezone.localdate()
    days = SCOPE_DAYS.get(scope, 30)
    return timezone.now() - timedelta(days=days)


def _filter_scope(qs, scope, date_field="created_at"):
    cutoff = _scope_cutoff(scope)
    if cutoff is None:
        return qs
    if scope == "today":
        return qs.filter(**{f"{date_field}__date": cutoff})
    return qs.filter(**{f"{date_field}__gte": cutoff})


def _collect_records(user, scope="today", modules=None):
    """Gather structured records across the 5-module pool (soul_navigation excluded)."""
    want = set(modules) if modules else None
    records = []

    if want is None or "thought_capture" in want:
        try:
            from daily_alignment.models import DailyTask

            if scope == "all":
                qs = DailyTask.objects.filter(daily_plan__user=user)
            elif scope == "today":
                from daily_alignment.views import thought_capture_queryset

                qs = thought_capture_queryset(user)
            else:
                qs = _filter_scope(
                    DailyTask.objects.filter(daily_plan__user=user),
                    scope,
                    "created_at",
                )
            base_url = _safe_reverse("daily_alignment:dashboard", "/daily-alignment/")
            for row in qs.order_by("-created_at").values("id", "title", "created_at")[:60]:
                title = (row.get("title") or "").strip()
                if title:
                    dt = row.get("created_at")
                    date_str = timezone.localtime(dt).strftime("%d %b %Y") if dt else "Today"
                    records.append({
                        "text": title,
                        "source_module": "thought_capture",
                        "source_label": f"Daily Alignment · {date_str}",
                        "entry_url": f"{base_url}#task-{row['id']}",
                        "full_entry_id": f"thought_capture-{row['id']}",
                    })
        except Exception:
            pass

    if want is None or "daily_alignment" in want:
        try:
            from daily_alignment.models import DailyPlan, DailyReflection

            plans = DailyPlan.objects.filter(user=user)
            if scope == "today":
                plans = plans.filter(date=timezone.localdate())
            elif scope != "all":
                cutoff = _scope_cutoff(scope)
                if cutoff is not None:
                    plans = plans.filter(date__gte=cutoff.date())
            base_url = _safe_reverse("daily_alignment:dashboard", "/daily-alignment/")
            for p in plans.order_by("-date")[:20]:
                for field_name in ("intention", "mantra"):
                    val = (getattr(p, field_name, "") or "").strip()
                    if val:
                        records.append({
                            "text": val,
                            "source_module": "daily_alignment",
                            "source_label": f"Daily Plan · {p.date}",
                            "entry_url": f"{base_url}#plan-{p.id}",
                            "full_entry_id": f"daily_alignment-{p.id}",
                        })

            reflections = DailyReflection.objects.filter(user=user)
            if scope == "today":
                reflections = reflections.filter(date=timezone.localdate())
            elif scope != "all":
                cutoff = _scope_cutoff(scope)
                if cutoff is not None:
                    reflections = reflections.filter(date__gte=cutoff.date())
            for r in reflections.order_by("-date")[:20]:
                for field_name in ("wins", "lessons", "gratitude"):
                    val = (getattr(r, field_name, "") or "").strip()
                    if val:
                        records.append({
                            "text": val,
                            "source_module": "daily_alignment",
                            "source_label": f"Daily Reflection · {r.date}",
                            "entry_url": f"{base_url}#reflection-{r.id}",
                            "full_entry_id": f"daily_reflection-{r.id}",
                        })
        except Exception:
            pass

    if want is None or "soullog" in want:
        try:
            from soullog.models import SoulLog

            logs = _filter_scope(
                SoulLog.objects.filter(user=user).order_by("-created_at"),
                scope,
                "created_at",
            )[:40]
            base_url = _safe_reverse("soullog:journal", "/soullog/")
            for log in logs:
                content = (getattr(log, "content", "") or "").strip()
                if content:
                    date_str = (
                        timezone.localtime(log.created_at).strftime("%d %b %Y")
                        if getattr(log, "created_at", None)
                        else "Entry"
                    )
                    records.append({
                        "text": content,
                        "source_module": "soullog",
                        "source_label": f"SoulLog · {date_str}",
                        "entry_url": f"{base_url}#entry-{log.id}",
                        "full_entry_id": f"soullog-{log.id}",
                    })
        except Exception:
            pass

    if want is None or "soul_reflection" in want:
        try:
            from soul_reflection.models import Dream, Insight, Reflection

            base_url = _safe_reverse("soul_reflection:dashboard", "/soul-reflection/")
            reflections = _filter_scope(
                Reflection.objects.for_user(user).prefetch_related("answers"),
                scope,
                "updated_at",
            )[:25]
            for r in reflections:
                dt = getattr(r, "updated_at", None)
                date_str = timezone.localtime(dt).strftime("%d %b %Y") if dt else f"#{r.id}"
                for ans in r.answers.all():
                    val = (ans.answer or ans.evidence or "").strip()
                    if val:
                        records.append({
                            "text": val,
                            "source_module": "soul_reflection",
                            "source_label": f"Soul Reflection · {date_str}",
                            "entry_url": f"{base_url}#reflection-{r.id}",
                            "full_entry_id": f"reflection-{r.id}-{ans.id}",
                        })

            insights = _filter_scope(
                Insight.objects.for_user(user).order_by("-created_at"),
                scope,
                "created_at",
            )[:25]
            for ins in insights:
                content = (getattr(ins, "content", "") or "").strip()
                if content:
                    dt = getattr(ins, "created_at", None)
                    date_str = timezone.localtime(dt).strftime("%d %b %Y") if dt else f"#{ins.id}"
                    records.append({
                        "text": content,
                        "source_module": "soul_reflection",
                        "source_label": f"Soul Reflection Insight · {date_str}",
                        "entry_url": f"{base_url}#insight-{ins.id}",
                        "full_entry_id": f"insight-{ins.id}",
                    })

            dreams = _filter_scope(
                Dream.objects.for_user(user).order_by("-created_at"),
                scope,
                "created_at",
            )[:20]
            for d in dreams:
                narrative = (d.narrative or d.feelings_on_waking or d.title or "").strip()
                if narrative:
                    dt = getattr(d, "created_at", None)
                    date_str = timezone.localtime(dt).strftime("%d %b %Y") if dt else f"#{d.id}"
                    records.append({
                        "text": narrative,
                        "source_module": "soul_reflection",
                        "source_label": f"Dream Log · {date_str}",
                        "entry_url": f"{base_url}#dream-{d.id}",
                        "full_entry_id": f"dream-{d.id}",
                    })
        except Exception:
            pass

    if want is None or "core_healing_path" in want:
        try:
            from Core_healing_path.models import HealingLog

            qs = _filter_scope(
                HealingLog.objects.filter(user=user).order_by("-created_at"),
                scope,
                "created_at",
            )[:40]
            base_url = _safe_reverse("core_healing_path:dashboard", "/core-healing-path/")
            for h in qs:
                parts = [
                    (getattr(h, f, "") or "").strip()
                    for f in ("entry", "trigger", "limiting_belief", "understanding", "clarity_statement")
                ]
                text = " ".join(p for p in parts if p)
                if text:
                    dt = getattr(h, "created_at", None)
                    date_str = timezone.localtime(dt).strftime("%d %b %Y") if dt else "Healing"
                    records.append({
                        "text": text,
                        "source_module": "core_healing_path",
                        "source_label": f"Core Healing · {date_str}",
                        "entry_url": f"{base_url}#log-{h.id}",
                        "full_entry_id": f"healing-{h.id}",
                    })
        except Exception:
            pass

    if want is None or "soul_anticipate" in want:
        try:
            from soul_anticipate.models import Anticipation

            qs = _filter_scope(
                Anticipation.objects.filter(user=user).order_by("-created_at"),
                scope,
                "created_at",
            )[:25]
            base_url = _safe_reverse("soul_anticipate:dashboard", "/soul-anticipate/")
            for a in qs:
                parts = [
                    (getattr(a, f, "") or "").strip()
                    for f in ("title", "predicted_obstacle", "predicted_thought", "planned_response")
                ]
                text = " ".join(p for p in parts if p)
                if text:
                    dt = getattr(a, "created_at", None)
                    date_str = timezone.localtime(dt).strftime("%d %b %Y") if dt else "Anticipate"
                    records.append({
                        "text": text,
                        "source_module": "soul_anticipate",
                        "source_label": f"Soul Anticipate · {date_str}",
                        "entry_url": f"{base_url}#ant-{a.id}",
                        "full_entry_id": f"anticipate-{a.id}",
                    })
        except Exception:
            pass

    return records


def _select_window_mix(records, per_module_cap=30, max_total=180):
    """Balance across active modules and mix recent + spread dates inside the scope."""
    if not records:
        return []

    by_module = {}
    order = []
    for r in records:
        mod = r.get("source_module") or "unknown"
        if mod not in by_module:
            by_module[mod] = []
            order.append(mod)
        by_module[mod].append(r)

    module_slices = {}
    for mod in order:
        items = by_module[mod]
        if len(items) <= per_module_cap:
            module_slices[mod] = items
            continue

        recent_n = max(1, int(per_module_cap * 0.6))
        spread_n = per_module_cap - recent_n
        recent = items[:recent_n]
        older_pool = items[recent_n:]

        picked_older = []
        if spread_n > 0 and older_pool:
            step = max(1, len(older_pool) / spread_n)
            used = set()
            for i in range(spread_n):
                idx = min(int(i * step), len(older_pool) - 1)
                if idx not in used:
                    used.add(idx)
                    picked_older.append(older_pool[idx])

        module_slices[mod] = recent + picked_older

    mixed = []
    idx = 0
    while len(mixed) < max_total:
        added = False
        for mod in order:
            bucket = module_slices[mod]
            if idx < len(bucket):
                mixed.append(bucket[idx])
                added = True
                if len(mixed) >= max_total:
                    break
        if not added:
            break
        idx += 1
    return mixed


def _collect_texts(user, scope="today", modules=None):
    return [r["text"] for r in _collect_records(user, scope, modules)]


def _clean(texts):
    out = []
    for t in texts:
        t = (t or "").strip()
        if len(t) < 3:
            continue
        if t.lower() in {"test", "asdf", "blah", "x", "xx", "n/a", "na"}:
            continue
        out.append(t)
    return out


def _build_triggered_sentences(records, limit=120):
    items = []
    seen = set()
    for rec in records:
        raw_text = rec.get("text") or ""
        for sent in _split_sentences(raw_text):
            key = sent.lower()
            if key in seen:
                continue
            triggers, reasons = _detect_triggers(sent)
            if not triggers:
                continue
            seen.add(key)
            dims_hit = _detect_dimensions(sent, triggers=triggers)
            items.append({
                "text": sent,
                "triggers": triggers,
                "dimensions": dims_hit,
                "why": "; ".join(reasons[:2]),
                "source_module": rec.get("source_module", "unknown"),
                "source_label": rec.get("source_label", "SoulOS Entry"),
                "entry_url": rec.get("entry_url", "/current-reality/"),
                "full_entry_id": rec.get("full_entry_id", ""),
                "full_text": _strip_metadata_prefix(raw_text),
            })
            if len(items) >= limit:
                return items
    return items


def _build_trigger_sources(triggered_sentences, triggers):
    """Map each trigger tag to its best matching source metadata (module + date + sentence)."""
    sources = {}
    for tag in triggers or []:
        match = None
        for item in triggered_sentences or []:
            if tag in (item.get("triggers") or []):
                match = {
                    "tag": tag,
                    "source_module": item.get("source_module", "unknown"),
                    "source_label": item.get("source_label", "SoulOS Entry"),
                    "entry_url": item.get("entry_url", "/current-reality/"),
                    "sentence": item.get("text", ""),
                }
                break
        if match:
            sources[tag] = match
    return sources


def analyze_dimensions(user, scope="today", modules=None):
    """Return the six universal dimensions with evidence."""
    texts = _clean(_collect_texts(user, scope, modules))

    result = {}
    used_values = set()
    for dim, keywords in DIMENSION_SIGNALS.items():
        evidence = []
        for t in texts:
            if _match_dimension(t, keywords) and t not in evidence:
                evidence.append(t)
            if len(evidence) >= 3:
                break
        primary = ""
        for ev in evidence:
            if ev not in used_values:
                primary = ev
                break
        if not primary and evidence:
            primary = evidence[0]
        if primary:
            used_values.add(primary)
        result[dim] = {
            "value": primary,
            "evidence": evidence,
            "count": len(evidence),
        }
    return result


def _first(dims, key):
    return dims.get(key, {}).get("value", "")


def build_reality(user, scope="today", modules=None):
    """Build Current Reality with sentence-level dimensions, per-trigger
    source maps, per-dimension buckets, 3-sentence dashboard preview, and provenance."""
    records = [
        r for r in _collect_records(user, scope, modules)
        if len((r.get("text") or "").strip()) >= 3
        and (r.get("text") or "").strip().lower() not in {"test", "asdf", "blah", "x", "xx", "n/a", "na"}
    ]

    records = _select_window_mix(records, per_module_cap=30, max_total=180)
    triggered_sentences = _build_triggered_sentences(records, limit=120)

    dimension_buckets = {dim: [] for dim in DIMENSION_SIGNALS}
    for item in triggered_sentences:
        for dim in item.get("dimensions") or []:
            if dim in dimension_buckets and len(dimension_buckets[dim]) < 12:
                dimension_buckets[dim].append(item)

    used_dim_sentences = set()
    dims = {}
    for dim, keywords in DIMENSION_SIGNALS.items():
        pref_tags = DIMENSION_TRIGGER_PREFERENCE.get(dim, [])
        candidates = [
            item for item in triggered_sentences
            if any(t in item["triggers"] for t in pref_tags)
        ] or [
            item for item in triggered_sentences
            if _match_dimension(item["text"], keywords)
        ]

        chosen = None
        is_fallback = False
        for item in candidates:
            if item["text"] not in used_dim_sentences:
                chosen = item
                break
        if chosen is None and candidates:
            chosen = candidates[0]
            is_fallback = True

        if chosen:
            used_dim_sentences.add(chosen["text"])
            primary = chosen["text"]
            triggers = chosen["triggers"]
            why = chosen["why"]
            evidence = [c["text"] for c in candidates[:3]]
            source_label = chosen["source_label"]
            source_module = chosen["source_module"]
            entry_url = chosen["entry_url"]
        else:
            primary = ""
            triggers = []
            why = "No trigger match"
            evidence = []
            source_label = ""
            source_module = ""
            entry_url = "/current-reality/"

        trigger_sources = _build_trigger_sources(triggered_sentences, triggers)
        dims[dim] = {
            "value": primary,
            "evidence": evidence,
            "count": len(evidence),
            "triggers": triggers,
            "trigger_sources": trigger_sources,
            "source_label": source_label,
            "source_module": source_module,
            "entry_url": entry_url,
            "why": why,
            "is_fallback": is_fallback,
        }

    dashboard_preview = []
    used_lanes = set()
    for lane in ("ATTENTION", "FRICTION", "DIRECTION"):
        pref = DIMENSION_TRIGGER_PREFERENCE.get(lane, [])
        chosen = None
        for item in triggered_sentences:
            if item["text"] in {p["text"] for p in dashboard_preview}:
                continue
            if any(t in item["triggers"] for t in pref):
                chosen = item
                break
        if chosen is None:
            for item in triggered_sentences:
                if item["text"] not in {p["text"] for p in dashboard_preview}:
                    chosen = item
                    break
        if chosen:
            entry = dict(chosen)
            entry["lane"] = lane
            entry["is_duplicate_lane"] = lane in used_lanes
            used_lanes.add(lane)
            dashboard_preview.append(entry)
        if len(dashboard_preview) >= 3:
            break

    attention = _first(dims, "ATTENTION")
    meaning = _first(dims, "MEANING")
    friction = _first(dims, "FRICTION")
    direction = _first(dims, "DIRECTION")
    patterns = _first(dims, "PATTERNS")
    change = _first(dims, "CHANGE")

    recent_insight = (
        triggered_sentences[0]["text"]
        if triggered_sentences
        else (_strip_metadata_prefix(meaning or change or attention or ""))
    )

    if friction:
        suggested_focus = f"Something difficult keeps showing up: {_strip_metadata_prefix(friction)[:120]}"
    elif direction:
        suggested_focus = f"You keep pointing toward: {_strip_metadata_prefix(direction)[:120]}"
    elif patterns:
        suggested_focus = f"A pattern keeps repeating: {_strip_metadata_prefix(patterns)[:120]}"
    elif meaning:
        suggested_focus = f"What feels important keeps coming up: {_strip_metadata_prefix(meaning)[:120]}"
    else:
        suggested_focus = "Capture a thought or two to see what is on your mind."

    return {
        "attention": attention,
        "meaning": meaning,
        "friction": friction,
        "direction": direction,
        "patterns": patterns,
        "change": change,
        "recent_insight": recent_insight,
        "suggested_focus": suggested_focus,
        "dimensions": dims,
        "dimension_buckets": dimension_buckets,
        "triggered_sentences": triggered_sentences,
        "dashboard_preview": dashboard_preview,
        "text_count": len(records),
    }