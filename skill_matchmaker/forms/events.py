from django import forms
from django.utils import timezone

from ..models import Event


class EventForm(forms.ModelForm):
    """Edits an event's post fields and meeting details together."""

    class Meta:
        model = Event
        fields = ["title", "content", "starts_at", "skill", "location", "meeting_link"]
        labels = {"starts_at": "Start date and time"}
        widgets = {
            "starts_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
        }
        help_texts = {
            "location": "Choose a campus location, enter a meeting link, or both.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[
            "starts_at"
        ].help_text = f"Enter the time in {timezone.get_current_timezone_name()}."
