"""作者明确文风指令：零审美默认、项目隔离、章节作用域与撤销。"""

from core.project_guidance_pack import (
    load_guidance_pack,
    record_author_directive,
    revoke_latest_author_directive,
)
from core.prose_author_directives import (
    directive_applies,
    parse_author_directive,
    render_active_directives,
)


def test_no_directive_for_plot_or_analysis_questions():
    assert parse_author_directive("第三章主角不能死，也不能改变战力", current_chapter=2) is None
    assert parse_author_directive("帮我分析一下这章的文风为什么僵硬", current_chapter=2) is None
    assert parse_author_directive("今天天气不错", current_chapter=2) is None
    assert parse_author_directive("撤销刚才的设定修改", current_chapter=2) is None
    revoked = parse_author_directive("撤销刚才的文风要求", current_chapter=2)
    assert revoked is not None and revoked.action == "revoke"


def test_explicit_book_scope_is_long_term():
    parsed = parse_author_directive("以后文风简洁一点，少用比喻", current_chapter=8)
    assert parsed is not None and parsed.action == "set"
    assert parsed.scope_type == "book"
    assert parsed.chapter_start is None
    assert directive_applies(parsed.to_dict(), 1)
    assert directive_applies(parsed.to_dict(), 99)


def test_unscoped_request_clarifies_instead_of_book_default():
    parsed = parse_author_directive("文风简洁一点", current_chapter=8)
    assert parsed is not None and parsed.action == "clarify"
    assert parsed.reason == "scope_ambiguous_ask_book_or_chapter"


def test_temporary_words_apply_to_current_chapter_not_book():
    for message in ("这次少点梗", "今天对话口语化一点", "先这样，节奏慢一些"):
        parsed = parse_author_directive(message, current_chapter=4)
        assert parsed is not None and parsed.action == "set", message
        assert parsed.scope_type == "chapter_range", message
        assert (parsed.chapter_start, parsed.chapter_end) == (4, 4), message
    unknown = parse_author_directive("这次少点梗", current_chapter=None)
    assert unknown is not None and unknown.action == "clarify"
    assert unknown.reason == "temporary_request_requires_current_chapter"


def test_chapter_scope_and_next_n_chapters():
    chapter = parse_author_directive("第3章允许更多幽默和吐槽", current_chapter=2)
    assert chapter is not None
    assert (chapter.chapter_start, chapter.chapter_end) == (3, 3)
    assert directive_applies(chapter.to_dict(), 3)
    assert not directive_applies(chapter.to_dict(), 4)

    next_n = parse_author_directive("接下来两章节奏慢一点", current_chapter=5)
    assert next_n is not None
    assert (next_n.chapter_start, next_n.chapter_end) == (5, 6)
    assert directive_applies(next_n.to_dict(), 6)
    assert not directive_applies(next_n.to_dict(), 7)


def test_local_edit_is_once_not_book_preference():
    parsed = parse_author_directive("把这一段改得更简洁", current_chapter=4)
    assert parsed is not None and parsed.action == "once"
    assert parsed.scope_type == "once"


def test_record_is_project_scoped_idempotent_and_revocable(tmp_path):
    other = tmp_path / "other_project"
    parsed = parse_author_directive("这本书允许细腻的心理描写", current_chapter=1)
    assert parsed is not None
    entry = record_author_directive(str(tmp_path), parsed.to_dict())
    assert entry is not None
    again = record_author_directive(str(tmp_path), parsed.to_dict())
    assert again and again["id"] == entry["id"]
    assert record_author_directive("", parsed.to_dict()) is None
    assert not (other / "02_设定" / "创作指导包.json").exists()

    pack = load_guidance_pack(str(tmp_path))
    assert len(pack["author_directives"]) == 1
    block = render_active_directives(pack["author_directives"], 12)
    assert "这本书允许细腻的心理描写" in block
    assert "不得改变剧情事实" in block

    revoked = revoke_latest_author_directive(str(tmp_path))
    assert revoked and revoked["id"] == entry["id"]
    pack2 = load_guidance_pack(str(tmp_path))
    assert pack2["author_directives"][0]["active"] is False
    assert render_active_directives(pack2["author_directives"], 12) == ""


def test_chapter_directive_only_renders_in_scope(tmp_path):
    parsed = parse_author_directive("本章对话更口语化", current_chapter=7)
    assert parsed is not None
    record_author_directive(str(tmp_path), parsed.to_dict())
    directives = load_guidance_pack(str(tmp_path))["author_directives"]
    assert "口语化" in render_active_directives(directives, 7)
    assert render_active_directives(directives, 8) == ""


