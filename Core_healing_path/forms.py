from django import forms
from django.forms.widgets import Input, Select
from django.utils.safestring import mark_safe
from .models import (
    HealingLog,
    InsightCheck,
    STAGE_CHOICES,
    TRANSFORMATION_ORDER,
    TRIGGER_CHOICES,
    EMOTION_CHOICES,
    LIMITING_BELIEF_CHOICES,
    COPING_STRATEGY_CHOICES,
    RITUAL_CHOICES,
    INSIGHT_TYPE_CHOICES,
)

THOUGHT_PATTERN_TYPE_CHOICES = [
    ("", "Select pattern type..."),
    ("fear", "Fear"),
    ("assumption", "Assumption"),
    ("prediction", "Prediction"),
    ("judgment", "Judgment"),
    ("comparison", "Comparison"),
    ("self_criticism", "Self Criticism"),
    ("approval_seeking", "Approval Seeking"),
    ("control_seeking", "Control Seeking"),
    ("unknown", "Unknown"),
]

THOUGHT_VALUE_CHOICES = [
    ("", "Select thought value..."),
    ("helpful", "Helpful"),
    ("neutral", "Neutral"),
    ("unhelpful", "Unhelpful"),
    ("unsure", "Unsure"),
]

BODY_LOCATION_CHOICES = [
    ("", "Select where you feel tension..."),
    ("head", "Head"),
    ("neck", "Neck"),
    ("chest", "Chest"),
    ("stomach", "Stomach"),
    ("shoulders", "Shoulders"),
    ("whole_body", "Whole Body"),
    ("other", "Other"),
]


class EditableSelect(Input):
    input_type = "text"
    template_name = "django/forms/widgets/input.html"

    def __init__(self, choices=None, attrs=None, **kwargs):
        self.choices = choices or []
        super().__init__(attrs=attrs, **kwargs)

    def render(self, name, value, attrs=None, renderer=None):
        final_attrs = self.build_attrs(attrs, extra_attrs={"type": self.input_type})
        final_attrs["list"] = f"datalist_{name}"
        input_html = super().render(name, value, final_attrs, renderer)
        options_html = "".join(
            f'<option value="{v}">{l}</option>' for v, l in self.choices if v
        )
        return mark_safe(
            f'{input_html}<datalist id="datalist_{name}">{options_html}</datalist>'
        )


class TensionObserverForm(forms.ModelForm):
    trigger = forms.CharField(
        label="What feels difficult right now?",
        max_length=100,
        required=False,
        widget=EditableSelect(
            choices=TRIGGER_CHOICES,
            attrs={
                "class": "form-control",
                "placeholder": "Start typing or choose an area...",
            },
        ),
    )

    body_location = forms.ChoiceField(
        label="Where do you feel it?",
        choices=BODY_LOCATION_CHOICES,
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    observation_response = forms.CharField(
        label="What do you notice when you pause?",
        max_length=1000,
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Notice what is there without trying to change it...",
            }
        ),
    )

    emotion = forms.ChoiceField(
        label="What emotion is most present right now?",
        choices=EMOTION_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    class Meta:
        model = HealingLog

        fields = [
            "stage",
            "entry",
            "intensity",
            "trigger",
            "body_location",
            "observation_response",
            "emotion",
        ]

        widgets = {
            "stage": forms.HiddenInput(),
            "entry": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "What feels difficult right now? Pause. Notice what is present without trying to fix it.",
                }
            ),
            "intensity": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "type": "range",
                    "min": "1",
                    "max": "10",
                }
            ),
        }


class AwarenessLensForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["entry"].required = False

    emotion = forms.ChoiceField(
        label="What emotion is most present right now?",
        choices=EMOTION_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    awareness_type = forms.ChoiceField(
        label="What is this?",
        choices=[
            ("", "Select one..."),
            ("thought", "A thought"),
            ("emotion", "A feeling"),
        ],
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    class Meta:
        model = HealingLog

        fields = [
            "stage",
            "entry",
            "emotion",
            "awareness_type",
        ]

        widgets = {
            "stage": forms.HiddenInput(),
            "entry": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "What do you notice right now? What thoughts are appearing? What are you trying to avoid or control? Can you observe this without changing it?",
                }
            ),
        }


