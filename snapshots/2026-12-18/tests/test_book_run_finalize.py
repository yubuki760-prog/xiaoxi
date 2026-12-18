"""BookRun 自动收尾：30/47 章审计、字数只报告、工作包失败可见。"""

from __future__ import annotations

import hashlib
import random
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.book_run import BookRunRunner, BookRunStore
from core.book_run_adapter import ActiveChainBookAdapter


@pytest.fixture(autouse=True)
def _offline_accepted_summary(monkeypatch):
    """批量收尾测试不调用真实摘要 LLM；摘要质量由专门测试覆盖。"""
    def fake_summary(_content, *, chapter=0, **_kwargs):
        return {
            "summary": f"第{chapter}章中人物核对线索并推进当前调查，在章末留下需要下一章承接的新发现与未完成动作。",
            "status": "actual_chapter_summary",
        }

    monkeypatch.setattr("core.chapter_accepted_summary.generate_accepted_summary", fake_summary)


class Inspector:
    def inspect_chapter(self, **kwargs):
        return {"score": 80, "passed": True, "l0_violations": []}


class Generator:
    def generate_chapter(self, **kwargs):
        number = kwargs["chapter_num"]
        path = Path(kwargs["task_plan"]["project_dir"]) / "02_章节" / f"第{number:03d}章" / "正文.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        subjects = ("林夏", "周远", "陈默", "苏晴", "顾川", "沈青")
        events = (
            "在旧档案馆翻出一页被涂改的名单", "从监控录像里认出陌生的访客",
            "沿着排水沟找到生锈的钥匙", "在医院走廊听见断续的呼救",
            "把藏在书页里的密码抄进笔记本", "核对船票后发现时间被人改动",
        )
        actions = (
            "决定连夜查明真相", "握紧门把手推开房门", "取出地图标记新的路线",
            "答应与知情者见面", "发现档案缺少关键一页", "意识到有人提前来过",
        )
        rng = random.Random(1000 + number)
        body = "".join(
            f"{rng.choice(subjects)}{rng.choice(events)}，随后{rng.choice(actions)}。"
            for _ in range(8)
        )
        path.write_text(f"第{number}章\n\n{body}", encoding="utf-8")
        return {"success": True, "filepath": str(path)}


def _harness(tmp_path: Path, chapters: int, expected_words: int = 0):
    controller = SimpleNamespace(
        chapter_generator=Generator(), quality_inspector=Inspector(),
        progress_tracker=SimpleNamespace(update_progress=lambda **kwargs: None),
        outline_manager=None, coherence_audit_scheduler=None,
        _log=lambda *args, **kwargs: None,
        _gcb_build_outline_context=lambda *args: {"chapters": []},
        _read_chapter_content_from_disk=lambda result, plan, number: Path(result["filepath"]).read_text(encoding="utf-8"),
    )
    plan = {
        "task_id": "task-final", "project_dir": str(tmp_path), "total_chapters": chapters,
        "total_word_count": expected_words, "genre": "", "quality_rules": {},
    }
    store = BookRunStore(tmp_path)
    run = store.create(
        run_id="run-final", task_id="task-final", start_chapter=1,
        end_chapter=chapters, total_chapters=chapters, plan_revision=1,
    )
    adapter = ActiveChainBookAdapter(controller, plan, project_dir=tmp_path)
    return controller, store, run, adapter


@pytest.mark.parametrize("chapters", [30, 47])
def test_full_book_finalize_runs_audit_once_and_never_rewrites_for_word_deviation(tmp_path, chapters):
    controller, store, run, adapter = _harness(tmp_path, chapters, expected_words=1)
    audit_calls = []
    original_audit = adapter._run_final_audit

    def counting_audit(run_data, report, errors):
        audit_calls.append(run_data["run_id"])
        return original_audit(run_data, report, errors)

    adapter._run_final_audit = counting_audit
    before = {}
    result = BookRunRunner(store, adapter, lease_seconds=0).run(run["run_id"])
    assert result["status"] == "completed"
    assert audit_calls == ["run-final"]
    for number in range(1, chapters + 1):
        path = tmp_path / "02_章节" / f"第{number:03d}章" / "正文.md"
        before[number] = hashlib.sha256(path.read_bytes()).hexdigest()
    report = store.get("run-final")["finalization"]["result"]
    assert report["audit"]["status"] == "needs_review"  # 候选优先；覆盖不完整仍保留在 checks
    audit_checks = report["audit"]["checks"]
    assert any(item.get("coverage_complete") is False for item in audit_checks.values())
    assert audit_checks["characters"]["verified"] is False
    assert set(audit_checks) >= {"timeline", "characters", "foreshadow", "repetition", "chapter_endings"}
    assert all(report["audit"]["checks"][name]["status"] != "skipped" for name in ("timeline", "characters", "foreshadow", "repetition", "chapter_endings"))
    final_report_path = tmp_path / "06_导出" / "BookRun_run-final_最终报告.json"
    import json
    final_report = json.loads(final_report_path.read_text(encoding="utf-8"))
    assert final_report["word_reconciliation"]["action"] == "report_only_no_trim_or_padding"
    assert final_report["word_reconciliation"]["deviation_ratio"] > 0.35
    for number, digest in before.items():
        path = tmp_path / "02_章节" / f"第{number:03d}章" / "正文.md"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest


def test_export_report_copy_matches_run_json_after_done(tmp_path):
    """GI-20261212-191025-c20565：收尾 done 后导出副本不得残留 running 中间态。

    收尾期间 adapter.finalize 写出的副本快照停留在 finalization=running，
    若 done 后不重写，06_导出 最终报告会与 run JSON 终态不一致。
    """
    import json

    controller, store, run, adapter = _harness(tmp_path, chapters=2, expected_words=1120)
    BookRunRunner(store, adapter, lease_seconds=0).run(run["run_id"])

    state = store.get("run-final")
    assert state["finalization"]["status"] == "done"

    export_copy = json.loads(
        (tmp_path / "06_导出" / "BookRun_run-final_最终报告.json").read_text(encoding="utf-8")
    )
    # 导出副本必须与 run JSON 同一收尾终态
    assert export_copy["finalization"]["status"] == "done"
    assert export_copy["finalization"]["replay_required"] is False
    assert export_copy["finalization"] == state["finalization"]
    markdown = (tmp_path / "06_导出" / "BookRun_run-final_最终报告.md").read_text(encoding="utf-8")
    assert "收尾状态：`done`" in markdown
    assert "收尾状态：`running`" not in markdown


def test_export_report_copy_matches_run_json_after_failed(tmp_path, monkeypatch):
    """GI-20261212-191025-c20565：收尾 failed 同样必须落终态副本，不得遗留 running。"""
    import json

    controller, store, run, adapter = _harness(tmp_path, chapters=2, expected_words=1120)

    def boom(run_data, report):
        raise RuntimeError("对账失败注入")

    monkeypatch.setattr(adapter, "_reconcile_words", boom)
    BookRunRunner(store, adapter, lease_seconds=0).run(run["run_id"])

    state = store.get("run-final")
    assert state["finalization"]["status"] == "failed"

    export_copy = json.loads(
        (tmp_path / "06_导出" / "BookRun_run-final_最终报告.json").read_text(encoding="utf-8")
    )
    assert export_copy["finalization"] == state["finalization"]
    assert export_copy["finalization"]["status"] == "failed"
    assert any("对账失败注入" in item for item in export_copy.get("errors", []))
    markdown = (tmp_path / "06_导出" / "BookRun_run-final_最终报告.md").read_text(encoding="utf-8")
    assert "收尾状态：`failed`" in markdown
