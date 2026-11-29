from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, UpdateView
from django.views.generic.edit import FormMixin

from ..forms.comments import CommentForm, ReplyForm
from ..forms.posts import PostForm
from ..models import Comment, Post


class PostDetailView(LoginRequiredMixin, FormMixin, DetailView):
    """Shows a post with its comments and a form to add one."""

    model = Post
    form_class = CommentForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["reaction_list"] = self.object.reaction_summary(self.request.user)
        context["reaction_next_url"] = self.object.get_absolute_url()
        reply_target = getattr(self, "reply_target", None)
        bound_reply = context["form"] if reply_target else None
        if reply_target:
            context["form"] = CommentForm()
        open_thread = (
            str(reply_target.parent_id or reply_target.pk)
            if reply_target
            else self.request.GET.get("thread")
        )
        comments = list(self.object.comments.select_related("author").prefetch_related("reactions"))
        by_id = {comment.pk: comment for comment in comments}
        for comment in comments:
            comment.thread_replies = []
            comment.thread_open = str(comment.pk) == open_thread
            comment.reaction_list = comment.reaction_summary(self.request.user)
            comment.reply_form = (
                bound_reply
                if reply_target and comment.pk == reply_target.pk
                else ReplyForm(auto_id=f"id_reply_{comment.pk}_%s")
            )
        for comment in comments:
            if comment.parent_id:
                by_id[comment.parent_id].thread_replies.append(comment)
        context["comments"] = [comment for comment in comments if comment.parent_id is None]
        return context

    def post(self, request, *args, **kwargs):
        # DetailView only handles GET, so load the post before handling the comment form
        self.object = self.get_object()
        form = self.get_form()
        if form.is_valid():
            return self.form_valid(form)
        return self.form_invalid(form)

    def form_valid(self, form):
        form.instance.post = self.object
        form.instance.author = self.request.user
        self.saved_comment = form.save()
        return super().form_valid(form)

    def get_success_url(self):
        # Redirecting means refreshing the page won't post the comment twice
        if self.saved_comment.parent_id:
            return self.saved_comment.get_absolute_url()
        return self.object.get_absolute_url()


class ReplyView(PostDetailView):
    """Adds a reply under the original top-level comment, even when replying to a reply."""

    form_class = ReplyForm
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        self.reply_target = get_object_or_404(
            Comment.objects.select_related("parent"),
            pk=kwargs["comment_pk"],
            post_id=kwargs["pk"],
        )
        return super().post(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["auto_id"] = f"id_reply_{self.reply_target.pk}_%s"
        return kwargs

    def form_valid(self, form):
        form.instance.parent = self.reply_target.parent or self.reply_target
        return super().form_valid(form)


class PostDeleteView(LoginRequiredMixin, DeleteView):
    model = Post
    success_url = reverse_lazy("home")

    def get_queryset(self):
        return Post.objects.filter(author=self.request.user)


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class PostUpdateView(LoginRequiredMixin, UpdateView):
    model = Post
    form_class = PostForm

    def get_queryset(self):
        return Post.objects.filter(author=self.request.user)
