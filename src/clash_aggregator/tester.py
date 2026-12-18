import os, time, subprocess, tempfile, secrets
from pathlib import Path
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed
import httpx, yaml

def test_nodes(nodes, settings):
    if not nodes:
        return []
    mihomo = os.getenv("MIHOMO_BIN", "mihomo")
    port = int(settings["mihomo"].get("controller_port", 19090))
    secret = secrets.token_urlsafe(24)
    workers = int(settings["mihomo"].get("test_workers", 25))
    # A node must reach every target to be considered usable. Fall back to the
    # single legacy test_url when no list is configured.
    test_urls = settings["mihomo"].get("test_urls") or [settings["mihomo"]["test_url"]]
    timeout = settings["mihomo"]["timeout_ms"]
    with tempfile.TemporaryDirectory() as td:
        cfg = {
            "mixed-port": 17890, "allow-lan": False, "mode": "rule",
            "log-level": "error", "ipv6": False,
            "tcp-concurrent": True, "unified-delay": True,
            "external-controller": f"127.0.0.1:{port}",
            "secret": secret, "proxies": nodes
        }
        cfg_path = Path(td) / "test.yaml"
        cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        proc = subprocess.Popen([mihomo, "-d", td, "-f", str(cfg_path)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        results = []
        base = f"http://127.0.0.1:{port}"
        try:
            with httpx.Client(timeout=12, headers={"Authorization": f"Bearer {secret}"}) as client:
                for _ in range(40):
                    try:
                        if client.get(base).status_code < 500:
                            break
                    except Exception:
                        time.sleep(0.25)

                def check(node):
                    name = node["name"]
                    delays = []
                    for url in test_urls:
                        # Single probes are flaky (transitive packet loss can
                        # fail one target on an otherwise healthy node); retry
                        # once before disqualifying.
                        delay = 0
                        for _ in range(2):
                            try:
                                r = client.get(
                                    f"{base}/proxies/{quote(name, safe='')}/delay",
                                    params={"url": url, "timeout": timeout}
                                )
                                r.raise_for_status()
                                delay = int(r.json().get("delay", 0))
                            except Exception:
                                delay = 0
                            if delay > 0:
                                break
                        if delay <= 0:
                            return {"name": name, "ok": False, "latency_ms": None}
                        delays.append(delay)
                    mean = int(sum(delays) / len(delays))
                    return {"name": name, "ok": True, "latency_ms": mean}

                # Bound concurrency to avoid overwhelming the ephemeral runner
                # or the tested endpoints while keeping large feeds practical.
                with ThreadPoolExecutor(max_workers=max(1, min(workers, 50))) as pool:
                    futures = [pool.submit(check, node) for node in nodes]
                    for future in as_completed(futures):
                        results.append(future.result())
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    return results
