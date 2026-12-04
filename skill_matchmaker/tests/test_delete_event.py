from datetime import timedelta

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from skill_matchmaker.models import (
    RSVP,
    CampusLocation,
    Comment,
    Event,
    Post,
    Reaction,
    Review,
    Skill,
    User,
)


class DeleteEventTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(email="host@example.com", password="test-pass")
        self.attendee = User.objects.create_user(email="attendee@example.com", password="test-pass")
        self.skill = Skill.objects.create(name="Guitar", category="Music")
        self.location = CampusLocation.objects.create(building="Milner Library", room="201")
        self.event = Event.objects.create(
            author=self.host,
            title="Guitar basics",
            content="Bring a guitar.",
            starts_at=timezone.now() - timedelta(days=1),
            skill=self.skill,
            location=self.location,
        )
        self.rsvp = RSVP.objects.create(event=self.event, user=self.attendee)
        self.review = Review.objects.create(event=self.event, reviewer=self.attendee, rating=5)
        self.comment = self.event.add_comment(self.attendee, "Thanks for the lesson!")
        self.reply = self.event.add_reply(self.comment, self.host, "You're welcome.")
        Reaction.objects.create(post=self.event, user=self.attendee, emoji=Reaction.Emoji.HEART)
        Reaction.objects.create(comment=self.reply, user=self.attendee, emoji=Reaction.Emoji.HEART)
        self.url = reverse("delete_post", args=[self.event.pk])
        self.client.force_login(self.host)

    def test_host_sees_delete_link_and_confirmation_without_losing_data(self):
        response = self.client.get(self.event.get_absolute_url())
        self.assertContains(response, f'href="{self.url}">Delete event</a>')

        response = self.client.get(self.url)
        self.assertContains(response, "<h1>Delete this event?</h1>", html=True)
        self.assertContains(response, "Are you sure?")
        self.assertContains(response, "RSVPs, reviews, comments, and reactions")
        self.assertContains(response, "Guitar basics")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, f'href="{self.event.get_absolute_url()}">Cancel</a>')
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
        self.assertTrue(RSVP.objects.filter(pk=self.rsvp.pk).exists())
        self.assertTrue(Review.objects.filter(pk=self.review.pk).exists())
        self.assertEqual(Comment.objects.filter(post=self.event).count(), 2)
        self.assertEqual(Reaction.objects.count(), 2)

    def test_cancel_returns_to_event_without_deleting_it(self):
        self.client.get(self.url)
        response = self.client.get(self.event.get_absolute_url())
        self.assertContains(response, "Guitar basics")
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
        self.assertTrue(RSVP.objects.filter(pk=self.rsvp.pk).exists())

    def test_confirming_deletes_event_and_related_data_but_keeps_other_records(self):
        other_event = Event.objects.create(
            author=self.host,
            title="Another lesson",
            content="Keep this event.",
            starts_at=timezone.now() + timedelta(days=1),
            skill=self.skill,
            location=self.location,
        )
        other_rsvp = RSVP.objects.create(event=other_event, user=self.attendee)
        other_comment = other_event.add_comment(self.attendee, "See you there.")
        other_reaction = Reaction.objects.create(
            post=other_event, user=self.attendee, emoji=Reaction.Emoji.HEART
        )

        response = self.client.post(self.url)
        self.assertRedirects(response, reverse("home"))
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())
        self.assertFalse(Post.objects.filter(pk=self.event.pk).exists())
        self.assertFalse(RSVP.objects.filter(pk=self.rsvp.pk).exists())
        self.assertFalse(Review.objects.filter(pk=self.review.pk).exists())
        self.assertFalse(Comment.objects.filter(pk__in=[self.comment.pk, self.reply.pk]).exists())
        self.assertEqual(list(Reaction.objects.all()), [other_reaction])
        self.assertTrue(Event.objects.filter(pk=other_event.pk).exists())
        self.assertTrue(RSVP.objects.filter(pk=other_rsvp.pk).exists())
        self.assertTrue(Comment.objects.filter(pk=other_comment.pk).exists())
        self.assertEqual(User.objects.count(), 2)
        self.assertTrue(Skill.objects.filter(pk=self.skill.pk).exists())
        self.assertTrue(CampusLocation.objects.filter(pk=self.location.pk).exists())
        self.assertNotContains(self.client.get(reverse("home")), "Guitar basics")
        self.assertNotContains(self.client.get(self.host.get_absolute_url()), "Guitar basics")
        self.assertEqual(self.client.get(self.event.get_absolute_url()).status_code, 404)

    def test_non_host_cannot_see_link_or_delete_by_get_or_post(self):
        self.client.force_login(self.attendee)
        self.assertNotContains(self.client.get(self.event.get_absolute_url()), self.url)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
        self.assertTrue(RSVP.objects.filter(pk=self.rsvp.pk).exists())

    def test_logged_out_get_and_post_require_login(self):
        self.client.logout()
        for response in (self.client.get(self.url), self.client.post(self.url)):
            self.assertRedirects(response, f"{reverse('login')}?next={self.url}")
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_post_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.host)
        client.get(self.url)
        self.assertEqual(client.post(self.url).status_code, 403)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
        response = client.post(self.url, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value})
        self.assertRedirects(response, reverse("home"))
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())

    def test_missing_or_already_deleted_event_returns_not_found(self):
        self.event.delete()
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url).status_code, 404)
