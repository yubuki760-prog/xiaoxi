"""Legacy self-check must scan runtime code and never report unverified repairs."""

from __future__ import annotations

from pathlib import Path

import core.self_check_and_autofix as self_check


def _source(path: Path, text: str = "VALUE = 1\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_module_collection_only_covers_runtime_core_and_plugins(tmp_path):
    _source(tmp_path / "core" / "safe.py")
    _source(tmp_path / "core" / "tests" / "test_probe.py")
    _source(tmp_path / "plugins" / "safe_plugin.py")
    _source(tmp_path / "backup_files" / "old" / "dangerous.py")
    _source(tmp_path / "superseded_backups" / "old.py")
    _source(tmp_path / "legacy_th71_work" / "archive.py")
    _source(tmp_path / ".runtime" / "site_packages" / "third_party.py")
    _source(tmp_path / "test_output" / "probe.py")

    modules = self_check._collect_importable_modules(tmp_path)

    assert set(modules) == {"core.safe", "plugins.safe_plugin"}


def test_fixer_converts_only_the_exact_broken_top_level_import(tmp_path):
    target = _source(
        tmp_path / "core" / "consumer.py",
        "import core.null_objects as objects\n",
    )
    _source(tmp_path / "core" / "null_objects.py")

    fixed, backup = self_check._fix_core_imports(
        target,
        "ModuleNotFoundError: No module named 'core.null_objects'",
        core_dir=tmp_path / "core",
    )

    assert fixed is True
    assert backup
    assert target.read_text(encoding="utf-8") == (
        "from . import null_objects as objects\n"
    )


def test_fixer_only_rewrites_import_named_by_the_import_error(tmp_path):
    target = _source(
        tmp_path / "core" / "consumer.py",
        "import core.null_objects\n",
    )
    original = target.read_text(encoding="utf-8")
    _source(tmp_path / "core" / "other_missing.py")

    fixed, _ = self_check._fix_core_imports(
        target,
        "ModuleNotFoundError: No module named 'core.other_missing'",
        core_dir=tmp_path / "core",
    )

    assert fixed is False
    assert target.read_text(encoding="utf-8") == original
    assert not list((tmp_path / "core").glob("backup_selfcheck/*"))


def test_fixer_rejects_dotted_imports_and_absent_relative_targets(tmp_path):
    dotted = _source(
        tmp_path / "core" / "dotted_consumer.py",
        "import core.null_objects.extra\n",
    )
    absent = _source(
        tmp_path / "core" / "absent_consumer.py",
        "import core.not_a_real_module\n",
    )

    dotted_fixed, _ = self_check._fix_core_imports(
        dotted,
        "ModuleNotFoundError: No module named 'core.null_objects.extra'",
        core_dir=tmp_path / "core",
    )
    absent_fixed, _ = self_check._fix_core_imports(
        absent,
        "ModuleNotFoundError: No module named 'core.not_a_real_module'",
        core_dir=tmp_path / "core",
    )

    assert dotted_fixed is False
    assert absent_fixed is False
    assert dotted.read_text(encoding="utf-8") == "import core.null_objects.extra\n"
    assert absent.read_text(encoding="utf-8") == "import core.not_a_real_module\n"


def _prepare_main(monkeypatch, tmp_path: Path) -> None:
    _source(tmp_path / "core" / "broken.py")
    monkeypatch.setattr(
        self_check,
        "__file__",
        str(tmp_path / "core" / "self_check_and_autofix.py"),
    )
    monkeypatch.setattr(
        self_check,
        "_ensure_directories_and_prompts",
        lambda _log: None,
    )
    monkeypatch.setattr(self_check, "_detect_syntax_errors", lambda _root: {})
    monkeypatch.setattr(
        self_check,
        "_collect_importable_modules",
        lambda _root: ["core.broken"],
    )


def test_main_returns_false_if_repair_does_not_clear_import_error(
    monkeypatch, tmp_path
):
    _prepare_main(monkeypatch, tmp_path)
    monkeypatch.setattr(
        self_check,
        "_detect_import_errors",
        lambda _modules: {"core.broken": "ModuleNotFoundError: still broken"},
    )
    monkeypatch.setattr(
        self_check,
        "_fix_core_imports",
        lambda _path, _error: (True, "backup"),
    )
    restored = []
    monkeypatch.setattr(
        self_check,
        "_restore_backup",
        lambda path, backup: restored.append((path, backup)) or True,
    )

    assert self_check.self_check_and_autofix(lambda _message: None) is False
    assert len(restored) == 1


def test_main_returns_true_only_when_recheck_is_clean(monkeypatch, tmp_path):
    _prepare_main(monkeypatch, tmp_path)
    calls = 0

    def detect(_modules):
        nonlocal calls
        calls += 1
        if calls == 1:
            return {"core.broken": "ModuleNotFoundError: core.broken"}
        return {}

    monkeypatch.setattr(self_check, "_detect_import_errors", detect)
    monkeypatch.setattr(
        self_check,
        "_fix_core_imports",
        lambda _path, _error: (True, "backup"),
    )

    assert self_check.self_check_and_autofix(lambda _message: None) is True
    assert calls >= 2
