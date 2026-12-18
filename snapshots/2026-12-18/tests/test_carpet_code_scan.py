"""carpet 扫描必须覆盖显式项目根，且零源码文件不得假绿。"""

import json

from tools import carpet_code_scan as carpet


def test_zero_code_files_is_failure(tmp_path, capsys):
    (tmp_path / "README.md").write_text("没有 Python 源码", encoding="utf-8")

    result = carpet.main(["--root", str(tmp_path)])

    assert result == 2
    assert "CODE_FILES=0" in capsys.readouterr().out


def test_root_argument_controls_scan_and_reports(tmp_path):
    (tmp_path / "sample.py").write_text("def value():\n    return 1\n", encoding="utf-8")

    result = carpet.main(["--root", str(tmp_path)])

    assert result == 0
    report_dir = tmp_path / "code_fix_report"
    payload = json.loads((report_dir / "carpet_code_scan_report.json").read_text(encoding="utf-8"))
    assert payload["code_files_scanned"] == 1
    assert (report_dir / "carpet_code_scan_report.md").is_file()


def test_generated_audit_outputs_are_not_scanned_as_product_source(tmp_path):
    (tmp_path / "sample.py").write_text("VALUE = 1\n", encoding="utf-8")
    generated = tmp_path / "test_output" / "broken_draft.py"
    generated.parent.mkdir()
    generated.write_text("  unexpected indent", encoding="utf-8")

    result = carpet.main(["--root", str(tmp_path)])

    assert result == 0
    payload = json.loads(
        (tmp_path / "code_fix_report" / "carpet_code_scan_report.json").read_text(encoding="utf-8")
    )
    assert payload["code_files_scanned"] == 1
    assert payload["counts"].get("ERROR", 0) == 0


def test_regression_gate_wires_project_scanner_with_explicit_root(monkeypatch):
    from tools import run_regression_gate as gate

    monkeypatch.setattr(gate, "_manifest_group", lambda *_args: [])
    checks = gate.build_checks()
    check = next(item for item in checks if item.name == "carpet 代码扫描")

    assert gate.CARPET_SCANNER == gate.PROJECT_ROOT / "tools" / "carpet_code_scan.py"
    assert check.command[1] == str(gate.CARPET_SCANNER)
    assert check.command[2:] == ["--root", str(gate.PROJECT_ROOT)]
