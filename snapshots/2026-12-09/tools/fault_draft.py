#!/usr/bin/env python3
"""故障签名自动起草（compat_toolset 扩展 · 工具13）——闭环最后一步的脚手架。

病根面：强约束要求「修复闭环=代码修复+验证通过+签名入库三件齐」，但签名
JSON 手写格式易错（六字段漏一个=契约闸红灯）、且经常被忘掉。本工具从
改动现场自动收集事实，生成填好 4/6 字段的草稿：

  自动收集：id（时间戳序号）、date、fix（参数或 change_ledger 改动清单）、
  verify（参数或默认建议命令）
  必须手填：signature（报错原文关键句）、root_cause（一句话根因）

草稿落 test_output/scaffold_drafts/fault_signature_draft_<n>.json，手填两字段
后由 --commit 并入正式库（入库前跑契约校验）。

用法：
    python tools/fault_draft.py "修复了一句话描述" \
        --fix "core/xxx.py runner 感知解析" --verify "python tools/llm_doctor.py"
    python tools/fault_draft.py --commit fault_signature_draft_01.json
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SIG_PATH = PROJECT_ROOT / "test_output" / "fault_signatures.json"
DRAFT_DIR = PROJECT_ROOT / "test_output" / "scaffold_drafts"
REQUIRED = ("id", "signature", "root_cause", "fix", "verify", "date")


def _opt(argv: list[str], key: str) -> str:
    if key in argv:
        i = argv.index(key)
        return argv[i + 1] if i + 1 < len(argv) else ""
    return ""


def _existing_ids(entries: list[dict]) -> set[str]:
    return {str(e.get("id", "")) for e in entries}


def _next_id(entries: list[dict]) -> str:
    stamp = time.strftime("%Y%m%d")
    used = _existing_ids(entries)
    if DRAFT_DIR.is_dir():
        for path in DRAFT_DIR.glob("fault_signature_draft_*.json"):
            suffix = path.stem.rsplit("_", 1)[-1]
            if suffix.isdigit():
                used.add(f"FS-{stamp}-{suffix}")
            try:
                draft = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            draft_id = draft.get("id")
            if isinstance(draft_id, str):
                used.add(draft_id)
    n = len(entries) + 1
    while f"FS-{stamp}-{n:02d}" in used:
        n += 1
    return f"FS-{stamp}-{n:02d}"


def _display_path(path: Path) -> str:
    """工程内显示相对路径；测试或自定义目录在工程外时显示绝对路径。"""
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def _cmd_draft(argv: list[str]) -> int:
    desc = next((a for a in argv if not a.startswith("-")), "")
    if not desc:
        print("FAIL 缺少故障描述")
        print('用法: python tools/fault_draft.py "故障描述" --fix "修复内容" --verify "验证命令"')
        return 2
    fix = _opt(argv, "--fix") or desc
    verify = _opt(argv, "--verify") or "python tools/run_regression_gate.py（交付底线）"
    data = json.loads(SIG_PATH.read_text(encoding="utf-8"))
    draft = {
        "id": _next_id(data.get("entries", [])),
        "signature": "（必填：报错原文关键句，如 wrong number of tensors; expected 2131, got 720）",
        "root_cause": "（必填：一句话根因）",
        "fix": fix,
        "verify": verify,
        "date": time.strftime("%Y-%m-%d"),
    }
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    out = DRAFT_DIR / f"fault_signature_draft_{draft['id'].split('-')[-1]}.json"
    out.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"DRAFT-OK {_display_path(out)}")
    print("手填 signature / root_cause 两字段后：")
    print(f"  python tools/fault_draft.py --commit {out.name}")
    return 0


def _cmd_commit(argv: list[str]) -> int:
    name = _opt(argv, "--commit")
    draft_path = DRAFT_DIR / name if not Path(name).is_absolute() else Path(name)
    if not draft_path.is_file():
        print(f"FAIL 草稿不存在: {draft_path}")
        return 1
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if not str(draft.get(k, "")).strip()
               or draft[k].startswith("（必填")]
    if missing:
        print(f"FAIL 草稿仍有未填字段: {missing}（signature/root_cause 必须手填）")
        return 1
    data = json.loads(SIG_PATH.read_text(encoding="utf-8"))
    if draft["id"] in _existing_ids(data.get("entries", [])):
        print(f"FAIL id 重复: {draft['id']}")
        return 1
    data.setdefault("entries", []).append(draft)
    SIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = _contract_check()
    if not ok:
        # 入库破坏契约 → 回滚本次追加，草稿保留待修
        data["entries"].pop()
        SIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print("FAIL 入库后契约闸红灯，已回滚；检查字段内容")
        return 1
    print(f"COMMIT-OK {draft['id']} 已入签名库（契约闸通过）")
    draft_path.unlink()
    return 0


def _contract_check() -> bool:
    """importlib 直调契约闸 main()（避免 subprocess；判定以 exit 码为准）。"""
    import contextlib
    import importlib.util
    import io as _io

    spec = importlib.util.spec_from_file_location(
        "check_fault_signatures",
        PROJECT_ROOT / "tools" / "check_fault_signatures.py")
    if spec is None or spec.loader is None:
        msg = "无法加载 check_fault_signatures.py"
        raise ImportError(msg)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with contextlib.suppress(Exception):
        sys.stdout = _io.TextIOWrapper(_io.BytesIO(), encoding="utf-8", errors="replace")
    try:
        return mod.main() == 0
    finally:
        with contextlib.suppress(Exception):
            sys.stdout = sys.__stdout__


def main(argv: list[str]) -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(_s, io.TextIOWrapper):
                _s.reconfigure(errors="replace")
    usage = ('用法: python tools/fault_draft.py "故障描述" '
             '[--fix "修复内容"] [--verify "验证命令"]\n'
             '       python tools/fault_draft.py --commit <草稿文件名>')
    if "--help" in argv or "-h" in argv:
        print(usage)
        return 0
    if not argv:
        print(usage)
        return 2
    if "--commit" in argv:
        return _cmd_commit(argv)
    return _cmd_draft(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
