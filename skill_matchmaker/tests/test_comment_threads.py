from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from skill_matchmaker.models import Comment, Post, Reaction, User


class CommentThreadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(email="author@ilstu.edu")
        cls.reader = User.objects.create_user(email="reader@ilstu.edu")
        cls.post = Post.objects.create(author=cls.author, title="Guitar", content="Let's practice")
        cls.comment = Comment.objects.create(
            post=cls.post, author=cls.author, content="Which chords?"
        )

    def setUp(self):
        self.client.force_login(self.reader)
        self.url = reverse("reply_comment", args=[self.post.pk, self.comment.pk])

    def test_reply_is_saved_with_current_author_and_parent_and_thread_reopens(self):
        response = self.client.post(
            self.url,
            {"content": "  C and G  ", "author": self.author.pk, "parent": "99999"},
        )
        reply = Comment.objects.exclude(pk=self.comment.pk).get()
        self.assertEqual(
            (reply.parent, reply.post, reply.author), (self.comment, self.post, self.reader)
        )
        self.assertEqual(reply.content, "C and G")
        self.assertRedirects(response, reply.get_absolute_url())
        page = self.client.get(response.url)
        self.assertContains(page, '<details class="comment-replies" open>', html=False)
        self.assertContains(page, f'id="comment-{reply.pk}"')

    def test_reply_to_reply_stays_under_original_comment(self):
        first = Comment.objects.create(
            post=self.post, parent=self.comment, author=self.reader, content="C and G"
        )
        response = self.client.post(
            reverse("reply_comment", args=[self.post.pk, first.pk]),
            {"content": "Sounds good"},
        )
        second = Comment.objects.get(content="Sounds good")
        self.assertEqual(second.parent, self.comment)
        self.assertFalse(first.replies.exists())
        self.assertRedirects(response, second.get_absolute_url())
        page = self.client.get(self.post.get_absolute_url())
        self.assertEqual([c.pk for c in page.context["comments"]], [self.comment.pk])
        self.assertEqual(
            [c.pk for c in page.context["comments"][0].thread_replies], [first.pk, second.pk]
        )
        self.assertContains(page, 'class="comment-replies"', count=1)
        self.assertContains(page, "<summary>2 replies</summary>", html=True)
        self.assertContains(page, f'id="comment-{first.pk}"', count=1)
        self.assertContains(page, f'id="comment-{second.pk}"', count=1)
        self.assertContains(page, f'id="id_reply_{first.pk}_content"', count=1)
        self.assertContains(page, f'id="id_reply_{second.pk}_content"', count=1)

    def test_blank_and_whitespace_replies_show_error_without_saving(self):
        for content in ("", "  \n\t  "):
            with self.subTest(content=content):
                response = self.client.post(self.url, {"content": content})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Enter a reply", count=1)
                self.assertContains(response, '<details class="reply-composer" open>')
                self.assertEqual(Comment.objects.count(), 1)
                self.assertFalse(response.context["form"].is_bound)
                # The error page is served from a POST-only reply URL. Post reactions
                # must return to the readable post page, not that submission endpoint.
                self.assertContains(
                    response,
                    f'<input type="hidden" name="next" value="{self.post.get_absolute_url()}">',
                    html=True,
                )
                self.assertContains(
                    response,
                    f'<form class="comment-form" method="post" action="{self.post.get_absolute_url()}">',
                )

    def test_blank_reply_to_reply_reopens_thread_and_correct_composer(self):
        reply = Comment.objects.create(
            post=self.post, parent=self.comment, author=self.reader, content="C and G"
        )
        response = self.client.post(
            reverse("reply_comment", args=[self.post.pk, reply.pk]), {"content": ""}
        )
        root = response.context["comments"][0]
        self.assertTrue(root.thread_open)
        self.assertFalse(root.reply_form.is_bound)
        self.assertTrue(root.thread_replies[0].reply_form.is_bound)
        self.assertContains(response, "Enter a reply")
        self.assertEqual(Comment.objects.count(), 2)

    def test_missing_comment_and_comment_from_another_post_are_404(self):
        other = Post.objects.create(author=self.author, title="Other", content="Other")
        for url in (
            reverse("reply_comment", args=[self.post.pk, 99999]),
            reverse("reply_comment", args=[other.pk, self.comment.pk]),
            reverse("reply_comment", args=[99999, self.comment.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url, {"content": "No"}).status_code, 404)
        self.assertEqual(Comment.objects.count(), 1)

    def test_reply_requires_login_post_and_csrf(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.reader)
        self.assertEqual(csrf_client.post(self.url, {"content": "No"}).status_code, 403)
        self.client.logout()
        response = self.client.post(self.url, {"content": "No"})
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")
        self.assertEqual(Comment.objects.count(), 1)

    def test_reply_content_is_escaped_and_survives_author_deletion(self):
        self.client.post(self.url, {"content": "<script>alert(1)</script>"})
        self.reader.delete()
        self.client.force_login(self.author)
        response = self.client.get(self.post.get_absolute_url())
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "Deleted user")
        self.assertEqual(Comment.objects.filter(parent=self.comment, author=None).count(), 1)

    def test_model_validation_rejects_nested_cross_post_and_self_parents(self):
        reply = Comment.objects.create(
            post=self.post, parent=self.comment, author=self.reader, content="Reply"
        )
        other = Post.objects.create(author=self.author, title="Other", content="Other")
        for post, parent in ((self.post, reply), (other, self.comment)):
            with self.subTest(post=post, parent=parent), self.assertRaises(ValidationError):
                Comment(post=post, parent=parent, author=self.reader, content="No").full_clean()
        self.comment.parent = self.comment
        with self.assertRaises(ValidationError):
            self.comment.full_clean()

    def test_query_count_does_not_grow_with_comments_replies_and_reactions(self):
        with CaptureQueriesContext(connection) as before:
            self.client.get(self.post.get_absolute_url())
        for index in range(6):
            comment = Comment.objects.create(
                post=self.post, author=self.reader, content=f"Comment {index}"
            )
            reply = Comment.objects.create(
                post=self.post, author=self.reader, parent=comment, content=f"Reply {index}"
            )
            Reaction.objects.create(comment=reply, user=self.reader, emoji="heart")
        with CaptureQueriesContext(connection) as after:
            response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(len(before), len(after))
        self.assertContains(response, "Reply 5")


class PostCommentMethodTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(email="author@ilstu.edu")
        cls.reader = User.objects.create_user(email="reader@ilstu.edu")
        cls.post = Post.objects.create(author=cls.author, title="Guitar", content="Let's practice")

    def test_add_comment_saves_a_top_level_comment_on_the_post(self):
        comment = self.post.add_comment(self.reader, "Which chords?")
        self.assertEqual(
            (comment.post, comment.author, comment.parent, comment.content),
            (self.post, self.reader, None, "Which chords?"),
        )
        self.assertEqual(list(self.post.comments.all()), [comment])

    def test_add_reply_puts_replies_to_replies_under_the_top_level_comment(self):
        comment = self.post.add_comment(self.author, "Which chords?")
        first = self.post.add_reply(comment, self.reader, "C and G")
        second = self.post.add_reply(first, self.author, "Sounds good")
        self.assertEqual((first.parent, second.parent), (comment, comment))
        self.assertEqual(list(comment.replies.all()), [first, second])

    def test_add_comment_and_add_reply_reject_blank_content_without_saving(self):
        comment = self.post.add_comment(self.author, "Which chords?")
        with self.assertRaises(ValidationError):
            self.post.add_comment(self.reader, "")
        with self.assertRaises(ValidationError):
            self.post.add_reply(comment, self.reader, "")
        self.assertEqual(list(self.post.comments.all()), [comment])

    def test_add_reply_rejects_a_comment_from_another_post(self):
        other = Post.objects.create(author=self.author, title="Piano", content="Scales")
        elsewhere = other.add_comment(self.author, "Which scales?")
        with self.assertRaises(ValidationError):
            self.post.add_reply(elsewhere, self.reader, "C major")
        self.assertFalse(self.post.comments.exists())


class CommentReactionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email="user@ilstu.edu")
        cls.other = User.objects.create_user(email="other@ilstu.edu")
        cls.post = Post.objects.create(author=cls.user, title="Post", content="Content")
        cls.comment = Comment.objects.create(post=cls.post, author=cls.user, content="Comment")
        cls.reply = Comment.objects.create(
            post=cls.post, parent=cls.comment, author=cls.other, content="Reply"
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_add_switch_remove_on_both_comments_and_replies(self):
        for target in (self.comment, self.reply):
            url = reverse("react_comment", args=[target.pk])
            with self.subTest(target=target):
                for emoji in Reaction.Emoji.values:
                    response = self.client.post(url, {"emoji": emoji})
                    self.assertRedirects(response, target.get_absolute_url())
                    reaction = target.reactions.get()
                    self.assertEqual(reaction.emoji, emoji)
                    self.assertIsNone(reaction.post_id)
                    self.assertEqual(reaction.user, self.user)
                self.client.post(url, {"emoji": emoji})
                self.assertFalse(target.reactions.exists())

    def test_counts_and_selection_are_separate_for_each_user_and_target(self):
        Reaction.objects.create(comment=self.comment, user=self.user, emoji="heart")
        Reaction.objects.create(comment=self.comment, user=self.other, emoji="heart")
        Reaction.objects.create(comment=self.reply, user=self.other, emoji="laugh")
        Reaction.objects.create(post=self.post, user=self.user, emoji="thumbs_up")
        response = self.client.get(self.post.get_absolute_url())
        root = response.context["comments"][0]
        self.assertEqual([r["count"] for r in root.reaction_list], [2, 0, 0, 0])
        self.assertEqual([r["picked"] for r in root.reaction_list], [True, False, False, False])
        reply = root.thread_replies[0]
        self.assertEqual([r["count"] for r in reply.reaction_list], [0, 0, 0, 1])
        self.assertFalse(any(r["picked"] for r in reply.reaction_list))
        for emoji in Reaction.Emoji.values:
            # One group on the post, one on the comment, and one on the reply.
            self.assertContains(response, f'name="emoji" value="{emoji}"', count=3)
        self.client.post(reverse("react_comment", args=[self.comment.pk]), {"emoji": "heart"})
        self.assertTrue(self.comment.reactions.filter(user=self.other, emoji="heart").exists())
        self.assertTrue(self.reply.reactions.filter(user=self.other, emoji="laugh").exists())
        self.assertEqual(self.post.reactions.get().emoji, "thumbs_up")

    def test_database_rejects_duplicate_reactions_and_invalid_targets(self):
        Reaction.objects.create(comment=self.comment, user=self.user, emoji="heart")
        invalid = [
            {"comment": self.comment, "user": self.user, "emoji": "laugh"},
            {"user": self.other, "emoji": "heart"},
            {"post": self.post, "comment": self.reply, "user": self.other, "emoji": "heart"},
        ]
        for fields in invalid:
            with (
                self.subTest(fields=fields),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                Reaction.objects.create(**fields)

    def test_invalid_or_missing_emoji_and_missing_comment_do_not_save(self):
        url = reverse("react_comment", args=[self.comment.pk])
        for data in ({"emoji": "banana"}, {}):
            self.assertEqual(self.client.post(url, data).status_code, 400)
        self.assertEqual(
            self.client.post(
                reverse("react_comment", args=[99999]), {"emoji": "heart"}
            ).status_code,
            404,
        )
        self.assertFalse(Reaction.objects.exists())

    def test_reaction_requires_login_post_and_csrf(self):
        url = reverse("react_comment", args=[self.comment.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(csrf_client.post(url, {"emoji": "heart"}).status_code, 403)
        self.client.logout()
        response = self.client.post(url, {"emoji": "heart"})
        self.assertRedirects(response, f"{reverse('login')}?next={url}")
        self.assertFalse(Reaction.objects.exists())

    def test_external_redirect_is_ignored_and_reply_thread_stays_open(self):
        response = self.client.post(
            reverse("react_comment", args=[self.reply.pk]),
            {"emoji": "heart", "next": "https://example.com/"},
        )
        self.assertRedirects(response, self.reply.get_absolute_url())
        page = self.client.get(response.url)
        self.assertTrue(page.context["comments"][0].thread_open)

    def test_deleting_comment_cascades_replies_and_their_reactions(self):
        for target in (self.comment, self.reply):
            Reaction.objects.create(comment=target, user=self.user, emoji="heart")
        Reaction.objects.create(post=self.post, user=self.user, emoji="heart")
        self.comment.delete()
        self.assertFalse(Comment.objects.exists())
        self.assertEqual(Reaction.objects.get().post, self.post)

    def test_deleting_post_cascades_threads_and_all_reactions(self):
        for target in (self.comment, self.reply):
            Reaction.objects.create(comment=target, user=self.user, emoji="heart")
        self.post.delete()
        self.assertFalse(Comment.objects.exists())
        self.assertFalse(Reaction.objects.exists())

    def test_deleting_user_removes_only_their_reactions_and_preserves_thread(self):
        Reaction.objects.create(comment=self.comment, user=self.user, emoji="heart")
        Reaction.objects.create(comment=self.reply, user=self.other, emoji="laugh")
        self.user.delete()
        self.assertEqual(Comment.objects.count(), 2)
        self.assertEqual(Reaction.objects.get().user, self.other)
