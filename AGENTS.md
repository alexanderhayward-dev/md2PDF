# AGENTS.md

Single source of truth for product context, decisions and deployment state.
Read by AI agents working in this repo; update it after significant changes.

---

## Product

**md2PDF** turns Markdown into well-typeset PDFs. Single operator (the owner). Two independent parts live in this repo:

| Part | Folder | Status |
|------|--------|--------|
| **md2PDF Web**: Flask service with JSON API + small web editor | `web/` | **Production-critical.** Other tools of the owner call its API. |
| **md2PDF for Mac**: PySide6 desktop app, built with py2app | repo root (`app.py`, `converter.py`, `setup.py`) | Low priority, not used by the owner anymore, but **must stay downloadable**: the hayONE website links to the GitHub release page. Do not delete or break it. |

The web editor UI at `/` is rarely used; nearly all traffic is API calls from other tools.

---

## API Consumers (do not break)

| Consumer | Code | Sends |
|----------|------|-------|
| TypeGodWeb (Vercel) | `~/Projects/TypeGodMD/TypeGodWeb/src/app/api/convert/md-to-pdf/route.ts`, env `MD2PDF_API_URL` | `{ "markdown" }` |
| SNOption dashboard (Vercel) | `~/Projects/SNOption/dashboard/api/md-to-pdf.js`, falls back to `https://md2pdf.hayone.dev` | `{ "markdown", "filename" }`, forwards `Content-Disposition` |

Both proxy server-side because the service sends no CORS headers. Neither sends auth.

**Contract:**
- `POST /export`, JSON `{ markdown: string, filename?: string, font?: string, size?: int, lang?: "de" | "en" }` → `200 application/pdf`, attachment `<filename>.pdf`. Missing or empty `markdown` → empty PDF (200), not an error. Without `lang` the language is detected from the text (quotes + hyphenation).
- `GET /health` → `200 {"status": "ok"}` (Railway healthcheck).
- Domain `md2pdf.hayone.dev`.

Change only additively (new routes, new optional fields). `web/tests/test_contract.py` encodes this contract; it must stay green. Adding auth would break both consumers: coordinate first.

---

## Services & Deployment

| What | Value |
|------|-------|
| Platform | Railway, workspace "AlexHay's Projects" |
| Project / service / env | `md2PDF` / `md2PDF` / `production` (region EU West) |
| Public URL | https://md2pdf.hayone.dev (also `md2pdf-production-fc46.up.railway.app`) |
| Project ID | `203742c5-9cc5-49c8-a211-0662701a21a6` |
| Service ID | `74569f83-ee2d-4270-afa7-5198ce79b300` |
| Environment ID | `0e7dd878-64de-4084-9d87-e028ba68e306` |
| Serverless sleep | on: first request after idle has a cold start of a few seconds |

**Railway is not connected to GitHub.** Pushing changes nothing in production. Deploys are CLI uploads of `web/`, done by the agent:

```bash
cd web
docker build --target test -t md2pdf-test .   # runs the test suite; must pass
railway up --ci -m "<what changed>"            # upload + build + deploy, waits for result
curl -s https://md2pdf.hayone.dev/health
railway logs --deployment <id>                  # check startup + first requests
```

**Service settings live in Railway, not in files.** `railway.toml`/`railway.json` were Config as Code, which Railway stopped reading after 2026-12-01 (the service was auto-migrated on 2026-12-20 and lost its healthcheck). The settings are now set directly on the service instance:

| Setting | Value |
|---------|-------|
| `dockerfilePath` | `Dockerfile` (builder shows `RAILPACK`; a set Dockerfile path makes Railway build the Dockerfile) |
| `healthcheckPath` / type / timeout | `/health` / HTTP / 120 s |
| `restartPolicyType` / max retries | `ON_FAILURE` / 10 |

Read or change them with the GraphQL API (`railway api`):

```bash
railway api 'query($e:String!,$s:String!){ serviceInstance(environmentId:$e, serviceId:$s){ builder dockerfilePath healthcheckPath healthcheckTimeout restartPolicyType } }' \
  --var e=0e7dd878-64de-4084-9d87-e028ba68e306 --var s=74569f83-ee2d-4270-afa7-5198ce79b300
```

