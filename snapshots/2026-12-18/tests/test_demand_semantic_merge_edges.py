"""需求语义合并的否定约束、内部禁止与双路径幂等边界。"""

from __future__ import annotations

from core.demand_semantic_contract import apply_deterministic_semantics

DEMAND = (
    "写一本面向年轻女性读者的古言悬疑小说。女主沈砚是仵作，"
    "世界观设定为女子不得入刑部；第一章必须埋下“玉佩缺角”的伏笔，"
    "后期回收为身世证据。参考《大宋提刑官》的勘验节奏，但只学习技法，不复制情节。"
    "不要后宫争宠，不要主角恋爱脑。"
)


def test_negative_character_and_world_constraints_do_not_become_positive_settings() -> None:
    spec = apply_deterministic_semantics(
        {}, "主角不要恋爱脑。注意，女主不要宫斗。世界观规定不得修仙。",
    )

    assert spec.get("character_notes", []) == []
    assert spec.get("world_rules", []) == []
    assert any("恋爱脑" in item for item in spec["forbidden_settings"])
    assert any("宫斗" in item for item in spec["forbidden_settings"])
    assert any("修仙" in item for item in spec["forbidden_settings"])


def test_world_rule_with_internal_prohibition_remains_positive_rule() -> None:
    spec = apply_deterministic_semantics({}, "世界观设定为女子不得入刑部。")

    assert any("女子不得入刑部" in item for item in spec["world_rules"])
    assert spec.get("forbidden_settings", []) == []


def test_llm_and_fast_path_share_deterministic_semantic_merge() -> None:

    llm_spec = {
        "world_rules": ["LLM 提取的其他规则"],
        "user_rejections": [{"rejected_content": "不要注水"}],
    }
    merged = apply_deterministic_semantics(llm_spec, DEMAND)

    assert any("女子不得入刑部" in item for item in merged["world_rules"])
    assert any("LLM 提取的其他规则" in str(item) for item in merged["world_rules"])
    assert any("后宫争宠" in str(item) for item in merged["user_rejections"])
    assert any("不要注水" in str(item) for item in merged["user_rejections"])
    assert merged["_semantic_evidence"]["world_rules"]
