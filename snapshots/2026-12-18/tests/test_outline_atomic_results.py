"""章纲场景拆成可独立兑现的结果；已完成节拍必须带入下轮保留清单。"""
from __future__ import annotations

from core.outline_atomic_results import adjudicate_atomic_results


def outline():
    return {"chapters": [{"chapter_num": 3, "key_scenes": [
        "林默与周启明当面对质，周启明承认误登并补页，林默核对记录确认从未失踪，旧案定性被推翻。",
        "林默填写更正单，在卷宗销毁前正式入档，放弃追究周启明，只要求完整归档。",
    ]}]}


def test_core_result_does_not_require_every_subaction():
    content = (
        "两人当面对质，周启明承认误登补页。林默出示学籍证明，旧案失踪结论被撤销。"
        "他填写更正单并注销错误记录。"
    )
    parsed = {"results": [
        {"outline_basis": "林默与周启明当面对质", "status": "completed",
         "result": "当面对质并承认", "quotes": ["两人当面对质，周启明承认误登补页。"]},
        {"outline_basis": "旧案定性被推翻", "status": "completed",
         "result": "旧案结论推翻", "quotes": ["旧案失踪结论被撤销。"]},
        {"outline_basis": "在卷宗销毁前正式入档", "status": "missing",
         "result": "正式入档", "evidence": "尚未归档"},
        {"outline_basis": "林默核对自己十年前的在学与居住记录", "status": "completed",
         "result": "核查记录", "quotes": ["林默出示学籍证明"]},
        {"outline_basis": "填写记录更正单", "status": "completed",
         "result": "更正注销", "quotes": ["他填写更正单并注销错误记录。"]},
    ]}
    result = adjudicate_atomic_results(parsed, content, 3, outline())

    assert len(result["missing_results"]) == 1
    assert "正式入档" in result["missing_results"][0]["result"]
    assert len(result["completed_results"]) >= 2
    assert result["obligations_assessed"] == result["obligations_total"]


def test_completed_results_have_quotes_for_preservation():
    content = "周启明当面承认补页。旧案失踪结论被撤销。"
    parsed = {"results": [
        {"outline_basis": "当面对质", "status": "completed",
         "quotes": ["周启明当面承认补页。"]},
        {"outline_basis": "旧案定性被推翻", "status": "completed",
         "quotes": ["旧案失踪结论被撤销。"]},
        {"outline_basis": "正式入档", "status": "uncertain", "evidence": "无法确认"},
    ]}
    result = adjudicate_atomic_results(parsed, content, 3, outline())

    assert all(item["quotes"] for item in result["completed_results"])
    assert result["unverified_results"]


def test_chapter_without_supported_atomic_results_does_not_register_failed_check():
    from core.outline_atomic_results import atomic_task_if_applicable

    outline_data = {"chapters": [{
        "chapter_num": 3,
        "summary": "调查员质疑试剂来源，主角要求核对编号。",
        "key_scenes": ["闪回中的受害者表情", "门缝下的手电筒光柱"],
    }]}
    assert atomic_task_if_applicable(object(), "正文", 3, outline_data) is None


def test_unreviewed_atomic_result_is_not_silent_pass():
    result = adjudicate_atomic_results({"results": []}, "正文", 3, outline())
    assert result["unverified_results"]
    assert result["claims_unverified"] is True
