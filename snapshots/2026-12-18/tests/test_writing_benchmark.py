"""写作模型 A/B 基准工具测试；全部使用假执行器，禁止真实模型请求。"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tools import writing_benchmark as wb

METRICS = ("want_next", "character_voice", "continuity", "naturalness")


def make_config(project: Path, **changes) -> dict:
    config = {
        "project_dir": str(project),
        "artifact_glob": "04_正文/**/*.txt",
        "cases": [{"id": "c1", "args": ["next", "--chapter", "1", "--yes", "--json"]}],
        "variants": [
            {"id": "v1", "args": [], "metadata": {"prompt_version": "p1"}},
            {"id": "v2", "args": ["--temperature", "0.8"], "metadata": {"prompt_version": "p2"}},
        ],
        "repeat": 1,
        "timeout_sec": 30,
    }
    config.update(changes)
    return config


class FakeExecutor:
    def __init__(self, project: Path, *, write: bool = True, payload: dict | None = None):
        self.project = project
        self.write = write
        self.payload = {"ok": True} if payload is None else payload
        self.calls: list[dict] = []

    def __call__(self, argv, cwd, timeout_sec):
        self.calls.append({"argv": list(argv), "cwd": cwd, "timeout": timeout_sec})
        if len(self.calls) == 1 and getattr(self, "timeout_first", False):
            return wb.ProcessOutcome(-1, "", "", True)
        if self.write:
            artifact = self.project / "04_正文" / "chapter1.txt"
            artifact.parent.mkdir(parents=True, exist_ok=True)
            artifact.write_text(f"fake manuscript version {len(self.calls)}", encoding="utf-8")
        return wb.ProcessOutcome(0, json.dumps(self.payload), "", False)


def test_success_requires_and_records_artifact_change(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCHMARK_FAKE_SECRET", "must-not-be-recorded")
    project = tmp_path / "project"
    (project / "04_正文").mkdir(parents=True)
    artifact = project / "04_正文" / "chapter1.txt"
    artifact.write_text("old", encoding="utf-8")
    out = tmp_path / "out"
    executor = FakeExecutor(project)

    report = wb.run_benchmark(make_config(project, repeat=2), out, executor=executor)

    assert report["literary_quality_verified"] is False
    assert report["human_review_status"] == "not_provided"
    assert report["summary"] == {"total": 4, "passed": 4, "failed": 0}
    assert [r["variant_id"] for r in report["rounds"]] == ["v1", "v1", "v2", "v2"]
    assert all(r["status"] == "command_passed+artifact_changed" for r in report["rounds"])
    assert all(r["command_passed"] is True and r["artifact_changed"] is True for r in report["rounds"])
    first = report["rounds"][0]
    assert first["artifact_changes"][0]["change_type"] == "modified"
    assert first["artifacts_before"] and first["artifacts_after"]
    assert first["duration_sec"] >= 0
    assert first["exit_code"] == 0
    saved = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert saved["literary_quality_verified"] is False
    serialized = (out / "result.json").read_text(encoding="utf-8")
    assert "must-not-be-recorded" not in serialized
    assert "BENCHMARK_FAKE_SECRET" not in serialized
    assert "--project" in executor.calls[0]["argv"]
    assert str(project) in executor.calls[0]["argv"]
    assert executor.calls[0]["cwd"] == wb.REPO_ROOT
    assert executor.calls[0]["timeout"] == 30
    assert executor.calls[0]["argv"][3:7] == ["next", "--chapter", "1", "--yes"]
    assert "--temperature" not in executor.calls[0]["argv"]
    assert executor.calls[2]["argv"][3:5] == ["--temperature", "0.8"]


def test_variant_project_and_cwd_create_real_ab_environment(tmp_path):
    project_a = tmp_path / "project_a"
    project_b = tmp_path / "project_b"
    cwd_b = tmp_path / "version_b"
    for path in (project_a, project_b, cwd_b):
        path.mkdir()
    config = make_config(project_a, variants=[
        {"id": "A", "args": [], "project_dir": str(project_a)},
        {"id": "B", "args": [], "project_dir": str(project_b), "cwd": str(cwd_b)},
    ])
    calls = []

    def executor(argv, cwd, timeout):
        calls.append((list(argv), Path(cwd)))
        target = Path(argv[argv.index("--project") + 1])
        artifact = target / "04_正文" / "chapter1.txt"
        artifact.parent.mkdir(parents=True, exist_ok=True)
        artifact.write_text(f"content {len(calls)}", encoding="utf-8")
        return wb.ProcessOutcome(0, '{"ok": true}', "", False)

    report = wb.run_benchmark(config, tmp_path / "out", executor=executor)
    assert calls[0][1] == wb.REPO_ROOT
    assert calls[1][1] == cwd_b
    assert str(project_b) in calls[1][0]
    assert report["comparison_mode"] == "distinct_variant_environments"
    assert report["rounds"][1]["project_dir"] == str(project_b)
    assert all(item["status"] == "command_passed+artifact_changed" for item in report["rounds"])


def test_same_environment_is_not_mislabeled_as_prompt_ab(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    report = wb.run_benchmark(make_config(project), tmp_path / "out", executor=FakeExecutor(project))
    assert report["comparison_mode"] == "same_environment_repeat"


def test_no_artifact_change_fails_even_when_cli_exits_zero(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    out = tmp_path / "out"
    report = wb.run_benchmark(make_config(project), out, executor=FakeExecutor(project, write=False))

    round_result = report["rounds"][0]
    assert round_result["command_passed"] is True
    assert round_result["artifact_changed"] is False
    assert round_result["status"] == "failed"
    assert "no_artifact_change" in round_result["failure_reasons"]
    assert report["summary"]["failed"] == 2
    assert wb.exit_code(report) == 1


def test_json_ok_false_fails_even_with_artifact_change(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    executor = FakeExecutor(project, payload={"ok": False, "status": "generation_failed"})
    report = wb.run_benchmark(make_config(project), tmp_path / "out", executor=executor)

    assert all(r["ok"] is False for r in report["rounds"])
    assert all("json_ok_false" in r["failure_reasons"] for r in report["rounds"])
    assert wb.exit_code(report) == 1


def test_nested_ok_false_does_not_override_top_level_ok(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    payload = {"ok": True, "data": {"previous": {"ok": False}}}
    fake = FakeExecutor(project, payload=payload)

    def executor(argv, cwd, timeout):
        outcome = fake(argv, cwd, timeout)
        return wb.ProcessOutcome(0, "startup log\n" + outcome.stdout, "", False)

    report = wb.run_benchmark(make_config(project), tmp_path / "out", executor=executor)
    assert all(r["status"] == "command_passed+artifact_changed" for r in report["rounds"])


def test_timeout_is_failed_and_recorded(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    executor = FakeExecutor(project)
    executor.timeout_first = True
    report = wb.run_benchmark(make_config(project), tmp_path / "out", executor=executor)

    first = report["rounds"][0]
    assert first["timed_out"] is True
    assert first["status"] == "failed"
    assert "timeout" in first["failure_reasons"]
    assert report["rounds"][1]["status"] == "command_passed+artifact_changed"


def test_nonzero_exit_and_truncated_output_are_safe(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    long_body = "正文秘密" * 1500
    outcome = wb.ProcessOutcome(7, long_body, "错误" * 2000, False)

    def executor(argv, cwd, timeout):
        return outcome

    report = wb.run_benchmark(make_config(project, variants=[{"id": "v1", "args": []}]),
                              tmp_path / "out", executor=executor)
    item = report["rounds"][0]
    assert "nonzero_exit" in item["failure_reasons"]
    assert len(item["stdout_summary"]) <= 2000
    assert len(item["stderr_summary"]) <= 2000
    assert item["stdout_truncated"] is True
    assert item["stderr_truncated"] is True
    serialized = json.dumps(report, ensure_ascii=False)
    assert long_body not in serialized
    assert "错误" * 2000 not in serialized
    assert report["output_notice"]["may_contain_manuscript"] is True


def test_prepare_review_blinds_variant_names_and_lists_paths(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    out = tmp_path / "out"
    executor = FakeExecutor(project)
    report = wb.run_benchmark(make_config(project), out, executor=executor)
    assert report["summary"]["failed"] == 0

    review, blind_map = wb.prepare_review(out / "result.json", seed=7)
    review_text = (out / "review.json").read_text(encoding="utf-8")
    assert "v1" not in review_text
    assert "v2" not in review_text
    assert "prompt_version" not in review_text
    assert review["literary_quality_verified"] is False
    items = review["cases"][0]["items"]
    assert {item["label"] for item in items} == {"A", "B"}
    for item in items:
        artifact = item["artifacts"][0]
        assert Path(artifact["absolute_path"]).is_file()
        assert artifact["root_relative_path"] == "04_正文/chapter1.txt"
    mapping = blind_map["mappings"]["c1"]
    assert set(mapping) == {"A", "B"}
    assert set(mapping.values()) == {"v1", "v2"}
    assert json.loads((out / "blind_map.json").read_text(encoding="utf-8")) == blind_map


def test_prepare_review_rejects_not_exactly_two_variants(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    out = tmp_path / "out"
    config = make_config(project, variants=[{"id": "only", "args": []}])
    wb.run_benchmark(config, out, executor=FakeExecutor(project))

    with pytest.raises(wb.UsageError, match="两个 variant"):
        wb.prepare_review(out / "result.json")


def test_prepare_review_rejects_three_variants_even_if_one_failed(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    out = tmp_path / "out"
    variants = [{"id": f"v{i}", "args": []} for i in range(3)]
    executor = FakeExecutor(project)
    original = executor.__call__

    def flaky(argv, cwd, timeout):
        outcome = original(argv, cwd, timeout)
        if "--fail-third" in argv:
            return wb.ProcessOutcome(1, "", "", False)
        return outcome

    # 第三个 variant 通过独立参数触发失败，前两个成功。
    for item in variants:
        if item["id"] == "v2":
            item["args"] = ["--fail-third"]
    wb.run_benchmark(make_config(project, variants=variants), out, executor=flaky)
    with pytest.raises(wb.UsageError, match="两个 variant"):
        wb.prepare_review(out / "result.json")


def test_stdout_secret_fields_are_redacted(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    payload = {"ok": False, "api_key": "sk-secret-value", "data": {"token": "tok-secret"}}
    report = wb.run_benchmark(make_config(project), tmp_path / "out",
                              executor=FakeExecutor(project, payload=payload))
    serialized = json.dumps(report, ensure_ascii=False)
    assert "sk-secret-value" not in serialized
    assert "tok-secret" not in serialized


def test_rating_summary_unblinds_descriptively_without_significance_claim(tmp_path):
    blind_map = {
        "mappings": {"c1": {"A": "v1", "B": "v2"}},
    }
    ratings = {
        "ratings": [
            {"case_id": "c1", "label": "A", "preference": "A",
             "scores": dict(zip(METRICS, [5, 4, 3, 5]))},
            {"case_id": "c1", "label": "B",
             "scores": dict(zip(METRICS, [2, 3, 4, 3]))},
        ]
    }
    ratings_path = tmp_path / "ratings.json"
    map_path = tmp_path / "blind_map.json"
    ratings_path.write_text(json.dumps(ratings), encoding="utf-8")
    map_path.write_text(json.dumps(blind_map), encoding="utf-8")

    summary = wb.summarize_ratings(ratings_path, map_path)

    assert summary["literary_quality_verified"] is False
    assert summary["human_review_status"] == "ratings_recorded"
    assert summary["significance_claimed"] is False
    assert summary["inferential_statistics_performed"] is False
    assert summary["sample_count"] == 2
    assert summary["variants"]["v1"]["sample_count"] == 1
    assert summary["variants"]["v1"]["means"]["want_next"] == 5.0
    assert summary["variants"]["v2"]["means"]["naturalness"] == 3.0
    assert summary["variants"]["v1"]["preference_count"] == 1
    assert "不得" in summary["note"]


@pytest.mark.parametrize("bad_score", [0, 6, True, 4.5, "5"])
def test_ratings_reject_invalid_scores(tmp_path, bad_score):
    map_path = tmp_path / "blind_map.json"
    map_path.write_text(json.dumps({"mappings": {"c1": {"A": "v1", "B": "v2"}}}), encoding="utf-8")
    scores = dict(zip(METRICS, [4, 4, 4, 4]))
    scores["want_next"] = bad_score
    ratings = {"ratings": [{"case_id": "c1", "label": "A", "scores": scores}]}
    ratings_path = tmp_path / "ratings.json"
    ratings_path.write_text(json.dumps(ratings), encoding="utf-8")

    with pytest.raises(wb.UsageError):
        wb.summarize_ratings(ratings_path, map_path)


def test_unknown_blind_label_and_missing_metric_rejected(tmp_path):
    map_path = tmp_path / "blind_map.json"
    map_path.write_text(json.dumps({"mappings": {"c1": {"A": "v1", "B": "v2"}}}), encoding="utf-8")
    ratings_path = tmp_path / "ratings.json"
    scores = dict(zip(METRICS, [4, 4, 4, 4]))
    ratings_path.write_text(json.dumps({"ratings": [
        {"case_id": "c1", "label": "X", "scores": scores},
    ]}), encoding="utf-8")
    with pytest.raises(wb.UsageError, match="未知"):
        wb.summarize_ratings(ratings_path, map_path)

    ratings_path.write_text(json.dumps({"ratings": [
        {"case_id": "c1", "label": "A", "scores": {"want_next": 4}},
    ]}), encoding="utf-8")
    with pytest.raises(wb.UsageError, match="缺少指标"):
        wb.summarize_ratings(ratings_path, map_path)


@pytest.mark.parametrize("changes", [
    {"cases": []},
    {"variants": []},
    {"timeout_sec": 0},
    {"timeout_sec": 90000},
    {"repeat": 0},
    {"cases": [{"id": "c1", "args": ["ok", 3]}]},
    {"variants": [{"id": "v1", "args": []}, {"id": "v2", "args": [None]}]},
])
def test_config_validation_usage_errors(tmp_path, changes):
    project = tmp_path / "project"
    project.mkdir()
    with pytest.raises(wb.UsageError):
        wb.run_benchmark(make_config(project, **changes), tmp_path / "out",
                         executor=FakeExecutor(project))


def test_missing_project_directory_is_usage_error(tmp_path):
    with pytest.raises(wb.UsageError, match="项目目录"):
        wb.run_benchmark(make_config(tmp_path / "missing"), tmp_path / "out",
                         executor=FakeExecutor(tmp_path))


def test_cli_run_failure_returns_1_and_bad_config_returns_2(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(make_config(project)), encoding="utf-8")
    code = wb.main(["run", "--config", str(config_path), "--output-dir", str(tmp_path / "out")],
                   executor=FakeExecutor(project, write=False))
    assert code == 1
    bad_path = tmp_path / "bad.json"
    bad_path.write_text("{}", encoding="utf-8")
    assert wb.main(["run", "--config", str(bad_path)], executor=FakeExecutor(project)) == 2


def test_direct_script_entrypoint_loads_tools_package():
    result = subprocess.run(
        [wb.sys.executable, str(wb.REPO_ROOT / "tools" / "writing_benchmark.py"), "--help"],
        cwd=wb.REPO_ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "prepare-review" in result.stdout


def test_real_subprocess_runner_uses_utf8_and_repo_cwd_without_dumping_env(monkeypatch):
    captured = {}

    def fake_run(argv, **kwargs):
        captured.update({"argv": argv, **kwargs})
        return subprocess.CompletedProcess(argv, 0, '{"ok": true}', "")

    monkeypatch.setattr(wb.subprocess, "run", fake_run)
    outcome = wb.run_subprocess([wb.sys.executable, "-m", "core.writing_cli"], wb.REPO_ROOT, 12)
    assert outcome.returncode == 0
    assert captured["cwd"] == wb.REPO_ROOT
    assert captured["timeout"] == 12
    assert captured["env"]["PYTHONIOENCODING"] == "utf-8"
    assert captured["env"]["PATH"] == wb.os.environ.get("PATH", "")
    assert captured["capture_output"] is True
