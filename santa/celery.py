"""Celery app: the worker takes jobs from the queue (Redis) and runs exchange/tasks.py."""
import logging
import os

from celery import Celery
from celery.signals import task_failure

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "santa.settings")

app = Celery("santa")
app.config_from_object("django.conf:settings", namespace="CELERY")  # reads CELERY_* settings
app.autodiscover_tasks()

logger = logging.getLogger(__name__)


@task_failure.connect
def log_task_failure(sender=None, task_id=None, exception=None, **kwargs):
    """Runs once a job has failed for good (after all retries). Grep logs for TASK_FAILED."""
    logger.error("TASK_FAILED task=%s id=%s error=%r", sender.name, task_id, exception)
