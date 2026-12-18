#!/usr/bin/env python
"""B2.2 工程完整性检查器（50w 工程文件缺口补全 · 2026-12-02）。

权威定义 = core/project_layout.py（目录白名单 + 外来目录归位策略 + 正文判定）。
纯 stdlib + 复用 ProjectLayout，零 LLM、确定性。

用法：
    python tools/project_integrity_check.py <工程目录> [工程目录2 ...]
    python tools/project_integrity_check.py <工程目录> --fix   # 外来目录只移不删归位

退出码：0 = 全部合格或显示帮助；1 = 任一工程不合格/路径无效/未提供工程目录。

检查项（错误码）：
    E_PROJECT_NOT_FOUND 工程路径不存在或不是目录
    E_PROJECT_NAME     工程名不符 *_作品_<12位字母数字>
    E_PLAN_FIELDS      project_plan.json 缺失或缺 project_name/genre/total_words/status
    E_NO_LOGS_DIR      缺 logs/
    E_NO_BODY          02_章节 无任何有效正文
    E_SHORT_BODY       正文不足 500 字节
    E_NO_README        缺 README_项目说明.txt
    E_TOO_FEW_DIRS     缺 01_大纲/02_章节/03_设定/04_正文 任一
    E_NO_MANUSCRIPT    02_章节 有正文但 04_正文/第NNN章.md 未镜像
    E_FOREIGN_DIR      工程根有外来目录（不在权威白名单）
    E_SETTING_JUNK     03_设定 混入非设定子目录且无 .json/.md 产物（动态分类含产物即合法）
    E_EMPTY_PRECREATE  03_设定/02_章节/01_大纲 下子目录递归无文件（预堆空目录铁证，--fix 清除）
    E_NUMBER_COLLISION 外来目录编号与权威目录撞车（如 05_宣传 vs 05_笔记）
警告码：
    E_NO_FALLBACK_LOG  logs/ 存在但无 ai_controller_fallback.log
    E_NO_OUTLINE       01_大纲 为空目录
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from core.project_layout import (
    AUTHORITATIVE_ROOT_DIRS,
    FOREIGN_DIR_POLICY,
    SETTING_RUNTIME_DIRS,
    SETTING_SUBDIRS,
    ProjectLayout,
    chapter_body_candidates,
)

NAME_RE = re.compile(r"^.+_作品_[0-9a-zA-Z]{12}$")
PLAN_FIELDS = ("project_name", "genre", "total_words", "status")
CORE_DIRS = ("01_大纲", "02_章节", "03_设定", "04_正文")
# 预堆空目录监测面（按需生成语义：空目录 = 预堆铁证）
PRECREATE_SCAN_DIRS = ("03_设定", "02_章节", "01_大纲")
# 编号撞车前缀 = 权威目录 NN_ 前缀推导（单事实源，与 AUTHORITATIVE_ROOT_DIRS 永不漂移）
NUMBERED_PREFIXES = frozenset(
    m.group(1) for m in (re.match(r"^(\d{2})_", d) for d in AUTHORITATIVE_ROOT_DIRS) if m
)
SHORT_BODY_BYTES = 500
MIGRATION_LOG = "外来目录迁移记录.json"


def _err(code: str, msg: str) -> dict:
    return {"code": code, "msg": msg}


def _norm(rel: str) -> str:
    """显示层路径统一正斜杠（消息与迁移记录同一口径）。"""
    return rel.replace("\\", "/")


def _check_name(proj: str, errors: list[dict]) -> None:
    """1. 工程名合规。"""
    base_name = os.path.basename(os.path.normpath(proj))
    if not NAME_RE.match(base_name):
        errors.append(_err("E_PROJECT_NAME",
                           f"工程名 {base_name!r} 不符 *_作品_<12位字母数字>"))


def _check_plan(proj: str, errors: list[dict]) -> None:
    """2. project_plan.json 四关键字段。"""
    plan_path = os.path.join(proj, "project_plan.json")
    if not os.path.isfile(plan_path):
        errors.append(_err("E_PLAN_FIELDS", "project_plan.json 缺失"))
        return
    try:
        with open(plan_path, encoding="utf-8") as f:
            plan = json.load(f)
    except Exception as exc:
        errors.append(_err("E_PLAN_FIELDS", f"project_plan.json 解析失败: {exc}"))
        return
    if isinstance(plan, dict):
        missing = [k for k in PLAN_FIELDS
                   if k not in plan or plan[k] in (None, "")]
        if missing:
            errors.append(_err("E_PLAN_FIELDS",
                               f"project_plan.json 缺关键字段: {', '.join(missing)}"))


def _check_logs(layout: ProjectLayout, errors: list[dict], warnings: list[dict]) -> None:
    """3. logs/ 目录与兜底日志（无日志 = 警告级）。"""
    if not os.path.isdir(layout.logs_dir):
        errors.append(_err("E_NO_LOGS_DIR", "缺 logs/ 目录"))
    elif not os.path.isfile(layout.fallback_log_path):
        warnings.append(_err("E_NO_FALLBACK_LOG",
                             "logs/ 无 ai_controller_fallback.log（首次生成后应出现）"))


def _check_dirs(proj: str, errors: list[dict]) -> None:
    """4/5. 核心目录 + README。"""
    missing_dirs = [d for d in CORE_DIRS if not os.path.isdir(os.path.join(proj, d))]
    if missing_dirs:
        errors.append(_err("E_TOO_FEW_DIRS",
                           f"缺核心目录: {', '.join(missing_dirs)}"))
    if not os.path.isfile(os.path.join(proj, "README_项目说明.txt")):
        errors.append(_err("E_NO_README", "缺 README_项目说明.txt"))


def _check_outline(proj: str, warnings: list[dict]) -> None:
    """6. 01_大纲 空 → 警告。"""
    outline_dir = os.path.join(proj, "01_大纲")
    if os.path.isdir(outline_dir) and not os.listdir(outline_dir):
        warnings.append(_err("E_NO_OUTLINE", "01_大纲 为空（尚无大纲文件）"))


def _collect_bodies(proj: str) -> list[tuple[int, str]]:
    """收集 02_章节 各章有效正文（复用 ProjectLayout 正文权威判定）。"""
    bodies: list[tuple[int, str]] = []
    chapter_re = re.compile(r"^第(\d+)章$")
    base = os.path.join(proj, "02_章节")
    if not os.path.isdir(base):
        return bodies
    for name in sorted(os.listdir(base)):
        m = chapter_re.match(name)
        if not (m and os.path.isdir(os.path.join(base, name))):
            continue
        num = int(m.group(1))
        for cand in chapter_body_candidates(proj, num):
            if os.path.isfile(cand):
                bodies.append((num, cand))
                break
    return bodies


def _check_bodies(proj: str, layout: ProjectLayout, errors: list[dict]) -> None:
    """7. 正文存在/长度 + 04_正文 镜像。"""
    bodies = _collect_bodies(proj)
    if not bodies:
        errors.append(_err("E_NO_BODY", "02_章节 无任何有效正文（正文.md，或旧名 第NNN章.txt）"))
        return
    for num, found in bodies:
        if os.path.getsize(found) < SHORT_BODY_BYTES:
            errors.append(_err("E_SHORT_BODY",
                               f"第{num}章正文不足 {SHORT_BODY_BYTES} 字节"))
        if not os.path.isfile(layout.manuscript_chapter_path(num)):
            errors.append(_err("E_NO_MANUSCRIPT",
                               f"第{num}章有正文但 04_正文/第{num:03d}章.md 未镜像"))


def _check_foreign_dirs(proj: str, errors: list[dict]) -> None:
    """8. 工程根外来目录 + 编号撞车。"""
    for entry in sorted(os.listdir(proj)):
        full = os.path.join(proj, entry)
        if not os.path.isdir(full) or entry in AUTHORITATIVE_ROOT_DIRS:
            continue
        errors.append(_err("E_FOREIGN_DIR", f"外来目录 {entry}/（权威位: {_norm(FOREIGN_DIR_POLICY.get(entry, '待归档'))}）"))
        m = re.match(r"^(\d{2})_", entry)
        if m and m.group(1) in NUMBERED_PREFIXES:
            errors.append(_err("E_NUMBER_COLLISION",
                               f"外来目录 {entry}/ 编号 {m.group(1)} 与权威目录撞车"))


def _dir_empty(full: str) -> bool:
    """目录递归无任何文件（空壳预堆判定）。"""
    return not any(files for _root, _dirs, files in os.walk(full))


def _has_setting_artifact(full: str) -> bool:
    """03_设定 动态分类合法性：递归含非空 .json/.md 产物即合法分类。"""
    for _root, _dirs, files in os.walk(full):
        for name in files:
            if name.lower().endswith((".json", ".md")):
                try:
                    if os.path.getsize(os.path.join(_root, name)) > 0:
                        return True
                except OSError:
                    continue
    return False


def _rmtree_empty(full: str) -> bool:
    """清除仅含空子目录的空壳目录树；含任一文件则不动。返回是否清除。"""
    if not _dir_empty(full):
        return False
    for root, _dirs, _files in os.walk(full, topdown=False):
        os.rmdir(root)
    return True


def _check_setting_junk(proj: str, errors: list[dict]) -> None:
    """9. 03_设定 杂项目录（白名单仅是已知分类名单；动态分类含 .json/.md 产物即合法）。"""
    setting_dir = os.path.join(proj, "03_设定")
    if not os.path.isdir(setting_dir):
        return
    for entry in sorted(os.listdir(setting_dir)):
        full = os.path.join(setting_dir, entry)
        if (os.path.isdir(full) and entry not in SETTING_SUBDIRS
                and not _has_setting_artifact(full)):
            errors.append(_err("E_SETTING_JUNK",
                               f"03_设定 混入杂项目录 {entry}/（无 .json/.md 产物，应迁 99_备份/外来目录归档/）"))


def _check_empty_precreate(proj: str, errors: list[dict]) -> None:
    """10. 预堆空目录（按需生成铁证）：子目录递归无任何文件即红灯。
    豁免：03_设定 下白名单内的运行时目录（产品子系统按需创建，创建时可能暂时空）。"""
    for base in PRECREATE_SCAN_DIRS:
        base_dir = os.path.join(proj, base)
        if not os.path.isdir(base_dir):
            continue
        for entry in sorted(os.listdir(base_dir)):
            full = os.path.join(base_dir, entry)
            if not (os.path.isdir(full) and _dir_empty(full)):
                continue
            if base == "03_设定" and entry in SETTING_RUNTIME_DIRS:
                continue  # 产品子系统运行时目录：按需创建，允许暂时空
            errors.append(_err("E_EMPTY_PRECREATE",
                               f"{base}/{entry}/ 为空目录（预堆空目录，--fix 清除）"))


def check_project(proj: str) -> dict:
    """核查一个工程目录。返回 {"ok": bool, "errors": [...], "warnings": [...]}。"""
    errors: list[dict] = []
    warnings: list[dict] = []
    proj = os.path.abspath(proj)
    if not os.path.isdir(proj):
        errors.append(_err("E_PROJECT_NOT_FOUND", "工程路径不存在或不是目录"))
        return {"ok": False, "errors": errors, "warnings": warnings}

    layout = ProjectLayout(proj)

    _check_name(proj, errors)
    _check_plan(proj, errors)
    _check_logs(layout, errors, warnings)
    _check_dirs(proj, errors)
    _check_outline(proj, warnings)
    _check_bodies(proj, layout, errors)
    _check_foreign_dirs(proj, errors)
    _check_setting_junk(proj, errors)
    _check_empty_precreate(proj, errors)

    return {"ok": not errors, "errors": errors, "warnings": warnings}


def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _conflict_path(dst: str, kind: str = "conflict") -> str:
    """生成同目录保留副本，保留原扩展名且绝不覆盖已有文件。"""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    root, ext = os.path.splitext(dst)
    candidate = f"{root}.{stamp}.{kind}{ext}"
    counter = 1
    while os.path.lexists(candidate):
        candidate = f"{root}.{stamp}_{counter}.{kind}{ext}"
        counter += 1
    return candidate


def _merge_move_entry(src: str, dst: str, stats: dict[str, int]) -> None:
    """递归移动单个条目；相同内容去重，不同内容改名保留，禁止覆盖。"""
    if not os.path.lexists(dst):
        os.replace(src, dst)
        return
    if os.path.isdir(src) and os.path.isdir(dst):
        for entry in os.listdir(src):
            _merge_move_entry(os.path.join(src, entry), os.path.join(dst, entry), stats)
        os.rmdir(src)
        return
    if (os.path.isfile(src) and os.path.isfile(dst)
            and _sha256_file(src) == _sha256_file(dst)):
        os.replace(src, _conflict_path(dst, "duplicate"))
        stats["duplicates"] += 1
        return
    rescued = _conflict_path(dst)
    os.replace(src, rescued)
    stats["conflicts"] += 1


def _move_dir(src: str, dst_rel: str, proj: str, moved: list[dict]) -> None:
    """外来目录只移不删归位；同名不同内容保留双方，绝不覆盖。"""
    if not os.path.isdir(src):
        return
    dst = os.path.join(proj, dst_rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.abspath(src) == os.path.abspath(dst):
        return
    stats = {"duplicates": 0, "conflicts": 0}
    _merge_move_entry(src, dst, stats)
    moved.append({"from": _norm(os.path.relpath(src, proj)),
                  "to": _norm(dst_rel),
                  "time": datetime.now().isoformat(),
                  "duplicates": stats["duplicates"],
                  "conflicts": stats["conflicts"]})


def _archive_setting_junk(proj: str, moved: list[dict]) -> None:
    """03_设定 杂项（白名单外且无 .json/.md 产物）→ 99_备份/外来目录归档/。"""
    setting_dir = os.path.join(proj, "03_设定")
    if not os.path.isdir(setting_dir):
        return
    for entry in sorted(os.listdir(setting_dir)):
        full = os.path.join(setting_dir, entry)
        if (os.path.isdir(full) and entry not in SETTING_SUBDIRS
                and not _has_setting_artifact(full)):
            _move_dir(full, os.path.join("99_备份", "外来目录归档", entry),
                      proj, moved)


def _purge_empty_precreate(proj: str, moved: list[dict]) -> None:
    """预堆空目录清除（只删空壳目录树，含任一文件不动；无数据不算删）。
    豁免：03_设定 下白名单内的运行时目录（产品子系统按需创建，不自动删除）。"""
    for base in PRECREATE_SCAN_DIRS:
        base_dir = os.path.join(proj, base)
        if not os.path.isdir(base_dir):
            continue
        for entry in sorted(os.listdir(base_dir)):
            full = os.path.join(base_dir, entry)
            if base == "03_设定" and entry in SETTING_SUBDIRS:
                continue  # 白名单内运行时目录：不清除
            if os.path.isdir(full) and _rmtree_empty(full):
                moved.append({"from": _norm(os.path.relpath(full, proj)),
                              "to": "",
                              "time": datetime.now().isoformat(),
                              "deleted_empty": True})


def fix_project(proj: str) -> dict:
    """外来目录只移不删归位（FOREIGN_DIR_POLICY + 03_设定 杂项 → 99_备份/外来目录归档/）。

    迁移动作写 system/外来目录迁移记录.json 留痕。
    """
    proj = os.path.abspath(proj)
    if not os.path.isdir(proj):
        error = _err("E_PROJECT_NOT_FOUND", "工程路径不存在或不是目录")
        return {"moved": [], "errors": [error]}
    layout = ProjectLayout(proj)
    moved: list[dict] = []

    # 1. 策略表内目录 → 权威位
    for name, dst_rel in FOREIGN_DIR_POLICY.items():
        _move_dir(os.path.join(proj, name), dst_rel, proj, moved)

    # 2. 03_设定 杂项 → 99_备份/外来目录归档/
    _archive_setting_junk(proj, moved)

    # 2.5 预堆空目录清除（只删空壳目录树，含任一文件不动；无数据不算删）
    _purge_empty_precreate(proj, moved)

    # 3. 迁移留痕（追加式）
    if moved:
        log_path = os.path.join(layout.system_dir, MIGRATION_LOG)
        os.makedirs(layout.system_dir, exist_ok=True)
        history = []
        if os.path.isfile(log_path):
            try:
                with open(log_path, encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, list):
                    history = loaded
                else:
                    error_message = "迁移记录顶层不是列表"
                    raise ValueError(error_message)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                corrupt = f"{log_path}.corrupt-{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
                os.replace(log_path, corrupt)
                print(f"  [警告] 原迁移记录无法解析，已原样备份：{corrupt}（{type(exc).__name__}）")
        history.extend(moved)
        tmp = f"{log_path}.{os.getpid()}.{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, log_path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    return {"moved": moved}


def _report_one(proj: str, do_fix: bool) -> bool:
    """处理单个工程（可选 --fix 迁移），逐项打印诊断。返回是否合格。"""
    if do_fix and os.path.isdir(os.path.abspath(proj)):
        result = fix_project(proj)
        for item in result["moved"]:
            print(f"  [迁移] {item['from']} -> {item['to']}")
            if item.get("conflicts"):
                print(f"  [冲突保留] {item['conflicts']} 个同名不同内容已改名保留，未覆盖目标")
            if item.get("duplicates"):
                print(f"  [重复保留] {item['duplicates']} 个哈希相同的源副本已改名保留，未删除")
    report = check_project(proj)
    tag = "PASS" if report["ok"] else "FAIL"
    print(f"[{tag}] {proj}")
    for e in report["errors"]:
        print(f"  [错误] {e['code']}: {e['msg']}")
    for w in report["warnings"]:
        print(f"  [警告] {w['code']}: {w['msg']}")
    return report["ok"]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    usage = "用法: python tools/project_integrity_check.py <工程目录> [...] [--fix]"
    if "--help" in argv or "-h" in argv:
        print(usage)
        print("检查工程目录完整性；--fix 只迁移外来目录、归档杂项和清除空目录。")
        print("退出码：0 = 合格/帮助；1 = 路径无效、工程不合格或未提供目录。")
        return 0

    do_fix = "--fix" in argv
    paths = [a for a in argv if a != "--fix"]
    if not paths:
        print(usage)
        return 1

    worst = 0
    for proj in paths:
        if not _report_one(proj, do_fix):
            worst = 1
    return worst


if __name__ == "__main__":
    sys.exit(main())
