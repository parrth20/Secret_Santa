# Secret Santa, Sorted — frontend plan

Based on `origin/main` at `da17713`, checked on 20 December 2026. The repository currently contains the Django API and tests, with no frontend. The supplied HLD is architectural context; its future milestones are not assumed to be implemented. This document changes no backend code.

## Product and visual direction

A small, warm, polished gift-exchange app: “A little mystery. A lot of joy.” The primary journey is create an exchange → invite friends → add wishes → draw → privately reveal a recipient.

Use a contemporary stationery aesthetic: warm paper, festive red buttons and ribbon header, evergreen supporting details, fine borders, soft shadows, restrained gift/ribbon illustrations. Keep the application calm and readable; reserve celebration for the reveal.

| Element | Direction |
| --- | --- |
| Canvas | Warm ivory `#FAF7F0` |
| Cards | White `#FFFFFF`, border `#E5DED2` |
| Primary | Festive red `#B52D37` with white text |
| Accent | Forest green `#254B3D`; pale blush `#F5E6E8` |
| Text | Charcoal `#252A27`; secondary `#5F6860` |
| Decoration | Muted gold `#BC9045`, not small body text |
| Typography | Expressive serif headings, clean sans-serif body; Georgia/system fonts work for the first build |
| Layout | Maximum content width 1120px, generous spacing, 16–24px card corners |
| Motion | Short transitions and one envelope-opening reveal; respect reduced motion |

Avoid a full-screen snowfall effect. Small decorative stars, editorial headings, and one strong illustration provide enough personality. Use initials for member avatars because the API has no photos.

## Screens and flow

| Screen | Layout and main action | Existing backend support |
| --- | --- | --- |
| Welcome `/` | Split hero with illustrated envelope; “Start an exchange” and “Sign in”; three-step explanation | Static frontend |
| Register / sign in | Compact form; preserve invite destination through authentication; show field-specific errors | Register and login |
| My exchanges `/groups` | “Make someone’s December”; exchange cards with budget, exchange date, status and organizer badge; welcoming empty state | Group list |
| Create `/groups/new` | Short form: name, budget, currency, optional exchange date and scheduled draw time; preview card; success leads to invite panel | Create group |
| Join `/join/:token` | Sign in if needed, then explicit “Join exchange”; do not join merely on opening a link | Join POST; no pre-join metadata endpoint |
| Exchange `/groups/:id` | Title, status, budget/date summary, next action; tabs for Overview, People, My wishlist; organizer Settings | Detail, members, own membership |
| My wishlist | Multiline gift wishes and optional delivery address; explicit Save; privacy explanation and saved state | Own membership GET/PUT |
| Organizer settings | Edit details; member removal; mutual exclusion pairs with clear names; draw confirmation | Group PATCH, exclusions, removal, draw |
| My recipient | Closed envelope → deliberate reveal → recipient name, wishlist and address; Hide details action | Own assignment only |

Do not show invented participant counts on exchange cards: group-list responses have no counts. Fetch members on the detail screen. Do not display “wishlist complete” beside other members: this information is not exposed.

### Exchange overview composition

```text
Secret Santa, Sorted                       My exchanges   Sign out

← All exchanges
The December Club                         [Open for joining]
A little mystery, shared with your favourite people.

[ Gift budget ₹1,000 ] [ Exchange 25 Dec ] [ 6 participants ]

Overview     People     My wishlist                   Settings*

┌────────────────────────────────┐  ┌───────────────────────┐
│ Your next little bit of magic  │  │ Invite your people    │
│ Add a few things you'd love.   │  │ Share the private link│
│ [Write my wishlist]            │  │ [Copy invitation]     │
└────────────────────────────────┘  └───────────────────────┘

┌────────────────────────────────┐  ┌───────────────────────┐
│ Everyone around the tree       │  │ Ready to draw?*       │
│ Initials + names               │  │ Review participants   │
│ [See all participants]         │  │ and exclusions.       │
│                               │  │ [Review & draw]       │
└────────────────────────────────┘  └───────────────────────┘

* Organizer controls only. All values above are illustrative.
```

After the draw, the main card becomes a gift envelope: “Someone special is waiting.” The CTA opens the private recipient screen. Never show a complete assignment graph, including to the organizer.

On mobile, stack cards, keep the main action near the top, allow tabs to scroll, and use a full-width reveal card. Maintain readable text at 320px, keyboard focus visibility, labelled inputs, 44px touch targets, and error/status announcements. Ensure contrast is checked during implementation.

## API mapping and frontend behaviour

All routes below start with `/api`, have no trailing slash, and protected requests use `Authorization: Token <token>`. The code uses DRF tokens, not the JWT mentioned in the HLD.

| Operation | Endpoint / payload |
| --- | --- |
| Register | `POST /auth/register` with `{name,email,password}` → `{token}` |
| Sign in | `POST /auth/login` with `{email,password}` → `{token}` |
| List/create exchanges | `GET/POST /groups`; creation fields: `name,budget_amount,currency,exchange_date,draw_at` |
| Read/edit exchange | `GET/PATCH /groups/:id`; read `is_organizer` to control UI |
| Join | `POST /groups/join/:token` |
| Participants | `GET /groups/:id/members` → membership IDs and names |
| My details | `GET/PUT /groups/:id/me` → `id,wishlist,address` |
| Exclusions | `GET/POST /groups/:id/exclusions`; POST `{a,b}` membership IDs |
| Delete exclusion | `DELETE /groups/:id/exclusions?a=...&b=...` |
| Draw | `POST /groups/:id/draw` → `{status:"drawn"}` |
| Private recipient | `GET /groups/:id/my-assignment` → `name,wishlist,address` |
| Leave/remove | `POST /groups/:id/members/:membershipId/remove` → 204 |

