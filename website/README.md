# LitLoop Official Website (`litloop.net`)

Static website, documentation center, university lookup, and Cloudflare Pages Functions download/updater mirror for [LitLoop](https://github.com/dysprosium231/litloop-paper-agent).

## Stack

- **Astro 5** (SSG, Content Collections, `@astrojs/sitemap`)
- **Tailwind CSS v4** (`@tailwindcss/vite`)
- **TypeScript** (`astro check`)
- **Cloudflare Pages Functions** (`functions/api/latest-release.js`, `functions/releases/latest.json.js`, `functions/releases/download/[[path]].js`)

## Local Development

```bash
cd website
npm ci
npm run sync-data
npm run dev
```

To test Cloudflare Pages Functions locally with Wrangler:

```bash
npm run build
npx wrangler pages dev dist
```

## Verification Commands

```bash
cd website
npm ci
npm run sync-data
npm run check
npm run build
npm test
```

From the repository root, also verify main-repo consistency:

```bash
python scripts/check_release_consistency.py
```

## Cloudflare Pages Deployment

Configure your Cloudflare Pages project connected to `dysprosium231/litloop-paper-agent`:

| Setting | Value |
|---|---|
| **Root directory** | `website` |
| **Build command** | `npm run build` |
| **Build output directory** | `dist` |
| **Node.js version** | `20` or `22` (`NODE_VERSION=20`) |

### Custom Domain & Optional Secret

1. **Custom Domain**: bind `litloop.net` (and optionally redirect `www.litloop.net` → `litloop.net`) in Cloudflare Pages → Custom domains.
2. **Optional Environment Variable**: add `GITHUB_TOKEN` (read-only public repo token) under **Settings → Environment variables (Production)** to raise the GitHub API rate limit for `GET /api/latest-release` from 60 req/h to 5,000 req/h.

## Security & Data Hygiene

- `scripts/sync-data.mjs` reads `../src/litloop/data/webvpn.json` and writes ONLY `{ name, province, type }` into `src/data/schools.json`. Internal `host`, `gateway`, `crypto_key`, and `crypto_iv` fields are stripped and verified by unit tests.
- `functions/releases/download/[[path]].js` strictly whitelists two-segment `[tag, asset]` paths under `dysprosium231/litloop-paper-agent` with strict tag regex, filename regex (no `..`), and allowed release extensions (`.exe`, `.msi`, `.zip`, `.tar.gz`, `.sig`, `.json`, `.txt`).
