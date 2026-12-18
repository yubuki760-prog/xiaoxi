"""ContextBuilder 项目目录第四级回退必须使用真实权威路径 API。"""

import core.path_utils as path_utils
from core.context_builder import ContextBuilder


def test_gpd_paths_fallback_uses_authoritative_path_utils(tmp_path, monkeypatch):
    calls = []

    def fake_get_project_dir(project_id):
        calls.append(project_id)
        return str(tmp_path)

    monkeypatch.setattr(path_utils, "get_project_dir", fake_get_project_dir)
    builder = object.__new__(ContextBuilder)

    assert builder._gpd_from_paths_module("p1") == str(tmp_path)
    assert calls == ["p1"]