Railway's new Infrastructure as Code (`.railway/railway.ts`, `railway config …`) was evaluated and not adopted: `railway config init` produced a generic template (wrong service name, Node env) instead of importing the service, and it needs a Node SDK in this Python repo.

**Rollback:** `railway deployment list` to find the last good deployment ID, then
`railway api 'mutation($id:String!){ deploymentRollback(id:$id) }' --var id=<deployment-id>`.

---

## Technical Setup

`web/` layout:
- `app.py`: Flask routes, request validation, logging
- `converter.py`: Markdown → HTML → PDF. markdown-it-py (CommonMark + GFM tables, task lists, strikethrough, footnotes, linkify, heading ids) plus own token rules: executive-summary box, bibliography entries, dashes/ellipsis, task checkboxes. `render_markdown()` serves both `/preview` and the PDF.
- `url_fetcher.py`: `SafeURLFetcher`, the only way WeasyPrint may load external resources
- `pdf_style.css`: PDF layout; `templates/`, `static/`: web editor
- `tests/`: pytest (contract, validation, security)
- `Dockerfile`: stages `base` → `test` (runs pytest during build) → `runtime` (non-root, last stage, what Railway builds)

**Run tests:** `docker build --target test -t md2pdf-test web` (from repo root). Docker is the reference environment: fonts and system libraries match production. WeasyPrint is not installed on the host.

**Run locally:** `docker build -t md2pdf web && docker run --rm -p 8080:8080 md2pdf`

**Updating dependencies:** direct deps are in `web/requirements.in`; `web/requirements.txt` holds exact pins incl. sub-dependencies. To update, resolve in the base image and replace the pins:

```bash
docker run --rm -v "$PWD/web/requirements.in:/r.in:ro" python:3.13-slim-bookworm \
  sh -c "pip install -q -r /r.in && pip freeze"
```

Then rebuild the test stage and compare rendered PDFs old vs new (e.g. `pdftoppm` + `compare -metric AE`) before deploying: a WeasyPrint update can change layout.

---

## Key Decisions

**2026-12-20: Layout fixes from the stress test**
- A stress test (wide/long tables, long code, emojis, scripts, big images, nested structures) plus 7 days of production logs (107 cold starts, 0 errors, max 250 MB RAM, ~4 s per 100 pages, cold start ~2 s) found five layout bugs, now fixed:
  - Tables/code blocks longer than a page left a near-empty page with an orphaned heading (`page-break-inside: avoid`). Fixed with **two-pass rendering**: every table/`pre` gets `id="md2pdf-blk-N"` plus an end marker; if start and end land on different pages (`Page.anchors`, public API), only those blocks get `md2pdf-breakable` and the document is rendered again. Blocks that fit stay together as before. This also hit a real TypeGod note (20 → 17 pages).
  - Long code lines were cut off at the page edge → `pre` wraps (`pre-wrap`, `overflow-wrap: anywhere`), without hyphenation or justification.
  - Images wider than the text were cut off → `img { max-width: 100% }`.
  - Emojis rendered as empty boxes → `fonts-noto-color-emoji` (fallback only; regular symbols like ✓ → keep their text font).
  - `5.` lists restarted at 1 (WeasyPrint ignores `<ol start>`) → `counter-reset: list-item N-1`.
- Verified: all 27 SNOption profiles pixel-identical before/after.
- Not fixed on purpose: CJK glyphs (needs ~60 MB fonts; no current need). Mermaid and LaTeX math render as code: feature candidates.

**2026-12-20: Web UI cleanup (step 3 of modernization)**
- Preview is a sandboxed iframe (no `allow-scripts`) styled with the real `pdf_style.css` (served at `/pdf-style.css`): raw HTML in Markdown can't run script, and the preview matches the PDF. Removed ~100 lines of hand-copied preview CSS.
- No Google Fonts: system font stacks in the UI (GDPR). `tests/test_web_ui.py` fails on any external `src`/`href`.
- Font menu reduced to Serif (Noto Serif) / Times (Liberation Serif) / Sans (Liberation Sans); before, Georgia≈Palatino and Helvetica≈Arial looked identical in the PDF.
- Mac app frozen instead of unified (see Known Issues).

