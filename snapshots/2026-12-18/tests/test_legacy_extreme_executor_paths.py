"""Relative executor paths must stay inside the configured project root."""

from __future__ import annotations

from core.extreme_evolution_executor import ExtremeEvolutionExecutor


def test_relative_parent_escape_is_rejected_before_write(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    executor = ExtremeEvolutionExecutor(root)

    result = executor.execute_batch({
        "operations": [{
            "action": "write",
            "file": "../outside.txt",
            "content": "must-not-escape",
        }],
    })

    assert result.overall_success is False
    assert "escapes project root" in result.errors[0]
    assert not outside.exists()


def test_nested_relative_path_inside_root_still_writes(tmp_path):
    root = tmp_path / "project"
    executor = ExtremeEvolutionExecutor(root)

    result = executor.execute_batch({
        "operations": [{"action": "write", "file": "data/new.txt", "content": "ok"}],
    })

    assert result.overall_success is True
    assert (root / "data" / "new.txt").read_text(encoding="utf-8") == "ok"


def test_absolute_explicit_target_remains_supported(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    target = tmp_path / "explicit.txt"
    executor = ExtremeEvolutionExecutor(root)

    result = executor.execute_batch({
        "operations": [{"action": "write", "file": str(target), "content": "allowed"}],
    })

    assert result.overall_success is True
    assert target.read_text(encoding="utf-8") == "allowed"
