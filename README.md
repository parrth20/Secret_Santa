# Secret Santa, Sorted

Run a Christmas gift exchange for friends in different cities. Set a budget, let
people share a wishlist privately, and tell each person who they drew.

**The hard part:** making a valid draw when some pairs are off-limits, then
handling a late dropout without revealing anyone's assignment.

- Live API: https://43-205-226-250.sslip.io (health check: `/healthz`)
- Frontend: deployed on AWS Amplify Hosting

## How it works

```
Browser (Amplify-hosted frontend)
   │ HTTPS
   ▼
nginx (TLS, rate limit, load balancer) ──► gunicorn + Django REST API ──► Postgres
                                              │ enqueue jobs
                                              ▼
                                   Redis queue ──► Celery worker + beat (emails, scheduled draws)
```

All of it runs with `docker compose` on one AWS EC2 free-tier server.
Scaling needs no code changes:
- Add a second worker server on the same queue.
- Add API servers to nginx's `upstream` block.

### The draw (`exchange/draw.py`)
- **Valid draw:** it's a bipartite perfect matching (Kuhn's algorithm), with
  givers on one side and receivers on the other. An edge exists only where the
  pair is allowed (no self, no off-limits pair). This finds a valid draw
  whenever one exists. If none exists, it names the person with the fewest
  options.
- **Late dropout:** when X leaves (`G → X → R`), only G plus 2 random givers are
  re-matched over the freed receivers. None of them keeps their old person.
  G can't tell whether their new person was X's, and everyone else is
  unchanged. Only those 3 people get a "your assignment changed" email.

## API

Base URL: `https://43-205-226-250.sslip.io/api`. JSON in, JSON out. Errors look
like `{"detail": "..."}`.

**Authentication:**
- `register` and `login` return `{"token": "..."}`.
- Send the token on every other call as `Authorization: Token <token>`.

| Method + path | Who | Body / result |
|---|---|---|
| `POST /auth/register` | anyone | `{name, email, password}` → `{token}` |
| `POST /auth/login` | anyone | `{email, password}` → `{token}` |
| `GET /groups` | logged in | my groups |
| `POST /groups` | logged in | `{name, budget_amount, currency?, exchange_date?}` → group (you become organizer) |
| `GET /groups/{id}` | member | `{id, name, budget_amount, currency, exchange_date, draw_at, status, invite_token, is_organizer}` |
| `PATCH /groups/{id}` | organizer | any of the fields above, e.g. `{draw_at}` to schedule the draw |
| `POST /groups/join/{invite_token}` | logged in | join; returns the group (409 after the draw) |
| `GET /groups/{id}/members` | member | `[{id, name}]` (names only) |
| `GET/PUT /groups/{id}/me` | member | `{id, wishlist, address}` (my own) |
| `GET/POST /groups/{id}/exclusions` | organizer | POST `{a, b}` (member ids): a and b can't draw each other |
| `DELETE /groups/{id}/exclusions?a=1&b=2` | organizer | remove a pair |
| `POST /groups/{id}/draw` | organizer | `{status: "drawn"}`, or 409 with the reason |
| `GET /groups/{id}/my-assignment` | member | `{name, wishlist, address}` of the person I drew (404 before the draw) |
| `POST /groups/{id}/members/{member_id}/remove` | organizer, or yourself (leave) | 204 |

`status` is `open` until names are drawn, then `drawn`.

Privacy:
- Non-members get 404.
- No endpoint returns anyone else's assignment.

**CORS:** the frontend's URL must be listed in `CORS_ALLOWED_ORIGINS` in the
server's `.env` (comma separated). Ask the backend owner to add your Amplify URL
and `http://localhost:<port>` for local development.

## Run it locally

```bash
cp .env.example .env            # then fill in the change-me values
./ops/local-cert.sh             # self-signed HTTPS cert for localhost
echo 'LETSENCRYPT_DIR=./ops/local-certs' >> .env
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose run --rm web python manage.py test     # 36 tests
INSECURE=1 ./smoke_test.sh https://localhost
```

## Deploy

- First time, on a fresh Ubuntu 24.04 EC2 server: see `ops/aws-setup.md`, then
  run `ssh santa 'bash -s' < ops/bootstrap.sh <domain> <email>`.
- After that, run `./deploy.sh` (it pulls from GitHub, rebuilds and migrates).

## Tech
Django 5.2, Django REST Framework, Celery 5, Redis, Postgres 17, nginx,
Let's Encrypt, Docker Compose, AWS EC2 (free tier), AWS Amplify Hosting.
