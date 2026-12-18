import json, os, time, yaml
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .collector import collect
from .util import fingerprint, safe_name
from .tester import test_nodes
from .state import load_state, save_state, update_state
from .builder import build_config, dump_config
from .v2ray import build_subscription
from .storage import publish

def main():
    t0 = time.monotonic()
    settings = yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))
    Path("output").mkdir(exist_ok=True)
    # Prior node state is restored into data/node_state.json by the workflow's
    # actions/cache step; on a fresh checkout load_state() simply returns {}.
    state = load_state()
    raw_nodes, sources = collect()
    # Local runs re-test the previous local output alongside the fresh pool so
    # known-good nodes survive pool rotation; CI never sets this env.
    if os.getenv("MERGE_PREVIOUS_LOCAL", "").lower() == "true":
        prev_path = os.getenv("LOCAL_PREVIOUS_CONFIG", "")
        if prev_path and Path(prev_path).exists():
            prev_nodes = yaml.safe_load(Path(prev_path).read_text(encoding="utf-8")).get("proxies") or []
            raw_nodes = raw_nodes + prev_nodes
            sources.append({"source": "previous-local", "status": "ok", "nodes": len(prev_nodes)})

    # Normalize names and deduplicate by full protocol identity.
    unique = {}
    for idx, node in enumerate(raw_nodes):
        node = dict(node)
        node["name"] = safe_name(node.get("name", f"node-{idx+1}"))
        key = fingerprint(node)
        if key not in unique:
            unique[key] = node
    candidates = list(unique.items())

    # Mihomo requires unique proxy names. Preserve readable labels and append
    # a short identity suffix only when two distinct nodes share a label.
    used_names = set()
    for key, node in candidates:
        base = node["name"]
        if base in used_names:
            node["name"] = f"{base}-{key[:6]}"
        used_names.add(node["name"])

    # Avoid exposing node names or credentials in logs.
    print(f"Collected {len(raw_nodes)} nodes; {len(candidates)} unique candidates.")
    results = test_nodes([n for _, n in candidates], settings)
    by_name = {r["name"]: r for r in results}

    kept = []
    max_latency = int(settings["mihomo"].get("max_latency_ms", 800))
    recovery = int(settings["filter"].get("recovery_successes", 2))
    max_failures = int(settings["filter"].get("max_failures", 3))
    for key, node in candidates:
        result = by_name.get(node["name"], {"ok": False, "latency_ms": None})
        ok = bool(result["ok"]) and (max_latency <= 0 or result["latency_ms"] <= max_latency)
        item = update_state(
            state, key, ok, result.get("latency_ms"),
            max_failures=max_failures, recovery_successes=recovery
        )
        # New nodes enter after one successful test; previously quarantined
        # nodes need the configured recovery count.
        if ok and (item.get("active") or item.get("successes", 0) >= recovery):
            kept.append((node, result["latency_ms"]))
        elif not ok and item.get("failures", 0) < max_failures and item.get("active"):
            # Keep transient failures only in state, not in published config.
            pass

    kept.sort(key=lambda x: x[1])
    passed = len(kept)
    limit = int(settings["filter"].get("max_output_nodes", 300))
    if limit > 0: kept = kept[:limit]
    final_nodes = [x[0] for x in kept]

    config = build_config(final_nodes, settings)
    config_text = dump_config(config)
    # Validate generated YAML before publishing.
    yaml.safe_load(config_text)
    Path("output/config.yaml").write_text(config_text, encoding="utf-8")
    v2ray_text = build_subscription(final_nodes)
    Path("output/v2ray.txt").write_text(v2ray_text, encoding="utf-8")
    report = {
        "config_name": settings["output"].get("config_name", "Clash Subscription Manager"),
        "sources": sources, "raw_nodes": len(raw_nodes),
        "unique_nodes": len(candidates), "tested_nodes": len(results),
        "passed_nodes": passed,
        "published_nodes": len(final_nodes),
        "latency_ms": [x[1] for x in kept]
    }
    Path("output/report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    save_state(state)
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    print(f"更新时间（北京时间）：{now}")
    print(f"收集 {len(raw_nodes)} / 去重 {len(candidates)} / 实测 {len(results)}")
    print(f"四站全可达并通过筛选：{passed} 个；发布 {len(final_nodes)} 个")
    if kept:
        lats = [x[1] for x in kept]
        print(f"发布节点延迟（四目标平均）：最快 {min(lats)} ms / 平均 {int(sum(lats) / len(lats))} ms / 最慢 {max(lats)} ms")
    print(f"运行耗时：{int(time.monotonic() - t0)} 秒")
    if not final_nodes:
        raise SystemExit("No nodes passed the quality filter; previous published config remains untouched.")
    if os.getenv("PUBLISH_TO_PAGES", "true").lower() == "true":
        publish(config_text, report, v2ray_text)

if __name__ == "__main__":
    main()
