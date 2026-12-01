from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from skill_matchmaker.models import EventRequest, Skill, User, UserSkill


class EventRequestTestCase(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(
            email="host@example.com", first_name="Hana", last_name="Host"
        )
        self.asker = User.objects.create_user(
            email="asker@example.com", first_name="Ari", last_name="Asker"
        )
        self.other = User.objects.create_user(email="other@example.com")
        self.guitar = Skill.objects.create(name="Guitar", category="Music")
        self.python = Skill.objects.create(name="Python", category="Technology")
        self.cooking = Skill.objects.create(name="Cooking", category="Life skills")
        UserSkill.objects.create(
            user=self.host, skill=self.guitar, skill_type=UserSkill.SkillType.OFFERED
        )
        UserSkill.objects.create(
            user=self.host, skill=self.python, skill_type=UserSkill.SkillType.OFFERED
        )
        # The host wants to learn cooking, so it can't be requested
        UserSkill.objects.create(
            user=self.host, skill=self.cooking, skill_type=UserSkill.SkillType.SOUGHT
        )
        self.profile_url = reverse("member_profile", args=[self.host.pk])
        self.request_url = reverse("request_event", args=[self.host.pk])

    def make_request(self, requester=None, skill=None):
        return EventRequest.objects.create(
            requester=requester or self.asker, host=self.host, skill=skill or self.guitar
        )


class EventRequestModelTests(EventRequestTestCase):
    def test_str(self):
        self.assertEqual(
            str(self.make_request()), "asker@example.com asked host@example.com to host Guitar"
        )

    def test_blocks_duplicate_request(self):
        self.make_request()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_request()

    def test_blocks_self_request(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            EventRequest.objects.create(requester=self.host, host=self.host, skill=self.guitar)


class RequestEventFormTests(EventRequestTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.asker)

    def test_profile_shows_form_with_offered_skills_only(self):
        response = self.client.get(self.profile_url)
        self.assertContains(response, "Request event")
        choices = list(response.context["form"].fields["skill"].queryset)
        self.assertEqual(choices, [self.guitar, self.python])

    def test_sends_request(self):
        response = self.client.post(self.request_url, {"skill": self.guitar.pk})
        self.assertRedirects(response, self.profile_url)
        request = EventRequest.objects.get()
        self.assertEqual(
            (request.requester, request.host, request.skill), (self.asker, self.host, self.guitar)
        )
        self.assertContains(self.client.get(self.profile_url), "Waiting for a reply:")

    def test_cannot_request_same_skill_while_waiting(self):
        self.make_request()
        response = self.client.post(self.request_url, {"skill": self.guitar.pk})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "You already asked this member to host this skill.")
        self.assertEqual(EventRequest.objects.count(), 1)

    def test_can_request_a_different_skill(self):
        self.make_request()
        self.client.post(self.request_url, {"skill": self.python.pk})
        self.assertEqual(EventRequest.objects.count(), 2)

    def test_can_request_again_after_dismissal(self):
        self.make_request().delete()
        self.client.post(self.request_url, {"skill": self.guitar.pk})
        self.assertEqual(EventRequest.objects.count(), 1)

    def test_other_members_can_request_same_skill(self):
        self.make_request(requester=self.other)
        self.client.post(self.request_url, {"skill": self.guitar.pk})
        self.assertEqual(EventRequest.objects.count(), 2)

    def test_rejects_skill_the_member_does_not_offer(self):
        response = self.client.post(self.request_url, {"skill": self.cooking.pk})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(EventRequest.objects.exists())

    def test_no_form_on_own_profile(self):
        self.client.force_login(self.host)
        self.assertNotContains(self.client.get(self.profile_url), "Request event")
        response = self.client.post(self.request_url, {"skill": self.guitar.pk})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(EventRequest.objects.exists())

    def test_no_form_when_member_offers_nothing(self):
        response = self.client.get(reverse("member_profile", args=[self.other.pk]))
        self.assertNotContains(response, "Request event")

    def test_request_url_only_allows_post(self):
        self.assertEqual(self.client.get(self.request_url).status_code, 405)

    def test_unknown_member_returns_404(self):
        response = self.client.post(
            reverse("request_event", args=[999999]), {"skill": self.guitar.pk}
        )
        self.assertEqual(response.status_code, 404)

    def test_requires_login(self):
        self.client.logout()
        response = self.client.post(self.request_url, {"skill": self.guitar.pk})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(EventRequest.objects.exists())


class EventRequestsPageTests(EventRequestTestCase):
    def test_nav_links_to_page(self):
        self.client.force_login(self.host)
        self.assertContains(self.client.get(reverse("home")), f'href="{reverse("event_requests")}"')

    def test_host_sees_who_asked_and_which_skill(self):
        self.make_request()
        self.client.force_login(self.host)
        response = self.client.get(reverse("event_requests"))
        self.assertContains(response, "Ari Asker")
        self.assertContains(response, "<strong>Guitar</strong>")
        self.assertContains(response, f'href="/events/new/?skill={self.guitar.pk}"')
        self.assertContains(response, "Dismiss")

    def test_only_shows_requests_sent_to_you(self):
        self.make_request()
        self.client.force_login(self.asker)
        self.assertContains(self.client.get(reverse("event_requests")), "No event requests.")

    def test_dismiss_removes_request(self):
        request = self.make_request()
        self.client.force_login(self.host)
        response = self.client.post(reverse("dismiss_event_request", args=[request.pk]))
        self.assertRedirects(response, reverse("event_requests"))
        self.assertFalse(EventRequest.objects.exists())

    def test_cannot_dismiss_someone_elses_request(self):
        request = self.make_request()
        self.client.force_login(self.asker)
        response = self.client.post(reverse("dismiss_event_request", args=[request.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(EventRequest.objects.exists())

    def test_dismiss_only_allows_post(self):
        request = self.make_request()
        self.client.force_login(self.host)
        response = self.client.get(reverse("dismiss_event_request", args=[request.pk]))
        self.assertEqual(response.status_code, 405)
