from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import DetailView, ListView

from ..models import Connection, Review, User


class MemberProfileView(LoginRequiredMixin, DetailView):
    """Shows a member's profile while keeping the viewer as the template's user."""

    model = User
    context_object_name = "member"
    template_name = "skill_matchmaker/member_profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # None when there is no request or connection between the viewer and this member
        context["connection"] = Connection.objects.between(self.request.user, self.object).first()
        context["reputation"] = Review.reputation_of(self.object)
        return context


class SearchMembersView(LoginRequiredMixin, ListView):
    """Lists other members whose name matches the search, 20 per page."""

    context_object_name = "members"
    paginate_by = 20
    template_name = "skill_matchmaker/search_members.html"

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()
        return (
            User.objects.search_by_name(self.query)
            .exclude(pk=self.request.user.pk)
            .order_by("last_name", "first_name", "pk")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.query
        return context
