# syedhammadali.netlify.app — portfolio

Single-file static portfolio for Syed Hammad Ali, AI QA Automation Engineer.

## Layout

```
portfolio/
├── dist/                      ← deploy THIS folder to Netlify
│   ├── index.html             the whole site (HTML + CSS + JS inlined)
│   ├── netlify.toml           publish config + security headers
│   ├── robots.txt
│   └── sitemap.xml
├── index.html                 working copy (edit here, then copy to dist/)
├── verify.py                  Playwright suite — 146 checks
├── shots/                     screenshots produced by verify.py
├── index.original.backup.html original live site, before any changes
└── index.neon.backup.html     intermediate neon-cyan version
```

## Deploying

The site is one static HTML file, so no build step is required.

**Drag and drop (easiest)**

1. Open <https://app.netlify.com/teams/hammadali633/projects>
2. Open the existing portfolio project → **Deploys**
3. Drag the `dist/` folder onto the drop zone

**Netlify CLI** (blocked on this machine — npm hits a self-signed certificate
through the local proxy, so install it elsewhere)

```bash
npm i -g netlify-cli
netlify login
netlify deploy --dir=dist --prod
```

## Contact form

The form uses **Web3Forms**. Submissions are emailed straight to
`hammadali633@gmail.com` — there is no dashboard to check and no backend to run.

- `action="https://api.web3forms.com/submit"` with `method="POST"`, so the form
  still works with JavaScript disabled
- `access_key` is the public form key (`3d151228-…`). Web3Forms keys are meant to
  be public; the key can only deliver to the verified owner address.
- `botcheck` is a hidden honeypot for spam
- With JS, submission goes through `fetch()` so the page never reloads

Verified working end-to-end from a browser on 2026-09-27.

### Why not the alternatives

- **Netlify Forms** was the original choice but only works on the deployed
  Netlify site, so the form was dead during local testing.
- **formsubmit.co** was tried and **rejected**: Kaspersky Endpoint Security
  blocks it as a *"threat of data loss"*. Visitors behind similar endpoint
  protection would have been blocked instead of reaching the form. Do not
  reintroduce it.

### Gotcha: never find-and-replace the access key

The submit handler validates the key by **shape** (a UUID regex), not by
comparing it to a placeholder string. An earlier `sed -i` replaced the
placeholder *inside the guard as well as the input*, so the guard compared the
key to itself and silently rejected every submission while the page looked
correctly configured. A test now asserts the key appears exactly once in the
source.

### Domain restriction

The Web3Forms form is registered against `syedhammadali.netlify.app`. If local
testing ever starts failing, add `localhost` as a second allowed domain in the
Web3Forms form settings.

## Running the tests

```bash
cd portfolio
python3 -m http.server 8899 &
python3 verify.py
```

146 checks covering: every nav tab (scroll, active state, heading clears the
navbar), every button and CTA, the contact form (validation, aria-invalid,
honeypot, offline fallback), the theme toggle (both toggles, persistence,
pre-paint application), mobile drawer (open/close/Escape/outside-click/opaque
background), tablet and mobile layout, OS colour-scheme preference, keyboard
tab order and skip link, and a JavaScript-disabled pass.

## What was fixed from the original site

**Broken functionality**

- Mobile navigation did not exist — `.nav-links { display: none }` below 768px
  meant no tab worked on a phone. Replaced with a real hamburger drawer.
- The certifications section had no nav link; it was unreachable by clicking.
- Fixed navbar covered section headings on anchor navigation (no
  `scroll-margin-top`).
- All content was `opacity: 0` until IntersectionObserver fired, so any JS
  failure left a blank page. Reveal is now gated behind a `.js-enabled` class.
- `cursor: none` was set globally on `body`, hiding the cursor on touch devices
  and whenever JS failed. The custom cursor was removed entirely.
- Nav order contradicted the on-page section numbering.
- `target="_blank"` links lacked `rel="noopener noreferrer"`.
- No focus-visible styles and no skip link.

**Content**

- Claimed "7+ Projects Delivered" while showing none — added 8 projects.
- Added education, languages, a QA process section and a GitHub link.
- Corrected experience from 4+ to 5+ years.
- Removed the stale `© 2025` (now derived from the current year).

**Polish**

- Removed the injected Netlify promo comment and an empty `.ai-item {}` rule.
- Added meta description, Open Graph and Twitter cards, canonical URL,
  JSON-LD `Person` schema, an inline SVG favicon, robots.txt and sitemap.xml.
- Added `prefers-reduced-motion` and print stylesheets.
- Replaced the neon-cyan theme with a professional navy/blue system in
  Inter + JetBrains Mono, plus a persisted light/dark toggle.
