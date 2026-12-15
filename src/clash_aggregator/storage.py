import os, json, html
from datetime import datetime, timezone
from pathlib import Path

# GitHub Pages serves a static directory. The workflow uploads `public/` as the
# Pages artifact; nothing here talks to an external storage service.
PAGES_DIR = Path(os.getenv("PAGES_DIR", "public"))


def _sub_path() -> str:
    # Optional unguessable path segment. This is obscurity only, NOT access
    # control: on a public repo the Pages artifact and Actions logs are public.
    path = os.getenv("PUBLISH_SUB_PATH", "config.yaml").strip().strip("/")
    return path or "config.yaml"


def publish(config_text, report, v2ray_text=None):
    PAGES_DIR.mkdir(parents=True, exist_ok=True)

    dest = PAGES_DIR / _sub_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(config_text, encoding="utf-8")
    if v2ray_text is not None:
        (dest.parent / "v2ray.txt").write_text(v2ray_text, encoding="utf-8")

    # report.json holds only counts and latencies (no node names, URLs or keys).
    (PAGES_DIR / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    name = html.escape(str(report.get("config_name", "Clash Subscription Manager")))
    nodes = int(report.get("published_nodes", 0))
    # The landing page never reveals the subscription path or any credential.
    (PAGES_DIR / "index.html").write_text(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name}</title></head>
<body style="font-family:system-ui,sans-serif;max-width:40rem;margin:3rem auto;padding:0 1rem">
<h1>{name}</h1>
<p>Status: <strong>online</strong></p>
<p>Published nodes: {nodes}</p>
<p>Last updated: {updated}</p>
<p>Import the subscription URL you were given into your Mihomo-compatible client.</p>
</body></html>
""", encoding="utf-8")