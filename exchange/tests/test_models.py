"""The database must refuse a broken draw on its own, even if app code has a bug."""
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase

from exchange.models import Assignment, Exclusion, Group, Membership


class ConstraintTests(TestCase):
    def setUp(self):
        users = [User.objects.create_user(f"u{i}@example.com") for i in range(3)]
        group = Group.objects.create(name="Office", organizer=users[0], budget_amount=500)
        self.a, self.b, self.c = [Membership.objects.create(group=group, user=u) for u in users]

    def assert_refused(self, make):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make()

    def test_no_self_assignment_or_exclusion(self):
        self.assert_refused(lambda: Assignment.objects.create(giver=self.a, receiver=self.a))
        self.assert_refused(lambda: Exclusion.objects.create(giver=self.a, receiver=self.a))

    def test_one_receiver_per_giver_and_one_giver_per_receiver(self):
        Assignment.objects.create(giver=self.a, receiver=self.b)
        self.assert_refused(lambda: Assignment.objects.create(giver=self.a, receiver=self.c))
        self.assert_refused(lambda: Assignment.objects.create(giver=self.c, receiver=self.b))

    def test_one_membership_per_user(self):
        self.assert_refused(
            lambda: Membership.objects.create(group=self.a.group, user=self.a.user)
        )
