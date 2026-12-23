from django import forms

from .models import Interpretation, Reflection, ReflectionAnswer


class ReflectionStartForm(forms.Form):
    CATEGORY_CHOICES = [("", "Just writing freely")] + Reflection.CATEGORY_CHOICES

    category = forms.ChoiceField(
        choices=CATEGORY_CHOICES,
        required=False,
        initial="uncategorized",
        label="What is this about?",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    is_guided = forms.BooleanField(
        required=False,
        initial=False,
        label="Use the guided 8-question process",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    prompt = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "class": "form-control",
                "placeholder": "Optional — leave blank to start with the guided 8 questions.",
            }
        ),
        label="What's on your mind?",
    )


class GuidedAnswerForm(forms.Form):
    answer = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
        label="Your answer",
    )
    assumption = forms.BooleanField(required=False, label="This is an assumption")
    evidence = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        label="Supporting or challenging evidence (optional)",
    )
    skipped = forms.BooleanField(required=False, label="Skip this question")

    def __init__(self, *args, prompt="", **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["answer"].label = prompt or "Your answer"


class ReflectionEditForm(forms.Form):
    category = forms.ChoiceField(choices=Reflection.CATEGORY_CHOICES, required=False)
    prompt = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )


class DreamForm(forms.Form):
    title = forms.CharField(max_length=200, label="Title")
    narrative = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 6}),
        label="Dream narrative",
        help_text="Describe the dream as you remember it.",
    )
    dream_date = forms.DateField(
        required=False,
        label="Dream date",
        initial=None,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    feelings_on_waking = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
        label="Feelings on waking",
    )
    waking_experience = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        label="Waking experience",
    )

    def __init__(self, *args, dream=None, **kwargs):
        super().__init__(*args, **kwargs)
        if dream is not None:
            self.fields["title"].initial = dream.title
            self.fields["narrative"].initial = dream.narrative
            self.fields["dream_date"].initial = dream.dream_date
            self.fields["feelings_on_waking"].initial = dream.feelings_on_waking
            self.fields["waking_experience"].initial = dream.waking_experience

    def clean(self):
        cleaned = super().clean()
        if "title" not in cleaned:
            self.add_error("title", "A title is required.")
        return cleaned


class InterpretationForm(forms.Form):
    content = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 4}),
        label="Interpretation",
    )
    interpretation_type = forms.ChoiceField(
        choices=Interpretation.TYPE_CHOICES,
        initial="association",
        label="Type",
    )


class InsightForm(forms.Form):
    content = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}),
        label="Insight, observation, or open question",
    )
    kind = forms.ChoiceField(
        choices=[
            ("observation", "Observation"),
            ("assumption", "Assumption"),
            ("open_question", "Open question"),
            ("discovery", "Discovery"),
        ],
        initial="observation",
        label="Kind",
    )
    source_type = forms.ChoiceField(
        choices=[("reflection", "Reflection"), ("dream", "Dream")],
        initial="reflection",
        label="Connected to",
    )


class ReflectionDeleteForm(forms.Form):
    acknowledged = forms.BooleanField(
        required=True,
        label="I understand this will permanently delete my reflection and its answers.",
    )


class DreamDeleteForm(forms.Form):
    acknowledged = forms.BooleanField(
        required=True,
        label="I understand this will permanently delete the dream, its versions, and its interpretations.",
    )