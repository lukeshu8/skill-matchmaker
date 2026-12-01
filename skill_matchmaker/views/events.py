from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.views import View
from django.views.generic.detail import SingleObjectMixin

from ..models import RSVP, Event


class RSVPView(LoginRequiredMixin, SingleObjectMixin, View):
    """RSVPs the logged-in user to an event, or cancels their RSVP."""

    model = Event

    def post(self, request, *args, **kwargs):
        event = self.get_object()  # 404 if the event doesn't exist

        # The host is going to their own event, so they can't RSVP
        if event.author == request.user:
            return HttpResponseForbidden()

        # RSVPs close when the event starts. The page shows that they're closed.
        if not event.has_started():
            RSVP.toggle(event, request.user)

        return redirect(event)
