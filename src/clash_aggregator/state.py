import json
from pathlib import Path

STATE_PATH = Path("data/node_state.json")

def load_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_state(state):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

def update_state(state, key, success, latency=None, max_failures=3, recovery_successes=2):
    item = state.setdefault(key, {
        "failures": 0, "successes": 0, "active": False, "seen_before": False
    })
    was_active = bool(item.get("active", False))
    if success:
        item["failures"] = 0
        item["successes"] = item.get("successes", 0) + 1
        item["last_latency_ms"] = latency
        # First-ever successful test admits a node. A quarantined node must
        # pass the configured consecutive-success threshold before re-entry.
        if not item.get("seen_before", False):
            item["active"] = True
        elif was_active:
            item["active"] = True
        elif item["successes"] >= recovery_successes:
            item["active"] = True
        item["seen_before"] = True
    else:
        item["successes"] = 0
        item["failures"] = item.get("failures", 0) + 1
        item["seen_before"] = True
        if item["failures"] >= max_failures:
            item["active"] = False
    return item
