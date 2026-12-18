"""AC 证据追踪器：只读扫描、路径核验、显式映射与 CLI 退出码。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "ac_trace.py"


@pytest.fixture()
def ac_trace():
    if not TOOL.is_file():
        pytest.fail("tools/ac_trace.py 尚未实现（预期 RED）")
    spec = importlib.util.spec_from_file_location("tools_ac_trace", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write(root: Path, relative: str, text: str = "") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _project(tmp_path: Path, spec_text: str, tasks_text: str = "") -> Path:
    root = tmp_path / "project"
    task_dir = root / ".trae" / "specs" / "demo"
    task_dir.mkdir(parents=True)
    (task_dir / "spec.md").write_text(spec_text, encoding="utf-8")
    if tasks_text:
        (task_dir / "tasks.md").write_text(tasks_text, encoding="utf-8")
    return root


def _run_json(ac_trace, root: Path, *extra: str, capsys):
    code = ac_trace.main(["--root", str(root), "--json", *extra])
    output = capsys.readouterr().out
    return code, json.loads(output)


def test_complete_ac_paths_summary_status_and_task_totals(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        """# 演示

## 验收标准

### AC-01：完整链路
实现 `core/demo.py`，测试 `tests/test_demo.py`。
- Evidence: `test_output/ac01.log`、`ac01_summary.json`
- Command: `python -m pytest tests/test_demo.py -q`

## 11. 后续章节
这里提到 core/outside.py，但不属于 AC-01。
""",
        """## Task 1
- **Status**: completed
- **AC**: AC-01
- 说明：文档里的 PASS 不等于本次验证。
""",
    )
    _write(root, "core/demo.py", "VALUE = 1\n")
    _write(root, "tests/test_demo.py", "def test_demo():\n    assert VALUE\n")
    _write(root, "test_output/ac01.log", "historical output\n")
    _write(root, "ac01_summary.json", "{}\n")
    _write(root, "core/outside.py", "OUTSIDE = True\n")

    report = ac_trace.scan_root(root)
    task = report["tasks"][0]
    item = task["acs"][0]

    assert item["task"] == "demo"
    assert item["ac_id"] == "AC-01"
    assert item["summary"] == "完整链路"
    assert item["implementation"] == ["core/demo.py"]
    assert item["tests"] == ["tests/test_demo.py"]
    assert item["evidence"] == ["test_output/ac01.log", "ac01_summary.json"]
    assert item["commands"] == ["python -m pytest tests/test_demo.py -q"]
    assert item["status"] == "completed"
    assert item["missing"] == []
    assert item["missing_paths"] == {
        "implementation": [], "tests": [], "evidence": [],
    }
    assert item["stale_evidence"] == []
    assert item["trace_complete"] is True
    assert item["current_verification"] == "not_run"
    assert all(check["exists"] for check in item["path_checks"])
    assert task["ac_count"] == 1 and task["complete"] == 1
    assert task["incomplete"] == 0
    assert report["totals"] == {
        "tasks": 1, "acs": 1, "complete": 1, "incomplete": 0,
    }


def test_bulleted_ac_includes_subheading_but_stops_at_parent_heading(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        """## 验收标准
- **AC-1：第一项**
实现 `core/inside.py`。

### 补充说明
子标题中的 `core/inside_sub.py` 仍属于 AC-1。

## 11. 后续章节
这里提到 `core/outside.py`，不属于 AC-1。
""",
    )
    for relative in ("core/inside.py", "core/inside_sub.py", "core/outside.py"):
        _write(root, relative)

    item = ac_trace.scan_root(root)["tasks"][0]["acs"][0]
    assert item["implementation"] == ["core/inside.py", "core/inside_sub.py"]


def test_global_test_mentions_match_numeric_ac_without_prefix_collision(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        """## AC-1：第一项
无显式测试路径。

