from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from .forms import SignUpForm


def index(request):
    return render(request, "system_apps/core/index.html")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard_app:home")

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("dashboard_app:home")
        return render(
            request,
            "system_apps/accounts/login.html",
            {"error": "Invalid username or password.", "username": username},
        )
    return render(request, "system_apps/accounts/login.html")


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard_app:home")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("dashboard_app:home")
    else:
        form = SignUpForm()
    return render(request, "system_apps/accounts/signup.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("index")


def terms_view(request):
    return render(request, "system_apps/legal/terms.html")


def privacy_view(request):
    return render(request, "system_apps/legal/privacy.html")