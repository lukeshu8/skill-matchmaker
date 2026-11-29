from django.forms import ModelForm

from ..models import Comment


class CommentForm(ModelForm):
    """Lets a user write a comment on a post."""

    class Meta:
        model = Comment
        fields = ["content"]
        # The form strips spaces, so a comment of only spaces is blank too
        error_messages = {"content": {"required": "Enter a comment"}}


class ReplyForm(CommentForm):
    class Meta(CommentForm.Meta):
        labels = {"content": "Your reply"}
        error_messages = {"content": {"required": "Enter a reply"}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["content"].widget.attrs["rows"] = 3
