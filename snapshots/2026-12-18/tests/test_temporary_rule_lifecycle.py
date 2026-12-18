# -*- coding: utf-8 -*-
"""T2 回归：临时铁律五步生命周期（产生 → 分类 → 注入 → 考核 → 淘汰/转正）。

设计依据：test_output/设计_铁律收敛与题材临时铁律机制.md。
红线：无 active 规则时注入为空串（零行为变化）；prompt 只加生成质量硬规则，无等级/打分清单。
"""
import inspect
import json
from pathlib import Path

import pytest

from core import temporary_rule_manager as trm

_ROOT = Path(__file__).resolve().parent.parent


def _project(tmp_path):
    return str(tmp_path / "proj")


def test_empty_store_zero_behavior(tmp_path):
    assert trm.build_injection_block(_project(tmp_path), "都市悬疑") == ""
    assert trm.build_injection_block("", "都市悬疑") == ""


def test_extract_and_merge_dedup_truncate(tmp_path):
    proj = _project(tmp_path)
    data = trm.load_store(proj)
    issues = ["剧情推进过快，主角动机不清", "剧情推进过快，主角动机不清", ""]
    added = trm.merge_candidates(data, trm.extract_candidates(issues, "都市悬疑", 2))
    assert added == 1
    rule = data["genres"]["都市悬疑"]["rules"][0]
    assert rule["text"].startswith("避免：")
    assert len(rule["text"]) <= trm.MAX_TEXT_LEN + 3


def test_unverifiable_warnings_not_collected_as_rules(tmp_path):
    """D17 实证（run5）：系统数据缺失类警告被收录成临时铁律（无意义注入）。
    只应收录可执行的内容质量问题。"""
    data = trm.load_store(_project(tmp_path))
    candidates = trm.extract_candidates(
        [
            "角色列表为空，无法验证角色一致性",
            "世界观设定为空，无法验证世界观一致性",
            "成长轨迹数据缺失或未启用",
            "对话质量问题: 检测到6处对话问题",
        ],
        "都市悬疑", 1,
    )
    assert [c["text"] for c in candidates] == ["避免：对话质量问题: 检测到6处对话问题"]


def test_cross_genre_candidate(tmp_path):
    data = trm.load_store(_project(tmp_path))
    trm.merge_candidates(data, trm.extract_candidates(["设定信息大段倾倒"], "都市悬疑", 1))
    added = trm.merge_candidates(data, trm.extract_candidates(["设定信息大段倾倒"], "玄幻修仙", 1))
    assert added == 1
    assert data["genres"]["玄幻修仙"]["rules"][0]["cross_genre_candidate"] is True


def test_injection_top5_sorted_by_violations(tmp_path):
    proj = _project(tmp_path)
    data = trm.load_store(proj)
    for i in range(7):
        trm.merge_candidates(data, trm.extract_candidates([f"问题{i}号的描述"], "都市悬疑", 1))
    for rule in data["genres"]["都市悬疑"]["rules"]:
        rule["violations"] = 3 if rule["text"].endswith("问题6号的描述") else 0
    trm.save_store(proj, data)
    block = trm.build_injection_block(proj, "都市悬疑")
    assert block.startswith("【本题材临时铁律")
    lines = block.splitlines()
    assert len(lines) == 1 + trm.MAX_INJECT
    assert "问题6号的描述" in lines[1]  # 违反次数最高者排第一


def test_legacy_02_setting_rules_remain_readable(tmp_path):
    proj = Path(_project(tmp_path))
    legacy = proj / "02_设定"
    legacy.mkdir(parents=True)
    store = {"version": 1, "genres": {"都市悬疑": {"rules": [{
        "id": "old", "text": "避免：旧规则", "status": "active",
        "violations": 0, "created_chapter": 1,
    }]}}}
    (legacy / "临时铁律.json").write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")

    assert trm.load_store(str(proj)) == store
    assert "旧规则" in trm.build_injection_block(str(proj), "都市悬疑")


def test_outcome_violation_and_clean(tmp_path):
    proj = _project(tmp_path)
    data = trm.load_store(proj)
    trm.merge_candidates(data, trm.extract_candidates(["主角动机不清"], "都市悬疑", 1))
    trm.record_outcomes(data, "都市悬疑", ["主角动机不清"])
    rule = data["genres"]["都市悬疑"]["rules"][0]
    assert rule["violations"] == 1
    assert rule["streak_clean"] == 0
    trm.record_outcomes(data, "都市悬疑", ["节奏偏慢"])
    assert rule["hits"] == 1
    assert rule["streak_clean"] == 1


