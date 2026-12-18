"""维护工具 CLI 帮助、参数错误与无副作用契约。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_tool(name: str):
    path = PROJECT_ROOT / "tools" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"{name}_maintenance_cli_test", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_manual_tools_help_returns_zero(capsys):
    for name in ("card_diff", "change_ledger", "fault_lookup",
                 "make_breakpoint", "new_test_scaffold"):
        module = _load_tool(name)
        assert module.main(["--help"]) == 0, name
        assert "用法:" in capsys.readouterr().out, name


def test_tests_for_changes_help_and_bad_depth_skip_graph(monkeypatch, capsys):
    module = _load_tool("tests_for_changes")

    def forbidden_graph():
        raise AssertionError("帮助和非法 depth 不得加载依赖图")

    monkeypatch.setattr(module, "_ensure_graph", forbidden_graph)
    assert module.main(["--help"]) == 0
    assert "用法:" in capsys.readouterr().out
    for argv in (["--depth"], ["--depth", "x", "core/config.py"],
                 ["--depth", "-1", "core/config.py"]):
        assert module.main(argv) == 2
        assert "--depth" in capsys.readouterr().out


def test_fault_draft_help_noargs_and_pending_ids(monkeypatch, tmp_path, capsys):
    module = _load_tool("fault_draft")
    real_draft = module._cmd_draft

    def forbidden_draft(argv):
        raise AssertionError("help/no-args 不得生成草稿")

    monkeypatch.setattr(module, "_cmd_draft", forbidden_draft)
    assert module.main(["--help", "--commit", "x.json"]) == 0
    assert module.main([]) == 2
    assert "用法:" in capsys.readouterr().out

    signatures = tmp_path / "fault_signatures.json"
    signatures.write_text(json.dumps({"entries": []}), encoding="utf-8")
    drafts = tmp_path / "drafts"
    drafts.mkdir()
    monkeypatch.setattr(module, "SIG_PATH", signatures)
    monkeypatch.setattr(module, "DRAFT_DIR", drafts)
    monkeypatch.setattr(module, "_cmd_draft", real_draft)
    assert module._cmd_draft(["first"]) == 0
    first = next(drafts.glob("fault_signature_draft_*.json"))
    original = first.read_text(encoding="utf-8")
    assert module._cmd_draft(["second"]) == 0
    assert first.read_text(encoding="utf-8") == original
    assert len(list(drafts.glob("fault_signature_draft_*.json"))) == 2


def test_readonly_audits_help_skip_analysis(monkeypatch, capsys):
    config = _load_tool("config_audit")
    dup = _load_tool("dup_symbols")

    def forbidden_config():
        raise AssertionError("config_audit help 不得读取配置")

    def forbidden_scan(*args, **kwargs):
        raise AssertionError("dup_symbols help 不得扫描源码")

    monkeypatch.setattr(config, "_config_literals", forbidden_config)
    monkeypatch.setattr(dup, "_iter_files", forbidden_scan)
    assert config.main(["--help"]) == 0
    assert "用法:" in capsys.readouterr().out
    assert dup.main(["--help"]) == 0
    assert "用法:" in capsys.readouterr().out


def test_literal_default_value_drift_fails_without_comparing_env(capsys):
    config = _load_tool("config_audit")
    managed = {"CTX": "literal", "ENABLED": "literal", "FROM_ENV": "env"}
    literals = {"CTX": 24576, "ENABLED": True, "FROM_ENV": "ignored"}
    defaults = {
        "CTX": {"kind": "literal", "value": 8192},
        "ENABLED": {"kind": "literal", "value": True},
        "FROM_ENV": {"kind": "env", "value": "old"},
    }

    code = config._print_audit_result(
        managed, set(managed), {}, set(), False,
        literal_values=literals, default_entries=defaults,
    )

    output = capsys.readouterr().out
    assert code == 1
    assert "值不一致" in output and "CTX" in output
    assert "ENABLED" not in output.split("值不一致")[1]
    assert "FROM_ENV" not in output.split("值不一致")[1]


def test_literal_model_path_is_not_managed():
    config = _load_tool("config_audit")
    node = __import__("ast").parse('LOCAL_GGUF_MODEL_PATH = "E:/models/blob"').body[0].value

    assert config._classify_constant("LOCAL_GGUF_MODEL_PATH", node)[0] == "unmanaged"
