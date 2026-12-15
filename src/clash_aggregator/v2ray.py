import base64
import json
from urllib.parse import quote, urlencode


def _host(server):
    return f"[{server}]" if ":" in str(server) else str(server)


def _b64url(text):
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def _ws_params(node, params):
    opts = node.get("ws-opts") or {}
    host = (opts.get("headers") or {}).get("Host", "")
    if host: params["host"] = host
    params["path"] = opts.get("path", "/")


def _grpc_params(node, params):
    params["serviceName"] = (node.get("grpc-opts") or {}).get("grpc-service-name", "")


def _h2_params(node, params):
    opts = node.get("h2-opts") or {}
    hosts = opts.get("host") or []
    if hosts: params["host"] = hosts[0]
    params["path"] = opts.get("path", "/")


def _transport(node, params):
    net = node.get("network", "tcp")
    if net == "ws":
        params["type"] = "ws"; _ws_params(node, params)
    elif net == "grpc":
        params["type"] = "grpc"; _grpc_params(node, params)
    elif net == "h2":
        params["type"] = "http"; _h2_params(node, params)
    elif net == "xhttp":
        opts = node.get("xhttp-opts") or {}
        params["type"] = "xhttp"
        if opts.get("host"): params["host"] = opts["host"]
        params["path"] = opts.get("path", "/")
        if opts.get("mode"): params["mode"] = opts["mode"]
    elif net in ("tcp", "raw"):
        params["type"] = "tcp"
        header = (node.get("tcp-opts") or {}).get("header") or {}
        if header.get("type") == "http": params["headerType"] = "http"
    else:
        return False
    return True


def _ss(node):
    if not node.get("cipher") or not node.get("password"):
        return None
    plugin = node.get("plugin")
    opts = node.get("plugin-opts") or {}
    plugin_str = ""
    if plugin == "obfs":
        plugin_str = f"obfs-local;obfs={opts.get('mode', 'http')};obfs-host={opts.get('host', '')}"
    elif plugin == "v2ray-plugin":
        plugin_str = f"v2ray-plugin;mode={opts.get('mode', 'websocket')}"
        if opts.get("host"): plugin_str += f";host={opts['host']}"
        if opts.get("path"): plugin_str += f";path={opts['path']}"
        if opts.get("tls"): plugin_str += ";tls"
    elif plugin:
        return None
    userinfo = _b64url(f"{node['cipher']}:{node['password']}")
    url = f"ss://{userinfo}@{_host(node['server'])}:{node['port']}"
    if plugin_str:
        url += "?plugin=" + quote(plugin_str, safe=";=")
    return url + "#" + quote(node["name"])


def _vmess(node):
    if node.get("reality-opts") or not node.get("uuid"):
        return None
    net = node.get("network", "tcp")
    if net == "raw":
        net = "tcp"
    if net not in ("tcp", "ws", "grpc", "h2", "http"):
        return None
    host, path = "", ""
    if net == "ws":
        opts = node.get("ws-opts") or {}
        host = (opts.get("headers") or {}).get("Host", "")
        path = opts.get("path", "/")
    elif net == "grpc":
        path = (node.get("grpc-opts") or {}).get("grpc-service-name", "")
    elif net == "h2":
        opts = node.get("h2-opts") or {}
        hosts = opts.get("host") or []
        host = hosts[0] if hosts else ""
        path = opts.get("path", "/")
    elif net == "http":
        opts = node.get("http-opts") or {}
        hosts = opts.get("host") or []
        host = hosts[0] if hosts else ""
        path = opts.get("path", "/")
    data = {
        "v": "2", "ps": node["name"], "add": str(node["server"]), "port": str(node["port"]),
        "id": node["uuid"], "aid": str(node.get("alterId", 0)),
        "scy": node.get("cipher") or "auto", "net": net, "type": "none",
        "host": host, "path": path,
        "tls": "tls" if node.get("tls") else "",
        "sni": node.get("servername", ""), "fp": node.get("client-fingerprint", ""),
    }
    return "vmess://" + base64.b64encode(json.dumps(data, ensure_ascii=False).encode()).decode()


def _trojan(node):
    if node.get("reality-opts") or not node.get("password"):
        return None
    params = {"security": "tls", "sni": node.get("sni") or node.get("servername") or ""}
    if not _transport(node, params):
        return None
    if node.get("skip-cert-verify"): params["allowInsecure"] = "1"
    return (f"trojan://{quote(str(node['password']), safe='')}@{_host(node['server'])}:{node['port']}"
            f"?{urlencode(params)}#{quote(node['name'])}")


def _vless(node):
    if not node.get("uuid"):
        return None
    reality = node.get("reality-opts") or {}
    security = "reality" if reality else ("tls" if node.get("tls") else "none")
    params = {"encryption": "none", "security": security}
    if not _transport(node, params):
        return None
    if node.get("servername"): params["sni"] = node["servername"]
    if node.get("client-fingerprint"): params["fp"] = node["client-fingerprint"]
    if node.get("flow"): params["flow"] = node["flow"]
    if reality:
        params["pbk"] = reality.get("public-key", "")
        if reality.get("short-id"): params["sid"] = reality["short-id"]
    if node.get("skip-cert-verify"): params["allowInsecure"] = "1"
    return (f"vless://{quote(str(node['uuid']), safe='')}@{_host(node['server'])}:{node['port']}"
            f"?{urlencode(params)}#{quote(node['name'])}")


def _hysteria2(node):
    if not node.get("password"):
        return None
    params = {}
    if node.get("sni"): params["sni"] = node["sni"]
    if node.get("skip-cert-verify"): params["insecure"] = "1"
    if node.get("obfs"):
        params["obfs"] = node["obfs"]
        if node.get("obfs-password"): params["obfs-password"] = node["obfs-password"]
    url = f"hysteria2://{quote(str(node['password']), safe='')}@{_host(node['server'])}:{node['port']}"
    if params:
        url += "?" + urlencode(params)
    return url + "#" + quote(node["name"])


_EXPORTERS = {"ss": _ss, "vmess": _vmess, "trojan": _trojan,
              "vless": _vless, "hysteria2": _hysteria2}


def build_subscription(nodes):
    links = []
    for node in nodes:
        exporter = _EXPORTERS.get(node.get("type"))
        if not exporter:
            continue
        try:
            link = exporter(node)
        except Exception:
            link = None
        if link:
            links.append(link)
    return base64.b64encode("\n".join(links).encode()).decode()