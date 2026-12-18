"""测试：无工程粘贴文本求评估 → chapter_evaluation（B9.5 附加项④ · 2026-10-19）。

守住「用户在没有工程时直接粘贴一段正文求评估」必须真正走 chapter_evaluation 并产出评估报告：
  · 权威 schema：chapter_evaluation 允许 no_project/planned 且不再强依赖大纲（requires_outline=False）；
  · 硬编码 STATE_INTENT_MATRIX 与 build_state_matrix() 派生矩阵保持一致（no_project/planned 均含之）；
  · 边界前提 _boundary_precondition_ok('chapter_evaluation','no_project') 放行；
  · chapter_evaluation 属只读意图，已从 _EXECUTION_INTENTS 移除 → 非祈使下压闸门不得误降正文评估；
  · handler 无 target_chapters 时对「够长的粘贴正文」返回 chapter_evaluated（含分数），短文本维持原提示。
全部确定性断言，零 LLM。
"""
from core.ai_controller import AIController
from core.intent_analyzer import (
    IntentAnalyzer,
    _ai_apply_nonimperative_guard,
    _boundary_precondition_ok,
    _EXECUTION_INTENTS,
    _is_strong_hypothetical,
)
from core.intent_schema import (
    INTENT_SCHEMA,
    build_state_matrix,
    validate_intent_schema,
)

# 与 LONG_31 同源的「长正文 + 末行评估指令」：正文含强假设标记（如果/不要），模拟真实粘贴素材
_PASTED_PROSE = "夜色压在长街上，风从巷口灌进来，吹得招牌吱呀作响。" * 30
_LONG_PASTED = "因为如果主角不肯退让，故事就会更紧凑。不要让他轻易妥协。\n" + _PASTED_PROSE + "\n帮我评估一下"


class _FakeInspector:
    """最小质量检查器替身：只回定值，避免真实评分链依赖。"""

    def inspect_chapter(self, content, chapter_num, quality_rules, task_plan, outline_data=None):
        return {
            "score": 88,
            "issues": ["节奏偏慢"],
            "special_score": 90,
            "special_grade": "A",
            "special_red_flags": [],
        }


def _make_inst():
    """构造不触发真实初始化的 AIController 替身（仅用于 handler 分支验证）。"""
    inst = object.__new__(AIController)
    inst.quality_inspector = _FakeInspector()
    inst._log = lambda *a, **k: None
    return inst


def test_schema_allows_no_project_and_planned():
    meta = INTENT_SCHEMA["chapter_evaluation"]
    assert "no_project" in meta.allowed_states, meta.allowed_states
    assert "planned" in meta.allowed_states, meta.allowed_states
    assert meta.requires_outline is False, "放宽至无工程时须同时解除大纲强依赖（检查项⑥）"


def test_derived_matrix_contains_evaluation():
    m = build_state_matrix()
    assert "chapter_evaluation" in m["no_project"], m["no_project"]
    assert "chapter_evaluation" in m["planned"], m["planned"]


def test_hardcoded_matrix_consistent_with_derived():
    derived = build_state_matrix()
    for state in ("no_project", "planned"):
        assert sorted(IntentAnalyzer.STATE_INTENT_MATRIX[state]) == sorted(derived[state]), state


def test_no_schema_violations():
    assert validate_intent_schema() == []


def test_boundary_precondition_ok_for_no_project():
    assert _boundary_precondition_ok("chapter_evaluation", "no_project") is True
    assert _boundary_precondition_ok("chapter_evaluation", "planned") is True


def test_not_in_execution_intents():
    # chapter_evaluation 全程只读（无写/无生成管线），不属「落地执行类」，须移出下压闸门集合。
    assert "chapter_evaluation" not in _EXECUTION_INTENTS, "只读评估意图不应被非祈使下压闸门误降"


def test_guard_does_not_demote_pasted_prose_eval():
    a = IntentAnalyzer()
    allowed = list(IntentAnalyzer.STATE_INTENT_MATRIX["no_project"])
    assert "chat" in allowed and "chapter_evaluation" in allowed
    # 粘贴正文含强假设标记（如果/不要）→ 强非指令为真，但主意图为只读评估，不得下压
    assert _is_strong_hypothetical(_LONG_PASTED) is True
    out = _ai_apply_nonimperative_guard(a, _LONG_PASTED, allowed, "chapter_evaluation", 0.7, "x")
    assert out[0] == "chapter_evaluation", out


