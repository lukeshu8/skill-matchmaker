from abc import ABC, abstractmethod
from urllib.parse import urlencode

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import QuerySet
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import ListView

from ..models import Post, User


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


class _PostTab(_SearchTab):
    label = "Posts"
    url_name = "search_posts"

    def results(self, query: str, user) -> QuerySet:
        # pk breaks ties so a post can't show up on two pages
        return (
            Post.objects.search_by_title(query)
            .select_related("author")
            .order_by("-created_at", "-pk")
        )


_MEMBERS = _MemberTab()
_POSTS = _PostTab()
# The first tab is the default
_TABS = (_MEMBERS, _POSTS)


class SearchResultsView(LoginRequiredMixin, ListView):
    """Lists one tab's results, 20 per page, under a tab bar that counts every tab."""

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
                "count": tab.results(self.query, self.request.user).count(),
                "is_current": tab.url_name == self.tab.url_name,
            }
            for tab in _TABS
        ]
        return context


class SearchMembersView(SearchResultsView):
    tab = _MEMBERS
    context_object_name = "members"
    template_name = "skill_matchmaker/search_members.html"


class SearchPostsView(SearchResultsView):
    tab = _POSTS
    context_object_name = "posts"
    template_name = "skill_matchmaker/search_posts.html"


class SearchView(LoginRequiredMixin, View):
    """Opens the first tab with results, or the default tab when none have any."""

    def get(self, request):
        query = request.GET.get("q", "").strip()
        tab = self._first_tab_with_results(query, request.user)
        return redirect(tab.url(query))

    def _first_tab_with_results(self, query: str, user) -> _SearchTab:
        # Search for the first tab with results
        for tab in _TABS:
            if tab.results(query, user).exists():
                return tab
        # No tab has results, return the first tab
        return _TABS[0]
