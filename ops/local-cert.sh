#!/usr/bin/env bash
# Laptop only: make a self-signed certificate so nginx can serve HTTPS on localhost.
# Same folder layout as Let's Encrypt, so nginx/santa.conf is identical everywhere.
# Then add LETSENCRYPT_DIR=./ops/local-certs to .env
set -euo pipefail
DIR="$(dirname "$0")/local-certs/live/santa"
mkdir -p "$DIR"
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=localhost" \
  -keyout "$DIR/privkey.pem" -out "$DIR/fullchain.pem" 2>/dev/null
echo "Wrote $DIR"
