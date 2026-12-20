# One image for everything: web (gunicorn) and the Celery worker.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Don't run as root inside the container. staticfiles/ is a shared volume
# that nginx serves; it must be writable by "app".
RUN useradd --create-home app && mkdir -p /app/staticfiles && chown app /app/staticfiles
USER app

EXPOSE 8000
CMD ["gunicorn", "santa.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2"]
