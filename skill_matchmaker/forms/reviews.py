from django import forms

from ..models import Review


class ReviewForm(forms.ModelForm):
    """Lets someone who RSVP'd rate an event's host from 1 to 5 stars."""

    class Meta:
        model = Review
        fields = ["rating", "comment"]
        widgets = {
            "rating": forms.RadioSelect,
            "comment": forms.Textarea(attrs={"rows": 3}),
        }
