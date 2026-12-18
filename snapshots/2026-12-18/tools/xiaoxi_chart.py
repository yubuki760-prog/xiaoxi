#!/usr/bin/env python3
"""xiaoxi_chart.py — 筱溪项目图表生成落地工具

包装全局 chart-visualization 技能的 generate.js（调蚂蚁 gpt-vis 服务），
把返回的远程图片 URL 下载到本地，输出可引用的本地路径。

用法:
  python tools/xiaoxi_chart.py --payload payload.json --out test_output/charts/demo.png

payload.json 格式（参考 .trae 全局技能 chart-visualization/references/）:
  {"tool":"generate_line_chart","args":{"data":[...],"title":"...","xField":"date","yField":"close"}}

支持的 tool 名见 references/generate_*_chart.md（area/bar/column/line/pie/radar/scatter/...）。
"""
import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

with contextlib.suppress(Exception):
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_RUNTIME_ROOT = os.path.join(PROJECT_ROOT, ".runtime", "python311_full")
_BUNDLED_NODE_CANDIDATES = (
    os.path.join(_RUNTIME_ROOT, "Lib", "site-packages", "nodejs_wheel", "node.exe"),
    os.path.join(sys.prefix, "Lib", "site-packages", "nodejs_wheel", "node.exe"),
)
_SKILL_CANDIDATES = (
    os.environ.get("XIAOXI_CHART_SKILL_DIR", ""),
    os.path.join(os.path.expanduser("~"), ".trae-cn", "skills", "chart-visualization"),
    os.path.join(PROJECT_ROOT, ".trae", "skills", "chart-visualization"),
)
CWD = next((path for path in _SKILL_CANDIDATES if path and os.path.isfile(os.path.join(path, "scripts", "generate.js"))), _SKILL_CANDIDATES[1])


def _resolve_node() -> str:
    """发现 node 可执行文件：PATH 优先，回退捆绑 nodejs_wheel，再回退可读错误。"""
    which = shutil.which("node") or shutil.which("node.exe")
    if which:
        return which
    for candidate in _BUNDLED_NODE_CANDIDATES:
        if os.path.isfile(candidate):
            return candidate
    err = (
        "未找到 node 运行时：既不在 PATH 也未检测到捆绑 nodejs_wheel/node.exe。"
        "请安装 Node.js 或确认 .runtime/python311_full 未被破坏。"
    )
    raise RuntimeError(err)


def run(payload: dict) -> str:
    """调 generate.js，返回图片 URL。"""
    script = os.path.join(CWD, "scripts", "generate.js")
    if not os.path.isfile(script):
        msg = (
            "未找到 chart-visualization 技能的 scripts/generate.js；"
            "请设置 XIAOXI_CHART_SKILL_DIR 为技能目录"
        )
        raise RuntimeError(msg)
    node = _resolve_node()
    # nosec 多码必须空格分隔：bandit NOSEC_COMMENT_TESTS 正则逗号无空格只解析出末码（B603 会被漏豁免）
    proc = subprocess.run(  # nosec B603 B607
        [node, "scripts/generate.js", json.dumps(payload, ensure_ascii=False)],
        cwd=CWD, capture_output=True, text=True, encoding="utf-8",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    out = (proc.stdout or "").strip()
    if proc.returncode != 0:
        msg = f"generate.js 失败 rc={proc.returncode}: {proc.stderr or out}"
        raise RuntimeError(msg)
    # 输出可能是纯 URL 或带其它文本，取最后一个 http(s):// 行
    url = None
    for line in out.splitlines():
        line = line.strip()
        if line.startswith(("http://", "https://")):
            url = line
    if not url:
        msg = f"未在输出中找到图片 URL，原始输出: {out[:300]}"
        raise RuntimeError(msg)
    return url


def download(url: str, out_path: str) -> str:
    if not url.startswith(("http://", "https://")):
        msg = f"仅允许 http/https 图片 URL，拒绝: {url[:200]}"
        raise ValueError(msg)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "xiaoxi-chart/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(out_path, "wb") as f:  # nosec B310  # scheme 已白名单校验，仅下载 http(s) 图片
        f.write(resp.read())
    return out_path


def main():
    p = argparse.ArgumentParser(description="筱溪图表生成并落地")
    p.add_argument("--payload", required=True, help="payload JSON 文件路径")
    p.add_argument("--out", default=None, help="输出图片路径（默认 test_output/charts/<type>_<ts>.png）")
    args = p.parse_args()

    with open(args.payload, encoding="utf-8") as f:
        payload = json.load(f)
    tool = payload.get("tool", "chart")
    out = args.out or os.path.join(
        "test_output", "charts", f"{tool}_{int(time.time())}.png"
    )
    print(f"生成图表 {tool} ...")
    url = run(payload)
    print(f"远程 URL: {url}")
    local = download(url, out)
    print(f"已落地: {local}")
    print(f"大小: {os.path.getsize(local)} bytes")


if __name__ == "__main__":
    main()