def test_handler_inline_eval_returns_report():
    inst = _make_inst()
    out = AIController._handle_chapter_evaluation(inst, _LONG_PASTED, {})
    assert out["action"] == "chapter_evaluated", out
    assert "88" in out["explanation"], out["explanation"]
    assert "90" in out["explanation"], out["explanation"]


def test_handler_short_text_keeps_prompt():
    inst = _make_inst()
    out = AIController._handle_chapter_evaluation(inst, "帮我评估一下", {})
    assert out["action"] == "chat", out


def test_handler_none_intent_params_keeps_prompt_instead_of_crashing():
    inst = _make_inst()
    inst.current_intent_params = None

    out = AIController._handle_chapter_evaluation(inst, "帮我评估一下", None)

    assert out["action"] == "chat", out
    assert "未指定" in out["explanation"] or "粘贴" in out["explanation"], out


def test_handler_empty_params_keeps_existing_current_intent_fallback(monkeypatch):
    import core.ai_controller_chapter_actions_mixin as actions

    inst = _make_inst()
    inst.current_intent_params = {"target_chapters": [9]}

    def _resolve(controller, user_prompt, target_chapters):
        assert target_chapters == [9]
        return True, {"action": "chat", "explanation": "resolved"}, target_chapters

    monkeypatch.setattr(actions, "_chapter_eval_resolve_targets", _resolve)
    out = AIController._handle_chapter_evaluation(inst, "评估", {})
    assert out == {"action": "chat", "explanation": "resolved"}


# ── B9.5 附加项⑤（2026-10-19）：有活跃工程但未给章节号 → 自动评估最新章 ──


class _FakePlanner:
    """最小任务规划器替身：只回给定 plan，供 handler 解析 project_dir。"""

    def __init__(self, plan):
        self._plan = plan

    def get_plan(self, task_id):
        return self._plan


def _make_inst_with_project(project_dir):
    inst = _make_inst()
    inst.current_task_id = "task_eval"
    inst.task_planner = _FakePlanner({"project_dir": str(project_dir)})
    return inst


def _write_chapter(project_dir, num):
    """按权威结构写第 num 章正文（章节目录 + 正文.md，> 最小字节）。"""
    d = project_dir / "02_章节" / f"第{num:03d}章"
    d.mkdir(parents=True, exist_ok=True)
    (d / "正文.md").write_text("这是一段足够长的正文内容，用于评估。" * 5, encoding="utf-8")


def test_resolve_latest_project_chapter_none_without_project():
    # 无活跃工程（无 task_planner）→ 返回 None，维持 ④ 的既有分支。
    inst = _make_inst()
    assert AIController._resolve_latest_project_chapter(inst) is None


def test_resolve_latest_project_chapter_returns_max_written(tmp_path):
    _write_chapter(tmp_path, 1)
    _write_chapter(tmp_path, 2)
    _write_chapter(tmp_path, 5)
    inst = _make_inst_with_project(tmp_path)
    assert AIController._resolve_latest_project_chapter(inst) == 5


def test_resolve_latest_project_chapter_none_when_no_body(tmp_path):
    # 有工程目录但尚未写任何正文 → None（不得凭目录/大纲冒充正文）。
    inst = _make_inst_with_project(tmp_path)
    assert AIController._resolve_latest_project_chapter(inst) is None


def test_handler_short_text_with_project_autoevals_latest(tmp_path):
    # 有工程 + 未给章节号 + 短指令 → 自动评估最新章（第 3 章），复用既有评估反馈格式。
    _write_chapter(tmp_path, 1)
    _write_chapter(tmp_path, 3)
    inst = _make_inst_with_project(tmp_path)
    out = AIController._handle_chapter_evaluation(inst, "帮我评估一下", {})
    assert out["action"] == "chapter_evaluated", out
    assert "第 3 章" in out["explanation"], out["explanation"]
    assert "88" in out["explanation"], out["explanation"]


def test_handler_long_pasted_still_preferred_over_project(tmp_path):
    # 有工程但用户粘贴了足够长的正文 → 仍走 ④ 内联文本评估（既有分支零回归）。
    _write_chapter(tmp_path, 1)
    inst = _make_inst_with_project(tmp_path)
    out = AIController._handle_chapter_evaluation(inst, _LONG_PASTED, {})
    assert out["action"] == "chapter_evaluated", out
    assert "粘贴文本（未关联工程）" in out["explanation"], out["explanation"]
