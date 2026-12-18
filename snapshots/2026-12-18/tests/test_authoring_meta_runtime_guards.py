"""真实写作授权、质量网关与旧执行器入口的元指令净化回归。"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from types import SimpleNamespace

from core.writing_authorization_runtime import prepare_generation_authorization
from tests.test_writing_authorization import _psm


def test_ready_continuation_quarantines_plan_before_prompt() -> None:
    owner = SimpleNamespace(project_state=_psm(outline_confirmed=True, ready=True))
    plan: dict = {
        "task_id": "t1",
        "core_details": ["【用户钦定】真相和人物由系统生成", "主角是旧物修复师"],
    }
    assert prepare_generation_authorization(owner, plan) is None
    assert plan["core_details"] == ["主角是旧物修复师"]
    assert plan["_prompt_quarantine"]["authoring_meta_removed"] is True


def test_context_quarantine_preserves_other_cards_and_outline() -> None:
    class Generator:
        def _safe_build_context(self, *_args, **_kwargs):
            return {
                "world_setting": (
                    "【全局设定】\n- other: 【用户钦定】真相和人物由系统生成, "
                    "算法熵增税：扣除信用点\n市民可查询信用评分。"
                ),
                "chapter_outline": [{"summary": "锈蚀留声机与失踪者声学指纹"}],
            }

    generator = Generator()
    owner = SimpleNamespace(
        project_state=_psm(outline_confirmed=True, ready=True), chapter_generator=generator,
    )
    assert prepare_generation_authorization(owner, {"task_id": "t1"}) is None
    context = generator._safe_build_context("t1", 1, {}, {}, {})
    assert "真相和人物由系统生成" not in context["world_setting"]
    assert "算法熵增税" in context["world_setting"]
    assert context["chapter_outline"][0]["summary"] == "锈蚀留声机与失踪者声学指纹"


def test_final_prompt_quarantine_covers_rewrite_guide() -> None:
    class Generator:
        def _ghc_prepare_prompt(self, _task, _chapter, plan, _outline, context, guide, *_args):
            return {"prompt": f"{plan['core_details']}|{context['world_setting']}|{guide['rewrite_feedback']}"}

    generator = Generator()
    owner = SimpleNamespace(
        project_state=_psm(outline_confirmed=True, ready=True), chapter_generator=generator,
    )
    assert prepare_generation_authorization(owner, {"task_id": "t1"}) is None
    result = generator._ghc_prepare_prompt(
        "t1", 1,
        {"core_details": ["【用户钦定】真相和人物由系统生成", "主角是修复师"]},
        {}, {"world_setting": "真相和人物由系统生成；算法熵增税扣除信用点"},
        {"rewrite_feedback": "真相和人物由系统生成；请强化声学线索"},
    )
    assert "真相和人物由系统生成" not in result["prompt"]
    assert "主角是修复师" in result["prompt"]
    assert "算法熵增税" in result["prompt"]
    assert "强化声学线索" in result["prompt"]


def test_freeform_prompt_is_cleaned_but_original_audit_is_preserved() -> None:
    class Generator:
        def _ghc_prepare_prompt(self, *_args):
            return {"prompt": _args[10]}

    generator = Generator()
    owner = SimpleNamespace(
        project_state=_psm(outline_confirmed=True, ready=True), chapter_generator=generator,
    )
    assert prepare_generation_authorization(owner, {"task_id": "t1"}) is None
    result = generator._ghc_prepare_prompt(
        "t1", 1, {}, {}, {}, {}, {}, {}, {}, True,
        "旧物修复师调查失踪者；真相和人物由系统生成",
    )
    assert result["prompt"] == "旧物修复师调查失踪者"


def test_external_lore_and_deep_archive_are_quarantined() -> None:
    class Generator:
        def _inject_external_lore_blocks(self, blocks, *_args):
            blocks.append("外部档案：真相和人物由系统生成；算法熵增税扣除信用点")

        def _load_deep_lore_context(self, *_args):
            return "深度档案：真相和人物由系统生成；医疗记录是关键证据"

    generator = Generator()
    owner = SimpleNamespace(
        project_state=_psm(outline_confirmed=True, ready=True), chapter_generator=generator,
    )
    assert prepare_generation_authorization(owner, {"task_id": "t1"}) is None
    blocks = []
    generator._inject_external_lore_blocks(blocks, {}, {}, "主角")
    deep = generator._load_deep_lore_context("t1", 1, {})
    assert "真相和人物由系统生成" not in "\n".join(blocks) + deep
    assert "算法熵增税扣除信用点" in blocks[0]
    assert "医疗记录是关键证据" in deep


def test_direct_legacy_executor_call_is_quarantined_at_generator_boundary() -> None:
    class Generator:
        def __init__(self):
            self.seen = {}

        def generate_chapter(self, **kwargs):
            self.seen.update(kwargs)
            return {"success": True}

    generator = Generator()
    controller = SimpleNamespace(
        chapter_generator=generator, project_state=_psm(outline_confirmed=True, ready=True),
    )
    plan = {"task_id": "t1"}
    assert prepare_generation_authorization(controller, plan) is None
    result = generator.generate_chapter(
        task_id="t1", chapter_num=1,
        task_plan={"core_details": ["真相和人物由系统生成", "主角是修复师"]},
        continuation_guide={"rewrite_feedback": "真相和人物由系统生成；保留雨声"},
    )
    assert result["success"] is True
    assert generator.seen["task_plan"]["core_details"] == ["主角是修复师"]
    assert generator.seen["continuation_guide"]["rewrite_feedback"] == "保留雨声"


def test_quality_gateway_sanitizes_plan_without_prior_auth_prepare() -> None:
    from core.chapter_quality_gateway import ChapterQualityGateway

    seen = {}

    class Generator:
        def generate_chapter(self, **kwargs):
            seen["plan"] = kwargs["task_plan"]
            return {"success": True}

    controller = SimpleNamespace(chapter_generator=Generator())
    gateway = object.__new__(ChapterQualityGateway)
    gateway.controller = controller
    gateway.generator = controller.chapter_generator
    gateway.task_plan = {
        "task_id": "t1",
        "core_details": ["【用户钦定】真相和人物由系统生成", "主角是修复师"],
    }
    gateway.chapter = 1
    gateway.__dict__["_continuity_guide"] = lambda: ""

    assert gateway._generate(None) == {"success": True}
    assert seen["plan"]["core_details"] == ["主角是修复师"]
    assert seen["plan"]["_prompt_quarantine"]["authoring_meta_removed"] is True


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            prefix = "." * node.level
            if node.module:
                modules.add(prefix + node.module)
            elif node.level:
                modules.update(prefix + alias.name for alias in node.names)
        elif isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
    return modules


def test_quarantine_filter_is_leaf_and_runtime_has_no_reverse_import() -> None:
    core = Path(__file__).resolve().parents[1] / "core"
    runtime_imports = _imported_modules(core / "authoring_meta_runtime.py")
    assert not any(
        module == "authoring_meta_quarantine"
        or module.endswith(".authoring_meta_quarantine")
        for module in runtime_imports
    )
    filter_imports = _imported_modules(core / "authoring_meta_filter.py")
    assert not any(module.startswith((".", "core")) for module in filter_imports)


_META = "【用户钦定】真相和人物由系统生成"


def _write_plan(tmp_path, name, data):
    system = tmp_path / "system"
    system.mkdir(exist_ok=True)
    path = system / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def test_real_lore_factory_directives_are_quarantined_without_disk_mutation(tmp_path) -> None:
    plan = {
        "core_constraints": [_META, "主角是旧物修复师", "算法熵增税扣除信用点"],
        "forbidden_always": ["反派长篇解释"],
    }
    plan_path = _write_plan(tmp_path, "lore_revelation_plan.json", plan)
    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin as Pipeline

    class Generator(Pipeline):
        def _log(self, _msg: str, _level: str = "INFO") -> None:
            return None

    generator = Generator()
    controller = SimpleNamespace(
        chapter_generator=generator, project_state=_psm(outline_confirmed=True, ready=True),
    )
    assert prepare_generation_authorization(controller, {"task_id": "t1"}) is None
    directive, manager = generator._ghc_resolve_lore_directive(
        {"project_dir": str(tmp_path)}, "t1", 1, {},
    )
    assert manager is not None
    assert "真相和人物由系统生成" not in directive
    assert "主角是旧物修复师" in directive
    assert "算法熵增税扣除信用点" in directive
    assert "反派长篇解释" in directive
    assert json.loads(plan_path.read_text(encoding="utf-8")) == plan