def test_lifecycle_archive_and_promote(tmp_path):
    proj = _project(tmp_path)
    data = trm.load_store(proj)
    trm.merge_candidates(data, trm.extract_candidates(["节奏拖沓"], "都市悬疑", 1))
    rule = data["genres"]["都市悬疑"]["rules"][0]
    rule["streak_clean"] = trm.ARCHIVE_STREAK
    exited = trm.apply_lifecycle(data, "都市悬疑")
    assert [r["status"] for r in exited] == ["archived"]
    assert data["genres"]["都市悬疑"]["rules"] == []

    trm.merge_candidates(data, trm.extract_candidates(["套路化开头"], "都市悬疑", 2))
    rule2 = data["genres"]["都市悬疑"]["rules"][0]
    rule2["violations"] = trm.PROMOTE_VIOLATIONS
    exited2 = trm.apply_lifecycle(data, "都市悬疑")
    assert exited2[0]["status"] == "promoted"
    assert exited2[0]["promote_to"] == "genre_paradigm"


def test_record_and_apply_end_to_end(tmp_path, monkeypatch):
    proj = _project(tmp_path)
    monkeypatch.chdir(tmp_path)  # 全局归档写入 tmp
    stats = trm.record_and_apply(proj, "都市悬疑", 1, ["人物动机不清"])
    assert stats["added"] == 1
    assert (Path(proj) / "03_设定" / "临时铁律.json").is_file()

    for ch in range(2, 7):  # 连续 5 章未复现 → 退场（本章新铁律不参与本章考核）
        trm.record_and_apply(proj, "都市悬疑", ch, ["另一个问题"])
    data = trm.load_store(proj)
    texts = [r["text"] for r in data["genres"]["都市悬疑"]["rules"]]
    assert all("人物动机不清" not in t for t in texts)
    archive = Path("test_output/temporary_rules_archive.jsonl")
    assert archive.is_file()
    assert "人物动机不清" in archive.read_text(encoding="utf-8")


@pytest.mark.allow_quiet_fallback(reason="显式验证存储损坏时的降级留痕行为")
def test_corrupt_store_falls_back_with_trace(tmp_path):
    proj = _project(tmp_path)
    path = Path(trm.store_path(proj))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{bad json", encoding="utf-8")
    assert trm.load_store(proj) == {"version": 1, "genres": {}}


@pytest.mark.allow_quiet_fallback(reason="显式验证部分结构损坏时的隔离、计数归一与留痕")
def test_malformed_genre_bucket_and_rule_are_isolated(tmp_path):
    proj = _project(tmp_path)
    path = Path(trm.store_path(proj))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, "genres": {
        "都市悬疑": [],
        "玄幻修仙": {"rules": ["bad", None, {
            "id": "ok", "text": "避免：设定倾倒", "status": "active",
            "violations": "bad", "created_chapter": None,
        }]},
    }}), encoding="utf-8")

    data = trm.load_store(proj)
    rules = trm._active_rules(data, "玄幻修仙")
    assert len(rules) == 1
    assert "设定倾倒" in trm.build_injection_block(proj, "玄幻修仙")

    stats = trm.record_outcomes(data, "玄幻修仙", ["其他问题"])
    assert stats == {"violations": 0, "clean": 1}
    assert rules[0]["violations"] == 0
    assert rules[0]["streak_clean"] == 1
    assert trm.apply_lifecycle(data, "玄幻修仙") == []


def test_outcomes_and_lifecycle_accept_empty_store_shape():
    data = {}

    assert trm.record_outcomes(data, "都市悬疑", ["问题"]) == {"violations": 0, "clean": 0}
    assert trm.apply_lifecycle(data, "都市悬疑") == []
    assert data == {"genres": {}}


def test_generation_side_wiring_present():
    from core.chapter_application_service import ChapterApplicationService
    from core.chapter_generator import ChapterGenerator

    prompt_module = inspect.getmodule(ChapterGenerator._build_chapter_prompt)
    assert prompt_module.__name__ == "core.chapter_prompt_assembly_mixin"
    prompt_src = inspect.getsource(prompt_module)
    assert "temporary_rule_manager" in prompt_src
    assert "build_injection_block" in prompt_src

    record_src = inspect.getsource(ChapterApplicationService.record_temporary_rule)
    assert "temporary_rule_manager" in record_src
    assert "record_and_apply" in record_src

    helpers_src = (_ROOT / "core" / "ai_controller_helpers.py").read_text(encoding="utf-8")
    assert "_gcb_record_temp_rule" in helpers_src
    assert "record_temporary_rule" in helpers_src
