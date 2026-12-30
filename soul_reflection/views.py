import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .ai_hooks import is_ai_available
from .forms import (
    DreamDeleteForm,
    DreamForm,
    GuidedAnswerForm,
    InsightForm,
    InterpretationForm,
    ReflectionDeleteForm,
    ReflectionEditForm,
    ReflectionStartForm,
)
from .integrations import get_reflection_signals, prepare_integration_context
from .models import (
    Dream,
    Interpretation,
    Insight,
    Reflection,
    ReflectionAnswer,
    ReflectionHistory,
)


def _history(reflection, action, detail=""):
    ReflectionHistory.objects.create(
        reflection=reflection, action=action, detail=detail
    )


def _build_context_hints(request):
    """Non-destructive prompt hints passed via query params (no DB writes)."""
    source_app = (request.GET.get("from") or request.GET.get("context") or "").strip()
    ref_title = (request.GET.get("title") or "").strip()
    allowed_sources = {
        "daily_alignment": "Daily Alignment",
        "soul_anticipate": "Soul Anticipate",
        "core_healing_path": "Core Healing Path",
        "soullog": "SoulLog",
        "current_reality": "Current Reality",
    }
    label = allowed_sources.get(source_app)
    if not label and not ref_title:
        return None
    return {
        "source_key": source_app,
        "source_label": label or "SoulOS",
        "reference_title": ref_title[:160],
    }


@login_required
def dashboard(request):
    reflections = Reflection.objects.for_user(request.user)[:8]
    drafts = Reflection.objects.for_user(request.user).filter(
        status__in=["draft", "in_progress"]
    )[:3]
    dreams = Dream.objects.for_user(request.user)[:5]
    insights = Insight.objects.for_user(request.user)[:5]
    return render(
        request,
        "soul_reflection/dashboard.html",
        {
            "reflections": reflections,
            "drafts": drafts,
            "dreams": dreams,
            "insights": insights,
            "reflection_signals": get_reflection_signals(request.user, scope="30d"),
        },
    )


@login_required
def reflection_start(request):
    context_hint = _build_context_hints(request)
    if request.method == "POST":
        form = ReflectionStartForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                reflection = Reflection.objects.create(
                    user=request.user,
                    category=form.cleaned_data["category"] or "uncategorized",
                    is_guided=form.cleaned_data["is_guided"],
                    prompt=form.cleaned_data["prompt"],
                    status="in_progress"
                    if form.cleaned_data["prompt"] or form.cleaned_data["is_guided"]
                    else "draft",
                    current_step=1 if form.cleaned_data["is_guided"] else 0,
                )
                detail = f"category={reflection.category}"
                if context_hint and context_hint["source_key"]:
                    detail = f"{detail} from={context_hint['source_key']}"
                _history(reflection, "created", detail)
                if reflection.is_guided:
                    return redirect(
                        "soul_reflection:reflection_step", pk=reflection.pk, step=1
                    )
                if reflection.prompt:
                    return redirect(
                        "soul_reflection:reflection_detail", pk=reflection.pk
                    )
                messages.info(
                    request, "Your reflection is empty. Add some thoughts to continue."
                )
                return redirect("soul_reflection:dashboard")
    else:
        initial = {}
        if context_hint and context_hint["reference_title"]:
            initial["prompt"] = f"Reflecting on: {context_hint['reference_title']}"
        form = ReflectionStartForm(initial=initial)
    return render(
        request,
        "soul_reflection/reflection_start.html",
        {"form": form, "context_hint": context_hint},
    )


@login_required
def reflection_detail(request, pk):
    reflection = get_object_or_404(Reflection.objects.for_user(request.user), pk=pk)
    answers = reflection.answers.all()
    return render(
        request,
        "soul_reflection/reflection_detail.html",
        {
            "reflection": reflection,
            "answers": answers,
            "is_ai_available": is_ai_available(),
            "integration_context": prepare_integration_context("summary"),
        },
    )


@login_required
def reflection_edit(request, pk):
    reflection = get_object_or_404(Reflection.objects.for_user(request.user), pk=pk)
    if request.method == "POST":
        form = ReflectionEditForm(request.POST)
        if form.is_valid():
            reflection.category = (
                form.cleaned_data.get("category") or reflection.category
            )
            reflection.prompt = form.cleaned_data.get("prompt", reflection.prompt)
            reflection.save(update_fields=["category", "prompt", "updated_at"])
            _history(reflection, "updated")
            messages.success(request, "Reflection updated.")
            return redirect("soul_reflection:reflection_detail", pk=reflection.pk)
    else:
        form = ReflectionEditForm(
            initial={"category": reflection.category, "prompt": reflection.prompt}
        )
    return render(
        request,
        "soul_reflection/reflection_edit.html",
        {"form": form, "reflection": reflection},
    )


