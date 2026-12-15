import base64
import hashlib
import json
import re
from urllib.parse import unquote

def decode_subscription_text(raw: str) -> str:
    text = raw.lstrip("\ufeff").strip()
    if not text:
        return text
    # Keep YAML as-is; otherwise try base64 share-link payload.
    if text.startswith(("proxies:", "port:", "mixed-port:", "payload:")) or "\nproxies:" in text:
        return text
    compact = re.sub(r"\s+", "", text)
    try:
        decoded = base64.b64decode(compact + "=" * (-len(compact) % 4)).decode("utf-8")
        if "://" in decoded or "proxies:" in decoded:
            return decoded
    except Exception:
        pass
    return text

def fingerprint(node: dict) -> str:
    # Include protocol-specific identity and transport/security fields.
    excluded = {"name", "udp", "dialer-proxy", "interface-name", "routing-mark"}
    identity = {k: v for k, v in node.items() if k not in excluded}
    canonical = json.dumps(identity, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

def safe_name(value: str) -> str:
    value = re.sub(r"[\x00-\x1f]", "", str(value)).strip()
    return value[:80] or "unnamed-node"

def decode_b64(value: str) -> str:
    value = unquote(value)
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)).decode("utf-8")
    except Exception:
        return base64.b64decode(value + "=" * (-len(value) % 4)).decode("utf-8")
