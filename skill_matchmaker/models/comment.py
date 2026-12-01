from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from .post import Post


class Comment(models.Model):
    """A comment a user writes on a post."""

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="comments",
    )
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "pk"]  # Oldest first, including replies within a thread

    def __str__(self):
        return f"Comment by {self.author or 'Deleted user'} on {self.post}"

    def get_absolute_url(self):
        url = reverse("post_detail", args=[self.post_id])
        return f"{url}?thread={self.parent_id or self.pk}#comment-{self.pk}"

    def clean(self):
        super().clean()
        if self.parent_id:
            if self.pk and self.replies.exists():
                raise ValidationError({"parent": "A comment with replies can't become a reply."})
            if self.parent_id == self.pk or self.parent.parent_id:
                raise ValidationError({"parent": "Replies must belong to a top-level comment."})
            if self.parent.post_id != self.post_id:
                raise ValidationError({"parent": "A reply must belong to the same post."})

    def reaction_summary(self, user):
        from .reaction import Reaction

        # Iterate the prefetched reactions so a thread doesn't query once per comment.
        counts = dict.fromkeys(Reaction.Emoji.values, 0)
        picked = None
        for reaction in self.reactions.all():
            counts[reaction.emoji] += 1
            if reaction.user_id == user.pk:
                picked = reaction.emoji
        return [
            {"value": value, "label": label, "count": counts[value], "picked": value == picked}
            for value, label in Reaction.Emoji.choices
        ]
