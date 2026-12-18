#!/usr/bin/env python3
"""配置对账（compat_toolset 扩展 · 工具7）：core/config.py ↔ config_defaults.json。

病根面：工作规则要求「改 config.py 默认值必须同步 config_defaults.json」，但
没有任何工具做双向对账——defaults 缺键=启动器设置面板管不到该配置，defaults
多键=陈旧残留。config_governance_engine 管的是 __getattr__ 魔数回退（另一类
问题），本工具不与其重叠。

用法：
    python tools/config_audit.py            # 对账报告（缺键 → exit 1）
    python tools/config_audit.py --strict   # 缺键或多键都 exit 1
"""
from __future__ import annotations

import ast
import io
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PY = PROJECT_ROOT / "core" / "config.py"
DEFAULTS_JSON = PROJECT_ROOT / "core" / "config_defaults.json"
MAX_LISTED = 30

# 非可管理键黑名单——必须与 launcher/master_control.py 的 BLACKLIST 保持同步。
# 这些是路径/模型/版本等由代码或环境决定、不进「启动器可管理默认值快照」的键。
_NON_MANAGED_BLACKLIST = {
    'BASE_DIR', 'DEFAULT_SAVE_DIR', 'KNOWLEDGE_BASE_DIR', 'NOVEL_PROJECTS_DIR',
    '_config_lock', '_db_connections', '__path__', 'VERSION', 'OLLAMA_URL',
    'MODEL_NAME', 'LOGS_DIR', 'MACROS_DIR', 'PLUGINS_DIR', 'DATA_DIR',
    'STATE_DIR', 'CHARACTER_FILE', 'WORLD_FILE', 'CONFLICT_FILE', 'PROMPT_TEMPLATES_DIR',
    'LOCAL_GGUF_MODEL_PATH',
}
# 可管理配置名首字符必须是大写字母（排除下划线开头的私有/运行时常量）。
_MANAGED_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
# 启动器总控窗口可编辑的标量类型（与 master_control.dump_defaults 的 isinstance 白名单一致）。
_SCALAR_TYPES = (bool, int, float, str)


def _is_getenv_call(node: ast.AST) -> bool:
    """节点本身是否为 os.getenv(...)/getenv(...) 调用。"""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr == "getenv":
        return True
    return isinstance(func, ast.Name) and func.id == "getenv"


def _is_managed_env(node: ast.AST) -> bool:
    """是否为 dump_defaults 认可的 env 配置（仅四种外层形态，禁止递归匹配嵌套 getenv）。

    与 master_control._match_env_kind 的正则逐条对应：
      int(os.getenv(...)) / float(os.getenv(...))   → 包装 Call
      os.getenv(...) == "true_token"                → Compare
      os.getenv(...)                                 → 裸 Call
    注意：ensure_path(Path(BASE_DIR, os.getenv(...))) 这类路径派生「不算」env，
    其外层是 ensure_path(...)，归 unmanaged。
    """
    if _is_getenv_call(node):  # 裸 getenv
        return True
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in ("int", "float")
            and node.args and _is_getenv_call(node.args[0])):
        return True
    return isinstance(node, ast.Compare) and bool(node.comparators) and _is_getenv_call(node.left)


def _classify_constant(name: str, value_node: ast.AST) -> tuple[str, str]:
    """判定单个全大写常量的归属。

    返回 (类别, 详情)：
      ("managed", "literal"|"env")  启动器可管理标量/env 配置；
      ("unmanaged", AST类型名)      私有/黑名单/派生/复合，不进默认快照。
    """
    if not _MANAGED_NAME_RE.match(name) or name in _NON_MANAGED_BLACKLIST:
        return "unmanaged", type(value_node).__name__
    if _is_managed_env(value_node):
        return "managed", "env"
    try:
        val = ast.literal_eval(value_node)
    except (ValueError, SyntaxError):
        return "unmanaged", type(value_node).__name__
    if isinstance(val, _SCALAR_TYPES):
        return "managed", "literal"
    return "unmanaged", type(value_node).__name__


def _config_literals() -> tuple[dict[str, str], set[str], dict[str, str]]:
    """分类 core/config.py 模块级全大写常量。

    返回 (managed, all_upper, unmanaged)：
      managed   启动器可管理键 {名: "literal"|"env"}。口径与
                launcher/master_control.py::ConfigManager.dump_defaults 完全一致：
                名称 [A-Z] 开头、不在黑名单、值为 env(getenv) 表达式或 bool/int/float/str 标量；
      all_upper 所有全大写赋值名集合（含私有/派生/复合，用于 stale 反向判定）；
      unmanaged 其余大写常量 {名: AST 类型}（派生路径/list/dict/None/私有/黑名单，
                仅作可见性提示，不纳入默认快照、不影响对账结论）。
    """
    tree = ast.parse(CONFIG_PY.read_text(encoding="utf-8", errors="replace"))
    managed: dict[str, str] = {}
    all_upper: set[str] = set()
    unmanaged: dict[str, str] = {}
    for node in tree.body:
        # 注解赋值（NAME: str = ...）与纯赋值同为模块级常量，须同等计入
        # （否则带注解的键被误报 stale —— 2026-11-30 R1 实证 5 个假 stale）。
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value_node = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target, value_node = node.target, node.value
        else:
            continue
        if not isinstance(target, ast.Name) or not target.id.isupper():
            continue
        name = target.id
        all_upper.add(name)
        bucket, detail = _classify_constant(name, value_node)
        if bucket == "managed":
            managed[name] = detail
        else:
            unmanaged[name] = detail
    return managed, all_upper, unmanaged


