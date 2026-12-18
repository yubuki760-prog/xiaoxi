"""版本输出文件名/run_id/version 不得越出输出与元数据目录。"""
from __future__ import annotations

import pytest

from core.output_versioning import VersionedOutputManager, build_versioned_output_paths


@pytest.mark.parametrize("run_id", ["../escape", "a/b", "a\\b", ""])
def test_build_paths_rejects_path_components(run_id):
    with pytest.raises(ValueError):
        build_versioned_output_paths("output/report.txt", run_id)


@pytest.mark.parametrize("filename", ["../outside.txt", "sub/report.txt", "..\\report.txt"])
def test_manager_rejects_nested_output_filename(tmp_path, filename):
    manager = VersionedOutputManager(tmp_path / "out")

    with pytest.raises(ValueError):
        manager.write("content", filename)
    with pytest.raises(ValueError):
        manager.read(filename)
    with pytest.raises(ValueError):
        manager.list_versions(filename)


def test_read_and_metadata_reject_escaping_version(tmp_path):
    manager = VersionedOutputManager(tmp_path / "out")

    assert manager.read("report.txt", version="../../secret") is None
    assert manager.read("report.txt", run_id="../../secret") is None
    assert manager.get_metadata("../../secret") is None


def test_normal_run_id_and_filename_still_work(tmp_path):
    manager = VersionedOutputManager(tmp_path / "out")

    result = manager.write("正文", "report.txt", run_id="run_001")

    assert result["run_id"] == "run_001"
    assert manager.read("report.txt", run_id="run_001") == "正文"
    assert manager.get_metadata("run_001") is not None
