# -*- coding: utf-8 -*-
"""F7 书名缺失回归：task_planner 生成的书名必须回写 spec，贯穿全部交付物。

缺陷复现（run8b）：
- task_plan title=\"星际菜园\"（task_planner LLM 生成）
- 但 project_plan.json title=\"未命名项目\"、README 标题只有题材、project_config title=\"未命名\"
- 根因：_apc_build_merged_spec / create_novel_project 都只从 spec 取 title，
  而 spec 无 title 时 task_plan 的书名从未回写 → 所有交付物丢书名。
"""
from __future__ import annotations

from unittest.mock import MagicMock

from core.ai_controller import AIController
from core.project_template_generator import ProjectTemplateGenerator


def make_controller() -> AIController:
    ctrl = AIController.__new__(AIController)
    ctrl._log = lambda *a, **k: None
    ctrl.task_planner = MagicMock()
    return ctrl


def make_spec_no_title() -> dict:
    return {
        "genre": "科幻",
        "main_character": "林远",
        "total_word_count": 4000,
        "words_per_chapter": 2000,
        "total_chapters": 2,
        "core_details": ["用户: 帮我写个短篇小说"],
    }


class TestTitleWriteBack:
    def test_task_plan_title_written_back_to_spec(self):
        """task_plan 有书名而 spec 无 → 合并后 spec 必须拿到同一书名。"""
        ctrl = make_controller()
        spec = make_spec_no_title()
        task_plan = {"task_id": "t1", "title": "星际菜园", "genre": "科幻"}

        ctrl._apc_merge_spec_into_task_plan(spec, task_plan, "t1")

        assert spec.get("title") == "星际菜园", (
            f"书名未回写 spec：spec.title={spec.get('title')!r}"
        )

    def test_merged_spec_carries_title_not_default(self):
        """project_plan 构建源 merged_spec 不得再落 '未命名项目'。"""
        ctrl = make_controller()
        spec = make_spec_no_title()
        task_plan = {"task_id": "t1", "title": "星际菜园"}

        ctrl._apc_merge_spec_into_task_plan(spec, task_plan, "t1")
        merged = ctrl._apc_build_merged_spec(spec, 4000, 2000, 2)

        assert merged.get("title") == "星际菜园", (
            f"merged_spec 书名缺失：{merged.get('title')!r}"
        )

    def test_user_confirmed_title_wins(self):
        """用户钦定书名不被 task_planner 推断书名覆盖（spec 优先原则）。"""
        ctrl = make_controller()
        spec = make_spec_no_title()
        spec["title"] = "用户钦定书名"
        task_plan = {"task_id": "t1", "title": "星际菜园"}

        ctrl._apc_merge_spec_into_task_plan(spec, task_plan, "t1")

        assert spec["title"] == "用户钦定书名"

    def test_degenerate_task_plan_title_not_written_back(self):
        """task_plan 书名为空/未命名* 属垃圾值，不得回填污染 spec。"""
        ctrl = make_controller()
        for junk in ("", "  ", "未命名", "未命名项目", "未命名任务"):
            spec = make_spec_no_title()
            task_plan = {"task_id": "t1", "title": junk}
            ctrl._apc_merge_spec_into_task_plan(spec, task_plan, "t1")
            assert "title" not in spec or not spec.get("title"), (
                f"垃圾书名被回写：{junk!r} → spec.title={spec.get('title')!r}"
            )

    def test_readme_heading_uses_title(self):
        """README 项目说明标题必须带书名（缺书名才回退题材）。"""
        import os
        import tempfile

        gen = ProjectTemplateGenerator.__new__(ProjectTemplateGenerator)
        gen._log = lambda *a, **k: None
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "01_大纲"), exist_ok=True)
            os.makedirs(os.path.join(tmp, "03_设定", "角色卡"), exist_ok=True)
            gen._create_initial_files(tmp, {"genre": "科幻", "title": "星际菜园"})
            with open(os.path.join(tmp, "README_项目说明.txt"), encoding="utf-8") as f:
                first_line = f.readline()
        assert "星际菜园" in first_line, f"README 标题未带书名：{first_line!r}"
