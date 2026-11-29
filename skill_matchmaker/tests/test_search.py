"""Test created by Nathan Hilbert"""

from django.test import TestCase

from skill_matchmaker.models import User


class SearchByNameBasisPathTests(TestCase):
    """Basis path tests for UserManager.search_by_name (SRS 3.1.9 Search Members by Name)."""

    def setUp(self):
        self.jane = User.objects.create_user(
            email="jane@ilstu.edu", first_name="Jane", last_name="Doe"
        )
        self.john = User.objects.create_user(
            email="john@ilstu.edu", first_name="John", last_name="Janeway"
        )
        User.objects.create_user(
            email="janet@ilstu.edu", first_name="Janet", last_name="Doe", is_active=False
        )

    def assertMatches(self, text, expected):
        self.assertCountEqual(User.objects.search_by_name(text), expected)

    # Basis path 1
    def test_blank_text_matches_nobody(self):
        self.assertMatches("   ", [])

    # Basis path 2
    def test_one_word_matches_first_or_last_name(self):
        self.assertMatches("jAN", [self.jane, self.john])

    # Basis path 3
    def test_every_word_must_match(self):
        self.assertMatches("doe jane", [self.jane])