**2026-12-20: CommonMark rendering (step 2 of modernization)**
- Replaced Python-Markdown with markdown-it-py. Before, typical LLM Markdown rendered wrong: lists directly after a paragraph became running text with dashes, 2-space nested lists flattened, `- [ ]` tasks merged into ordered lists, no `~~strike~~`/footnotes/bare-URL links, and the executive-summary box showed raw Markdown. Verified with real TypeGod notes and SNOption profiles (before/after PDFs reviewed by the owner).
- Executive summary and bibliography are now token rules on the parsed document (no longer triggered inside code blocks); the bibliography uses CSS classes instead of heading ids.
- Language detection (`de` default, `en` when clearly English) sets quotes („…“ vs “…”) and `<html lang>` for hyphenation; optional `lang` request field overrides it.
- Kept from before: raw HTML allowed, `--`/`---`/`...` typography. Not adopted: `(c)`→© replacements (would hit enumerations like "(a), (b), (c)").
- Heading ids are GitHub-style (`#übersicht`, `#1-management-summary--elevator-pitch`), so internal links written for GitHub work.

**2026-12-20: Hardening pass (step 1 of modernization)**
- Fixed arbitrary file read / SSRF: Markdown allows raw HTML, and WeasyPrint's default fetcher loaded `file://` and internal URLs, so `<a rel="attachment" href="file:///etc/passwd">` embedded server files in the PDF. `SafeURLFetcher` now allows only `data:` and `http(s)` to public IPs, validated at connect time and on every redirect, with size (10 MB), count (50) and timeout (10 s) limits. Public images still render.
- `font` is whitelisted and `size` clamped to an int (6–24): both were interpolated into CSS unchecked (CSS injection → SSRF).
- Bad requests return 400 JSON; internal errors return a generic 500 and are logged with traceback; 413 is JSON.
- Pinned all dependencies; Python 3.11 → 3.13; image runs as non-root; dropped unused system packages (curl, cairo, gdk-pixbuf, libffi-dev). Rendered PDFs verified pixel-identical to the previous image.
- Raw HTML in Markdown stays allowed (consumers may rely on it); the fetcher is the security boundary.

**2026-04-17: Gunicorn 1 worker, 2 threads, max-requests 200** to reduce RAM on sporadic single-user load.

---

## Known Issues / Roadmap

Modernization steps 1–3 (harden → rendering → cleanup) are done; next are new features.

Deliberately left as is:
- **Mac app** (repo root) is frozen: own copy of `converter.py`/`pdf_style.css` with the old Python-Markdown rendering. Sharing the web converter would require a py2app rebuild and new GitHub release, a risk to the linked download for little gain. Touch it only for a concrete Mac-app request.
- Web UI fonts: the font menu offers only the three faces that differ in the container (values stay API-compatible; the API still accepts all five legacy names).

---

## Gotchas

- Rendering is two-pass when a table/code block spans pages (see Key Decisions). Keep the `md2pdf-blk-*` ids/markers and `_blocks_spanning_pages()` in sync; `tests/test_layout.py` covers it.
- Every WeasyPrint entry point (`HTML(...)`, `CSS(...)`) must get `url_fetcher=SafeURLFetcher()`; otherwise the file-read hole is back. `tests/test_security.py` catches this.
- Fonts are substitutes: Georgia/Palatino → Noto Serif, Helvetica/Arial → Liberation Sans, Times → Liberation Serif, code → DejaVu Sans Mono. Changing font packages or the base image changes how PDFs look.
- Rendering changes affect every consumer's PDFs. Before deploying parser/CSS changes, render real documents old vs new and compare (`pdftoppm` + `compare -metric AE`); samples: SNOption `dashboard/src/data/vendors.json` (`fullContent`, with the table→list transform from `toPdfMarkdown()` in `App.tsx`) and TypeGod notes.
- Blocked resources only log a WeasyPrint `ERROR` line and are left out; rendering continues.
- `railway up` must run from `web/` (that directory is linked; the repo root is not).
