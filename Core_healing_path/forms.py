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
        label="What area of life is creating the tension?",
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
        label="Where do you feel this tension?",
        choices=BODY_LOCATION_CHOICES,
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    observation_response = forms.CharField(
        label="What happens when you simply observe this tension for a moment?",
        max_length=1000,
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Notice what arises without trying to change it...",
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
                    "placeholder": "What tension is present right now? Pause. Observe before explaining. Notice what is present without trying to fix it.",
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
        label="Awareness Type",
        choices=[
            ("", "Select type..."),
            ("thought", "This is thought"),
            ("emotion", "This is emotion"),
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
                    "placeholder": "What do you notice right now? What thoughts are appearing? What emotions are present? What seems urgent? What are you trying to avoid? What are you trying to control? Can you observe this experience without changing it?",
                }
            ),
        }


class BeliefAnchorForm(forms.ModelForm):
    limiting_belief = forms.CharField(
        label="Limiting Belief",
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
                    "placeholder": "What belief might be connected to this experience? What assumption are you making? Where did this belief come from? How has this belief influenced your decisions? Does this belief still serve you? What might change if you questioned this belief?",
                }
            ),
            "custom_affirmation": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Write your custom affirmation...",
                }
            ),
            "reframe": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "If this belief no longer controlled the situation, what perspective would become possible?",
                }
            ),
        }


class ThoughtAnalyzerForm(forms.ModelForm):
    thought_pattern_type = forms.ChoiceField(
        label="Thought Pattern Type",
        choices=THOUGHT_PATTERN_TYPE_CHOICES,
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    thought_value = forms.ChoiceField(
        label="Thought Value",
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
                    "placeholder": "What thought keeps repeating? How strong does this thought feel? What emotion strengthens this thought? What evidence seems to support this thought? What evidence challenges this thought? What happens if you do not follow this thought? What is the thought trying to make you do? What would happen if this thought was allowed to exist without action?",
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
                    "placeholder": "What understanding emerged during this session? What action is aligned with that understanding?",
                }
            ),
            "alignment_action": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What action is aligned with that understanding?",
                }
            ),
            "stop_action": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What action will you stop doing?",
                }
            ),
            "continue_action": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What action will you continue doing?",
                }
            ),
            "awareness_practice": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What awareness will you return to today?",
                }
            ),
            "challenge_situation": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "What situation may challenge this understanding?",
                }
            ),
            "response_plan": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "How will you respond when that situation appears?",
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
                    "placeholder": "What understanding emerged? What surprised you?",
                }
            ),
            "understanding": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What understanding emerged?",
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
                    "placeholder": "What changed in how you see this situation?",
                }
            ),
            "illusion_released": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What illusion lost power today?",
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
                    "placeholder": "What will you remember from this session?",
                }
            ),
            "gratitude": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What are you grateful for after this reflection? (Optional)",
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
                    "placeholder": "What understanding stands out most from this reflection session?",
                }
            ),
            "meaningful_understanding": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Which understanding still feels meaningful after reflection?",
                }
            ),
            "understanding_changes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Did any understanding become clearer, weaker, or different as you reflected?",
                }
            ),
            "supporting_observation": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What experience or observation supports this understanding?",
                }
            ),
            "practical_application": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "How can you apply this understanding in daily life?",
                }
            ),
            "next_step": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What action would reflect this understanding?",
                }
            ),
            "personal_principle": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 6,
                    "placeholder": "Is there a simple principle you would like to remember from this reflection?",
                }
            ),
        }