## AC-10：第十项
无显式测试路径。
""",
    )
    _write(root, "tests/test_ac_one.py", "# AC-1\ndef test_one():\n    pass\n")
    _write(root, "tests/test_ac_ten.py", "# AC-10\ndef test_ten():\n    pass\n")

    report = ac_trace.scan_root(root)
    one, ten = report["tasks"][0]["acs"]

    assert one["tests"] == ["tests/test_ac_one.py"]
    assert ten["tests"] == ["tests/test_ac_ten.py"]
    assert "tests/test_ac_ten.py" not in one["tests"]
    assert "tests/test_ac_one.py" not in ten["tests"]


def test_tasks_under_document_title_keep_status_scoped_to_each_ac(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        "### AC-1：第一项\n### AC-2：第二项\n",
        """# 任务清单

## Task A
- **Status**: in_progress
- **AC**: AC-1

## Task B
- **Status**: completed
- **AC**: AC-2
""",
    )

    items = ac_trace.scan_root(root)["tasks"][0]["acs"]
    assert [item["status"] for item in items] == ["in_progress", "completed"]


def test_task_paths_stay_on_the_line_that_explicitly_mentions_ac(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        "### AC-1：第一项\n### AC-2：第二项\n",
        """## Task A
- **Status**: in_progress
- **AC**: AC-1、AC-2
- AC-1 实现 `core/one.py`，测试 `tests/test_one.py`，证据 `test_output/one.log`。
- AC-2 实现 `core/two.py`，测试 `tests/test_two.py`，证据 `test_output/two.log`。
""",
    )
    for relative in (
        "core/one.py", "tests/test_one.py", "test_output/one.log",
        "core/two.py", "tests/test_two.py", "test_output/two.log",
    ):
        _write(root, relative, "x\n")

    one, two = ac_trace.scan_root(root)["tasks"][0]["acs"]
    assert one["implementation"] == ["core/one.py"]
    assert one["tests"] == ["tests/test_one.py"]
    assert one["evidence"] == ["test_output/one.log"]
    assert two["implementation"] == ["core/two.py"]
    assert two["tests"] == ["tests/test_two.py"]
    assert two["evidence"] == ["test_output/two.log"]


def test_missing_and_stale_paths_are_exposed_but_default_exit_is_zero(
    ac_trace, tmp_path, capsys,
):
    root = _project(
        tmp_path,
        """### AC-02：缺失证据
- Implementation: `core/absent.py`
- Tests: `tests/test_absent.py`
- Evidence: `test_output/gone.log`
""",
        """## Task 2
- **Status**: completed
- **AC**: AC-02
- PASS：只是旧文档声明。
""",
    )

    code, report = _run_json(ac_trace, root, capsys=capsys)
    item = report["tasks"][0]["acs"][0]

    assert code == 0
    assert item["status"] == "completed"
    assert item["missing"] == ["implementation", "tests", "evidence"]
    assert item["missing_paths"]["implementation"] == ["core/absent.py"]
    assert item["missing_paths"]["tests"] == ["tests/test_absent.py"]
    assert item["missing_paths"]["evidence"] == ["test_output/gone.log"]
    assert item["stale_evidence"] == ["test_output/gone.log"]
    assert item["evidence_state"] == "stale"
    assert item["trace_complete"] is False
    assert item["current_verification"] == "not_run"
    assert report["totals"]["incomplete"] == 1

    assert ac_trace.main(["--root", str(root), "--strict", "--json"]) == 1


def test_strict_task_filter_and_repeated_task_selection(ac_trace, tmp_path, capsys):
    root = tmp_path / "project"
    specs = root / ".trae" / "specs"
    for task in ("good", "bad", "empty"):
        (specs / task).mkdir(parents=True)

    (specs / "good" / "spec.md").write_text(
        """### AC-01：完整
