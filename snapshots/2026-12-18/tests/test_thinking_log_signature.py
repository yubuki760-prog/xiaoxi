"""R3 回归：_append_thinking_log 调用形参必须与真签名一致（单 entry dict）。

背景（2026-12-03 · 50w 批5 实证）：
core/ai_controller_helpers.py `_post_chapter_success` 以 (task_id, {...}) 两参调用
`_append_thinking_log`，而真签名 core/ai_controller.py `def _append_thinking_log(self, entry)`
只收一个 entry dict → 每章 TypeError 被 `log_suppressed_exception` 静默吞掉，
思考日志整条链路静默丢失（复测探针 3 章 3 吞实证）。
"""

import ast
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")

_DEF_NAME = "_append_thinking_log"


def _find_def_argcount():
    """返回 _append_thinking_log 定义的形参个数（含 self）。"""
    path = os.path.join(CORE, "ai_controller.py")
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == _DEF_NAME:
            args = node.args
            return len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
    raise AssertionError("core/ai_controller.py 未找到 _append_thinking_log 定义")


def _iter_calls():
    for fname in ("ai_controller.py", "ai_controller_helpers.py"):
        path = os.path.join(CORE, fname)
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == _DEF_NAME
            ):
                yield fname, node


def test_thinking_log_call_arity_matches_signature():
    def_args = _find_def_argcount()  # 含 self
    expected = def_args - 1  # 调用侧不含 self
    calls = list(_iter_calls())
    assert calls, "core/ 未发现 _append_thinking_log 调用点（探针失效）"
    for fname, call in calls:
        passed = len(call.args) + len(call.keywords)
        assert passed == expected, (
            f"{fname}:{call.lineno} _append_thinking_log 实参 {passed} 个，"
            f"真签名只收 {expected} 个（entry dict）——TypeError 会被"
            f" log_suppressed_exception 静默吞掉，思考日志静默丢失"
        )


def test_thinking_log_entry_is_dict_literal():
    """调用侧 entry 必须是 dict 字面量/可序列化构造（禁止把 task_id 平铺成第二参）。"""
    for fname, call in _iter_calls():
        assert len(call.args) == 1, (
            f"{fname}:{call.lineno} 应只传 1 个 entry dict 位置参数"
        )
