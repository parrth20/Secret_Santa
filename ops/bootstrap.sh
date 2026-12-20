#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 EC2 server. Run ON the server:
#   ssh santa 'bash -s' < ops/bootstrap.sh secretsanta-parth.duckdns.org you@gmail.com
# Safe to re-run: every step checks whether it is already done.
set -euo pipefail

DOMAIN="$1"   # DuckDNS name pointing at this server's Elastic IP
EMAIL="$2"    # Let's Encrypt sends certificate expiry warnings here
APP=/srv/santa
REPO=https://github.com/parrth20/Secret_Santa.git

echo "== packages: docker, certbot, firewall, auto security updates =="
sudo apt-get update -q
sudo DEBIAN_FRONTEND=noninteractive apt-get install -yq \
  docker.io docker-compose-v2 git certbot ufw fail2ban unattended-upgrades
sudo usermod -aG docker "$USER"
sudo dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== docker logs: rotate at 10 MB x 3 files so the disk never fills =="
echo '{"log-driver":"json-file","log-opts":{"max-size":"10m","max-file":"3"}}' \
  | sudo tee /etc/docker/daemon.json >/dev/null
sudo systemctl restart docker

echo "== 2 GB swap (t3.micro has only 1 GB RAM) =="
if [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
  sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "== SSH: keys only, no root login =="
printf 'PasswordAuthentication no\nPermitRootLogin no\n' \
  | sudo tee /etc/ssh/sshd_config.d/99-santa.conf >/dev/null
sudo systemctl reload ssh

echo "== firewall: same ports as the AWS security group =="
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp
sudo ufw --force enable

echo "== app code =="
sudo mkdir -p "$APP" && sudo chown "$USER": "$APP"
[ -d "$APP/.git" ] || git clone "$REPO" "$APP"

echo "== .env with fresh random secrets (only if missing) =="
if [ ! -f "$APP/.env" ]; then
  cat > "$APP/.env" <<EOF
DJANGO_SECRET_KEY=$(openssl rand -hex 32)
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=$DOMAIN
POSTGRES_DB=santa
POSTGRES_USER=santa
POSTGRES_PASSWORD=$(openssl rand -hex 16)
POSTGRES_HOST=db
CELERY_BROKER_URL=redis://redis:6379/0
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
EOF
  chmod 600 "$APP/.env"
fi

echo "== HTTPS certificate (port 80 must be free: run before nginx starts) =="
# Renewal runs automatically (certbot's systemd timer). nginx is paused for a few
# seconds during renewal, every ~60 days.
if [ ! -d /etc/letsencrypt/live/santa ]; then
  sudo certbot certonly --standalone --non-interactive --agree-tos -m "$EMAIL" \
    --cert-name santa -d "$DOMAIN" \
    --pre-hook "docker compose -f $APP/docker-compose.yml stop nginx" \
    --post-hook "docker compose -f $APP/docker-compose.yml start nginx"
fi

echo "== start everything =="
cd "$APP"
sudo docker compose up -d --build
sudo docker compose exec -T web python manage.py migrate --noinput
sudo docker compose ps
echo "Done. Check: curl -I https://$DOMAIN/healthz"
