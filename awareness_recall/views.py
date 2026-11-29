from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required

from .models import AwarenessRecall


@login_required
def start(request):
    """Remember where the user came from, then open the recall flow."""
    next_url = request.GET.get("next") or request.META.get("HTTP_REFERER") or "/"
    request.session["awareness_recall_next"] = next_url
    mode = request.GET.get("mode")
    if mode == "quick":
        return redirect(reverse("awareness_recall:index") + "?mode=quick")
    return redirect("awareness_recall:index")


@login_required
def index(request):
    previous_page = request.session.get("awareness_recall_next", "")
    quick = request.GET.get("mode") == "quick"
    saved = None

    if request.method == "POST":
        original_intention = (request.POST.get("original_intention") or "").strip()
        next_action = (request.POST.get("next_action") or "").strip()
        interruption_type = request.POST.get("interruption_type") or "UNKNOWN"
        requires_attention = request.POST.get("requires_attention") or "NOT_SURE"
        interruption_notes = (request.POST.get("interruption_notes") or "").strip()

        if original_intention and next_action:
            saved = AwarenessRecall.objects.create(
                user=request.user,
                previous_page=previous_page,
                original_intention=original_intention,
                interruption_type=interruption_type,
                requires_attention=requires_attention,
                interruption_notes=interruption_notes,
                next_action=next_action,
            )
            request.session.pop("awareness_recall_next", None)
        else:
            saved = None

    context = {
        "quick": quick,
        "saved": saved,
        "previous_page": previous_page,
        "interruption_choices": AwarenessRecall.INTERRUPTION_CHOICES,
        "attention_choices": AwarenessRecall.ATTENTION_CHOICES,
    }
    return render(request, "awareness_recall/index.html", context)