core/good.py tests/test_good.py test_output/good.log
""", encoding="utf-8",
    )
    (specs / "bad" / "spec.md").write_text(
        "### AC-02：缺失\n没有任何路径。\n", encoding="utf-8",
    )
    (specs / "empty" / "spec.md").write_text("# 无验收编号\n", encoding="utf-8")
    (specs / "bare-empty").mkdir()
    for relative in ("core/good.py", "tests/test_good.py", "test_output/good.log"):
        _write(root, relative, "x\n")

    assert ac_trace.main([
        "--root", str(root), "--task", "good", "--strict", "--json",
    ]) == 0
    good_report = json.loads(capsys.readouterr().out)
    assert [task["task"] for task in good_report["tasks"]] == ["good"]

    assert ac_trace.main([
        "--root", str(root), "--task", "bad", "--strict", "--json",
    ]) == 1
    capsys.readouterr()

    code, report = _run_json(
        ac_trace, root, "--task", "good", "--task", "empty",
        "--task", "bare-empty", capsys=capsys,
    )
    assert code == 0
    assert [task["task"] for task in report["tasks"]] == ["bare-empty", "empty", "good"]
    assert all(
        task["ac_count"] == task["complete"] == task["incomplete"] == 0
        for task in report["tasks"][:2]
    )
    assert report["totals"]["tasks"] == 3
    assert report["totals"]["acs"] == 1


def test_task_level_ac_scope_assigns_later_paths_and_bom_is_supported(ac_trace, tmp_path):
    root = tmp_path / "project"
    task_dir = root / ".trae" / "specs" / "demo"
    task_dir.mkdir(parents=True, exist_ok=True)
    try:
        (task_dir / "spec.md").write_bytes(b"\xef\xbb\xbf### AC-01: x\n")
        (task_dir / "tasks.md").write_text(
            "## Task N1\n- AC: AC-01\n- Status: in_progress\n"
            "- 实现：core/demo.py\n- 测试：tests/test_demo.py\n",
            encoding="utf-8-sig",
        )
        _write(root, "core/demo.py", "x")
        _write(root, "tests/test_demo.py", "# AC-01\n")
        report = ac_trace.scan_root(root, ["demo"])
        item = report["tasks"][0]["acs"][0]
        assert item["implementation"] == ["core/demo.py"]
        assert item["tests"] == ["tests/test_demo.py"]
    finally:
        import shutil
        shutil.rmtree(root, ignore_errors=True)


def test_explicit_mapping_overrides_heuristic_categories(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        """### AC-03：显式映射
<!-- ac-trace: AC-03 implementation=core/explicit.py; tools/explicit.py tests=tests/test_explicit.py evidence=test_output/explicit.log -->
启发式误关联 core/heuristic.py、tests/test_heuristic.py 和 test_output/heuristic.log。
""",
        """## Task
- **Status**: completed
- AC-03 另提到 `core/task_heuristic.py` 与 `test_output/task_heuristic.log`。
""",
    )
    for relative in (
        "core/explicit.py", "tools/explicit.py", "tests/test_explicit.py",
        "test_output/explicit.log", "core/heuristic.py",
        "tests/test_heuristic.py", "test_output/heuristic.log",
        "core/task_heuristic.py", "test_output/task_heuristic.log",
    ):
        _write(root, relative, "x\n")
    _write(root, "tests/test_global_ac03.py", "# AC-03\n")

    item = ac_trace.scan_root(root)["tasks"][0]["acs"][0]

    assert item["implementation"] == ["core/explicit.py", "tools/explicit.py"]
    assert item["tests"] == ["tests/test_explicit.py"]
    assert item["evidence"] == ["test_output/explicit.log"]
    assert "core/heuristic.py" not in item["implementation"]
    assert "tests/test_heuristic.py" not in item["tests"]
    assert "test_output/heuristic.log" not in item["evidence"]
    assert "core/task_heuristic.py" not in item["implementation"]
    assert "test_output/task_heuristic.log" not in item["evidence"]
    assert "tests/test_global_ac03.py" not in item["tests"]
    assert item["missing"] == []


def test_partial_explicit_mapping_overrides_only_named_category(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        """### AC-04：部分映射
<!-- ac-trace: AC-04 tests=tests/test_explicit.py -->
实现位于 `core/heuristic.py`，证据位于 `test_output/heuristic.log`，
另有启发式测试 `tests/test_heuristic.py`。
""",
    )
    for relative in (
        "core/heuristic.py", "test_output/heuristic.log",
        "tests/test_explicit.py", "tests/test_heuristic.py",
    ):
        _write(root, relative, "x\n")

    item = ac_trace.scan_root(root)["tasks"][0]["acs"][0]
    assert item["implementation"] == ["core/heuristic.py"]
    assert item["tests"] == ["tests/test_explicit.py"]
    assert item["evidence"] == ["test_output/heuristic.log"]


def test_explicit_only_mapping_file_controls_mapped_and_unmapped_acs(ac_trace, tmp_path):
    root = _project(
        tmp_path,
        """### AC-13：真实端到端
