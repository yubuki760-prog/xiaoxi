"""N4b 路由级验收：真实 ask_ai 入口、用户可见回执与最终章节 prompt 一致。"""

from __future__ import annotations

from typing import Any

import pytest

from core.ai_controller import AIController
from core.chapter_generator import ChapterGenerator
from core.project_guidance_pack import load_guidance_pack


class _Tracker:
    def __init__(self, chapter: int | None):
        self.chapter = chapter

    def get_next_chapter(self, _task_id: str) -> int:
        return self.chapter or 0


def _controller(monkeypatch, tmp_path, chapter: int | None = 4) -> AIController:
    ctrl = AIController.__new__(AIController)
    ctrl.current_task_id = "task-test"
    ctrl.current_project_dir_path = str(tmp_path)
    ctrl.progress_tracker = _Tracker(chapter)
    ctrl.task_planner = None
    ctrl._author_directive_notices = []
    ctrl._author_directive_inject_errors = []
    ctrl._log = lambda *args, **kwargs: None
    ctrl._invalidate_state_context_cache = lambda: None
    ctrl._ask_deadline = None

    # 只隔离意图/路由；保留 ask_ai -> bootstrap -> directive -> finalize 的真实链路。
    monkeypatch.setattr("core.ai_controller._ask_ai_early_routes", lambda *a, **k: (False, None))
    monkeypatch.setattr("core.ai_controller._ask_ai_intent_analyze", lambda *a, **k: {"primary_intent": "chat"})
    monkeypatch.setattr("core.ai_controller._ask_ai_self_cognition_prompt", lambda *a, **k: "")
    monkeypatch.setattr("core.ai_controller._ask_ai_late_routes", lambda *a, **k: (True, {"action": "chat", "explanation": "正常回复"}))
    monkeypatch.setattr("core.ai_controller._ask_ai_post_dispatch", lambda _self, _action, result, *_args: result)
    monkeypatch.setattr("core.ai_controller.RouteTrace", lambda: _NoopTrace())
    return ctrl


class _NoopTrace:
    def record(self, *args, **kwargs):
        return None


def _ask(ctrl: AIController, message: str) -> dict[str, Any]:
    return ctrl.ask_ai(message, ingress_message_id="test-message")


def _receipt(result: dict[str, Any], status: str) -> dict[str, Any]:
    matches = [r for r in result.get("author_directive_receipts", []) if r.get("status") == status]
    assert matches, result
    return matches[-1]


def _chapter_prompt(project_dir: str, chapter: int) -> str:
    generator = ChapterGenerator()
    generator._author_directive_inject_errors = []
    return generator._build_chapter_prompt(
        chapter_num=chapter,
        task_plan={"project_dir": project_dir, "genre": "都市", "style": "自然流畅", "words_per_chapter": 2000},
        context={},
        chapter_outline={"title": "调查", "summary": "主角核查线索"},
    )


def test_ask_ai_temporary_scope_saved_and_visible_in_final_prompt(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=4)
    result = _ask(ctrl, "这次少点梗")
    receipt = _receipt(result, "saved")
    assert "第4–4章" in result["explanation"]
    assert receipt["injection_status"] == "verified_render"
    directive_id = receipt["directive_id"]

    prompt4 = _chapter_prompt(str(tmp_path), 4)
    prompt5 = _chapter_prompt(str(tmp_path), 5)
    assert directive_id in prompt4 and "这次少点梗" in prompt4
    assert directive_id not in prompt5 and "这次少点梗" not in prompt5


def test_ask_ai_meme_request_adds_no_plot_distortion_boundary(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=4)
    _ask(ctrl, "第4章多一点幽默和吐槽")
    prompt = _chapter_prompt(str(tmp_path), 4)
    assert "不得为梗让人物降智" in prompt
    assert "不得改变关键决定、事实状态或后果" in prompt
    assert "神人/抽象强者剧情" not in prompt  # 未明确要求时不主动启用


def test_ask_ai_strong_absurd_request_is_explicitly_scoped(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=4)
    _ask(ctrl, "第4章允许神人抽象剧情")
    prompt = _chapter_prompt(str(tmp_path), 4)
    assert "作者明确允许神人/抽象强者剧情" in prompt
    assert "仍需保留动机、自洽逻辑、实力规则和后果" in prompt


def test_clear_legacy_style_requires_confirmation_and_reports(monkeypatch, tmp_path):
    import json

    (tmp_path / "project_plan.json").write_text(json.dumps({
        "style": "自然流畅",
        "writing_style": "作者原话保留",
        "writing_style_profile": "默认平铺直叙，关键剧情采用高光微操",
    }, ensure_ascii=False), encoding="utf-8")
    ctrl = _controller(monkeypatch, tmp_path, chapter=2)
    first = _ask(ctrl, "清除来源不明的旧文风覆盖")
    receipt = _receipt(first, "clarify")
    assert "确认清除" in first["explanation"]
    assert "writing_style_profile" in receipt["fields"]
    assert json.loads((tmp_path / "project_plan.json").read_text(encoding="utf-8"))["writing_style_profile"]
    second = _ask(ctrl, "确认清除旧文风覆盖")
    _receipt(second, "cleared")
    plan = json.loads((tmp_path / "project_plan.json").read_text(encoding="utf-8"))
    assert "writing_style_profile" not in plan
    assert plan["writing_style"] == "作者原话保留"


