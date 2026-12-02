"""A8 批 B2 守卫：E0202（log_bridge 属性遮蔽工厂方法）+ E0203（gui 节流时间戳）。

必红 4（修复前必须失败）：
  1. LogInterceptor 实例属性遮蔽 min_level/max_level 工厂方法（E0202 真语义 bug）
  2. 修复后私有属性 _min_level/_max_level 承载过滤配置
  3. gui.py CompleteAssistantGUI 缺类级默认值 _last_personality_update
  4. gui.py _update_personality_display 含 hasattr 节流守卫（E0203）
守卫绿 2（修复前后均须保持）：
  5. 工厂 + should_pass 过滤行为不变
  6. 节流时间戳赋值锚点保持
"""
from __future__ import annotations

import ast
from pathlib import Path

from core.log_bridge import LogInterceptor

GUI_SRC = Path(__file__).resolve().parent.parent / "core" / "gui.py"


def _gui_class_node() -> ast.ClassDef:
    tree = ast.parse(GUI_SRC.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "CompleteAssistantGUI":
            return node
    raise AssertionError("未找到 CompleteAssistantGUI 类定义")


def _gui_func_node(name: str) -> ast.FunctionDef:
    for node in ast.walk(_gui_class_node()):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"未找到 {name} 方法")


def _attr_names(func: ast.FunctionDef) -> set[str]:
    return {
        n.attr
        for n in ast.walk(func)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self"
    }


# ---------- 必红 1：E0202 实例属性遮蔽工厂方法 ----------
def test_e0202_instance_attr_does_not_shadow_factory_method():
    it = LogInterceptor(min_level="WARN")
    # 修复前：it.min_level 是字符串 "WARN"，工厂方法被实例属性遮蔽
    assert callable(it.min_level), f"min_level 工厂被实例属性遮蔽: {it.min_level!r}"
    assert callable(it.max_level), f"max_level 工厂被实例属性遮蔽: {it.max_level!r}"


# ---------- 必红 2：私有属性承载过滤配置 ----------
def test_e0202_config_stored_in_private_attrs():
    it = LogInterceptor(min_level="WARN", max_level="ERROR")
    assert it._min_level == "WARN"
    assert it._max_level == "ERROR"


# ---------- 必红 3：gui 类级默认值 ----------
def test_e0203_class_level_default_exists():
    cls = _gui_class_node()
    defaults: dict[str, ast.AST] = {}
    for stmt in cls.body:
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            defaults[stmt.target.id] = stmt.value
        elif isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name):
            defaults[stmt.targets[0].id] = stmt.value
    assert "_last_personality_update" in defaults, "缺少类级默认值 _last_personality_update"
    assert isinstance(defaults["_last_personality_update"], ast.Constant)
    assert defaults["_last_personality_update"].value == 0.0


# ---------- 必红 4：收敛 hasattr 节流守卫 ----------
def test_e0203_no_hasattr_throttle_guard():
    func = _gui_func_node("_update_personality_display")
    stale_guards = [
        node
        for node in ast.walk(func)
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "hasattr"
            and node.args
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value == "_last_personality_update"
        )
    ]
    assert stale_guards == [], f"hasattr 节流守卫仍在（{len(stale_guards)} 处），应改用类级默认值"


# ---------- 守卫绿 5：工厂 + 过滤行为不变 ----------
def test_guard_factory_and_filter_behavior_unchanged():
    strict = LogInterceptor.min_level("WARN")
    assert strict.should_pass("x", "DEBUG") is False
    assert strict.should_pass("x", "ERROR") is True
    capped = LogInterceptor.max_level("ERROR")
    assert capped.should_pass("x", "CRITICAL") is False
    assert capped.should_pass("x", "INFO") is True


# ---------- 守卫绿 6：节流赋值锚点保持 ----------
def test_guard_throttle_timestamp_assignment_kept():
    assert "_last_personality_update" in _attr_names(_gui_func_node("_update_personality_display"))
