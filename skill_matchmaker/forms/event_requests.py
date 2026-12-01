from django import forms

from ..models import Skill, UserSkill


class EventRequestForm(forms.Form):
    """Lets a member ask another member to host an event for one of the skills they offer."""

    skill = forms.ModelChoiceField(queryset=Skill.objects.none())

    def __init__(self, *args, requester, host, **kwargs):
        super().__init__(*args, **kwargs)
        self.requester = requester
        self.host = host

        # Only the skills the host can teach
        self.fields["skill"].queryset = Skill.objects.filter(
            user_skills__user=host,
            user_skills__skill_type=UserSkill.SkillType.OFFERED,
        )

    def clean_skill(self):
        skill = self.cleaned_data["skill"]

        # A request is waiting until the host dismisses it
        if self.requester.event_requests_sent.filter(host=self.host, skill=skill).exists():
            raise forms.ValidationError(
                "You already asked this member to host this skill. Wait for them to respond."
            )

        return skill
