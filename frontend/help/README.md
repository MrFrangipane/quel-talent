# Help

The help of the app, in French, for its users: a [VitePress](https://vitepress.dev) site, served at `/help/` by the web
image. Documentation for developers is in [`docs/`](../../docs).

```bash
npm install
npm run dev           # http://localhost:5173/help/ (also at /help/ of the app, while `npm start` runs)
npm run build         # fails on a dead link or a missing image
npm run screenshots   # takes every image of images/ again: a minute
```

## Write a page

1. Add `my-page.md`, then a line in the `sidebar` of `.vitepress/config.mts`.
2. Name it in the route of its screen, `data: { help: 'my-page#section' }` (`src/app/app.routes.ts`), or, for a tab, in
   `dashboard-widgets.ts` or `admin-tabs.ts`: a « ? » then shows in the top bar (on phones, *Aide* in the user menu opens
   it). Give the section a fixed anchor, `## Title {#section}`: nothing checks these links.
3. Present the feature in one or two sentences in `index.md`, with a link.

What people want to do, not a tour of the screen: who can do it, one image, 3 to 6 steps, then the pitfalls. Buttons and
menus are in bold, with their exact names. The [wording](../../docs/ui-guidelines.md#wording) is that of the app.

## Screenshots

`screenshots/take.mjs` builds the app, starts it on a temporary database, creates a sandbox in it and takes the images.
It needs `uv sync` in `backend/`, `npm install` in `frontend/`, and Edge on Windows or Chrome elsewhere (or another
Chromium-based browser: `BROWSER_CHANNEL=chrome`).

Add an image to its `shots`, then take only that one: `npm run screenshots -- its-name`.

Run it before a release that changed the look of a page, check the images, and commit them. The dates of a sandbox are
counted from the day it is created, so every image with a date changes each time: commit only those that matter.