@login_required
def reflection_step(request, pk, step):
    reflection = get_object_or_404(
        Reflection.objects.for_user(request.user), pk=pk, is_guided=True
    )
    total = len(ReflectionAnswer.GUIDED_PROMPTS)
    if step > total:
        return redirect("soul_reflection:reflection_detail", pk=reflection.pk)

    prompt = ReflectionAnswer.GUIDED_PROMPTS[step - 1]
    answer, _ = ReflectionAnswer.objects.get_or_create(
        reflection=reflection, step=step, defaults={"prompt_key": f"step_{step}"}
    )

    if request.method == "POST":
        form = GuidedAnswerForm(request.POST, prompt=prompt)
        if form.is_valid():
            answered = form.cleaned_data["answer"].strip()
            answer.answer = answered
            answer.skipped = form.cleaned_data["skipped"] and not answered
            answer.assumption = form.cleaned_data["assumption"]
            answer.evidence = form.cleaned_data["evidence"]
            answer.save()
            _history(reflection, "step_saved", f"step={step} skipped={answer.skipped}")
            next_step = step + 1
            if next_step > total:
                reflection.mark_complete()
                _history(reflection, "completed")
                messages.success(
                    request, "Reflection complete. Thank you for reflecting."
                )
                return redirect("soul_reflection:reflection_detail", pk=reflection.pk)
            return redirect(
                "soul_reflection:reflection_step", pk=reflection.pk, step=next_step
            )
    else:
        form = GuidedAnswerForm(prompt=prompt)

    return render(
        request,
        "soul_reflection/answer_step.html",
        {
            "form": form,
            "reflection": reflection,
            "step": step,
            "total_steps": total,
            "prompt": prompt,
            "remaining": total - step,
        },
    )


@login_required
@require_POST
def reflection_answer_ajax(request, pk, step):
    """Progressive-disclosure save endpoint used by the guided flow."""
    reflection = get_object_or_404(
        Reflection.objects.for_user(request.user), pk=pk, is_guided=True
    )
    total = len(ReflectionAnswer.GUIDED_PROMPTS)
    if step < 1 or step > total:
        return JsonResponse({"success": False, "error": "Invalid step"}, status=400)

    prompt = ReflectionAnswer.GUIDED_PROMPTS[step - 1]
    form = GuidedAnswerForm(request.POST, prompt=prompt)
    if not form.is_valid():
        return JsonResponse({"success": False, "errors": form.errors}, status=400)

    answer, _ = ReflectionAnswer.objects.get_or_create(
        reflection=reflection, step=step, defaults={"prompt_key": f"step_{step}"}
    )
    answer.answer = form.cleaned_data["answer"].strip()
    answer.skipped = form.cleaned_data["skipped"] and not answer.answer
    answer.assumption = form.cleaned_data["assumption"]
    answer.evidence = form.cleaned_data["evidence"]
    answer.save()
    _history(reflection, "step_saved", f"step={step}")

    next_step = step + 1
    return JsonResponse(
        {
            "success": True,
            "next_step": next_step if next_step <= total else None,
            "complete": next_step > total,
        }
    )


@login_required
def reflection_delete(request, pk):
    reflection = get_object_or_404(Reflection.objects.for_user(request.user), pk=pk)
    if request.method == "POST":
        form = ReflectionDeleteForm(request.POST)
        if form.is_valid() and form.cleaned_data["acknowledged"]:
            _history(reflection, "deleted")
            reflection.delete()
            messages.success(request, "Reflection deleted.")
            return redirect("soul_reflection:dashboard")
    else:
        form = ReflectionDeleteForm()
    return render(
        request,
        "soul_reflection/reflection_delete_confirm.html",
        {"form": form, "reflection": reflection},
    )


@login_required
def reflection_history(request):
    reflections = Reflection.objects.for_user(request.user).prefetch_related("history")[
        :100
    ]
    return render(
        request, "soul_reflection/reflection_history.html", {"reflections": reflections}
    )


@login_required
def reflection_search(request):
    query = request.GET.get("q", "").strip()
    reflections = Reflection.objects.for_user(request.user)
    if query:
        reflections = reflections.filter(prompt__icontains=query)
    return render(
        request,
        "soul_reflection/reflection_history.html",
        {"reflections": reflections[:100], "query": query},
    )


@login_required
def dream_list(request):
    return render(
        request,
        "soul_reflection/dream_list.html",
        {"dreams": Dream.objects.for_user(request.user)[:50]},
    )


@login_required
def dream_create(request):
    context_hint = _build_context_hints(request)
    if request.method == "POST":
        form = DreamForm(request.POST)
        if form.is_valid():
            dream = Dream.objects.create(
                user=request.user,
                title=form.cleaned_data["title"],
                narrative=form.cleaned_data["narrative"] or "(No narrative recorded.)",
                dream_date=form.cleaned_data.get("dream_date") or timezone.now().date(),
                feelings_on_waking=form.cleaned_data["feelings_on_waking"],
                waking_experience=form.cleaned_data["waking_experience"],
            )
            messages.success(request, "Dream saved.")
            return redirect("soul_reflection:dream_detail", pk=dream.pk)
    else:
        initial = {}
        if context_hint and context_hint["reference_title"]:
            initial["waking_experience"] = context_hint["reference_title"]
        form = DreamForm(initial=initial)
    return render(
        request,
        "soul_reflection/dream_form.html",
        {"form": form, "dream": None, "context_hint": context_hint},
    )


