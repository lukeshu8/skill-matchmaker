from django.conf import settings
from django.db import models

from .skill import Skill


class EventRequest(models.Model):
    """A member asking another member to host an event for a skill they offer."""

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_requests_sent",
    )
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_requests_received",
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="event_requests",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]  # Newest requests first
        constraints = [
            # A request is waiting until the host dismisses it, so only one can exist at a time
            models.UniqueConstraint(
                fields=["requester", "host", "skill"],
                name="one_waiting_event_request_per_skill",
                violation_error_message="You already asked this member to host this skill.",
            ),
            models.CheckConstraint(
                condition=~models.Q(requester=models.F("host")),
                name="no_self_event_request",
                violation_error_message="You can't ask yourself to host an event.",
            ),
        ]

    def __str__(self):
        return f"{self.requester} asked {self.host} to host {self.skill}"
