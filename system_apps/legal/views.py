from django.shortcuts import render

LEGAL_META = {
    "last_updated": "December 28, 2026",
    "contact_email": "soulos.2025@gmail.com",  # replace with a monitored inbox
}


def privacy(request):
    return render(request, "system_apps/legal/privacy.html", LEGAL_META)


def terms(request):
    return render(request, "system_apps/legal/terms.html", LEGAL_META)