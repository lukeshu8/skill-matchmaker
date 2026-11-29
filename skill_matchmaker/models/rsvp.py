from django.conf import settings
from django.db import models

from .event import Event


class RSVP(models.Model):
    """A user saying they'll go to an event."""

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="rsvps",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="rsvps",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "RSVP"
        ordering = ["created_at"]  # The first person to RSVP is listed first
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"],
                name="one_rsvp_per_user_per_event",
            ),
        ]

    def __str__(self):
        return f"{self.user} RSVP'd to {self.event}"

    @classmethod
    def toggle(cls, event, user):
        """RSVP the user to the event, or cancel their RSVP if they already have one."""
        rsvp = cls.objects.filter(event=event, user=user).first()
        if rsvp is None:
            cls.objects.create(event=event, user=user)
        else:
            rsvp.delete()
