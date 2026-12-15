import base64
import json
import re
from urllib.parse import urlsplit, parse_qs, unquote
import yaml
from .util import decode_subscription_text, decode_b64, safe_name

def _yaml_nodes(text):
    obj = yaml.safe_load(text)
    if isinstance(obj, dict) and isinstance(obj.get("proxies"), list):
        return [p for p in obj["proxies"] if isinstance(p, dict) and p.get("type") and p.get("server") and p.get("port")]
    return []

def _parse_ss(uri):
    body = uri[5:].split("#", 1)[0]
    name = unquote(uri.split("#", 1)[1]) if "#" in uri else "SS"
    query = ""
    if "?" in body:
        body, query = body.split("?", 1)
    if "@" in body:
        userinfo, hostpart = body.rsplit("@", 1)
        if ":" not in userinfo:
            userinfo = decode_b64(userinfo)
        method, password = userinfo.split(":", 1)
        host, port = hostpart.rsplit(":", 1)
    else:
        decoded = decode_b64(body)
        userinfo, hostpart = decoded.rsplit("@", 1)
        method, password = userinfo.split(":", 1)
        host, port = hostpart.rsplit(":", 1)
    node = {"name": safe_name(name), "type": "ss", "server": host.strip("[]"),
            "port": int(port), "cipher": method, "password": password, "udp": True}
    plugin = parse_qs(query).get("plugin", [""])[0]
    if plugin:
        parts = plugin.split(";")
        opts = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
        if parts[0] == "obfs-local":
            node["plugin"] = "obfs"
            node["plugin-opts"] = {"mode": opts.get("obfs", "http"),
                                   "host": opts.get("obfs-host", "")}
        elif parts[0] == "v2ray-plugin":
            node["plugin"] = "v2ray-plugin"
            node["plugin-opts"] = {"mode": opts.get("mode", "websocket")}
            for src, dst in (("host", "host"), ("path", "path")):
                if opts.get(src): node["plugin-opts"][dst] = opts[src]
            if "tls" in parts[1:]: node["plugin-opts"]["tls"] = True
    return node

def _parse_vmess(uri):
    payload = uri[8:]
    data = json.loads(decode_b64(payload))
    net = data.get("net", "tcp")
    node = {"name": safe_name(data.get("ps", "VMess")), "type": "vmess",
            "server": data["add"], "port": int(data["port"]),
            "uuid": data["id"], "alterId": int(data.get("aid", 0)),
            "cipher": data.get("scy", "auto"), "udp": True}
    if data.get("tls") == "tls":
        node["tls"] = True
        if data.get("sni"): node["servername"] = data["sni"]
        if data.get("fp"): node["client-fingerprint"] = data["fp"]
    if net == "ws":
        node["network"] = "ws"
        node["ws-opts"] = {"path": data.get("path", "/")}
        if data.get("host"): node["ws-opts"]["headers"] = {"Host": data["host"]}
    elif net == "grpc":
        node["network"] = "grpc"
        node["grpc-opts"] = {"grpc-service-name": data.get("path", "")}
    return node

def _parse_uri(uri):
    if uri.startswith("ss://"): return _parse_ss(uri)
    if uri.startswith("vmess://"): return _parse_vmess(uri)
    parts = urlsplit(uri)
    scheme = parts.scheme.lower()
    name = safe_name(unquote(parts.fragment) or scheme.upper())
    q = parse_qs(parts.query)
    host = parts.hostname
    port = parts.port
    if not host or not port: raise ValueError("missing host/port")
    if scheme == "trojan":
        node = {"name": name, "type": "trojan", "server": host, "port": port,
                "password": unquote(parts.username or ""), "udp": True}
        if q.get("sni"): node["sni"] = q["sni"][0]
        if q.get("allowInsecure"): node["skip-cert-verify"] = q["allowInsecure"][0].lower() == "true"
        return node
    if scheme == "vless":
        node = {"name": name, "type": "vless", "server": host, "port": port,
                "uuid": unquote(parts.username or ""), "udp": True}
        security = q.get("security", [""])[0]
        if security == "tls":
            node["tls"] = True
            if q.get("sni"): node["servername"] = q["sni"][0]
            if q.get("fp"): node["client-fingerprint"] = q["fp"][0]
        if q.get("type", [""])[0] == "ws":
            node["network"] = "ws"
            node["ws-opts"] = {"path": q.get("path", ["/"])[0]}
            if q.get("host"): node["ws-opts"]["headers"] = {"Host": q["host"][0]}
        elif q.get("type", [""])[0] == "grpc":
            node["network"] = "grpc"
            node["grpc-opts"] = {"grpc-service-name": q.get("serviceName", [""])[0]}
        if q.get("flow"): node["flow"] = q["flow"][0]
        return node
    if scheme in ("hysteria2", "hy2"):
        node = {"name": name, "type": "hysteria2", "server": host, "port": port,
                "password": unquote(parts.username or ""), "udp": True}
        if q.get("sni"): node["sni"] = q["sni"][0]
        if q.get("obfs"): node["obfs"] = q["obfs"][0]
        if q.get("obfs-password"): node["obfs-password"] = q["obfs-password"][0]
        return node
    raise ValueError(f"unsupported URI scheme: {scheme}")

def parse_subscription(raw):
    text = decode_subscription_text(raw)
    try:
        nodes = _yaml_nodes(text)
        if nodes: return nodes
    except Exception:
        pass
    nodes = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"): continue
        try:
            nodes.append(_parse_uri(line))
        except Exception:
            continue
    return nodes
