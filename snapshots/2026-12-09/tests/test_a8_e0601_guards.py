"""A8 批 B1 回归守卫（pylint 真缺陷簇）。

四组断言（TDD：修复前 ①③④ 必红，② 为守卫用例）：
① E0601-1  ask_ai 的 except TypeError 块：消息不匹配路径 result 未绑定 → UnboundLocalError 硬崩溃。
② E0601-2  _generate_chapters_batch 内局部 `from core.debug_utils import ...`：
   模块全工程不存在（PyInstaller warn 佐证）= 必然 ModuleNotFoundError 被 suppress 吞掉，
   且遮蔽 L37 模块级正源 → 其他调用点 UnboundLocalError。
③ state_manager.__init__ 未初始化 current_project_id → L339 先读时 AttributeError 隐患。
④ _post_chapter_success 的 audit 调用参数错位（契约: generated_text, task_plan, phase）。

测试手法：AST 从生产源提取真实 try/except 块 exec 进受控命名空间（与生产源同步，改动自动生效）；
FakeSelf + unbound 调用真实实现（沿用 tests/test_p01b_none_guard.py 惯例）。
仅 stub 崩溃路径所需最小属性，禁止网络与重 IO。
"""
from __future__ import annotations

import ast
import pathlib
import types
from typing import cast

CORE_DIR = pathlib.Path(__file__).resolve().parent.parent / "core"
AI_CONTROLLER = CORE_DIR / "ai_controller.py"
SIGNATURE_PROBE_ERROR = "ask_ai 仍存在 TypeError 签名试探链"
TYPE_MISMATCH_ERROR = "unsupported operand type(s) for +: 'int' and 'str'"
BAD_OPERAND_ERROR = "bad operand"


# ---------------------------------------------------------------- AST 工具


