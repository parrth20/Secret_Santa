#!/usr/bin/env bash
# End-to-end check against a running server: register 3 people, create a group,
# join, draw, and show each person's own assignment.
# Usage: ./smoke_test.sh                            (laptop, straight to gunicorn)
#        INSECURE=1 ./smoke_test.sh https://localhost (laptop, through nginx, self-signed cert)
#        ./smoke_test.sh https://your-domain        (server)
set -euo pipefail

API="${1:-http://127.0.0.1:8000}/api"
J="Content-Type: application/json"
RUN=$RANDOM  # unique emails on every run

# -k accepts the laptop's self-signed certificate. Never needed on the server.
K=""; [ "${INSECURE:-}" = 1 ] && K="-k"
curl() { command curl $K "$@"; }

json() { python3 -c "import sys, json; print(json.load(sys.stdin)['$1'])"; }

register() {
  curl -sf -X POST "$API/auth/register" -H "$J" \
    -d "{\"email\":\"$1$RUN@example.com\",\"password\":\"pine-cone-42!\",\"name\":\"$1\"}" | json token
}

echo "healthz: $(curl -sf "${API%/api}/healthz")"
ASHA=$(register Asha); BEN=$(register Ben); CHEN=$(register Chen)

GROUP_JSON=$(curl -sf -X POST "$API/groups" -H "$J" -H "Authorization: Token $ASHA" \
  -d '{"name":"Friends","budget_amount":"500"}')
GROUP=$(echo "$GROUP_JSON" | json id)
INVITE=$(echo "$GROUP_JSON" | json invite_token)

for T in $BEN $CHEN; do
  curl -sf -o /dev/null -X POST "$API/groups/join/$INVITE" -H "Authorization: Token $T"
done
curl -sf -o /dev/null -X PUT "$API/groups/$GROUP/me" -H "$J" -H "Authorization: Token $BEN" \
  -d '{"wishlist":"socks","address":"Pune"}'

echo "members: $(curl -sf "$API/groups/$GROUP/members" -H "Authorization: Token $ASHA")"
echo "draw:    $(curl -sf -X POST "$API/groups/$GROUP/draw" -H "Authorization: Token $ASHA")"
for T in $ASHA $BEN $CHEN; do
  echo "my-assignment: $(curl -sf "$API/groups/$GROUP/my-assignment" -H "Authorization: Token $T")"
done
echo "no token -> $(curl -s -o /dev/null -w '%{http_code}' "$API/groups") (expect 401)"
echo "SMOKE TEST PASSED"
