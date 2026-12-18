"""创作流程元指令不得作为故事事实进入大纲、正文、重写或外部档案。"""

from __future__ import annotations

import json

from core.authoring_meta_quarantine import quarantine_task_plan
from core.demand_semantic_contract import build_semantic_prompt_block


def test_semantic_block_warns_without_repeating_meta_instruction() -> None:
    plan = {
        "core_details": [
            "【用户钦定】书名：雨夜修件人",
            "【用户钦定】真相和人物由系统生成",
            "【用户钦定】主角沈砚秋是旧物修复师",
        ],
        "world_rules": ["算法系统根据犯罪阻断记录扣除信用点"],
    }
    block = build_semantic_prompt_block(plan)
    assert "真相和人物由系统生成" not in block
    assert "创作流程元指令隔离" in block
    assert "不是故事内事实" in block
    assert "不得让角色或叙述者引用" in block
    assert "书名：雨夜修件人" not in block
    assert "主角沈砚秋是旧物修复师" not in block
    assert "算法系统根据犯罪阻断记录扣除信用点" in block


def test_legitimate_world_truth_is_not_deleted() -> None:
    from core.demand_semantic_contract import is_authoring_meta_instruction

    assert not is_authoring_meta_instruction("世界真相由城市预测系统生成，市民可查询信用评分")
    assert not is_authoring_meta_instruction("算法系统根据犯罪阻断记录扣除信用点")
    assert is_authoring_meta_instruction("【用户钦定】真相和人物由系统生成")


def test_semantic_dict_rule_is_filtered_without_rewriting_audit_evidence() -> None:
    from core.demand_semantic_contract import build_semantic_prompt_block

    plan = {
        "world_rules": [{
            "content": "真相和人物由系统生成",
            "source": "user_explicit",
            "evidence": "真相和人物由系统生成",
        }, {
            "content": "城市预测系统依据信用点分配医疗资源",
            "source": "user_explicit",
            "evidence": "城市预测系统依据信用点分配医疗资源",
        }],
    }
    block = build_semantic_prompt_block(plan)
    assert "真相和人物由系统生成" not in block
    assert "城市预测系统依据信用点分配医疗资源" in block
    assert plan["world_rules"][0]["evidence"] == "真相和人物由系统生成"


def test_negative_quality_guard_is_not_mistaken_for_story_fact() -> None:
    from core.authoring_meta_quarantine import _strip_meta_clauses

    guard = "禁止把“真相和人物由系统生成”写进对白或旁白"
    cleaned, changed = _strip_meta_clauses(guard)
    assert cleaned == guard
    assert changed == 0


def test_original_prompt_is_audit_evidence_and_must_not_be_rewritten() -> None:
    original = "旧物修复师发现线索；真相和人物由系统生成"
    plan = {"original_prompt": original, "core_details": ["真相和人物由系统生成"]}
    quarantine_task_plan(plan)
    assert plan["original_prompt"] == original
    assert plan["core_details"] == []


def test_outline_narrative_contract_filters_legacy_setting_facts() -> None:
    from core.narrative_contract import build_outline_contract

    contract = build_outline_contract([
        "【用户钦定】真相和人物由系统生成",
        "算法熵增税扣除社会安全信用点",
    ])
    assert "真相和人物由系统生成" not in contract
    assert "算法熵增税扣除社会安全信用点" in contract


def test_wizard_confirmation_quarantines_before_task_plan_and_cards() -> None:
    from core.writing_project_creation import create_from_wizard

    class Ports:
        current_task_status = "none"

        def _restore_status_for_creation(self, *_args):
            return None

        def _set_creation_allowed(self, *_args):
            return None

    class Service:
        def __init__(self):
            self.ports = Ports()
            self.spec = {
                "title": "雨夜修件人",
                "original_prompt": "真相和人物由系统生成",
                "core_details": ["【用户钦定】真相和人物由系统生成"],
            }
            self.plan = dict(self.spec)

        def reset_terminal_task_status(self):
            return None

        def confirm_commit(self, spec, *_args):
            return spec

        def unify_word_counts(self, spec):
            return spec, 20000, 2500, 8

        def build_task_plan(self, spec, _prompt):
            self.plan = dict(spec)
            return self.plan, "t1", None

        def create_project(self, spec, plan, *_args):
            return {"ok": True, "project_dir": "/tmp/project"}, "/tmp/project", None

        def generate_project_plan(self, *_args):
            return None

        def post_create_finalize(self, *_args):
            return None

        def _decide_deep_lore(self, _spec):
            return False, [], "off"

        def _run_deep_lore(self, *_args):
            return None

    service = Service()
    result = create_from_wizard(service, service.spec, create_outline=False)
    assert result["status"] == "complete"
    assert service.plan["core_details"] == []
    assert service.spec["original_prompt"] == "真相和人物由系统生成"