class BeliefAnchorForm(forms.ModelForm):
    limiting_belief = forms.CharField(
        label="Belief",
        max_length=255,
        required=False,
        widget=EditableSelect(
            choices=LIMITING_BELIEF_CHOICES, attrs={"class": "form-control"}
        ),
    )

    class Meta:
        model = HealingLog
        fields = [
            "stage",
            "entry",
            "limiting_belief",
            "custom_affirmation",
            "reframe",
        ]
        widgets = {
            "stage": forms.HiddenInput(),
            "entry": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "What belief might be influencing this? What assumption are you making? Does it still fit? What might change if you questioned it?",
                }
            ),
            "custom_affirmation": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Write a belief you want to keep...",
                }
            ),
            "reframe": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "If this belief no longer held, what would look different?",
                }
            ),
        }


class ThoughtAnalyzerForm(forms.ModelForm):
    thought_pattern_type = forms.ChoiceField(
        label="What kind of thought is this?",
        choices=THOUGHT_PATTERN_TYPE_CHOICES,
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    thought_value = forms.ChoiceField(
        label="Does this thought help?",
        choices=THOUGHT_VALUE_CHOICES,
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    class Meta:
        model = HealingLog
        fields = [
            "stage",
            "entry",
            "intensity",
            "thought_pattern_type",
            "thought_value",
        ]
        widgets = {
            "stage": forms.HiddenInput(),
            "entry": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "What thought keeps repeating? How strong does it feel? What evidence supports it? What evidence challenges it? What happens if you do not follow it?",
                }
            ),
            "intensity": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "type": "range",
                    "min": "1",
                    "max": "10",
                }
            ),
        }


class AlignmentPracticeForm(forms.ModelForm):
    class Meta:
        model = HealingLog
        fields = [
            "stage",
            "entry",
            "alignment_action",
            "stop_action",
            "continue_action",
            "awareness_practice",
            "challenge_situation",
            "response_plan",
        ]
        widgets = {
            "stage": forms.HiddenInput(),
            "entry": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "What are you learning? What will you do based on that?",
                }
            ),
            "alignment_action": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What will you do based on that?",
                }
            ),
            "stop_action": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What will you do less of?",
                }
            ),
            "continue_action": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What will you keep doing?",
                }
            ),
            "awareness_practice": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What do you want to keep in mind today?",
                }
            ),
            "challenge_situation": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What might get in the way?",
                }
            ),
            "response_plan": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What will you do when that happens?",
                }
            ),
        }


class ClarityFlowForm(forms.ModelForm):
    class Meta:
        model = HealingLog
        fields = [
            "stage",
            "entry",
            "understanding",
            "surprise",
            "perspective_shift",
            "illusion_released",
            "clarity_statement",
            "remember_later",
            "gratitude",
        ]
        widgets = {
            "stage": forms.HiddenInput(),
            "entry": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "What are you learning? What surprised you?",
                }
            ),
            "understanding": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What are you learning?",
                }
            ),
            "surprise": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What surprised you?",
                }
            ),
            "perspective_shift": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What looks different now?",
                }
            ),
            "illusion_released": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What assumption no longer fits?",
                }
            ),
            "clarity_statement": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What became clearer?",
                }
            ),
            "remember_later": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What do you want to remember from this?",
                }
            ),
            "gratitude": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What are you glad about right now? (Optional)",
                }
            ),
        }


class InsightCheckForm(forms.ModelForm):
    class Meta:
        model = InsightCheck
        fields = [
            "key_understanding",
            "meaningful_understanding",
            "understanding_changes",
            "supporting_observation",
            "practical_application",
            "next_step",
            "personal_principle",
            "feels_relevant",
            "supported_by_experience",
            "helpful_in_daily_life",
            "useful_under_stress",
            "worth_revisiting",
            "worth_practicing",
        ]
        widgets = {
            "key_understanding": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 6,
                    "placeholder": "What stands out most from this?",
                }
            ),
            "meaningful_understanding": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What still feels important after thinking about it?",
                }
            ),
            "understanding_changes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Did anything become clearer or different as you reflected?",
                }
            ),
            "supporting_observation": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What experience supports this?",
                }
            ),
            "practical_application": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "How could you use this in daily life?",
                }
            ),
            "next_step": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What is one thing you could do next?",
                }
            ),
            "personal_principle": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 6,
                    "placeholder": "Is there a simple thing you want to remember from this?",
                }
            ),
        }