@login_required
def dream_detail(request, pk):
    dream = get_object_or_404(Dream.objects.for_user(request.user), pk=pk)
    interpretations = dream.interpretations.all()
    return render(
        request,
        "soul_reflection/dream_detail.html",
        {
            "dream": dream,
            "versions": dream.versions.all(),
            "interpretations": interpretations,
            "current_interpretation": interpretations.filter(is_current=True).first(),
            "insights": Insight.objects.for_user(request.user).filter(
                source_type="dream", source_id=dream.id
            )[:20],
            "integration_context": prepare_integration_context("dream"),
        },
    )


@login_required
def dream_edit(request, pk):
    dream = get_object_or_404(Dream.objects.for_user(request.user), pk=pk)
    if request.method == "POST":
        form = DreamForm(request.POST, dream=dream)
        if form.is_valid():
            dream.title = form.cleaned_data["title"]
            dream.feelings_on_waking = form.cleaned_data["feelings_on_waking"]
            dream.waking_experience = form.cleaned_data["waking_experience"]
            if form.cleaned_data.get("dream_date"):
                dream.dream_date = form.cleaned_data["dream_date"]
            narrative = form.cleaned_data.get("narrative", "").strip()
            if narrative and narrative != dream.current_narrative():
                dream.edit_narrative(narrative)
            dream.save(
                update_fields=[
                    "title",
                    "feelings_on_waking",
                    "waking_experience",
                    "updated_at",
                ]
            )
            messages.success(
                request, "Dream updated. Previous narratives are preserved."
            )
            return redirect("soul_reflection:dream_detail", pk=dream.pk)
    else:
        form = DreamForm(dream=dream)
    return render(
        request, "soul_reflection/dream_form.html", {"form": form, "dream": dream}
    )


@login_required
def dream_delete(request, pk):
    dream = get_object_or_404(Dream.objects.for_user(request.user), pk=pk)
    if request.method == "POST":
        form = DreamDeleteForm(request.POST)
        if form.is_valid() and form.cleaned_data["acknowledged"]:
            dream.delete()
            messages.success(request, "Dream deleted.")
            return redirect("soul_reflection:dream_list")
    else:
        form = DreamDeleteForm()
    return render(
        request,
        "soul_reflection/dream_delete_confirm.html",
        {"form": form, "dream": dream},
    )


@login_required
def interpretation_create(request, pk):
    dream = get_object_or_404(Dream.objects.for_user(request.user), pk=pk)
    if request.method == "POST":
        form = InterpretationForm(request.POST)
        if form.is_valid():
            dream.interpretations.create(
                content=form.cleaned_data["content"],
                interpretation_type=form.cleaned_data["interpretation_type"],
            )
            messages.success(
                request, "Interpretation saved. Earlier interpretations are preserved."
            )
            return redirect("soul_reflection:dream_detail", pk=dream.pk)
    else:
        form = InterpretationForm()
    return render(
        request,
        "soul_reflection/interpretation_form.html",
        {"form": form, "dream": dream},
    )


@login_required
def interpretation_revise(request, pk, interpretation_pk):
    dream = get_object_or_404(Dream.objects.for_user(request.user), pk=pk)
    old = get_object_or_404(
        Interpretation.objects.filter(dream=dream), pk=interpretation_pk
    )
    if request.method == "POST":
        form = InterpretationForm(request.POST)
        if form.is_valid():
            new = dream.interpretations.create(
                content=form.cleaned_data["content"],
                interpretation_type=form.cleaned_data["interpretation_type"],
            )
            old.supersede(new)
            messages.success(
                request,
                "New perspective recorded. Your earlier interpretation remains in history.",
            )
            return redirect("soul_reflection:dream_detail", pk=dream.pk)
    else:
        form = InterpretationForm(initial={"content": old.content})
    return render(
        request,
        "soul_reflection/interpretation_form.html",
        {"form": form, "dream": dream, "existing": old},
    )


@login_required
def insight_list(request):
    return render(
        request,
        "soul_reflection/insight_list.html",
        {"insights": Insight.objects.for_user(request.user)[:100]},
    )


@login_required
def insight_create(request):
    if request.method == "POST":
        form = InsightForm(request.POST)
        if form.is_valid():
            Insight.objects.create(
                user=request.user,
                content=form.cleaned_data["content"],
                kind=form.cleaned_data["kind"],
                source_type=form.cleaned_data["source_type"],
            )
            messages.success(request, "Insight saved.")
            return redirect("soul_reflection:insight_list")
    else:
        form = InsightForm()
    return render(request, "soul_reflection/insight_form.html", {"form": form})


@login_required
def integrations_preview(request):
    context = prepare_integration_context("summary")
    return render(
        request,
        "soul_reflection/integrations_stub.html",
        {
            "integration_context": context,
            "reflection_signals": get_reflection_signals(request.user, scope="30d"),
        },
    )