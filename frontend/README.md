# Secret Santa frontend

React + TypeScript + Vite frontend. Backend files are unchanged.

## Run locally

```sh
cd frontend
npm install
npm run dev
```

Open the Local URL printed by Vite. **Explore the demo** opens a labelled, in-memory design preview. Demo changes are temporary, do not send emails, and do not create real groups. The demo is for visual walkthroughs, not a simulation of the backend matching algorithm.

For real accounts, run Parth's backend on `127.0.0.1:8000`. The Vite development server proxies `/api` to it. Production requires static hosting of `dist` plus same-origin `/api` routing and fallback to `index.html` for frontend invite routes. No deployment configuration was changed.

```sh
npm run build
```

Auth tokens are kept in memory. Refreshing requires signing in again. Sign out clears this frontend session; the backend currently has no token-revocation endpoint. Recipient details are hidden when the window loses focus and fetched again on reveal. The decorative reveal is not an access-control mechanism.

SMTP/worker configuration is owned by the backend. The UI does not claim email delivery. Scheduled draws are checked every five minutes. Account recovery, profile editing, delivery status, and explicit scheduled-failure banners await corresponding API support.

The interface uses CSS gift illustrations, Lucide icons, and Google Fonts with local system/Georgia fallbacks. No image-generation service or external image assets are required.

The midnight theme includes continuously falling decorative snow and snow caps on selected headings. The floating control pauses/resumes snowfall. Reduced-motion preferences disable snowfall, and mobile uses fewer particles.