def test_task_plan_quarantine_scrubs_fact_carriers() -> None:
    plan = {
        "idea": "旧物修复师通过旧物发现线索；真相和人物由系统生成",
        "core_details": ["【用户钦定】真相和人物由系统生成", "主角沈砚秋是旧物修复师"],
        "setting_cards": [{
            "name": "【用户钦定】真相和人物由系统生成",
            "summary": "真相和人物由系统生成",
            "raw_fields": {"description": "真相和人物由系统生成"},
        }],
        "world_rules": ["世界真相由城市预测系统生成，市民可查询信用评分"],
    }
    changed = quarantine_task_plan(plan)
    rendered = json.dumps(plan, ensure_ascii=False)

    assert changed >= 4
    assert "真相和人物由系统生成" not in rendered
    assert "旧物修复师通过旧物发现线索" in plan["idea"]
    assert plan["core_details"] == ["主角沈砚秋是旧物修复师"]
    assert plan["setting_cards"] == []
    assert "世界真相由城市预测系统生成" in rendered


def test_scoring_prompt_quarantines_ledger_but_keeps_evidence(tmp_path, monkeypatch) -> None:
    from core import quality_scoring_rules as rules
    from core.quality_inspection_runtime import prepare_quality_context

    meta = "【用户钦定】真相和人物由系统生成"
    card = {
        "id": f"other_{meta}", "name": meta, "summary": meta,
        "detail": {"summary": meta},
        "retrieval": {"keywords": [meta], "search_text": meta},
        "evidence": f"原稿曾出现：{meta}",
        "consistency_rules": ["算法熵增税扣除信用点"],
    }
    source = {"setting_cards": [card], "surface_settings": [meta]}
    system = tmp_path / "system"
    system.mkdir()
    ledger_path = system / "setting_ledger.json"
    ledger_path.write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(rules, "get_dynamic_dimensions", lambda *_a, **_k: [])
    monkeypatch.setattr(
        rules, "_rsp_retrieve_cards_context",
        lambda *_a: ([card], {"active_card_names": [meta], "active_cards": [card]}),
    )
    prepare_quality_context(None, {}, 1)
    content = f"沈砚秋想起创作说明：{meta}，随后继续检查义肢。"
    prompt = rules.render_scoring_prompt(
        content, 1, {"project_dir": str(tmp_path), "genre": "悬疑"},
        project_dir=str(tmp_path), custom_rules=[],
    )
    text = prompt.split("【语义设定分类账本】\n", 1)[1]
    ledger = json.JSONDecoder().raw_decode(text[text.index("{"):])[0]
    evidence = []

    def check(value, key=""):
        if key in {"evidence", "quote", "provenance"}:
            evidence.append(value)
        elif isinstance(value, dict):
            for child_key, item in value.items():
                check(item, child_key)
        elif isinstance(value, list):
            for item in value:
                check(item, key)
        else:
            assert meta not in str(value)

    check(ledger)
    assert evidence
    assert all(meta in item for item in evidence)
    assert "算法熵增税扣除信用点" in text
    assert content in prompt
    assert json.loads(ledger_path.read_text(encoding="utf-8")) == source
    assert card["name"] == meta


def test_scoring_plan_guard_preserves_outline_content_and_original_prompt(monkeypatch) -> None:
    from core import quality_scoring_rules as rules
    from core.authoring_meta_quarantine import install_review_read_guards

    meta = "真相和人物由系统生成"
    captured = {}

    def original(content, chapter_num, task_plan, *args, **kwargs):
        captured.update(task_plan)
        return "prompt"

    monkeypatch.setattr(rules, "render_scoring_prompt", original)
    install_review_read_guards()
    plan = {
        "original_prompt": meta,
        "chapter_outline": {"summary": f"角色读到旧稿：{meta}"},
        "chapter_content": f"正文证据：{meta}",
        "core_details": [meta, "主角是旧物修复师"],
        "setting_ledger": {"setting_cards": [{"id": meta, "name": meta}]},
    }
    assert rules.render_scoring_prompt("正文", 1, plan) == "prompt"
    assert captured["original_prompt"] == meta
    assert captured["chapter_outline"]["summary"].endswith(meta)
    assert captured["chapter_content"].endswith(meta)
    assert captured["core_details"] == ["主角是旧物修复师"]
    assert captured["setting_ledger"]["setting_cards"] == []
    assert plan["core_details"] == [meta, "主角是旧物修复师"]


def test_stale_guard_id_does_not_skip_new_scoring_function(monkeypatch) -> None:
    from core import authoring_meta_quarantine as guards
    from core import quality_scoring_rules as rules

    meta = "真相和人物由系统生成"
    captured = {}

    def replacement(content, chapter_num, task_plan, *args, **kwargs):
        captured.update(task_plan)
        return "prompt"

    monkeypatch.setattr(rules, "render_scoring_prompt", replacement)
    guards._REVIEW_GUARDED.add(id(replacement))
    guards.install_review_read_guards()

    assert rules.render_scoring_prompt("正文", 1, {"core_details": [meta]}) == "prompt"
    assert captured["core_details"] == []
