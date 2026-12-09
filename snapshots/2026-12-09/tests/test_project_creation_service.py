"""Task11 项目创建应用服务：显式字段、确认恢复与失败回滚契约。

这些用例先于实现编写；旧 AIController._apc_* 入口只作为兼容委托验证。
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.project_creation_service import CreationApplicationService, CreationPorts


class _Planner:
    def __init__(self, plan=None):
        self.plan = plan or {}
        self.saved = []
        self.project_dir = ""
        self.plans_dir = ""
        self.prompts = []

    def parse_user_request(self, prompt):
        self.prompts.append(prompt)
        return dict(self.plan)

    def _save_plan(self, plan):
        self.saved.append(dict(plan))


class _Owner:
    """白名单端口宿主：只提供创建流程声明的协作能力。"""

    def __init__(self):
        self.logs = []
        self.task_planner = _Planner({"task_id": "task-1", "title": "推断书名"})
        self.current_project_id = "proj-old"
        self.current_project_dir = ""
        self.current_project_dir_path = ""
        self.current_task_id = ""
        self.current_task_status = "none"
        self.conversation_history = []
        self.pending_stage_cleared = 0
        self.status_restores = []
        self.published = []
        self._pending_final_spec = {"title": "待确认"}
        self._pending_stage = "spec_confirm"
        self._pending_user_prompt = "原始创作灵感"
        self._last_extracted_spec = None
        self._last_extraction_prompt = "原始创作灵感"
        self._old_task_status_before_create = "completed"
        self._extraction_degraded_steps = []
        self._pre_extracted_spec = None

    def _log(self, message, level="INFO"):
        self.logs.append((str(message), level))

    def _safe_int(self, value, default=0):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return default

    def _set_task_status(self, status):
        self.current_task_status = status

    def _restore_status_for_creation(self, status, reason):
        self.status_restores.append((status, reason))
        self.current_task_status = status
        return True

    def _build_spec_confirm_msg(self, spec, title):
        return f"{title}:{spec.get('title', '')}"

    def _sanitize_extracted_spec(self, spec, *, user_prompt="", locked=False):
        del user_prompt, locked
        return dict(spec)

    def _raise_if_cancelled(self, stage):
        del stage

    def _set_creation_allowed(self, allowed, reason=""):
        self.creation_allowed = allowed
        self.creation_allowed_reason = reason


def _service(owner=None):
    owner = owner or _Owner()
    return CreationApplicationService(owner), owner


def test_merge_protects_private_fields_explicit_values_and_number_sources():
    service, owner = _service()
    plan = {
        "task_id": "task-1", "status": "planned", "project_dir": "old-dir",
        "total_chapters": 30, "title": "推断书名",
        "_number_sources": {"total_chapters": {"source": "inferred"}},
    }
    spec = {
        "task_id": "must-not-win", "status": "completed", "project_dir": "new-dir",
        "title": "用户书名", "total_chapters": 40,
        "_derived_fields": ["total_chapters"],
        "_number_sources": {"total_chapters": {"source": "user_explicit", "locked": True}},
    }

    service.merge_spec_into_task_plan(spec, plan, "task-1")

    assert plan["task_id"] == "task-1"
    assert plan["status"] == "planned"
    assert plan["project_dir"] == "old-dir"
    assert plan["total_chapters"] == 30  # 推导值不得覆盖计划中的显式值
    assert plan["title"] == "用户书名"
    assert plan["_number_sources"]["total_chapters"]["source"] == "user_explicit"
    assert owner.task_planner.saved == [plan]


def test_merge_writes_plan_title_back_only_when_spec_title_missing():
    service, _ = _service()
    spec = {"genre": "科幻"}
    plan = {"task_id": "task-1", "title": "星际菜园"}
    service.merge_spec_into_task_plan(spec, plan, "task-1")
    assert spec["title"] == "星际菜园"

    confirmed = {"title": "用户书名"}
    plan = {"task_id": "task-1", "title": "推断书名"}
    service.merge_spec_into_task_plan(confirmed, plan, "task-1")
    assert confirmed["title"] == "用户书名"


def test_stale_spec_revision_merges_settings_but_not_numeric_fields():
    service, _ = _service()
    spec = {
        "plan_revision": 1, "genre": "悬疑", "total_word_count": 100000,
        "total_chapters": 40, "_number_sources": {"total_chapters": {"source": "user_explicit"}},
    }
    plan = {
        "task_id": "task-1", "plan_revision": 2,
        "total_word_count": 500000, "total_chapters": 200,
    }
    service.merge_spec_into_task_plan(spec, plan, "task-1")
    assert plan["genre"] == "悬疑"
    assert plan["total_word_count"] == 500000
    assert plan["total_chapters"] == 200


@pytest.mark.parametrize("revision", [0, None, "__missing__"], ids=["zero", "null", "missing"])
def test_unversioned_stale_spec_cannot_overwrite_current_plan_numbers(revision):
    service, owner = _service()
    current_sources = {
        "total_word_count": {"source": "user_explicit", "locked": True},
        "words_per_chapter": {"source": "default", "locked": False},
        "total_chapters": {"source": "derived", "locked": False},
    }
    spec = {
        "genre": "悬疑",
        "total_word_count": 100000,
        "words_per_chapter": 2500,
        "total_chapters": 40,
        "_number_sources": {
            field: {"source": "user_explicit", "locked": True}
            for field in current_sources
        },
    }
    if revision != "__missing__":
        spec["plan_revision"] = revision
    plan = {
        "task_id": "task-1",
        "plan_revision": 2,
        "total_word_count": 500000,
        "words_per_chapter": 2500,
        "total_chapters": 200,
        "_number_sources": current_sources,
    }

    service.merge_spec_into_task_plan(spec, plan, "task-1")

    assert plan["genre"] == "悬疑"
    assert plan["total_word_count"] == 500000
    assert plan["total_chapters"] == 200
    assert plan["_number_sources"] == current_sources
    assert owner.task_planner.saved == [plan]


def test_fast_and_llm_extraction_converge_after_spec_gate_and_plan_merge():
    from core.project_creation_service import fast_extract_explicit_spec

    prompt = "《星海园丁》 题材：科幻 主角：林远 共 2 章，每章 2000 字"
    fast_spec = fast_extract_explicit_spec(prompt)
    llm_spec = {
        "title": "星海园丁", "genre": "科幻", "main_character": "林远",
        "total_chapters": 2, "words_per_chapter": 2000, "total_word_count": 4000,
        "_number_sources": fast_spec["_number_sources"],
        "_derived_fields": fast_spec["_derived_fields"],
    }
    service, _ = _service()
    gated_fast = service.gate_and_merge(fast_spec, prompt, False)
    gated_llm = service.gate_and_merge(llm_spec, prompt, False)
    plan_fast = {"task_id": "task-1"}
    plan_llm = {"task_id": "task-1"}
    service.merge_spec_into_task_plan(gated_fast, plan_fast, "task-1")
    service.merge_spec_into_task_plan(gated_llm, plan_llm, "task-1")
    for key in ("title", "genre", "main_character", "total_chapters", "words_per_chapter", "total_word_count"):
        assert plan_fast[key] == plan_llm[key]
    assert plan_fast["_number_sources"] == plan_llm["_number_sources"]


def test_same_revision_confirmed_spec_can_update_plan_fields_and_numbers():
    service, _ = _service()
    spec = {
        "plan_revision": 2, "total_word_count": 120000, "total_chapters": 40,
        "_number_sources": {
            "total_word_count": {"source": "user_explicit"},
            "total_chapters": {"source": "user_explicit"},
        },
    }
    plan = {
        "task_id": "task-1", "plan_revision": 2,
        "total_word_count": 100000, "total_chapters": 30,
        "_number_sources": {
            "total_word_count": {"source": "inferred"},
            "total_chapters": {"source": "inferred"},
        },
    }
    service.merge_spec_into_task_plan(spec, plan, "task-1")
    assert plan["total_word_count"] == 120000
    assert plan["total_chapters"] == 40
    assert plan["_number_sources"]["total_word_count"]["source"] == "user_explicit"


def test_build_merged_spec_keeps_user_values_and_existing_key_contract():
    service, _ = _service()
    spec = {
        "title": "确认书名", "genre": "科幻", "main_character": "林远",
        "setting_ledger": {"generation_policy": {"allow_deep_lore_expansion": True}},
        "user_decisions": ["保留空间站"],
    }
    merged = service.build_merged_spec(spec, 120000, 3000, 40)
    assert merged["title"] == "确认书名"
    assert merged["total_word_count"] == 120000
    assert merged["words_per_chapter"] == 3000
    assert merged["total_chapters"] == 40
    assert merged["generation_policy"]["allow_deep_lore_expansion"] is True
    # build_merged_spec 是下游白名单投影，不自动扩写未声明的新键。
    assert "user_decisions" not in merged


def test_build_merged_spec_marks_style_profile_provenance():
    service, _ = _service()
    merged = service.build_merged_spec(
        {"title": "来源测试", "writing_style_profile": "冷峻克制"},
        120000, 3000, 40,
    )
    assert merged["_style_sources"]["writing_style_profile"]["source"] == "inferred"
    assert merged["_style_sources"]["writing_style"]["source"] == "system_default"
    authored = service.build_merged_spec(
        {"writing_style": "冷峻克制，保留长句"}, 120000, 3000, 40,
    )
    assert authored["_style_sources"]["writing_style"]["source"] == "author_explicit"
    explicit = service.build_merged_spec(
        {"writing_style_profile": "作者手改", "_style_sources": {"writing_style_profile": {"source": "author_explicit"}}},
        120000, 3000, 40,
    )
    assert explicit["_style_sources"]["writing_style_profile"]["source"] == "author_explicit"


def test_cancel_clears_all_pending_creation_state_without_project_write():
    service, owner = _service()
    confirming, spec, early = service.resolve_confirm_intent(
        "取消创建", False, False, True, False, False, False,
    )
    assert confirming is False
    assert spec is None
    assert early is not None
    assert early[0] is True
    assert "已取消" in early[1]["explanation"]
    assert owner._pending_final_spec is None
    assert owner._pending_stage is None
    assert owner._pending_user_prompt is None


def test_modify_revises_pending_spec_and_returns_confirmation():
    service, owner = _service()
    owner.revision_manager = SimpleNamespace(
        revise_setting_spec=lambda **kwargs: {"spec": {**kwargs["current_spec"], "title": "修订书名"}}
    )
    confirming, spec, early = service.resolve_confirm_intent(
        "把书名改掉", False, False, False, True, False, False,
    )
    assert confirming is False
    assert spec is None  # 旧契约：修改分支以 early response 返回确认提示
    assert early is not None
    assert early[1]["need_confirm"] is True
    assert "修订书名" in early[1]["explanation"]
    assert owner._pending_final_spec["title"] == "修订书名"


def test_missing_pending_spec_recovers_from_last_extracted():
    service, owner = _service()
    owner._pending_final_spec = None
    owner._last_extracted_spec = {"title": "上次设定", "genre": "科幻"}
    result = service.recover_pending_spec("确认创建")
    assert result["action"] == "spec_recovered_pending_confirm"
    assert result["need_confirm"] is True
    recovered = owner._pending_final_spec
    assert recovered is not None
    assert recovered["title"] == "上次设定"
    assert owner._pending_stage == "spec_confirm"


def test_task_plan_failure_restores_pre_create_status_and_clears_pending():
    service, owner = _service()

    def fail_parse(_prompt):
        message = "planner broken"
        raise RuntimeError(message)

    owner.task_planner.parse_user_request = fail_parse
    plan, task_id, early = service.build_task_plan({"title": "测试"}, "原始创作灵感")
    assert plan is None
    assert task_id is None
    assert early is not None
    assert early[0] is True
    assert "任务计划错误" in early[1]["explanation"]
    assert owner.status_restores == [("completed", "create:rollback")]
    assert owner._pending_final_spec is None
    assert owner._pending_stage is None


def test_project_template_failure_restores_status_and_returns_explicit_error():
    service, owner = _service()
    owner.project_generator = SimpleNamespace(
        create_novel_project=lambda *_args: {"success": False, "error": "模板失败", "project_dir": ""}
    )
    result, project_dir, early = service.create_project(
        {"title": "测试"}, {"task_id": "task-1", "project_id": "proj-1"},
        "task-1", "原始创作灵感", 10,
    )
    assert result is None
    assert project_dir is None
    assert early is not None
    assert "模板失败" in early[1]["explanation"]
    assert owner.current_task_status == "completed"
    assert owner._pending_final_spec is None


def test_ports_reject_undeclared_controller_access():
    owner = SimpleNamespace(unexpected_secret="not allowed")
    ports = CreationPorts(owner)
    with pytest.raises(AttributeError, match="未声明读取权限"):
        getattr(ports, "unexpected_secret")  # noqa: B009 - 故意验证未声明属性
    with pytest.raises(AttributeError, match="未声明写入权限"):
        setattr(ports, "unexpected_secret", "changed")  # noqa: B010 - 故意验证未声明属性


def test_handle_cancel_short_circuits_before_extraction_or_project_creation():
    service, owner = _service()
    owner.project_generator = SimpleNamespace(create_novel_project=lambda *_: pytest.fail("取消后不得创建项目"))
    owner._iterative_extract_spec = lambda *_args, **_kwargs: pytest.fail("取消后不得重新提取")
    result = service.handle("取消创建，算了")
    assert result["action"] == "chat"
    assert "已取消" in result["explanation"]
    assert owner._pending_final_spec is None
    assert owner._pending_stage is None
    assert owner._pending_user_prompt is None


def _advance_psm_to_writing(psm, project_dir):
    from core.project_state_manager import ProjectStatus

    psm.set_project_info(task_id="task-1", project_id="proj-safe", project_dir=str(project_dir))
    transitions = (
        ProjectStatus.SPEC_CONFIRMED, ProjectStatus.OUTLINE_GENERATING,
        ProjectStatus.OUTLINE_GENERATED, ProjectStatus.OUTLINE_CONFIRMED,
        ProjectStatus.IN_PROGRESS,
    )
    for status in transitions:
        assert psm.transition_to(status, source="test")
    assert psm.get_status() == ProjectStatus.IN_PROGRESS


def test_successful_create_binds_real_directory_plan_and_psm_status(tmp_path, monkeypatch):
    from core.project_state_manager import ProjectStateManager, ProjectStatus

    previous_psm = ProjectStateManager._instance
    ProjectStateManager.reset_instance_for_test()
    try:
        psm = ProjectStateManager.get_instance()
        psm.initialize(log_callback=lambda *_a, **_k: None)
        psm.transition_to(ProjectStatus.PLANNING, reason="test setup", source="test")
        owner, status_requests, project_dir, plan, result, real_dir, early = _run_successful_create(
            tmp_path, monkeypatch, psm,
        )
        # 契约识别要求测试体自身含真实断言；完整字段检查由两个辅助函数共同完成。
        assert result["success"] is True
        assert early is None
        _assert_create_result(project_dir, plan, result, real_dir, early)
        _assert_bound_state(owner, status_requests, project_dir, psm)
    finally:
        ProjectStateManager._instance = previous_psm


class _Manifest:
    def __init__(self, _dir, task_planner=None, log_callback=None):
        del _dir, task_planner, log_callback

    def initialize(self, **_kwargs):
        return {"revision": 1}


def _run_successful_create(tmp_path, monkeypatch, psm, *, previous_project_dir=""):
    service, owner = _service()
    owner.task_planner.project_dir = previous_project_dir
    owner.project_state = psm
    status_requests = []

    def _request_status(status):
        status_requests.append(status)
        if psm is None:
            owner.current_task_status = status
            return
        from core.ai_controller import AIController

        allowed = AIController._set_task_status(owner, status)
        owner.current_task_status = psm.get_status_legacy() if allowed else "none"

    owner._set_task_status = _request_status
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    owner.project_generator = SimpleNamespace(create_novel_project=lambda *_args: {
        "success": True, "project_dir": str(project_dir), "project_id": "proj-safe",
    })
    owner._context_accumulator = SimpleNamespace(cleared=0)
    owner._context_accumulator.clear = lambda: setattr(owner._context_accumulator, "cleared", 1)
    monkeypatch.setattr("core.plan_revision_service.PlanRevisionService", _Manifest)
    spec = {
        "title": "确认书名", "genre": "科幻", "main_character": "林远",
        "total_word_count": 4000, "words_per_chapter": 2000, "total_chapters": 2,
        "_number_sources": {},
    }
    plan = {"task_id": "task-1", "title": "确认书名", "original_prompt": "原始创作灵感"}
    result, real_dir, early = service.create_project(spec, plan, "task-1", "原始创作灵感", 2)
    return owner, status_requests, project_dir, plan, result, real_dir, early


def _assert_create_result(project_dir, plan, result, real_dir, early):
    assert early is None
    assert result["success"] is True
    assert real_dir == str(project_dir)
    assert plan["project_dir"] == str(project_dir)
    assert plan["project_id"] == "proj-safe"
    assert plan["plan_revision"] == 1


def _assert_bound_state(owner, status_requests, project_dir, psm):
    assert owner.current_task_id == "task-1"
    assert owner.current_project_dir == str(project_dir)
    assert owner.current_task_status == "spec_confirmed"
    assert status_requests[-1] == "spec_confirmed"
    _advance_psm_to_writing(psm, project_dir)
    assert owner._context_accumulator.cleared == 1
    assert owner.task_planner.saved[-1]["task_id"] == "task-1"
    assert project_dir.is_dir()


def _assert_successful_create(tmp_path, monkeypatch, psm):
    owner, status_requests, project_dir, plan, result, real_dir, early = _run_successful_create(
        tmp_path, monkeypatch, psm,
    )
    _assert_create_result(project_dir, plan, result, real_dir, early)
    _assert_bound_state(owner, status_requests, project_dir, psm)


def test_handle_confirm_runs_full_creation_orchestration(tmp_path, monkeypatch):
    service, owner = _service()
    project_dir = tmp_path / "created"
    project_dir.mkdir()
    owner._pending_final_spec = {
        "title": "确认书名", "genre": "科幻", "main_character": "林远",
        "total_word_count": 4000, "words_per_chapter": 2000, "total_chapters": 2,
        "_number_sources": {},
    }
    owner.task_planner.plan = {
        "task_id": "task-1", "title": "确认书名", "original_prompt": "原始创作灵感",
    }
    owner.project_generator = SimpleNamespace(create_novel_project=lambda *_args: {
        "success": True, "project_dir": str(project_dir), "project_id": "proj-safe",
    })
    owner._context_accumulator = SimpleNamespace(clear=lambda: None)
    owner._auto_generate_outline = lambda *_args: pytest.fail("本用例关闭自动大纲")
    owner.event_bus = SimpleNamespace(publish=lambda *_args, **_kwargs: None)
    service.generate_project_plan = lambda *_args: None
    service.post_create_finalize = lambda *_args: None
    service._decide_deep_lore = lambda _spec: (False, [], "flat")
    service._run_deep_lore = lambda *_args: None

    class _Manifest:
        def __init__(self, _dir, task_planner=None, log_callback=None):
            del _dir, task_planner, log_callback

        def initialize(self, **_kwargs):
            return {"revision": 1}

    monkeypatch.setattr("core.plan_revision_service.PlanRevisionService", _Manifest)
    monkeypatch.setattr("core.config.AUTO_OUTLINE_AFTER_CREATION", False)
    result = service.handle("确认创建")
    assert result["action"] == "project_created"
    assert result["project_dir"] == str(project_dir)
    assert result["task_id"] == "task-1"
    assert owner._pending_final_spec is None
    assert owner.current_task_id == "task-1"
    assert owner.current_task_status == "spec_confirmed"


def test_successful_create_rebinds_planner_from_previous_project(tmp_path, monkeypatch):
    owner, _status_requests, project_dir, _plan, _result, _real_dir, early = _run_successful_create(
        tmp_path, monkeypatch, None, previous_project_dir=str(tmp_path / "old-project"),
    )
    assert early is None
    assert owner.task_planner.project_dir == str(project_dir)
    assert owner.task_planner.plans_dir == str(project_dir / "system" / "task_plans")


def _wizard_harness(tmp_path, monkeypatch):
    service, owner = _service()
    project_dir = tmp_path / "wizard-created"
    project_dir.mkdir()
    owner.project_generator = SimpleNamespace(create_novel_project=lambda *_args: {
        "success": True, "project_dir": str(project_dir), "project_id": "proj-wizard",
    })
    owner._context_accumulator = SimpleNamespace(clear=lambda: None)
    owner.event_bus = SimpleNamespace(publish=lambda *_args, **_kwargs: None)
    service.generate_project_plan = lambda *_args: None
    service.post_create_finalize = lambda *_args: None
    service._decide_deep_lore = lambda _spec: (False, [], "flat")
    service._run_deep_lore = lambda *_args: None
    outline_calls = []
    owner._auto_generate_outline = lambda *_args: outline_calls.append("outline") or {
        "action": "outline_generated", "explanation": "大纲已生成",
    }

    class _Manifest:
        def __init__(self, _dir, task_planner=None, log_callback=None):
            del _dir, task_planner, log_callback

        def initialize(self, **_kwargs):
            return {"revision": 1}

    monkeypatch.setattr("core.plan_revision_service.PlanRevisionService", _Manifest)
    spec = {
        "title": "向导新书", "genre": "科幻", "main_character": "林远",
        "idea": "一个明确的故事核心", "total_chapters": 12, "total_word_count": 240000,
    }
    return service, owner, project_dir, outline_calls, spec


def test_wizard_honors_explicit_numbers_without_creating_outline(tmp_path, monkeypatch):
    from core.writing_project_creation import create_from_wizard

    service, owner, _project_dir, outline_calls, spec = _wizard_harness(tmp_path, monkeypatch)
    created = create_from_wizard(service, spec, create_outline=False)
    assert created["action"] == "project_created", created
    assert outline_calls == []
    plan = owner.task_planner.saved[-1]
    assert plan["total_chapters"] == 12
    assert plan["total_word_count"] == 240000
    assert plan["_number_sources"]["total_chapters"]["source"] == "user_explicit"
    assert owner._pending_final_spec is None


def test_wizard_outline_success_and_failure_are_distinct(tmp_path, monkeypatch):
    from core.writing_project_creation import create_from_wizard

    service, owner, project_dir, outline_calls, spec = _wizard_harness(tmp_path, monkeypatch)
    outlined = create_from_wizard(service, {**spec, "title": "第二本"}, create_outline=True)
    assert outlined["action"] == "project_created_and_outline_generated"
    assert outline_calls == ["outline"]

    owner._auto_generate_outline = lambda *_args: {"action": "chat", "error": "模型不可用"}
    failed_outline = create_from_wizard(service, {**spec, "title": "第三本"}, create_outline=True)
    assert failed_outline["action"] == "project_created"
    assert failed_outline["outline_generated"] is False
    assert "模型不可用" in failed_outline["outline_error"]
    assert failed_outline["project_dir"] == str(project_dir)


def test_controller_old_apc_entry_is_thin_compat_delegate():
    from core.ai_controller import AIController

    source = AIController._apc_build_merged_spec.__code__.co_consts
    assert any("兼容委托" in str(item) for item in source)
    assert AIController._creation_service is not None