def _module_assignments(tree: ast.Module):
    """统一展开单目标普通赋值与带注解赋值。"""
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            yield node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            yield node.target, node.value


def _literal_config_values() -> dict[str, object]:
    """提取可静态求值的 literal 标量；env/派生表达式不参与值比较。"""
    values: dict[str, object] = {}
    tree = ast.parse(CONFIG_PY.read_text(encoding="utf-8", errors="replace"))
    for target, value_node in _module_assignments(tree):
        if not isinstance(target, ast.Name) or not _MANAGED_NAME_RE.match(target.id):
            continue
        if target.id in _NON_MANAGED_BLACKLIST or _is_managed_env(value_node):
            continue
        try:
            value = ast.literal_eval(value_node)
        except (ValueError, SyntaxError):
            continue
        if isinstance(value, _SCALAR_TYPES):
            values[target.id] = value
    return values


def _config_py_entries(value: dict) -> dict[str, dict]:
    return {
        str(name): entry for name, entry in value.items()
        if isinstance(entry, dict)
    }


def _default_entries(obj: object) -> dict[str, dict]:
    """定位 config_py 下的配置条目；保留 kind/value 供类型敏感比较。"""
    entries: dict[str, dict] = {}
    if isinstance(obj, dict):
        if obj.get("kind") in {"literal", "env"} and "value" in obj:
            return entries
        for key, value in obj.items():
            if key == "config_py" and isinstance(value, dict):
                entries.update(_config_py_entries(value))
            else:
                entries.update(_default_entries(value))
    elif isinstance(obj, list):
        for item in obj:
            entries.update(_default_entries(item))
    return entries


def _defaults_keys(obj) -> set[str]:
    """递归收 defaults.json 全部键名。"""
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys |= _defaults_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            keys |= _defaults_keys(item)
    return keys


def _report(title: str, items: list[str], mark: str) -> None:
    print(f"{mark} {title}: {len(items)}")
    for name in items[:MAX_LISTED]:
        print(f"  - {name}")
    if len(items) > MAX_LISTED:
        print(f"  …共 {len(items)} 个")


def _force_utf8_output() -> None:
    """尽力把 stdout/stderr 切到容错编码（Windows 控制台容错）。"""
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(_s, io.TextIOWrapper):
                _s.reconfigure(errors="replace")


def _value_drift(managed: dict, literals: dict, entries: dict) -> list[str]:
    drift = []
    for name, kind in sorted(managed.items()):
        if kind != "literal" or name not in literals:
            continue
        entry = entries.get(name)
        if not isinstance(entry, dict) or entry.get("kind") != "literal" or "value" not in entry:
            continue
        expected, actual = literals[name], entry["value"]
        if type(expected) is not type(actual) or expected != actual:
            drift.append(f"{name} (config={expected!r}, defaults={actual!r})")
    return drift


def _print_unmanaged(unmanaged: dict) -> None:
    if not unmanaged:
        return
    preview = ", ".join(sorted(unmanaged)[:MAX_LISTED])
    suffix = " …" if len(unmanaged) > MAX_LISTED else ""
    print(f"ℹ 非可管理大写常量 {len(unmanaged)} 个（派生路径/list/dict/None/私有/黑名单，"
          f"设计上不进默认快照，不影响对账）: {preview}{suffix}")


def _print_audit_result(managed: dict, all_upper: set, unmanaged: dict,
                        defaults: set, strict: bool, *,
                        literal_values: dict | None = None,
                        default_entries: dict | None = None) -> int:
    """输出键与 literal 值审计；env 表达式不做静态等值比较。"""
    missing = sorted(set(managed) - defaults)
    stale = sorted(k for k in defaults - all_upper if k.isupper())
    value_drift = _value_drift(managed, literal_values or {}, default_entries or {})
    _report("可管理配置 config.py 有而 defaults 缺（启动器管不到，须补录）", missing, "✗")
    _report("defaults 有而 config.py 无（陈旧残留，核查后清理）", stale, "ℹ")
    _report("literal 值不一致（改 config.py 后须同步 defaults）", value_drift, "✗")
    print(f"CONFIG-AUDIT: managed={len(managed)} unmanaged={len(unmanaged)} "
          f"defaults={len(defaults)} missing={len(missing)} stale={len(stale)} "
          f"value_drift={len(value_drift)}")
    _print_unmanaged(unmanaged)
    failed = bool(missing or value_drift) or (strict and bool(stale))
    print("CONFIG-AUDIT-" + ("OK" if not failed else "FAIL"))
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    _force_utf8_output()
    if "--help" in argv or "-h" in argv:
        print("用法: python tools/config_audit.py [--strict]")
        print("核对 core/config.py 可管理常量与 core/config_defaults.json；--strict 将陈旧残留也判为失败。")
        return 0
    managed, all_upper, unmanaged = _config_literals()
    defaults_data = json.loads(DEFAULTS_JSON.read_text(encoding="utf-8"))
    defaults = _defaults_keys(defaults_data)
    return _print_audit_result(
        managed, all_upper, unmanaged, defaults, "--strict" in argv,
        literal_values=_literal_config_values(), default_entries=_default_entries(defaults_data),
    )


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
