from django.conf import settings
from django.db import models
from django.urls import reverse


class PostManager(models.Manager):
    def search_by_title(self, text: str):
        """Posts whose title contains each word of the text."""
        words = text.split()
        if not words:
            return self.none()

        posts = self.all()
        for word in words:
            posts = posts.filter(title__icontains=word)
        return posts


class Post(models.Model):
    """A post a user writes. Comments, events, and reactions build upon this class."""

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="posts",
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PostManager()

    class Meta:
        ordering = ["-created_at"]  # posts come back sorted by newest first

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("post_detail", args=[self.pk])

    def add_comment(self, author, content: str):
        """Saves a top-level comment on this post. Raises ValidationError if it isn't valid."""
        return self._save_comment(author, content, parent=None)

    def add_reply(self, target, author, content: str):
        """Saves a reply under target's top-level comment, so threads stay one level deep."""
        return self._save_comment(author, content, parent=target.parent or target)

    def _save_comment(self, author, content, parent):
        from .comment import Comment  # local import avoids circular import

        comment = Comment(post=self, author=author, parent=parent, content=content)
        comment.full_clean()
        comment.save()
        return comment

    def reaction_summary(self, user):
        from .reaction import Reaction  # local import avoids circular import

        counts = dict(self.reactions.values_list("emoji").annotate(models.Count("id")))
        picked = self.reactions.filter(user=user).values_list("emoji", flat=True).first()
        return [
            {
                "value": value,
                "label": label,
                "count": counts.get(value, 0),
                "picked": value == picked,
            }
            for value, label in Reaction.Emoji.choices
        ]
