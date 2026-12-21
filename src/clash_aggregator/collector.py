import os
import httpx
import yaml
from .parser import parse_subscription

def load_sources():
    # URLs are provided through GitHub Actions secrets, never committed.
    sources = []
    for i in range(1, 21):
        url = os.getenv(f"SUB_URL_{i}", "").strip()
        if url:
            sources.append((f"source-{i}", url))
    local = "config/subscriptions.yaml"
    if os.path.exists(local):
        try:
            cfg = yaml.safe_load(open(local, encoding="utf-8")) or {}
            for item in cfg.get("subscriptions", []):
                if not item.get("enabled", True): continue
                url = os.getenv(item.get("url_env", ""), item.get("url", "")).strip()
                print(f"DEBUG: item name={item.get('name')}, url_env={item.get('url_env')}, url={url}")
                if url: sources.append((item.get("name", "source"), url))
        except Exception as e:
            print(f"Cannot read local subscriptions config: {e}")
    # Deduplicate identical URL entries without printing credentials.
    seen, unique = set(), []
    for name, url in sources:
        if url not in seen:
            seen.add(url); unique.append((name, url))
    print(f"DEBUG: load_sources returning {len(unique)} sources: {unique}")
    return unique

def collect():
    nodes, report = [], []
    with httpx.Client(timeout=25, follow_redirects=True,
                      headers={"User-Agent": "ClashSubscriptionManager/1.0"}) as client:
        for name, url in load_sources():
            try:
                response = client.get(url)
                response.raise_for_status()
                parsed = parse_subscription(response.text)
                nodes.extend(parsed)
                report.append({"source": name, "status": "ok", "nodes": len(parsed)})
            except Exception as exc:
                report.append({"source": name, "status": "error", "error": type(exc).__name__})
    return nodes, report
