# Clash Subscription Manager v2.0.0（GitHub Pages 公开版）

一个基于 **Python + Mihomo** 的订阅聚合流水线：收集你授权的订阅链接 → 解析常见格式 → 去重 →
用 Mihomo 实测延迟 → 跟踪连续失败/恢复 → 生成单一 Mihomo YAML → **发布到 GitHub Pages**。
Windows / Android 客户端把发布出的公开 HTTPS 地址作为远程配置导入，即可定期自动更新。

本版本已移除 Cloudflare R2 与令牌保护 Worker，**仅通过 GitHub Pages 分发**，面向**公开仓库 + 公开 Pages**。

---

## ⚠️ 先读这里：「公开」意味着什么

GitHub Pages 没有鉴权。从公开仓库发布到公开 Pages，等于把节点交给所有人：

- **`config.yaml` 含节点完整凭据**——服务器地址、端口、密码、UUID、传输/TLS 选项。任何拿到 URL 的人都能使用你的节点并看到这些秘密。
- **Actions 工件公开**：公开仓库下，任何人都能从运行页下载 `github-pages` 与 `build-report` 工件，与 URL 是否「难猜」无关。
- **Actions 日志公开**：流水线只打印数量（不打印节点名/URL/密钥），secret 会被掩码——但仍应假设打印内容人人可见。
- **难猜的 URL 路径只是混淆，不是访问控制**：`PAGES_SUB_TOKEN` 只让在线 URL 更难被猜到，保护不了工件，也挡不住已持有链接的人。

**只发布你愿意完全公开的节点**（一次性/授权公共节点）。不要发布付费私有凭据；不要用公共节点跑银行、支付、工作或任何敏感流量。一旦泄露，只能在源头轮换凭据——已复制的数据无法撤回。

若需要真正的访问控制，请勿使用本公开版：改用私有仓库并在配置前置鉴权代理。

---

## 功能特性

- 支持 Clash YAML 订阅与常见分享链接：`ss://`、`vmess://`、`trojan://`、`vless://`、`hysteria2://` / `hy2://`，以及 base64 包裹的分享链接订阅。
- 去重：对「协议身份 + 传输/安全选项」做 SHA-256 指纹（不含节点名）。
- 测速：在 runner 上通过 Mihomo 本地控制器 API 做 HTTP 延迟测试。
- 失败/恢复跟踪：用 `actions/cache` 跨运行持久化，无需外部存储。
- 区域分组：按节点名推断；无法识别的归入 `其他地区`。
- 定时发布：每 6 小时一次 + push 到 `main` + 手动触发。
- 附带静态状态页 `index.html` 与非敏感诊断 `report.json`。

---

## 架构

### 流水线数据流

```
订阅链接(secrets) ─► collect 收集 ─► parse 解析 ─► 指纹去重 ─► Mihomo 测速 ─► 筛选/排序 ─► build 生成 YAML
                                                                          │
                          actions/cache(node_state.json) ◄────────────────┤  失败/恢复计数
                                                                          ▼
                                                    public/ ─► upload-pages-artifact ─► deploy-pages
                                                                          ▼
                                          https://<user>.github.io/<repo>/…/config.yaml
```

### 模块职责（`src/clash_aggregator/`）

| 模块 | 职责 |
|---|---|
| `main.py` | 编排全流程：读配置 → 收集 → 去重 → 测速 → 状态更新 → 筛选排序 → 生成/校验 YAML → 发布 |
| `collector.py` | 读取订阅源（环境变量 `SUB_URL_1…20` + 本地 `config/subscriptions.yaml`），HTTP 拉取，去重相同 URL |
| `parser.py` | 解析 Clash YAML 与分享链接，输出标准化节点字典 |
| `util.py` | base64 解码、`fingerprint()` 指纹、`safe_name()` 名称清洗 |
| `tester.py` | 启动临时 Mihomo（本地控制器 + 随机 secret），并发调用 `/proxies/<name>/delay` 测延迟 |
| `state.py` | 节点状态读写与 `update_state()`：连续失败隔离、连续成功恢复 |
| `builder.py` | 生成 Mihomo 配置：区域分组、`速度排序`/`url-test`/`select` 组、DNS、规则 |
| `storage.py` | 发布器：把配置/报告/状态页写入本地 `public/` 目录（供 Pages 上传） |

