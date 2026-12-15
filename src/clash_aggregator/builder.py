import re, yaml
from .util import safe_name

def region(name):
    s = name.lower()
    if any(x in s for x in ["香港", "hong kong", "hongkong", " hk-", "hk " ]): return "香港节点"
    if any(x in s for x in ["台湾", "taiwan", " taipei", "tw-", "tw " ]): return "台湾节点"
    if any(x in s for x in ["日本", "japan", "tokyo", "osaka", "jp-", "jp " ]): return "日本节点"
    if any(x in s for x in ["新加坡", "singapore", "sg-", "sg " ]): return "新加坡节点"
    if any(x in s for x in ["美国", "united states", " usa", "us-", "us " , " los angeles", " san jose"]): return "美国节点"
    return "其他地区"

def build_config(nodes, settings):
    names = [n["name"] for n in nodes]
    groups = []
    all_names = names[:]
    groups.append({"name": "节点选择", "type": "select",
                   "proxies": ["自动选择", "速度排序", "香港节点", "台湾节点", "日本节点",
                               "新加坡节点", "美国节点", "其他地区", "全部节点", "DIRECT"]})
    groups.append({"name": "自动选择", "type": "url-test", "proxies": all_names,
                   "url": settings["mihomo"]["test_url"], "interval": settings["output"]["interval_seconds"],
                   "tolerance": settings["output"]["tolerance_ms"], "timeout": settings["mihomo"]["timeout_ms"]})
    # Nodes arrive pre-sorted by measured latency (fastest first); a select
    # group preserves that order for manual picking.
    groups.append({"name": "速度排序", "type": "select", "proxies": all_names or ["DIRECT"]})
    for group in ["香港节点", "台湾节点", "日本节点", "新加坡节点", "美国节点", "其他地区"]:
        subset = [n["name"] for n in nodes if region(n["name"]) == group]
        if subset:
            groups.append({"name": group, "type": "url-test", "proxies": subset,
                           "url": settings["mihomo"]["test_url"], "interval": settings["output"]["interval_seconds"],
                           "tolerance": settings["output"]["tolerance_ms"]})
        else:
            groups.append({"name": group, "type": "select", "proxies": ["DIRECT"]})
    groups.append({"name": "全部节点", "type": "select", "proxies": all_names or ["DIRECT"]})
    return {
        "mixed-port": 7890, "allow-lan": False, "mode": "rule",
        "log-level": "warning", "ipv6": False,
        "geodata-mode": True, "geo-auto-update": True, "geo-update-interval": 24,
        "geox-url": {
            "geoip": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/geoip.dat",
            "geosite": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/geosite.dat",
            "mmdb": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/country.mmdb",
        },
        "dns": {"enable": True, "ipv6": False, "enhanced-mode": "fake-ip",
                "fake-ip-range": "198.18.0.1/16",
                "fake-ip-filter": ["*.lan", "*.local", "+.msftconnecttest.com", "+.msftncsi.com"],
                "default-nameserver": ["223.5.5.5", "119.29.29.29"],
                "nameserver": ["https://223.5.5.5/dns-query", "https://120.53.53.53/dns-query"]},
        "proxies": nodes, "proxy-groups": groups,
        "rules": [
            "GEOSITE,private,DIRECT",
            "GEOSITE,cn,DIRECT",
            "GEOIP,private,DIRECT,no-resolve",
            # no-resolve: foreign fake-ip domains skip local DNS (polluted or
            # slow on CN networks) and are resolved remotely by the proxy.
            "GEOIP,CN,DIRECT,no-resolve",
            "MATCH,节点选择",
        ]
    }

def dump_config(config):
    return yaml.safe_dump(config, allow_unicode=True, sort_keys=False)