def test_prompt_architecture_does_not_restore_default_style_blocks():
    from core.prompt_architecture_engine import PromptArchitecture

    arch = PromptArchitecture()
    task_plan = {"writing_style_profile": "默认平铺直叙", "genre": "都市"}
    PromptArchitecture._fcp_add_style_blocks(arch, task_plan)
    assert arch.block_count == 0

    PromptArchitecture._fcp_add_constraint_blocks(
        arch, task_plan, {}, "都市", "自然流畅", 2000,
    )
    assembled = arch.assemble(total_token_budget=4000)
    assert "绝对禁止使用 AI 常用词" not in assembled
    assert "多用动词和名词" not in assembled


def test_project_plan_save_does_not_force_style_imitation(tmp_path, monkeypatch):
    from core import config as core_config
    from core.project_plan_builder import ProjectPlanBuilder

    monkeypatch.setattr(core_config, "is_artifact_enabled", lambda *args, **kwargs: False)
    builder = ProjectPlanBuilder()
    plan = {
        "task_id": "t1",
        "title": "测试",
        "main_character": "沈星河",
        "writing_style_profile": "默认平铺直叙",
        "constraints": {},
    }
    result = builder.save_plan(plan, str(tmp_path))
    assert result in {True, None}  # JSON 失败才是 False；跳过 Markdown 时按既有契约返回 None。
    assert (tmp_path / "project_plan.json").is_file()
    rules = plan["constraints"]["locked_rules"]
    assert rules and all("必须严格模仿" not in rule for rule in rules)
    assert any("主角名字" in rule for rule in rules)


def test_conflicting_same_scope_does_not_render_both(tmp_path):
    first = parse_author_directive("以后允许多玩梗", current_chapter=2)
    second = parse_author_directive("以后禁止玩梗", current_chapter=2)
    assert first and second
    one = record_author_directive(str(tmp_path), first.to_dict())
    two = record_author_directive(str(tmp_path), second.to_dict())
    assert one and two and one["id"] != two["id"]
    pack = load_guidance_pack(str(tmp_path))
    assert pack["author_directives"][0]["active"] is False
    block = render_active_directives(pack["author_directives"], 10)
    assert "禁止玩梗" in block
    assert "允许多玩梗" not in block


def test_chapter_specific_overrides_book_but_other_topics_coexist(tmp_path):
    book = parse_author_directive("以后禁止玩梗", current_chapter=2)
    chapter = parse_author_directive("第3章允许多吐槽", current_chapter=2)
    imagery = parse_author_directive("以后少用比喻", current_chapter=2)
    assert book and chapter and imagery
    for parsed in (book, chapter, imagery):
        record_author_directive(str(tmp_path), parsed.to_dict())
    directives = load_guidance_pack(str(tmp_path))["author_directives"]
    chapter3 = render_active_directives(directives, 3)
    assert "允许多吐槽" in chapter3 and "禁止玩梗" not in chapter3
    assert "少用比喻" in chapter3
    chapter4 = render_active_directives(directives, 4)
    assert "禁止玩梗" in chapter4 and "允许多吐槽" not in chapter4


def test_precise_revoke_by_id_and_chapter(tmp_path):
    first = parse_author_directive("第3章多吐槽", current_chapter=2)
    second = parse_author_directive("第4章少用比喻", current_chapter=2)
    assert first and second
    one = record_author_directive(str(tmp_path), first.to_dict())
    two = record_author_directive(str(tmp_path), second.to_dict())
    assert one and two
    revoked = revoke_latest_author_directive(str(tmp_path), target_id=one["id"])
    assert revoked and revoked["id"] == one["id"]
    pack = load_guidance_pack(str(tmp_path))
    assert pack["author_directives"][0]["active"] is False
    assert pack["author_directives"][1]["active"] is True
    revoked2 = revoke_latest_author_directive(str(tmp_path), chapter=4)
    assert revoked2 and revoked2["id"] == two["id"]


def test_valid_legacy_guidance_pack_updates_in_place(tmp_path):
    import json

    path = tmp_path / "02_设定" / "创作指导包.json"
    path.parent.mkdir(parents=True)
    original = {"version": 1, "author_directives": [], "user_requests": ["保留旧包"]}
    path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
    parsed = parse_author_directive("以后少用比喻", current_chapter=2)
    assert parsed

    entry = record_author_directive(str(tmp_path), parsed.to_dict())

    assert entry is not None
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["user_requests"] == ["保留旧包"]
    assert [row["id"] for row in saved["author_directives"]] == [entry["id"]]
    assert not (tmp_path / "03_设定" / "创作指导包.json").exists()


def test_corrupt_guidance_pack_is_not_overwritten(tmp_path):
    path = tmp_path / "02_设定" / "创作指导包.json"
    path.parent.mkdir(parents=True)
    path.write_text("{broken json", encoding="utf-8")
    before = path.read_bytes()
    parsed = parse_author_directive("以后少用比喻", current_chapter=2)
    assert parsed
    assert record_author_directive(str(tmp_path), parsed.to_dict()) is None
    assert path.read_bytes() == before
