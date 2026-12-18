"""AC-3/4：Python 区域定位、包含矩阵、并行 claim 与 hash 对账。"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


regions = _load("code_region_index_under_test", "tools/code_region_index.py")
ctl = _load("sessionctl_for_region_test", "tools/sessionctl.py")


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    (root / "core" / "sample.py").write_text(
        "VALUE = 1\n"
        "def alpha():\n    return 1\n"
        "def beta():\n    return 2\n"
        "class Box:\n"
        "    def run(self):\n        return 3\n",
        encoding="utf-8",
    )
    return root


@pytest.fixture
def store(tmp_path, project):
    return ctl.ControlStore(tmp_path / "control", project_root=project)


def _start(store, sid):
    return store.start(task="region-test", session_id=sid, next_action="test")


def test_region_index_uses_qualified_names_and_survives_line_shift(project):
    path = project / "core/sample.py"
    found = regions.resolve_region(path, "Box.run")
    assert found.parent == "Box"
    assert found.kind == "method"
    original_hash = found.content_sha256
    source = path.read_text(encoding="utf-8")
    path.write_text("# inserted\n" * 4 + source, encoding="utf-8")
    shifted = regions.resolve_region(path, "Box.run")
    assert shifted.qualified_name == "Box.run"
    assert shifted.start_line > found.start_line
    assert shifted.content_sha256 == original_hash


def test_region_overlap_matrix():
    assert regions.region_overlaps("alpha", "alpha")
    assert regions.region_overlaps("Box", "Box.run")
    assert regions.region_overlaps("Box.run", "Box")
    assert regions.region_overlaps("module:*", "alpha")
    assert not regions.region_overlaps("alpha", "beta")
    assert not regions.region_overlaps("Box.run", "alpha")


def test_disjoint_regions_claim_concurrently_and_same_region_conflicts(store):
    _start(store, "a")
    _start(store, "b")
    first = store.claim("a", "core/sample.py", mode="code_region", section="alpha")
    second = store.claim("b", "core/sample.py", mode="code_region", section="beta")
    assert first["section"] == "alpha"
    assert second["section"] == "beta"
    with pytest.raises(ctl.ControlError) as caught:
        store.claim("b", "core/sample.py", mode="code_region", section="alpha")
    assert caught.value.code == ctl.EXIT_CLAIM_CONFLICT
    with pytest.raises(ctl.ControlError):
        store.claim("b", "core/sample.py", mode="code_region", section="module:*")


def test_file_claim_conflicts_with_any_region(store):
    _start(store, "a")
    _start(store, "b")
    store.claim("a", "core/sample.py", mode="code_region", section="alpha")
    with pytest.raises(ctl.ControlError):
        store.claim("b", "core/sample.py", mode="file_write")
    store.release("a", "core/sample.py#alpha")
    store.claim("a", "core/sample.py", mode="file_write")
    with pytest.raises(ctl.ControlError):
        store.claim("b", "core/sample.py", mode="code_region", section="beta")


def test_hash_reconcile_detects_external_change_and_allows_review(store, project):
    _start(store, "a")
    store.claim("a", "core/sample.py", mode="code_region", section="alpha")
    path = project / "core/sample.py"
    path.write_text(path.read_text(encoding="utf-8") + "# external\n", encoding="utf-8")
    blocked = store.check_pre_edit("core/sample.py", "a", region="alpha")
    assert blocked["blocked"] is True
    assert "HASH-DRIFT" in blocked["lines"][0]
    with pytest.raises(ctl.ControlError) as caught:
        store.reconcile("a", paths=["core/sample.py"])
    assert caught.value.details["paths"]["core/sample.py"]["status"] == "unreviewed_external_change"
    report = store.reconcile("a", paths=["core/sample.py"], review_hashes=True)
    assert report["paths"]["core/sample.py"]["status"] == "reconciled"
    allowed = store.reconcile_region("a", "core/sample.py", "alpha")
    assert allowed["reviewed_hash"]
    assert store.check_pre_edit("core/sample.py", "a", region="alpha")["blocked"] is False


def test_unknown_symbol_is_rejected_before_claim(store):
    _start(store, "a")
    with pytest.raises((regions.RegionNotFound, ctl.ControlError)):
        store.claim("a", "core/sample.py", mode="code_region", section="missing")


def test_syntax_error_is_a_controlled_region_error(tmp_path):
    path = tmp_path / "broken.py"
    path.write_text("def broken(:\n", encoding="utf-8")

    with pytest.raises(regions.RegionNotFound, match="语法解析失败") as caught:
        regions.index_file(path)

    assert "line 1" in str(caught.value)


def test_claim_on_syntax_error_does_not_leak_syntax_error(store, project):
    _start(store, "a")
    path = project / "core/sample.py"
    path.write_text("def broken(:\n", encoding="utf-8")

    with pytest.raises(ctl.ControlError) as caught:
        store.claim("a", "core/sample.py", mode="code_region", section="broken")

    assert caught.value.code == ctl.EXIT_BAD_ARGUMENT
    assert "语法解析失败" in str(caught.value)


def test_parent_claim_hash_drift_applies_to_child_region(store, project):
    _start(store, "a")
    store.claim("a", "core/sample.py", mode="code_region", section="Box")
    path = project / "core/sample.py"
    path.write_text(path.read_text(encoding="utf-8") + "# external\n", encoding="utf-8")

    blocked = store.check_pre_edit("core/sample.py", "a", region="Box.run")

    assert blocked["blocked"] is True
    assert "HASH-DRIFT" in blocked["lines"][0]
    assert "region=Box" in blocked["lines"][0]
