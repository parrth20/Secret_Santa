# Load Celery when Django starts, so the web app can put jobs on the queue.
from .celery import app as celery_app

__all__ = ["celery_app"]