def test_ask_ai_unscoped_and_unknown_chapter_clarify_without_save(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=4)
    result = _ask(ctrl, "文风简洁一点")
    _receipt(result, "clarify")
    assert "尚未保存" in result["explanation"]
    assert load_guidance_pack(str(tmp_path)) is None

    ctrl2 = _controller(monkeypatch, tmp_path, chapter=None)
    result2 = _ask(ctrl2, "本章别玩梗")
    _receipt(result2, "clarify")
    assert "未确定当前章" in result2["explanation"]
    assert load_guidance_pack(str(tmp_path)) is None


def test_ask_ai_next_n_and_book_scope(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=5)
    result = _ask(ctrl, "后面三章多吐槽")
    receipt = _receipt(result, "saved")
    assert receipt["scope"] == "第5–7章"
    assert "多吐槽" in _chapter_prompt(str(tmp_path), 6)
    assert "多吐槽" not in _chapter_prompt(str(tmp_path), 8)

    result2 = _ask(ctrl, "全书轻松一点")
    receipt2 = _receipt(result2, "saved")
    assert receipt2["scope"] == "本书长期"
    assert "全书轻松一点" in _chapter_prompt(str(tmp_path), 20)


def test_ask_ai_analysis_not_saved_and_no_receipt(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=4)
    result = _ask(ctrl, "分析一下这段文风为什么僵硬")
    assert "author_directive_receipts" not in result
    assert load_guidance_pack(str(tmp_path)) is None


def test_ask_ai_project_isolation(monkeypatch, tmp_path):
    project_a = tmp_path / "a"
    project_b = tmp_path / "b"
    project_a.mkdir()
    project_b.mkdir()
    ctrl_a = _controller(monkeypatch, project_a, chapter=1)
    receipt_a = _receipt(_ask(ctrl_a, "以后禁止比喻"), "saved")
    ctrl_b = _controller(monkeypatch, project_b, chapter=1)
    result = _ask(ctrl_b, "今天少用比喻")
    receipt_b = _receipt(result, "saved")
    prompt_b = _chapter_prompt(str(project_b), 1)
    prompt_a = _chapter_prompt(str(project_a), 1)
    assert "今天少用比喻" in prompt_b and receipt_b["directive_id"] in prompt_b
    assert "以后禁止比喻" not in prompt_b and receipt_a["directive_id"] not in prompt_b
    assert "以后禁止比喻" in prompt_a and receipt_b["directive_id"] not in prompt_a


def test_ask_ai_revoke_by_id_and_latest(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=3)
    first = _receipt(_ask(ctrl, "第3章多吐槽"), "saved")
    second = _receipt(_ask(ctrl, "以后少用比喻"), "saved")
    result = _ask(ctrl, f"撤销编号 {first['directive_id']}")
    revoked = _receipt(result, "revoked")
    assert revoked["directive_id"] == first["directive_id"]
    pack = load_guidance_pack(str(tmp_path))
    states = {d["id"]: d["active"] for d in pack["author_directives"]}
    assert states[first["directive_id"]] is False
    assert states[second["directive_id"]] is True

    result2 = _ask(ctrl, "撤销刚才的文风要求")
    revoked2 = _receipt(result2, "revoked")
    assert revoked2["directive_id"] == second["directive_id"]


def test_ask_ai_no_project_returns_save_failure(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=3)
    ctrl.current_project_dir_path = ""
    result = _ask(ctrl, "以后少用比喻")
    _receipt(result, "save_failed")
    assert "尚未绑定" in result["explanation"]


def test_ask_ai_saved_but_render_error_is_inject_failed(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=3)
    monkeypatch.setattr(
        "core.prose_author_directives.render_active_directives",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("render boom")),
    )
    result = _ask(ctrl, "第3章少用比喻")
    _receipt(result, "inject_failed")
    assert "已保存" in result["explanation"] and "不能确认" in result["explanation"]
    assert load_guidance_pack(str(tmp_path))["author_directives"]


def test_final_prompt_missing_directive_reports_inject_failure(monkeypatch, tmp_path):
    ctrl = _controller(monkeypatch, tmp_path, chapter=3)
    saved = _receipt(_ask(ctrl, "第3章少用比喻"), "saved")
    assert saved

    generator = ChapterGenerator()
    generator._author_directive_inject_errors = []
    monkeypatch.setattr(
        generator, "_bcp_project_guidance",
        lambda *args, **kwargs: None,
    )
    prompt = generator._build_chapter_prompt(
        chapter_num=3,
        task_plan={"project_dir": str(tmp_path), "genre": "都市", "style": "自然流畅", "words_per_chapter": 2000},
        context={},
        chapter_outline={"summary": "调查"},
    )
    assert "少用比喻" not in prompt
    errors = generator._author_directive_inject_errors
    assert errors and errors[0]["status"] == "inject_failed"
    assert saved["directive_id"] in errors[0]["directive_ids"]