### 关键机制

- **去重与命名**：按指纹去重；Mihomo 要求代理名唯一，重名时追加指纹前 6 位后缀。
- **测速**：Mihomo 控制器绑定 `127.0.0.1:<controller_port>`，随机 secret；并发数上限 50。对 `mihomo.test_urls` 逐个目标实测（Google/X/Pixiv/ChatGPT），**全部可达才入选**，任一失败即淘汰（短路，死节点只耗一次超时）；延迟取各目标平均值用于排序。
- **速度排序分组**：`速度排序` 为 `select` 组，成员按实测延迟升序（快的在前），供手动挑选；`自动选择` 仍为 `url-test` 自动选最快。
- **状态机**：新节点首次测速成功即入选；被隔离节点需连续 `recovery_successes` 次成功才回归；连续 `max_failures` 次失败被隔离。
- **筛选排序**：延迟超过 `max_latency_ms` 剔除；按延迟升序；截断到 `max_output_nodes`。
- **安全阀**：生成后先 `yaml.safe_load` 校验；若零节点通过则运行失败，**保留上次已发布配置**。
- **发布**：`public/<PUBLISH_SUB_PATH>`（默认 `config.yaml`）+ `report.json` + `index.html`；状态文件不发布，仅留在 `data/` 供缓存。

### GitHub Actions 工作流（`.github/workflows/build.yml`）

触发：`schedule`(每 6 小时) / `push`(main 且改动 src、settings、workflow) / `workflow_dispatch`。

步骤：checkout → setup-python → 装依赖 → 下载 Mihomo（release JSON 存文件再解析，避免参数超长）→
`actions/cache` 恢复节点状态 → 计算发布路径 → 构建测速（写 `public/`）→ configure-pages →
upload-pages-artifact(`public/`) → deploy-pages → 上传诊断工件。

---

## 配置

### 1. 订阅链接（secrets，勿提交）

仓库 → Settings → Secrets and variables → Actions：

| Secret | 必填 | 说明 |
|---|---|---|
| `SUB_URL_1` … `SUB_URL_5` | 是(≥1) | 你授权的订阅链接 |
| `PAGES_SUB_TOKEN` | 否 | ≥32 位随机串，生成难猜 URL 路径 |

- 工作流默认暴露 5 个槽位；`collector.py` 最多读 20 个。要用更多，在 workflow `env:` 里照样子加 `SUB_URL_6: ${{ secrets.SUB_URL_6 }}`… 并设对应 secret。
- 本地运行可复制 `config/subscriptions.example.yaml` 为 `config/subscriptions.yaml`（已被 `.gitignore` 排除）。
- 生成 token：`python -c "import secrets; print(secrets.token_urlsafe(36))"`

### 2. 运行参数（`config/settings.yaml`）

```yaml
mihomo:
  test_url: "https://www.gstatic.com/generate_204"  # 客户端 url-test 复测目标
  test_urls:              # 发布前实测目标：节点须全部可达才入选
    - "https://www.google.com/generate_204"
    - "https://x.com"
    - "https://www.pixiv.net"
    - "https://chatgpt.com"
  timeout_ms: 7000        # 单目标测速超时
  test_workers: 25        # 测速并发（上限 50）
  max_latency_ms: 800     # 延迟上限，0 关闭
  controller_port: 19090  # 临时 Mihomo 控制器端口
  log_level: "warning"
filter:
  recovery_successes: 2   # 隔离节点回归所需连续成功次数
  max_failures: 3         # 连续失败隔离阈值
  max_output_nodes: 300   # 输出节点上限，0 不限
output:
  config_name: "Clash Subscription Manager"
  interval_seconds: 300   # url-test 组复测间隔
  tolerance_ms: 80        # url-test 容差
```