正文误带 `core/heuristic.py`、`tests/test_heuristic.py`、`test_output/heuristic.log`。

### AC-14：内容质量
另一处 `core/other_heuristic.py` 与 `test_output/other.log`。
""",
        """- AC-13 任务描述提到 `core/task_heuristic.py`。
""",
    )
    mapping = {
        "schema_version": 1,
        "mapping_mode": "explicit_only",
        "acs": {
            "AC-13": {
                "implementation": ["core/explicit.py"],
                "tests": ["tests/test_explicit.py"],
                "evidence": ["test_output/explicit.log"],
            },
        },
    }
    _write(root, ".trae/specs/demo/ac_trace.json", json.dumps(mapping))
    for relative in (
        "core/explicit.py", "tests/test_explicit.py", "test_output/explicit.log",
        "core/heuristic.py", "tests/test_heuristic.py", "test_output/heuristic.log",
        "core/task_heuristic.py", "core/other_heuristic.py", "test_output/other.log",
        "tests/test_global_ac13.py", "tests/test_global_ac14.py",
    ):
        _write(root, relative, "# AC-13 AC-14\n" if relative.startswith("tests/") else "x\n")

    task = ac_trace.scan_root(root)["tasks"][0]
    mapped, unmapped = task["acs"]

    assert task["mapping_mode"] == "explicit_only"
    assert mapped["implementation"] == ["core/explicit.py"]
    assert mapped["tests"] == ["tests/test_explicit.py"]
    assert mapped["evidence"] == ["test_output/explicit.log"]
    assert mapped["mapping_source"] == "explicit_file"
    assert mapped["trace_complete"] is True
    assert mapped["current_verification"] == "not_run"
    assert unmapped["implementation"] == []
    assert unmapped["tests"] == []
    assert unmapped["evidence"] == []
    assert unmapped["mapping_source"] == "unmapped"
    assert unmapped["missing"] == ["implementation", "tests", "evidence"]
    assert unmapped["trace_complete"] is False


def test_invalid_explicit_mapping_fails_closed_instead_of_using_heuristics(ac_trace, tmp_path):
    root = _project(tmp_path, "### AC-03：映射损坏\n`core/heuristic.py`\n")
    _write(
        root, ".trae/specs/demo/ac_trace.json",
        json.dumps({"mapping_mode": "explicit_only", "acs": {"AC-03": {"tests": "tests/test_x.py"}}}),
    )
    _write(root, "core/heuristic.py", "x\n")

    with pytest.raises(ValueError, match="ac_trace.json"):
        ac_trace.scan_root(root)


def test_long_summary_is_truncated(ac_trace, tmp_path):
    title = "这是一个非常长的验收标题" * 12
    root = _project(tmp_path, f"### AC-04：{title}\n内容\n")

    item = ac_trace.scan_root(root)["tasks"][0]["acs"][0]
    assert len(item["summary"]) <= 123
    assert item["summary"].endswith("...")


def test_root_and_argument_errors_return_two(ac_trace, tmp_path):
    assert ac_trace.main(["--root", str(tmp_path / "missing")]) == 2
    assert ac_trace.main(["--not-an-option"]) == 2

    root = tmp_path / "without_specs"
    root.mkdir()
    assert ac_trace.main(["--root", str(root)]) == 2

    specs_root = root / ".trae" / "specs" / "known"
    specs_root.mkdir(parents=True)
    (specs_root / "spec.md").write_text("### AC-01：x\n", encoding="utf-8")
    assert ac_trace.main(["--root", str(root), "--task", "unknown"]) == 2
