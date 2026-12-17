# Clash Subscription Manager（GitHub Pages 公开版）

<!-- STATS:BEGIN -->
## 运行统计（每次运行自动替换，勿手改）

- 更新时间（北京时间）：2026-12-17 14:03:36
- 订阅源：source-1 ok 2584, source-2 ok 423, source-3 ok 577, source-4 ok 500, source-5 ok 60
- 收集 4144 / 去重 3709 / 实测 3709
- 四站全可达并通过筛选：1744 个；发布 1000 个
- 发布节点延迟（四目标平均）：最快 14 ms / 平均 114 ms / 最慢 202 ms
<!-- STATS:END -->

Python + Mihomo 订阅聚合流水线：收集授权订阅 → 解析 → 去重 → 对 Google/X/GitHub/ChatGPT 实测 →
按失败/恢复状态筛选 → 生成单一 Mihomo YAML → 发布到 **GitHub Pages**。客户端导入公开 HTTPS 订阅即可自动更新。

> ⚠️ **公开即全公开**：公开仓库 + 公开 Pages 无鉴权。`config.yaml` 含节点完整凭据；Actions 工件与日志 likewise 人人可下载/查看。`PAGES_SUB_TOKEN` 只是让 URL 难猜，**不是访问控制**。只发布你愿意完全公开的节点；勿用公共节点跑敏感流量；泄露只能在源头轮换。需真正鉴权请改私有仓库 + 前置代理。

## 功能

- 解析 Clash YAML 与 `ss/vmess/trojan/vless/hysteria2(hy2)` 分享链接、base64 订阅。
- SHA-256 指纹去重（不含节点名）；重名自动加后缀。
- 多目标实测：节点须 **Google/X/GitHub/ChatGPT 全部可达** 才入选；延迟取四目标平均。
- 失败隔离 / 连续成功恢复，状态用 `actions/cache` 跨运行持久化。
- 分组：`自动选择`(url-test)、`速度排序`(select，按实测速度升序)、区域组、`全部节点`。
- 内置分流规则：私有网段与 GEOSITE/GEOIP 中国域名/IP 直连，其余走`节点选择`；geo 数据自动更新。
- 同步生成 v2ray 订阅（base64 分享链接），与 Clash 配置同目录发布，节点与排序一致。
- 外部 cron（cron-job.org）每 2 小时触发为主，GitHub schedule 每 6 小时兜底，另加 push + 手动触发；每次运行把统计写回本文「运行统计」章节。

## 架构

```
订阅(secrets) → collect → parse → 去重 → Mihomo 多目标测速 → 状态筛选/排序 → build YAML
        actions/cache(node_state) ↺                                            ↓
                                              public/ → upload-pages-artifact → deploy-pages → Pages
```

模块（`src/clash_aggregator/`）：`main` 编排；`collector` 拉取订阅；`parser` 解析；`util` 指纹/解码；
`tester` 起临时 Mihomo 并发测延迟；`state` 失败/恢复状态机；`builder` 生成分组与规则；
`storage` 写 `public/`；`readme_stats` 替换本文统计章节。

工作流（`.github/workflows/build.yml`）：checkout → python → 依赖 → 下载 Mihomo → 恢复状态缓存 →
构建测速 → **更新并推送 README 统计** → configure/upload/deploy Pages → 诊断工件。
零节点通过则运行失败、保留上次发布配置。

## 配置

**订阅 secrets**（Settings → Secrets and variables → Actions，勿提交）：`SUB_URL_1…5`（必填≥1；
`collector` 最多读 20，需更多在 workflow `env:` 加槽位）；可选 `PAGES_SUB_TOKEN`（≥32 位随机串）。

**`config/settings.yaml`** 关键项：
- `mihomo.test_urls`：发布前实测目标列表（全可达才入选）；用同域轻量路径（generate_204/robots.txt）加速实测，可达性语义不变；`test_url` 为客户端 url-test 复测目标。
- `mihomo.max_latency_ms`(800)：延迟上限，0 关闭；`timeout_ms`、`test_workers`(≤50)。
- `filter.max_failures`(3) / `recovery_successes`(2)：隔离与恢复阈值。
- `filter.max_output_nodes`(1000)：发布上限，0 不限。
- `output.interval_seconds` / `tolerance_ms`：url-test 复测间隔与容差。

**环境变量**：`PUBLISH_TO_PAGES`(true)、`PUBLISH_SUB_PATH`(config.yaml)、`PAGES_DIR`(public)、`MIHOMO_BIN`、`SUB_URL_n`。

**Actions 权限**：`contents: write`（回推 README）、`pages: write`、`id-token: write`、`actions: read`。
Settings → Pages → Source 选 **GitHub Actions**；对 fork/首次贡献者要求审批、不给 fork PR 写令牌。

## 部署与客户端

1. 公开仓库（默认分支 main）→ Settings → Pages → Source: GitHub Actions。
2. 配置 secrets → Actions → Run workflow（外部 cron 每 2 小时为主，GitHub schedule 每 6 小时兜底）。
3. 订阅 URL：`https://<user>.github.io/<repo>/config.yaml`（有 token 则 `/sub/<token>/config.yaml`）。勿公开贴带 token 的 URL。
- Windows：Clash Verge Rev → Profiles → New → Remote，粘贴 URL，设更新间隔。
- Android：FlClash → 添加远程配置，同一 URL。拉取失败则经可信通道下载后本地导入；勿关 TLS 校验。
4. v2ray 订阅：同目录 `v2ray.txt`（如 `https://<user>.github.io/<repo>/v2ray.txt`，有 token 则 `/sub/<token>/v2ray.txt`）。
- Windows：v2rayN → 订阅分组 → 添加订阅 URL；Android：v2rayNG / NekoBox → 订阅导入。
- hysteria2 节点需客户端支持（v2rayN 走 sing-box 内核、NekoBox 原生支持）；纯 Xray 内核客户端会忽略该协议。

## 本地开发

```bash
pip install -r requirements.txt
# 干跑：PUBLISH_TO_PAGES=false MIHOMO_BIN=<mihomo路径> SUB_URL_1=<订阅> PYTHONPATH=src
python -m clash_aggregator.main
# 预览站点：PUBLISH_TO_PAGES=true 后 python -m http.server -d public 8080
```
勿提交 `public/`、`output/`、`data/`、`config/subscriptions.yaml`。

## 限制与安全

- 解析器非万能转换器，不支持的高级传输被跳过；优先用机场签发 YAML。区域分组按名称而非地理。
- v2ray 订阅无法表达的节点（特殊插件/传输）仅在 `v2ray.txt` 中跳过，Clash 配置不受影响。
- runner 测速是云端快照，不保证中国大陆连通性。规则：私有网段 + GEOSITE/GEOIP CN 直连，其余走`节点选择`；geo 数据取自 MetaCubeX meta-rules-dat（jsDelivr 镜像）。DNS 仅国内 DoH；`GEOIP,CN` 带 no-resolve，国外域名经 fake-ip 交由代理远端解析，避免污染与解析等待。
- 仅从 MetaCubeX 官方 release 下载 Mihomo；不从订阅源下载可执行文件。
- 订阅 URL/配置/状态/token 一律不提交；公开仓库日志勿回显 secret；泄露在源头轮换。
- `report.json` 仅含数量/延迟时可公开；加入节点名等元数据则停止公开。