### 3. 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PUBLISH_TO_PAGES` | `true` | 是否写 `public/`；本地干跑设 `false` |
| `PUBLISH_SUB_PATH` | `config.yaml` | `public/` 内的发布路径；workflow 用 token 设为 `sub/<token>/config.yaml` |
| `PAGES_DIR` | `public` | 发布目录 |
| `MIHOMO_BIN` | `mihomo` | 本地 Mihomo 可执行文件路径 |
| `SUB_URL_n` | — | 订阅链接 |

### 4. GitHub Actions 权限

```yaml
permissions:
  contents: read    # 检出公开仓库
  pages: write      # 部署 Pages 工件
  id-token: write   # deploy-pages 所需 OIDC
  actions: read     # deploy-pages 列出 github-pages 工件
```

Settings → Actions → General：保持只读默认；对 fork/首次贡献者要求审批；**禁止给 fork PR 写令牌**。
Settings → Pages → Source 选 **GitHub Actions**。

---

## 部署与使用

1. 上传本项目到**公开**仓库（默认分支 `main`）。
2. Settings → Pages → Source 选 **GitHub Actions**。
3. 配置 secrets（见上）。
4. Actions → 「Build and publish to GitHub Pages」→ Run workflow（亦每 6 小时自动跑）。

订阅 URL（首次部署后）：
- 无 token：`https://<user>.github.io/<repo>/config.yaml`
- 有 token：`https://<user>.github.io/<repo>/sub/<PAGES_SUB_TOKEN>/config.yaml`

自行用 secret 拼出带 token 的 URL，**不要贴到公开 issue/README/日志**。

### 客户端远程更新

- **Windows — Clash Verge Rev**：Profiles → New → Remote，粘贴订阅 URL，设更新间隔（如 360 分钟），保存并启用。
- **Android — FlClash**（或其它维护中的 Mihomo 客户端）：添加远程配置，粘贴同一 URL，设自动更新。
- 设备 VPN/TUN 权限为本地设置。若客户端拉取失败，经可信通道下载 YAML 后本地导入；**不要关闭 TLS 校验**。

---

## 本地开发

```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS/Linux:         source .venv/bin/activate
pip install -r requirements.txt
```

干跑（不发布）：

```powershell
$env:PUBLISH_TO_PAGES="false"
$env:MIHOMO_BIN="C:\tools\mihomo.exe"
$env:SUB_URL_1="https://你的授权订阅"
$env:PYTHONPATH="src"
python -m clash_aggregator.main
```

预览站点：设 `PUBLISH_TO_PAGES="true"` 后 `python -m http.server -d public 8080`。
勿提交 `public/`、`output/config.yaml`、`data/`。

---

## 重要限制

1. 解析器覆盖常见 URI 变体，非万能转换器；不支持的高级传输会被跳过。优先用机场签发的 Mihomo/Clash YAML。
2. 区域分组基于名称而非地理位置；命名习惯不同请改 `builder.py` 的 `region()`。
3. GitHub runner 未必能连通所有节点；输出是云端质量快照，不保证中国大陆连通性。
4. 默认规则 `MATCH,节点选择` 仅为简单默认；日常使用前请自行添加合规路由策略。
5. 仅从 MetaCubeX 官方 release 下载 Mihomo 本体；绝不从订阅源下载任意可执行文件。

## 安全清单

- 视所有发布节点为**完全公开**；只用一次性/授权公共节点。
- 订阅 URL 放 secrets；勿提交 URL、配置、状态、token。
- 公开仓库下勿在日志回显带 token 的 URL 或任何 secret。
- fork/首次贡献者运行需审批；不给 fork PR 写令牌。
- `permissions:` 保持最小（contents read / pages write / id-token write / actions read）。
- 泄露后在源头轮换订阅与节点凭据；已复制数据无法撤回。
- `report.json` 仅含数量/延迟时可公开；若加入节点名等元数据则停止公开。