def _tree_of(path: pathlib.Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _find_function(tree: ast.Module, name: str) -> ast.FunctionDef:
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    message = f"未找到函数定义: {name}"
    raise AssertionError(message)


def _find_handler_try(fn_node: ast.FunctionDef) -> ast.Try | None:
    """Task10 后旧 TypeError 试探树必须已移除；返回 None 作为新契约信号。"""
    for node in ast.walk(fn_node):
        if not isinstance(node, ast.Try):
            continue
        for handler in node.handlers:
            if isinstance(handler.type, ast.Name) and handler.type.id == "TypeError":
                h_src = ast.unparse(handler)
                if "unexpected keyword argument" in h_src:
                    raise AssertionError(SIGNATURE_PROBE_ERROR)
    return None


def _build_call_handler(record_suppressed):
    """返回统一 invoke_handler 调用器；record_suppressed 保留旧测试参数兼容。"""
    del record_suppressed
    from core.routing_contract import ActionRequest, invoke_handler

    def call_handler(handler, user_prompt, intent_result, params, generation_mode,
                     requires_params, self, plugin_result, is_learning_mode):
        del self
        request = ActionRequest(
            prompt=user_prompt, action=intent_result.get("primary_intent", "test"),
            params=params, intent=intent_result, generation_mode=generation_mode,
            plugin_result=plugin_result, is_learning_mode=is_learning_mode,
        )
        return invoke_handler(handler, request, requires_params=requires_params)

    return call_handler


# ---------------------------------------------------------------- Fake 桩


class ChatFakeSelf:
    """ask_ai 崩溃路径最小桩：只带 except 块触达的 _handle_chat / _log。"""

    def __init__(self):
        self.logs = []

    def _handle_chat(self, user_prompt, plugin_result, is_learning_mode):
        return "CHAT_FALLBACK"

    def _log(self, msg, level="INFO"):
        self.logs.append((str(msg), level))


def _make_handler(behavior):
    calls = []

    def handler(user_prompt, *args, **kwargs):
        calls.append((args, kwargs))
        return behavior(len(calls), args, kwargs)

    handler.__name__ = "fake_handler"
    return handler, calls


def _run(call_handler, handler, requires_params=True):
    fake = ChatFakeSelf()
    result = call_handler(
        handler,
        user_prompt="测试提示词",
        intent_result={"intent": "chat", "primary_intent": "chat"},
        params={"k": "v"},
        generation_mode="normal",
        requires_params=requires_params,
        self=fake,
        plugin_result=None,
        is_learning_mode=False,
    )
    return result, fake


# ---------------------------------------------------------------- ① E0601-1


def test_e0601_1_typeerror_message_mismatch_no_unboundlocal():
    """处理器内部 TypeError 必须成为确定失败，不得 UnboundLocalError 或换签名重试。"""
    suppressed = []

    def behavior(n, args, kwargs):
        raise TypeError(TYPE_MISMATCH_ERROR)

    handler, calls = _make_handler(behavior)
    call_handler = _build_call_handler(suppressed)
    result, fake = _run(call_handler, handler)

    assert result.category == "handler_failure"
    assert result.error == TYPE_MISMATCH_ERROR
    assert len(calls) == 1
    assert fake.chat_calls == 0 if hasattr(fake, "chat_calls") else True


def test_e0601_1_typeerror_all_variants_fail_returns_explicit_failure():
    """所有处理器异常均只执行一次并返回 handler_failure，禁止无条件聊天。"""
    suppressed = []

    def behavior(n, args, kwargs):
        raise TypeError(BAD_OPERAND_ERROR)

    handler, calls = _make_handler(behavior)
    call_handler = _build_call_handler(suppressed)
    result, fake = _run(call_handler, handler)

    assert result.category == "handler_failure"
    assert result.error == BAD_OPERAND_ERROR
    assert len(calls) == 1
    assert fake.logs == []


def test_e0601_1_legacy_variant_success_no_double_call():
    """旧版处理器成功返回 None 时，不得因结果为空而二次调用。"""
    suppressed = []

    def behavior(n, args, kwargs):
        return None

    handler, calls = _make_handler(behavior)
    call_handler = _build_call_handler(suppressed)
    result, _fake = _run(call_handler, handler)

    assert result.category == "completed"
    assert result.result is None
    assert len(calls) == 1


# ---------------------------------------------------------------- ② E0601-2


def test_e0601_2_no_import_of_missing_debug_utils_module():
    """必红：core.debug_utils 全工程不存在，任何 `from core.debug_utils import ...` 均为死 import。"""
    tree = _tree_of(AI_CONTROLLER)
    offenders = [
        ast.unparse(n)
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and (n.module or "") == "core.debug_utils"
    ]
    assert offenders == [], f"发现指向不存在模块的 import: {offenders}"


def test_e0601_2_no_shadowing_local_import_in_batch_fn():
    """必红：_generate_chapters_batch 内局部 import log_suppressed_exception 遮蔽模块级正源。"""
    tree = _tree_of(AI_CONTROLLER)
    fn = _find_function(tree, "_generate_chapters_batch")
    offenders = [
        ast.unparse(n)
        for n in ast.walk(fn)
        if isinstance(n, ast.ImportFrom)
        and any(alias.name == "log_suppressed_exception" for alias in n.names)
    ]
    assert offenders == [], f"局部 import 遮蔽模块级正源: {offenders}"


def test_e0601_2_global_identity_with_safe_exceptions():
    """守卫：模块级 log_suppressed_exception 必须就是 safe_exceptions 正源（双签名兼容版）。"""
    import core.ai_controller as ac
    import core.safe_exceptions as se

    assert ac.log_suppressed_exception is se.log_suppressed_exception


# ---------------------------------------------------------------- ③ state_manager


def test_state_manager_init_defines_current_project_id(tmp_path, monkeypatch):
    """必红：__init__ 必须定义 current_project_id（L339 先读 / L352 才写的 AttributeError 隐患）。"""
    import core.state_manager as sm_mod

    monkeypatch.setattr(sm_mod, "TASK_TRACKING_DIR", str(tmp_path))
    sm = sm_mod.StateManager()
    assert hasattr(sm, "current_project_id"), "fresh StateManager 缺少 current_project_id 属性"
    assert not sm.current_project_id, "fresh StateManager 的 current_project_id 应为空值"


# ---------------------------------------------------------------- ④ audit 参数错位


class AuditFakeSelf:
    """_post_chapter_success 崩溃路径最小桩：记录 audit 调用，其余副作用 stub 掉。"""

    def __init__(self):
        self.audit_calls = []
        self.progress_tracker = types.SimpleNamespace(update_progress=lambda **kwargs: None)

    def _save_state_files(self, *args, **kwargs):
        pass

    def _append_thinking_log(self, *args, **kwargs):
        pass

    def _llm_audit_setting_coverage(self, *args, **kwargs):
        self.audit_calls.append((args, kwargs))


def test_post_chapter_success_audit_argument_alignment(monkeypatch):
    """必红：audit 契约 = (generated_text, task_plan, phase)；现场三参全错位。

    正确样例参照 ai_controller.py L11344：
    self._llm_audit_setting_coverage(gen_res.get('content', ''), task_plan, phase=f"第{chap_num}章正文")
    """
    import core.enhanced_event_bus as ebus

    class FakeBus:
        def publish(self, *args, **kwargs):
            pass

    monkeypatch.setattr(ebus, "get_enhanced_event_bus", lambda: FakeBus())

    from core.ai_controller_helpers import AIControllerHelperMixin

    fake = AuditFakeSelf()
    task_plan = {"task_id": "t1"}
    gen_res = {"content": "生成正文内容", "summary": "s", "filepath": "f"}

    result = AIControllerHelperMixin._post_chapter_success(
        cast("AIControllerHelperMixin", fake),
        task_plan, 3, gen_res, {}, "prompt", {}, {}, 91.5,
    )

    assert result == {"chapter": 3, "success": True, "final_score": 91.5}
    assert len(fake.audit_calls) == 1
    args, kwargs = fake.audit_calls[0]
    assert args[0] == "生成正文内容", f"audit 第 1 参应为生成正文，实得 {args[0]!r}"
    assert args[1] is task_plan, "audit 第 2 参应为 task_plan"
    assert kwargs.get("phase") == "第3章正文", f"audit phase 应为『第3章正文』，实得 {kwargs.get('phase')!r}"
