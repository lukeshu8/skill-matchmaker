from django.conf import settings
from django.db import models, transaction

from .post import Post


class Reaction(models.Model):
    """An emoji a user picked on a post or comment (including replies)."""

    class Emoji(models.TextChoices):
        HEART = "heart", "❤️"
        THUMBS_UP = "thumbs_up", "👍"
        THUMBS_DOWN = "thumbs_down", "👎"
        LAUGH = "laugh", "😂"

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="reactions",
        null=True,
        blank=True,
    )
    comment = models.ForeignKey(
        "Comment",
        on_delete=models.CASCADE,
        related_name="reactions",
        null=True,
        blank=True,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reactions",
    )
    emoji = models.CharField(max_length=20, choices=Emoji.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # A user can react to a post once. To change emoji, update the existing reaction.
            models.UniqueConstraint(
                fields=["post", "user"],
                name="one_reaction_per_user_per_post",
            ),
            models.UniqueConstraint(
                fields=["comment", "user"],
                name="one_reaction_per_user_per_comment",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(post__isnull=False, comment__isnull=True)
                    | models.Q(post__isnull=True, comment__isnull=False)
                ),
                name="reaction_has_exactly_one_target",
            ),
        ]

    def __str__(self):
        return f"{self.get_emoji_display()} by {self.user} on {self.post or self.comment}"  # type: ignore

    @classmethod
    @transaction.atomic
    def toggle(cls, target, user, emoji):
        """Add, switch, or remove the user's reaction on a post or comment."""
        field = "post" if isinstance(target, Post) else "comment"
        reaction, created = cls.objects.select_for_update().get_or_create(
            **{field: target}, user=user, defaults={"emoji": emoji}
        )
        if created:
            return
        if reaction.emoji == emoji:
            reaction.delete()
        else:
            reaction.emoji = emoji
            reaction.save(update_fields=["emoji"])
