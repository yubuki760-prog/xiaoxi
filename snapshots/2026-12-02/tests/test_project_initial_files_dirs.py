# -*- coding: utf-8 -*-
"""D11 回归：建工程初始文件写入必须自建父目录。

背景（2026-12-02 小链路实测）：线A 改为「目录按需生成」后，03_设定 分类子目录不再预建；
`_create_initial_files` 直接写 03_设定/角色卡/角色模板.txt → FileNotFoundError，建工程整链崩溃。
"""
from pathlib import Path

from core.project_template_generator import ProjectTemplateGenerator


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
