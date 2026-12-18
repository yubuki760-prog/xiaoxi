"""Recovered quality-report hash and legacy context-gap trust contracts."""

import json
import sys
from pathlib import Path

import pytest

from tools import recover_quality_report_evidence as recovery


def _project_with_quality(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    chapter_dir = project / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    (chapter_dir / "chapter_001.json").write_text(json.dumps({
        "title": "第一章", "content_hash": "",
        "quality_scores": {"score": 80, "issues": ["对话重复"], "suggestions": ["删减重复"]},
    }, ensure_ascii=False), encoding="utf-8")
    (chapter_dir / "正文.md").write_text("正文内容", encoding="utf-8")
    return project


def test_recovery_preserves_existing_annotations_and_unique_backups(tmp_path, monkeypatch):
    project = _project_with_quality(tmp_path)
    note = Path(project) / "02_章节" / "第001章" / "批注笔记.md"
    sentinel = "# 我的手写批注\n\n唯一哨兵-XYZ\n"
    note.write_text(sentinel, encoding="utf-8")
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)

    first = recovery.recover_chapter(project, 1, write=True)
    first_backups = list((cwd / "backup_files" / "latest_backup").glob(
        "quality_report_recovery_*/第001章/批注笔记.md",
    ))
    second = recovery.recover_chapter(project, 1, write=True)
    all_backups = list((cwd / "backup_files" / "latest_backup").glob(
        "quality_report_recovery_*/第001章/批注笔记.md",
    ))

    assert first["status"] == second["status"] == "recovered"
    assert note.read_text(encoding="utf-8") == sentinel
    assert len(first_backups) == 1
    assert len(all_backups) == 2
    assert len({path.parent.parent.name for path in all_backups}) == 2
    assert sum(path.read_text(encoding="utf-8") == sentinel for path in all_backups) >= 1


def test_recovery_creates_missing_annotation_without_overwriting(tmp_path, monkeypatch):
    project = _project_with_quality(tmp_path)
    monkeypatch.chdir(tmp_path)
    note = Path(project) / "02_章节" / "第001章" / "批注笔记.md"
    assert not note.exists()

    recovery.recover_chapter(project, 1, write=True)

    assert note.is_file()
    assert "批注" in note.read_text(encoding="utf-8")


def test_cli_rejects_missing_project_and_bad_chapters(tmp_path, monkeypatch, capsys):
    project = _project_with_quality(tmp_path)
    for argv, expected in [
        (["recover", "--project", str(tmp_path / "absent")], "工程目录不存在"),
        (["recover", "--project", str(project), "--chapters", "abc"], "正整数"),
        (["recover", "--project", str(project), "--chapters", "0"], "正整数"),
    ]:
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit) as exc:
            recovery.main()
        assert exc.value.code == 2
        assert expected in capsys.readouterr().err
    assert "Traceback" not in capsys.readouterr().err


def test_cli_missing_selected_record_keeps_partial_success(tmp_path, monkeypatch):
    project = _project_with_quality(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [
        "recover", "--project", str(project), "--chapters", "1,999", "--write",
    ])
    assert recovery.main() == 1
    report = tmp_path / "test_output/reports/quality_report_recovery_20261208.json"
    summary = json.loads(report.read_text(encoding="utf-8"))
    assert summary["recovered"] == 1
    assert summary["missing"] == 1
    assert [item["status"] for item in summary["results"]] == [
        "recovered", "chapter_record_missing",
    ]


def test_recovery_hash_state_distinguishes_missing_legacy_hash_from_stale():
    from tools.recover_quality_report_evidence import _chapter_hash_state

    content = "当前正文"
    actual = __import__("hashlib").sha256(content.encode("utf-8")).hexdigest()
    assert _chapter_hash_state({"content_hash": actual}, content) == (actual, actual, True)
    recorded, current, matched = _chapter_hash_state({}, content)
    assert (recorded, current, matched) == ("", actual, False)


def test_recovery_payload_marks_missing_hash_unverifiable_not_stale(tmp_path):
    from tools.recover_quality_report_evidence import _recovery_payload

    payload = _recovery_payload(
        tmp_path / "chapter_001.json", 1, {"issues": []}, [], "", "b" * 64,
    )
    assert payload["report_status"] == "unverifiable_missing_hash"
    assert payload["hash_status"] == "missing_recorded_hash"
    assert payload["source_hash"] == ""


def test_legacy_context_gaps_are_separated_from_text_issues():
    from tools.recover_quality_report_evidence import classify_legacy_context_issues

    raw = [
        "角色列表为空，无法验证角色一致性",
        "世界观设定为空，无法验证世界观一致性",
        "伏笔列表为空，无法验证伏笔回收",
        "成长轨迹数据缺失或未启用",
        "设定覆盖率偏低 (0%)",
        "主角给自己打电话，属明显笔误",
    ]
    result = classify_legacy_context_issues(raw)

    assert len(result["issues"]) == 1
    assert "给自己打电话" in result["issues"][0]
    assert len(result["context_missing"]) == 5
    assert result["context_missing_count"] == 5
    assert result["raw_issues"] == raw
    assert result["classification"] == "legacy_context_missing_separated_not_rescored"


def test_recovery_payload_contains_context_gap_classification(tmp_path):
    from tools.recover_quality_report_evidence import _recovery_payload

    quality = {"score": 75, "issues": ["角色列表为空，无法验证角色一致性", "对话重复"]}
    payload = _recovery_payload(tmp_path / "c.json", 6, quality, [], "", "")

    assert payload["scores"]["issues"] == ["对话重复"]
    assert payload["scores"]["raw_issues"][0].startswith("角色列表为空")
    assert payload["context_missing_count"] == 1
    assert any("角色列表为空" in item for item in payload["sections"]["unevaluated"])


def test_recovery_payload_keeps_changed_body_stale(tmp_path):
    from tools.recover_quality_report_evidence import _recovery_payload

    payload = _recovery_payload(
        tmp_path / "chapter_001.json", 1, {"issues": []}, [], "a" * 64, "b" * 64,
    )
    assert payload["report_status"] == "stale"
    assert payload["hash_status"] == "changed"
