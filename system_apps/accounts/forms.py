from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class SignUpForm(UserCreationForm):
    full_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    date_of_birth = forms.DateField(
        required=False,
        widget=forms.DateInput(
            attrs={"type": "date", "autocomplete": "bday"}
        ),
    )
    terms_accepted = forms.BooleanField(
        required=True,
        label="I agree to the Terms and Privacy Policy",
    )

    class Meta:
        model = User
        fields = [
            "username",
            "full_name",
            "email",
            "date_of_birth",
            "password1",
            "password2",
            "terms_accepted",
        ]

    def clean_username(self):
        return (self.cleaned_data.get("username") or "").strip()

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["full_name"].strip()
        if commit:
            user.save()
        return user