- Use the ID from `/me` to identify the caller in the members list. Names are not unique identifiers.
- Exclusions are mutual: show “Asha and Ben cannot draw each other,” with each pair listed once.
- Keep budget inputs as decimal strings, format with `Intl.NumberFormat`, and preserve the API’s currency code.
- Treat exchange dates as calendar dates, without timezone shifts. For scheduled draws, send an ISO datetime in UTC and label the displayed timezone. The scheduler checks every five minutes, so show “Scheduled around …” rather than an exact countdown promise. Allow clearing a schedule with `draw_at: null`.
- A successful draw is final in this API. Disable repeat clicks, confirm first, then refresh group and assignment data. A transport timeout requires re-fetching group status before offering another attempt.
- The server minimum is two participants. Disable draw below two, but let the backend decide exclusion feasibility; show its 409 explanation inline.
- For open groups, show “Names haven’t been drawn yet” without treating this as an error. If a drawn group returns assignment 404, offer refresh/retry; do not present it as a completed reveal.
- Treat 401 as sign-in required; 403 as permission denied; group 404 as unavailable without disclosing whether it exists; 409 as a recoverable conflict. Support DRF field errors and `{detail}` errors.
- Render wishlist/address content as text, never injected HTML. Start with a text wishlist because the API stores one text field. Structured gift items and uploads are future scope.
- Keep delivery address collapsed until requested. The reveal animation is presentation, not an access-control boundary.
- Keep auth and recipient data in memory for the first version; reload requires sign-in. Clear all user-specific caches on sign-out/account change. Do not log tokens, invite tokens, addresses, or recipient payloads.
- Re-fetch group and recipient data on focus and before showing recipient details. Current payloads cannot reliably identify assignment changes, especially with duplicate names; see the handoff.
- Leaving/removing requires confirmation. The organizer cannot leave. Do not promise a fixed number of changed assignments: dropout recovery can expand beyond three people.
- Assignment and changed-assignment email tasks now exist. Successful drawing does not prove delivery: say “Names drawn — your recipient is ready.” Do not show sent/delivered badges without an API delivery state. The default email backend prints messages in worker logs; production SMTP must be configured.
- Scheduled draw failures clear `draw_at`, leave the group open, and attempt an organizer email. There is no API failure reason/history. Refresh group state and show “No draw scheduled” when appropriate; do not infer a failure from a null schedule alone. Ask Parth for explicit failure metadata before building a failure banner.
- If draw/removal returns a server error, re-fetch state before retrying: email queue submission runs after the database transaction commits, so an error can occur after the assignment change has saved.
- `done` exists as a model status but there is no completion endpoint. Respect it if returned; do not expose a “Complete exchange” action yet.

## Frontend implementation shape

Use React + TypeScript + Vite in a new `frontend/` directory. This is a client app consuming an existing Django API, so a static build fits the HLD without adding an application server. React Router handles routes; TanStack Query handles server state, refresh and mutation invalidation; CSS variables and CSS modules hold the visual system. Keep simple form state local.

Official references: [React’s Vite setup and SPA considerations](https://react.dev/learn/build-a-react-app-from-scratch), [Vite guide](https://vite.dev/guide/). A SPA needs explicit routing, loading, error, and cache handling.

```text
frontend/
  src/
    app/          routing, providers, app shell
    api/          request client, types, endpoint functions
    features/     auth, groups, invitations, wishlist, draw
    components/   button, field, dialog, avatar, status, envelope
    styles/       tokens, globals, responsive layout
  public/         decorative assets
```

Use a frontend dev proxy for `/api` to local Django, avoiding a backend CORS change. For deployment, request same-origin static hosting and `/api/` reverse proxy from Parth. The web server must return the SPA entry for frontend routes while preserving API/admin routes. No backend, Docker, or infrastructure edits are part of frontend work.

## Build order and acceptance

1. **Visual foundation:** shell, tokens, responsive controls, welcome, exchange overview and reveal designs using clearly labelled mock data. Validate mobile and keyboard access.
2. **Core integration:** register/login, create/list/detail, invite continuation, join, members and own wishlist. Check field errors, empty states, invalid links, auth expiry and reload behaviour.
3. **Organizer and draw:** settings, exclusions, removal, confirmed draw, private reveal. Verify participant/organizer role differences, 409 recovery and duplicate submission handling.
4. **Polish and handoff:** loading skeletons, retry states, reduced motion, focus management, mobile layouts and static build. Add only backend-dependent features that Parth confirms are ready.

Integration acceptance: with three accounts, create an exchange, join through an invite, save wishes, configure an allowed exclusion, draw and view each account’s own recipient. Check that the UI never requests other users’ assignments. Check invalid/reused invites, session switching, draw timeout recovery, removal after draw and stale recipient refresh. Do not treat frontend hiding as proof of server authorization.

Deliver FE changes on a separate `codex/frontend` branch when implementation begins. No backend changes or publishing are included in this planning pass.
