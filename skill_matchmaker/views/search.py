from abc import ABC, abstractmethod
from urllib.parse import urlencode

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import QuerySet
from django.urls import reverse
from django.views.generic import ListView

from ..models import User


class _SearchTab(ABC):
    """One tab of search results. Views and the tab bar depend only on this interface."""

    label: str
    url_name: str

    @abstractmethod
    def results(self, query: str, user) -> QuerySet: ...

    def url(self, query: str) -> str:
        return f"{reverse(self.url_name)}?{urlencode({'q': query})}"


class _MemberTab(_SearchTab):
    label = "Members"
    url_name = "search_members"

    def results(self, query: str, user) -> QuerySet:
        return (
            User.objects.search_by_name(query)
            .exclude(pk=user.pk)
            .order_by("last_name", "first_name", "pk")
        )


_MEMBERS = _MemberTab()
# The first tab is the default
_TABS = (_MEMBERS,)


class SearchResultsView(LoginRequiredMixin, ListView):
    """Lists one tab's results, 20 per page, under a tab bar of every tab."""

    tab: _SearchTab
    paginate_by = 20

    @property
    def query(self) -> str:
        return self.request.GET.get("q", "").strip()

    def get_queryset(self):
        return self.tab.results(self.query, self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.query
        context["tabs"] = [
            {
                "label": tab.label,
                "url": tab.url(self.query),
                "is_current": tab.url_name == self.tab.url_name,
            }
            for tab in _TABS
        ]
        return context


class SearchMembersView(SearchResultsView):
    tab = _MEMBERS
    context_object_name = "members"
    template_name = "skill_matchmaker/search_members.html"
