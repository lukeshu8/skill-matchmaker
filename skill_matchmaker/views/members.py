from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.views.generic import DetailView, ListView

from ..forms.event_requests import EventRequestForm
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

        if self.object != self.request.user:
            # RequestEventView passes in a form with errors; otherwise start with an empty one
            form = kwargs.get("form") or EventRequestForm(
                requester=self.request.user, host=self.object
            )
            context["form"] = form
            # Only show the form when the member offers at least one skill
            context["can_request_event"] = form.fields["skill"].queryset.exists()
            context["waiting_requests"] = self.request.user.event_requests_sent.filter(
                host=self.object
            ).select_related("skill")

        return context


class RequestEventView(MemberProfileView):
    """Asks a member to host an event for one of their skills. Only allows POST."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()  # 404 if the member doesn't exist
        if self.object == request.user:
            return HttpResponseForbidden()

        form = EventRequestForm(request.POST, requester=request.user, host=self.object)
        if not form.is_valid():
            # Show the profile again with the form's error message
            return self.render_to_response(self.get_context_data(form=form))

        request.user.event_requests_sent.create(host=self.object, skill=form.cleaned_data["skill"])
        # Redirecting means refreshing the page won't send the request twice
        return redirect(self.object)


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
