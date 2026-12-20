"""Background jobs. The web app puts them on the queue; the Celery worker runs them."""
import logging
from smtplib import SMTPException

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from . import services
from .models import Group, Membership

logger = logging.getLogger(__name__)


# Network/SMTP hiccups: retry with growing waits (1s, 2s, 4s ...), give up after 5 tries.
@shared_task(autoretry_for=(SMTPException, OSError), retry_backoff=True, max_retries=5)
def send_assignment_email(membership_id, changed=False):
    """Tell one giver who they drew. Sent only to the giver's own inbox."""
    giver = Membership.objects.select_related("user", "group", "gives_to__receiver__user").get(
        pk=membership_id
    )
    if not giver.active:
        return
    group = giver.group
    receiver = giver.gives_to.receiver.user.first_name
    subject = (f"Your Secret Santa assignment changed: {group.name}" if changed
               else f"You drew a name: {group.name}")
    intro = "Someone left the group, so your assignment changed." if changed else "Names are drawn!"
    body = (
        f"Hi {giver.user.first_name},\n\n{intro}\n\n"
        f"You are the Secret Santa for: {receiver}\n"
        f"Budget: {group.budget_amount} {group.currency}\n"
        f"Exchange date: {group.exchange_date or 'not set yet'}\n\n"
        "Open Secret Santa to see their wishlist and address. Keep it a secret!"
    )
    send_mail(subject, body, None, [giver.user.email])


@shared_task
def run_due_draws():
    """Beat runs this every 5 minutes: draw every open group whose draw_at has passed."""
    due = Group.objects.filter(status=Group.Status.OPEN, draw_at__lte=timezone.now())
    for group in due.select_related("organizer"):
        try:
            services.run_draw(group.id)
            logger.info("SCHEDULED_DRAW_OK group=%s", group.id)
        except services.DrawError as e:
            # Stop retrying every 5 minutes; the organizer fixes it and draws by hand.
            Group.objects.filter(pk=group.id).update(draw_at=None)
            logger.warning("SCHEDULED_DRAW_FAILED group=%s reason=%s", group.id, e)
            send_mail(
                f"Scheduled draw failed: {group.name}",
                f"Hi {group.organizer.first_name},\n\nThe scheduled draw could not run: {e}\n"
                "Fix it in Secret Santa and draw names by hand.",
                None,
                [group.organizer.email],
            )
