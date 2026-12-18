# -*- coding: utf-8 -*-
"""D11 回归：建工程初始文件写入必须自建父目录。

背景（2026-12-02 小链路实测）：线A 改为「目录按需生成」后，03_设定 分类子目录不再预建；
`_create_initial_files` 直接写 03_设定/角色卡/角色模板.txt → FileNotFoundError，建工程整链崩溃。
"""
from pathlib import Path

from core.project_template_generator import ProjectTemplateGenerator


def _parse_request(text):
    gen = object.__new__(ProjectTemplateGenerator)
    gen._log = lambda *args, **kwargs: None
    return gen._parse_user_request(text)


def test_word_count_specs_derive_missing_chapters_and_preserve_explicit_words():
    info = _parse_request("都市悬疑，总字数50万字，每章2000字")
    assert info["total_chapters"] == 250
    assert info["words_per_chapter"] == 2000

    info = _parse_request("科幻，总字数60万字，每章3000字")
    assert info["total_chapters"] == 200
    assert info["words_per_chapter"] == 3000


def test_explicit_chapters_still_derive_words_per_chapter():
    info = _parse_request("玄幻，共100章，总字数50万字")
    assert info["total_chapters"] == 100
    assert info["words_per_chapter"] == 5000


def test_explicit_words_without_total_words_are_not_overwritten():
    info = _parse_request("悬疑，共80章，每章2500字")
    assert info["total_chapters"] == 80
    assert info["words_per_chapter"] == 2500


def test_zero_counts_do_not_trigger_division_by_zero_or_lose_genre():
    for text in ("都市悬疑，共0章，总字数50万字", "都市悬疑，总字数50万字，每章0字"):
        info = _parse_request(text)
        assert info["genre"] == "都市"
        assert info["total_chapters"] > 0
        assert info["words_per_chapter"] > 0


def test_initial_files_self_create_parent_dirs(tmp_path):
    project_dir = tmp_path / "proj"
    project_dir.mkdir()  # 只给空工程根：模拟线A 按需生成后的最小目录状态

    gen = ProjectTemplateGenerator()
    files = gen._create_initial_files(
        str(project_dir), {"genre": "都市悬疑", "total_chapters": 2, "words_per_chapter": 2500}
    )

    for path in files:
        assert Path(path).is_file(), f"初始文件未落盘: {path}"
    assert (project_dir / "03_设定" / "角色卡" / "角色模板.txt").is_file()
