from django.conf import settings
from django.db import models

from .event import Event


class Review(models.Model):
    """A rating that someone who RSVP'd gives an event's host after the event."""

    class Rating(models.IntegerChoices):
        ONE = 1, "1 star"
        TWO = 2, "2 stars"
        THREE = 3, "3 stars"
        FOUR = 4, "4 stars"
        FIVE = 5, "5 stars"

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews_written",
    )
    rating = models.PositiveSmallIntegerField(choices=Rating.choices)
    comment = models.TextField(blank=True)  # Optional
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]  # Newest reviews first
        constraints = [
            models.UniqueConstraint(
                fields=["event", "reviewer"],
                name="one_review_per_user_per_event",
                violation_error_message="You already reviewed this event.",
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="review_rating_1_to_5",
                violation_error_message="Pick a rating from 1 to 5 stars.",
            ),
        ]

    def __str__(self):
        return f"{self.get_rating_display()} from {self.reviewer} on {self.event}"  # type: ignore

    @classmethod
    def reputation_of(cls, host):
        """The host's average rating and number of reviews across all their events."""
        return cls.objects.filter(event__author=host).aggregate(
            average=models.Avg("rating"),
            count=models.Count("id"),
        )
