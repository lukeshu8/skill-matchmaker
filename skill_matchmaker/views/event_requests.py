from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views import View
from django.views.generic import ListView
from django.views.generic.detail import SingleObjectMixin


class EventRequestsView(LoginRequiredMixin, ListView):
    """Lists the requests other members sent asking the logged-in user to host an event."""

    context_object_name = "event_requests"
    template_name = "skill_matchmaker/event_requests.html"

    def get_queryset(self):
        return self.request.user.event_requests_received.select_related("requester", "skill")


class DismissEventRequestView(LoginRequiredMixin, SingleObjectMixin, View):
    """Removes a request sent to the logged-in user. Only allows POST."""

    def get_queryset(self):
        # get_object() looks up the URL's pk only in these rows, so other requests return 404
        return self.request.user.event_requests_received.all()

    def post(self, request, *args, **kwargs):
        self.get_object().delete()
        return redirect("event_requests")
