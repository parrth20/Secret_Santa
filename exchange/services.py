"""Database side of the draw. Used by the API now and by the worker (scheduled draws) later.

Each function locks the group row (SELECT ... FOR UPDATE), so two requests
at the same moment can't draw twice or corrupt a redraw.
"""
from django.db import transaction

from .draw import DrawImpossible, draw, remove_dropout
from .models import Assignment, Exclusion, Group, Membership


class DrawError(Exception):
    """The draw or dropout can't happen. The message is safe to show the user."""


def _excluded(group):
    return set(Exclusion.objects.filter(giver__group=group).values_list("giver_id", "receiver_id"))


def _replace_assignments(group, result):
    Assignment.objects.filter(giver__group=group).delete()
    Assignment.objects.bulk_create(Assignment(giver_id=g, receiver_id=r) for g, r in result.items())


def run_draw(group_id):
    """Draw names for an open group. Returns {giver_id: receiver_id}."""
    with transaction.atomic():
        group = Group.objects.select_for_update().get(pk=group_id)
        if group.status != Group.Status.OPEN:
            raise DrawError("Names were already drawn.")
        people = list(group.memberships.filter(active=True).values_list("id", flat=True))
        if len(people) < 2:
            raise DrawError("Need at least 2 people to draw names.")
        try:
            result = draw(people, _excluded(group))
        except DrawImpossible as e:
            name = Membership.objects.get(pk=e.most_limited).user.first_name
            raise DrawError(f"No valid draw: {name} has too many exclusions.") from e
        _replace_assignments(group, result)
        group.status = Group.Status.DRAWN
        group.save(update_fields=["status"])
    return result


def remove_member(membership_id):
    """Remove someone. Before the draw: delete them. After: redraw a few people in secret.
    Returns the giver ids whose assignment changed (they get told in Phase 4)."""
    with transaction.atomic():
        member = Membership.objects.get(pk=membership_id)
        group = Group.objects.select_for_update().get(pk=member.group_id)
        if group.status == Group.Status.OPEN:
            member.delete()
            return []
        if group.status == Group.Status.DONE:
            raise DrawError("This exchange is already over.")

        before = dict(
            Assignment.objects.filter(giver__group=group).values_list("giver_id", "receiver_id")
        )
        if len(before) <= 2:
            raise DrawError("Too few people would be left to swap gifts.")
        try:
            after = remove_dropout(before, member.id, _excluded(group))
        except DrawImpossible as e:
            raise DrawError("Can't redraw without breaking someone's exclusions.") from e
        _replace_assignments(group, after)
        member.active = False
        member.save(update_fields=["active"])
    return sorted(g for g in after if after[g] != before[g])
