# Clash Subscription Manager v2.0.0 — GitHub Pages edition

A Python + Mihomo pipeline that collects your authorized subscriptions, parses common
formats, deduplicates nodes, tests delay with Mihomo, tracks consecutive failures, builds a
single Mihomo YAML, and **publishes it to GitHub Pages** on a schedule. Windows and Android
clients import the resulting public HTTPS URL as a remote profile and auto-update.

This edition removes Cloudflare R2 and the token-protected Worker. Delivery is **GitHub Pages
only**, from a **public repository** with **public Pages**.

---

## ⚠️ Read this first: what "public" means here

Publishing to public Pages from a public repo exposes your nodes to **everyone**. There is no
authentication on GitHub Pages.

- **`config.yaml` contains full node credentials** — server addresses, ports, passwords, UUIDs,
  and transport/TLS options. Anyone who obtains the URL can use your nodes and see these secrets.
- **Actions artifacts are public.** On a public repo, anyone can download the `github-pages`
  artifact and the `build-report` artifact from the run page, regardless of any "secret" URL path.
- **Actions logs are public.** The pipeline prints only counts (never node names, URLs, or keys),
  and secret values are masked — but assume anything printed is world-readable.
- **An unguessable URL path is obscurity, not access control.** `PAGES_SUB_TOKEN` only makes the
  live URL harder to guess; it does not protect the artifact or stop anyone who has the link.

**Only publish nodes you are willing to make fully public.** Use dedicated, throwaway, or
provider-authorized public nodes. Never publish paid/private airport credentials, and never route
banking, payment, work, or other sensitive traffic through public nodes. If a URL or node leaks,
rotate the subscription/node credentials at the source — you cannot "unpublish" copied data.

If you need real access control, do **not** use this public-Pages edition; keep the repo private
and put an authenticating proxy in front of the config.

---

## Features

- Clash YAML subscriptions and share-link schemes: `ss://`, `vmess://`, `trojan://`, `vless://`,
  `hysteria2://` / `hy2://`, plus base64-wrapped share-link feeds.
- Deduplication via SHA-256 fingerprint of protocol identity and transport/security options.
- Mihomo HTTP delay testing through its local controller API on the runner.
- Failure/recovery tracking persisted between runs with `actions/cache` (no external storage).
- Region groups inferred from node names; unknown names go to `其他地区`.
- Scheduled GitHub Actions run every six hours, on push to `main`, and manual dispatch.
- Static landing page (`index.html`) and non-sensitive diagnostics (`report.json`).

## How delivery works

```
subscriptions (secrets) ─► collect ─► parse ─► dedupe ─► Mihomo test ─► build config.yaml
                                                                          │
                       actions/cache (node_state.json) ◄──────────────────┤
                                                                          ▼
                                              public/  ─► upload-pages-artifact ─► deploy-pages
                                                                          ▼
                                          https://<user>.github.io/<repo>/…/config.yaml
```

The workflow uploads the generated `public/` directory as the official Pages artifact and
deploys it with `actions/deploy-pages`. No commit to a `gh-pages` branch is required, and no
generated config is ever committed to the repo.

---

## Repository setup

### 1. Create a public repository

Upload this project to a **public** GitHub repository (default branch `main`). Do **not** commit
subscription URLs, generated YAML, state, or `.env` files — `.gitignore` already excludes
`config/subscriptions.yaml`, `data/`, `output/`, and `public/`.

### 2. Enable GitHub Pages with Actions as the source

Repository → **Settings → Pages → Build and deployment → Source: GitHub Actions**.
(Not "Deploy from a branch".) The first successful workflow run publishes the site.

### 3. Add Actions secrets

Repository → **Settings → Secrets and variables → Actions → New repository secret**.

| Secret | Required | Value |
|---|---|---|
| `SUB_URL_1` … `SUB_URL_5` | yes (≥1) | Your authorized subscription URLs |
| `PAGES_SUB_TOKEN` | optional | Random ≥32-char string for an unguessable URL path |

Generate a token, e.g.:

```bash
python -c "import secrets; print(secrets.token_urlsafe(36))"
```

The workflow exposes five subscription slots. Add more `SUB_URL_n` lines to
`.github/workflows/build.yml` if needed (`collector.py` reads up to 20).

### 4. GitHub Actions permissions

The workflow declares least-privilege permissions at the top level:

```yaml
permissions:
  contents: read    # checkout the public repo
  pages: write      # deploy the Pages artifact
  id-token: write   # OIDC token required by actions/deploy-pages
  actions: read     # deploy-pages lists the uploaded github-pages artifact
```

