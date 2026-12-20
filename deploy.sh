#!/usr/bin/env bash
# Ship the latest pushed code to the server over SSH.
# Usage: ./deploy.sh            (uses the "santa" host from ~/.ssh/config)
#        ./deploy.sh other-host
set -euo pipefail

HOST="${1:-santa}"

ssh "$HOST" 'set -e
  cd /srv/santa
  git pull --ff-only
  docker compose up -d --build
  docker compose exec -T web python manage.py migrate --noinput
  docker image prune -f >/dev/null
  docker compose ps'
