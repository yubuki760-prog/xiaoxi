"""依赖图应显式记录不可读文件和不存在的扫描目标，而不是中断或静默空图。"""
from __future__ import annotations

from collections import defaultdict

from tools.arch_health import _dep_graph as dep_graph


def test_scan_file_oserror_is_reported_not_raised(tmp_path, monkeypatch):
    source = tmp_path / "broken.py"
    source.write_text("VALUE = 1\n", encoding="utf-8")
    original_open = open

    def deny(path, *args, **kwargs):
        if str(path) == str(source):
            raise PermissionError("locked")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", deny)
    skipped = []
    dep_graph._scan_file(source, {}, defaultdict(list), tmp_path, skipped=skipped)
    assert skipped == ["broken.py"]


def test_build_graph_records_missing_target(tmp_path):
    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")
    graph = dep_graph.build_graph(root=tmp_path, targets=["core", "missing_dir"])
    assert graph["module_count"] == 1
    assert graph["missing_targets"] == ["missing_dir"]