Also check **Settings → Actions → General → Workflow permissions**:
- "Read repository contents and packages permissions" is sufficient; the workflow's own
  `permissions:` block grants the extra `pages`/`id-token` scopes it needs.
- Restrict who can edit workflows and who can approve runs. On a public repo, anyone can open a
  pull request — **never** enable "Send write tokens to workflows from fork pull requests", and
  require approval for first-time contributors. Secrets are not passed to fork PRs by default;
  keep it that way.

The deploy job targets the `github-pages` environment. If you add environment protection rules,
allow this workflow to deploy.

### 5. Run it

GitHub → **Actions → "Build and publish to GitHub Pages" → Run workflow**. It also runs every six
hours and on pushes to `main` that touch the pipeline. If zero nodes pass the filter, the run
fails and the previously published Pages config is left untouched.

---

## Your subscription URL

After the first deploy, the base URL is shown in the run's `github-pages` environment and in
**Settings → Pages**:

- Without `PAGES_SUB_TOKEN`:
  `https://<user>.github.io/<repo>/config.yaml`
- With `PAGES_SUB_TOKEN`:
  `https://<user>.github.io/<repo>/sub/<PAGES_SUB_TOKEN>/config.yaml`

Construct the tokenized URL yourself from your secret. **Do not paste it into public issues,
READMEs, or logs.** Remember: the token is obscurity only (see the warning above).

## Windows and Android remote update

Both clients fetch the same generated YAML and refresh it on their own interval.

- **Windows — Clash Verge Rev:** Profiles → New → Type "Remote", paste the subscription URL,
  set an update interval (e.g. 360 min), save and activate.
- **Android — FlClash (or another maintained Mihomo client):** Profiles → add remote profile →
  paste the same URL → set auto-update.
- Device VPN/TUN permissions remain local settings. If a client cannot fetch the URL, download
  the YAML through a trusted channel and import it as a local profile. **Do not disable TLS
  verification.**

GitHub Pages serves `.yaml` with a generic content type; mainstream Mihomo clients parse by
content, not by header. If a client insists on a specific type, import locally instead.

---

## Local development

```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS/Linux:         source .venv/bin/activate
pip install -r requirements.txt
```

Dry run without publishing (writes `output/` and, when enabled, `public/`):

```powershell
$env:PUBLISH_TO_PAGES="false"
$env:MIHOMO_BIN="C:\tools\mihomo.exe"
$env:SUB_URL_1="https://your-authorized-subscription"
$env:PYTHONPATH="src"
python -m clash_aggregator.main
```

To preview the site locally, set `PUBLISH_TO_PAGES="true"` and serve `public/`:

```bash
python -m http.server -d public 8080
```

`PUBLISH_SUB_PATH` controls the output path inside `public/` (default `config.yaml`).
Never commit `public/` or `output/config.yaml`.

## Tuning

Edit `config/settings.yaml`:
- `mihomo.max_latency_ms`: latency ceiling; `0` disables it.
- `filter.max_failures`: consecutive failures before quarantine.
- `filter.recovery_successes`: successful runs required for re-entry.
- `filter.max_output_nodes`: cap output size.
- `mihomo.test_url`: HTTP endpoint used for delay checks.

Mihomo's `url-test` groups re-test nodes on the client after import; the pipeline's initial test
runs on the GitHub runner.

## Important limitations

1. The starter parser supports common URI variants, not every advanced transport. Unsupported
   schemes are skipped. Prefer provider-issued Mihomo/Clash YAML where possible.
2. Region grouping is name-based, not geolocation. Adjust `region()` in `builder.py` for other
   naming conventions.
3. GitHub-hosted runners may not reach every node; the output is a cloud-runner quality snapshot,
   not a guarantee of mainland China connectivity.
4. Default rules use `MATCH,节点选择`. Add your own lawful routing policy before daily use.
5. Only Mihomo itself is downloaded (official MetaCubeX release). The project never downloads
   arbitrary executables from subscription sources.

## Security checklist

- Treat every published node as **fully public**; use only throwaway/authorized public nodes.
- Keep subscription URLs in Actions secrets; never commit them, the config, state, or tokens.
- Never echo the tokenized URL or any secret in logs on a public repo.
- Require approval for fork/first-time-contributor workflow runs; never grant write tokens to
  fork PRs.
- Keep `permissions:` minimal (`contents: read`, `pages: write`, `id-token: write`, `actions: read`).
- Rotate subscription URLs and node credentials at the source if exposed; copied data cannot be
  recalled.
- `report.json` is safe to publish only while it contains counts/latencies — if you add node names
  or other metadata, stop publishing it.