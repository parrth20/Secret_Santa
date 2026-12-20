"""Queue tests. No Redis needed: we check what gets queued (mocked .delay)
and run the task functions directly. Django's test runner catches sent emails in mail.outbox."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from exchange import services, tasks
from exchange.models import Exclusion, Group, Membership

DELAY = "exchange.tasks.send_assignment_email.delay"


def make_group(n=5, prefix="p", **group_fields):
    users = [User.objects.create_user(f"{prefix}{i}@example.com", f"{prefix}{i}@example.com",
                                      first_name=f"{prefix.upper()}{i}")
             for i in range(n)]
    group = Group.objects.create(name="Friends", organizer=users[0], budget_amount=500, **group_fields)
    members = [Membership.objects.create(group=group, user=u) for u in users]
    return group, members


class QueueingTests(TestCase):
    def test_draw_queues_one_email_per_person_after_commit(self):
        group, members = make_group()
        with patch(DELAY) as delay, self.captureOnCommitCallbacks(execute=True):
            services.run_draw(group.id)
            delay.assert_not_called()  # nothing queued before the transaction is saved
        self.assertEqual(sorted(c.args[0] for c in delay.call_args_list), sorted(m.id for m in members))

    def test_dropout_queues_changed_emails_only_for_changed_givers(self):
        group, members = make_group(10)
        with patch(DELAY), self.captureOnCommitCallbacks(execute=True):
            services.run_draw(group.id)
        with patch(DELAY) as delay, self.captureOnCommitCallbacks(execute=True):
            changed = services.remove_member(members[3].id)
        self.assertEqual(len(changed), 3)
        self.assertEqual(sorted(c.args[0] for c in delay.call_args_list), changed)
        self.assertTrue(all(c.kwargs == {"changed": True} for c in delay.call_args_list))


class EmailTests(TestCase):
    def setUp(self):
        self.group, self.members = make_group(3)
        with patch(DELAY):
            services.run_draw(self.group.id)

    def test_email_goes_only_to_the_giver_and_names_their_receiver(self):
        giver = self.members[0]
        giver.refresh_from_db()
        tasks.send_assignment_email(giver.id)
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, ["p0@example.com"])
        self.assertIn(giver.gives_to.receiver.user.first_name, msg.body)
        self.assertIn("500", msg.body)

    def test_changed_email_has_its_own_subject(self):
        tasks.send_assignment_email(self.members[1].id, changed=True)
        self.assertIn("changed", mail.outbox[0].subject)

    def test_no_email_for_someone_who_left(self):
        Membership.objects.filter(pk=self.members[1].id).update(active=False)
        tasks.send_assignment_email(self.members[1].id)
        self.assertEqual(mail.outbox, [])


class ScheduledDrawTests(TestCase):
    def test_draws_only_groups_that_are_due(self):
        past = timezone.now() - timedelta(minutes=1)
        due, _ = make_group(draw_at=past)
        later, _ = make_group(prefix="q", draw_at=timezone.now() + timedelta(days=1))
        with patch(DELAY):
            tasks.run_due_draws()
        self.assertEqual(Group.objects.get(pk=due.id).status, Group.Status.DRAWN)
        self.assertEqual(Group.objects.get(pk=later.id).status, Group.Status.OPEN)

    def test_failed_scheduled_draw_stops_and_tells_the_organizer(self):
        group, members = make_group(3, draw_at=timezone.now() - timedelta(minutes=1))
        for other in members[1:]:  # P0 may give to nobody
            Exclusion.objects.create(giver=members[0], receiver=other)
        tasks.run_due_draws()
        group.refresh_from_db()
        self.assertEqual(group.status, Group.Status.OPEN)
        self.assertIsNone(group.draw_at)  # no retry every 5 minutes
        self.assertEqual(mail.outbox[0].to, ["p0@example.com"])
        self.assertIn("too many exclusions", mail.outbox[0].body)
