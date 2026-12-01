from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import Post, User


class SharePostTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="person@example.com", password="test-password")
        self.other = User.objects.create_user(email="other@example.com", password="test-password")
        self.post = Post.objects.create(author=self.user, title="Mine", content="Content")
        self.other_post = Post.objects.create(author=self.other, title="Theirs", content="Content")
        self.client.force_login(self.user)

    def share_url(self, post):
        # The test client's host is "testserver"
        return f"http://testserver{post.get_absolute_url()}"

    def test_home_page_has_share_button_for_each_post(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'class="share-button"', count=2)
        self.assertContains(response, f'data-share-url="{self.share_url(self.post)}"')
        self.assertContains(response, f'data-share-url="{self.share_url(self.other_post)}"')

    def test_post_page_has_share_button(self):
        response = self.client.get(self.post.get_absolute_url())
        self.assertContains(response, 'class="share-button"', count=1)
        self.assertContains(response, f'data-share-url="{self.share_url(self.post)}"')

    def test_can_share_another_members_post(self):
        response = self.client.get(self.other_post.get_absolute_url())
        self.assertContains(response, f'data-share-url="{self.share_url(self.other_post)}"')

    def test_share_url_is_a_full_link(self):
        response = self.client.get(reverse("home"))
        url = response.context["posts"][0].share_url
        self.assertTrue(url.startswith("http://testserver/"))
        self.assertTrue(url.endswith(response.context["posts"][0].get_absolute_url()))

    def test_share_url_uses_https_when_request_is_secure(self):
        response = self.client.get(self.post.get_absolute_url(), secure=True)
        self.assertEqual(
            response.context["share_url"], f"https://testserver{self.post.get_absolute_url()}"
        )

    def test_share_button_does_not_submit_a_form(self):
        response = self.client.get(self.post.get_absolute_url())
        self.assertContains(response, '<button type="button" class="share-button"')

    def test_page_loads_share_script(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'src="/static/skill_matchmaker/share.js"')
        self.assertContains(response, 'role="status"')

    def test_share_script_copies_link_and_shows_message(self):
        path = finders.find("skill_matchmaker/share.js")
        self.assertIsNotNone(path)
        with open(path, encoding="utf-8") as file:
            script = file.read()
        self.assertIn("navigator.clipboard", script)
        self.assertIn("Link copied", script)

    def test_shared_link_opens_the_post(self):
        # Someone who receives the link and is logged in can open it
        self.client.force_login(self.other)
        response = self.client.get(self.share_url(self.post))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mine")

    def test_shared_link_sends_logged_out_user_to_login(self):
        self.client.logout()
        response = self.client.get(self.post.get_absolute_url())
        self.assertRedirects(response, f"{reverse('login')}?next={self.post.get_absolute_url()}")

    def test_home_page_without_posts_has_no_share_button(self):
        Post.objects.all().delete()
        response = self.client.get(reverse("home"))
        self.assertNotContains(response, 'class="share-button"')
