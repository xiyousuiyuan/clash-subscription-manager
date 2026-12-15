import json, re
from datetime import datetime, timezone, timedelta
from pathlib import Path

BEGIN = "<!-- STATS:BEGIN -->"
END = "<!-- STATS:END -->"
BJT = timezone(timedelta(hours=8))


def render(report):
    lat = report.get("latency_ms") or []
    if lat:
        speed = f"最快 {min(lat)} ms / 平均 {round(sum(lat)/len(lat))} ms / 最慢 {max(lat)} ms"
    else:
        speed = "无"
    src = ", ".join(f"{s['source']} {s['status']} {s.get('nodes', 0)}" for s in report.get("sources", []))
    updated = datetime.now(BJT).strftime("%Y-%m-%d %H:%M:%S")
    return (
        f"{BEGIN}\n"
        f"## 运行统计（每次运行自动替换，勿手改）\n\n"
        f"- 更新时间（北京时间）：{updated}\n"
        f"- 订阅源：{src or '无'}\n"
        f"- 收集 {report.get('raw_nodes', 0)} / 去重 {report.get('unique_nodes', 0)} / 实测 {report.get('tested_nodes', 0)}\n"
        f"- 四站全可达并通过筛选：{report.get('passed_nodes', report.get('published_nodes', 0))} 个；"
        f"发布 {report.get('published_nodes', 0)} 个\n"
        f"- 发布节点延迟（四目标平均）：{speed}\n"
        f"{END}"
    )


def update(readme_path="README.md", report_path="output/report.json"):
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    text = Path(readme_path).read_text(encoding="utf-8")
    section = render(report)
    # Drop any existing marked block (wherever it is) so the section stays at top.
    if BEGIN in text and END in text:
        text = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", "", text, flags=re.S)
    lines = text.split("\n")
    head_end = 0
    for i, line in enumerate(lines):
        if line.startswith("# "):
            head_end = i + 1
            break
    rest_start = head_end
    while rest_start < len(lines) and lines[rest_start].strip() == "":
        rest_start += 1
    head = "\n".join(lines[:head_end])
    new = (head + "\n\n" if head else "") + section + "\n\n" + "\n".join(lines[rest_start:])
    Path(readme_path).write_text(new, encoding="utf-8")


if __name__ == "__main__":
    update()