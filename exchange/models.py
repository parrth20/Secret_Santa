"""Data model for a Secret Santa gift exchange.

Group       one gift exchange (budget, dates, invite link)
Membership  one person in one group (their wishlist + address)
Exclusion   "giver may not draw receiver" (e.g. couples)
Assignment  the secret result: giver -> receiver
"""
import secrets

from django.conf import settings
from django.db import models


def new_invite_token():
    return secrets.token_urlsafe(16)


class Group(models.Model):
    class Status(models.TextChoices):
        OPEN = "open"  # people can still join
        DRAWN = "drawn"  # assignments exist
        DONE = "done"  # exchange is over

    name = models.CharField(max_length=100)
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="organized_groups"
    )
    budget_amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    exchange_date = models.DateField(null=True, blank=True)
    # Optional scheduled draw. The worker draws groups whose draw_at has passed.
    draw_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    invite_token = models.CharField(max_length=32, unique=True, default=new_invite_token)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Membership(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    # Private: visible to the member, and after the draw to their Santa only.
    wishlist = models.TextField(blank=True)
    address = models.TextField(blank=True)
    # False = dropped out. The row stays so history and exclusions still make sense.
    active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "user"], name="one_membership_per_user"),
        ]

    def __str__(self):
        return f"{self.user} in {self.group}"


class Exclusion(models.Model):
    """giver may not draw receiver. "A and B can't draw each other" is stored as two rows."""

    giver = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="+")
    receiver = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["giver", "receiver"], name="unique_exclusion"),
            models.CheckConstraint(
                condition=~models.Q(giver=models.F("receiver")), name="exclusion_not_self"
            ),
        ]


class Assignment(models.Model):
    """The secret. One-to-one on both sides, so the database itself refuses
    a giver with two receivers or a receiver with two givers."""

    giver = models.OneToOneField(Membership, on_delete=models.CASCADE, related_name="gives_to")
    receiver = models.OneToOneField(
        Membership, on_delete=models.CASCADE, related_name="receives_from"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(giver=models.F("receiver")), name="assignment_not_self"
            ),
        ]
