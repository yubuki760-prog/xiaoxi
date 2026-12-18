"""P2 前段修复回归：工程模板目录权威树 / SUR 多工程隔离 / demand 空值防御 /
章节读候选权威优先 / 结构适配层权威对齐。

对应缺陷（r3 轮）：
- project_template_generator 仍生成 V1.0 旧树（04_世界观/06_草稿/07_成品）
- setting_unified_repository 全局单例跨工程串数据
- user_demand_parser DemandContext.from_state 对 None 值 int(None) 崩溃
- progress_tracker 章节读候选缺权威命名 正文.md
- project_structure_adapter.NEW_STRUCTURE 旧名与 ProjectLayout 不一致
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

# 权威目录名（ProjectLayout.ensure_base_tree）
_AUTH_DIRS = [
    "01_大纲", "02_章节", "03_设定", "04_正文",
    "05_笔记", "06_导出", "07_素材", "99_备份", "system",
]
_LEGACY_DIRS = ["04_世界观", "06_草稿", "07_成品"]


def test_template_directory_authoritative_tree():
    """工程模板必须只生成权威树：04_正文/06_导出/07_素材，禁止旧名目录。"""
    from core.project_template_generator import ProjectTemplateGenerator

    tmp = tempfile.mkdtemp(prefix="p2_tpl_")
    try:
        gen = ProjectTemplateGenerator()
        project_dir = os.path.join(tmp, "测试工程")
        # 直接走目录结构生成（跳过 LLM/蓝图验证，聚焦目录树断言）
        gen._create_directory_structure(project_dir, {"total_chapters": 3})

        for name in _AUTH_DIRS:
            assert os.path.isdir(os.path.join(project_dir, name)), f"缺少权威目录: {name}"
        for name in _LEGACY_DIRS:
            assert not os.path.exists(os.path.join(project_dir, name)), f"禁止生成旧名目录: {name}"
        # 非多世界工程不创建 00_世界管理
        assert not os.path.exists(os.path.join(project_dir, "00_世界管理"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_sur_multi_project_isolation():
    """SUR 实例按 project_dir 隔离：同工程同实例、异工程异实例。"""
    from core.setting_unified_repository import (
        SettingUnifiedRepository,
        get_setting_repository,
    )

    saved = (dict(SettingUnifiedRepository._instances), SettingUnifiedRepository._unbound_instance)
    try:
        SettingUnifiedRepository._instances.clear()
        SettingUnifiedRepository._unbound_instance = None

        a = SettingUnifiedRepository.get_instance("/tmp/p2_proj_a")  # nosec B108
        a2 = SettingUnifiedRepository.get_instance("/tmp/p2_proj_a")  # nosec B108
        b = SettingUnifiedRepository.get_instance("/tmp/p2_proj_b")  # nosec B108
        assert a is a2, "同工程必须返回同一实例"
        assert a is not b, "不同工程必须返回不同实例（多工程隔离）"
        assert get_setting_repository("/tmp/p2_proj_a") is a, "便捷函数须透传工程隔离"  # nosec B108

        lazy1 = SettingUnifiedRepository.get_instance()
        lazy2 = get_setting_repository()
        assert lazy1 is lazy2, "无参调用返回唯一惰性挂载实例（兼容旧调用）"
        assert lazy1 is not a, "惰性实例不得与工程专属实例混用"
    finally:
        SettingUnifiedRepository._instances.clear()
        SettingUnifiedRepository._instances.update(saved[0])
        SettingUnifiedRepository._unbound_instance = saved[1]


def test_sur_cross_project_guard():
    """同一实例禁止跨工程 initialize：已绑定工程后换工程必须拒绝。"""
    from core.setting_unified_repository import SettingUnifiedRepository

    saved = (dict(SettingUnifiedRepository._instances), SettingUnifiedRepository._unbound_instance)
    tmp_a = tempfile.mkdtemp(prefix="p2_sur_a_")
    tmp_b = tempfile.mkdtemp(prefix="p2_sur_b_")
    try:
        SettingUnifiedRepository._instances.clear()
        SettingUnifiedRepository._unbound_instance = None

        inst = SettingUnifiedRepository.get_instance()
        assert inst.initialize(tmp_a) is True, "首次绑定工程应成功"
        assert inst.initialize(tmp_a) is True, "同工程重复 initialize 幂等"
        assert inst.initialize(tmp_b) is False, "跨工程复用必须拒绝（防数据串工程）"
        # 数据目录必须指向首个绑定工程
        assert os.path.abspath(inst._data_dir) == os.path.abspath(os.path.join(tmp_a, "settings"))
    finally:
        SettingUnifiedRepository._instances.clear()
        SettingUnifiedRepository._instances.update(saved[0])
        SettingUnifiedRepository._unbound_instance = saved[1]
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_demand_context_none_values_safe():
    """from_state 对键存在值 None 必须零值兜底，不得 int(None)/list(None) 崩溃。"""
    from core.user_demand_parser import DemandContext

    state = {
        "project_id": None,
        "project_status": None,
        "current_genre": None,
        "current_word_count": None,
        "active_settings": None,
        "recent_demands": None,
        "chapter_count": None,
        "outline_status": None,
        "last_user_prompt": None,
        "conversation_turn": None,
    }
    ctx = DemandContext.from_state(state)  # 不应抛异常
    assert ctx.current_word_count == 0
    assert ctx.chapter_count == 0
    assert ctx.conversation_turn == 0
    assert ctx.active_settings == []
    assert ctx.recent_demands == []
    assert ctx.current_genre == ""


def test_progress_tracker_candidate_prefers_authoritative_name():
    """章节文本读取候选必须优先权威命名 02_章节/第NNN章/正文.md（旧候选仅兼容保留）。"""
    src_path = os.path.join(
        os.path.dirname(__file__), "..", "progress_tracker.py"
    )
    with open(src_path, encoding="utf-8") as f:
        src = f.read()

    auth_token = '"02_章节", f"第{chapter_num:03d}章", "正文.md"'  # nosec B105
    legacy_token = '"07_成品", f"第{chapter_num:03d}章.txt"'  # nosec B105
    assert auth_token in src, "候选列表缺少权威命名 正文.md"
    assert legacy_token in src, "旧候选应保留为历史工程兼容（只增不改）"
    assert src.index(auth_token) < src.index(legacy_token), "权威候选必须排在旧候选之前"


def test_new_structure_matches_project_layout():
    """NEW_STRUCTURE 值必须与 ProjectLayout 权威名一致，禁止旧名。"""
    from core.project_structure_adapter import ProjectStructureAdapter

    ns = ProjectStructureAdapter.NEW_STRUCTURE
    assert ns["chapters"] == "02_章节"
    assert ns["settings"] == "03_设定"
    assert ns["worldview"] == "03_设定"  # 世界观已归位设定层
    assert ns["drafts"] == "02_章节"     # 草稿在章节工作区
    assert ns["final"] == "04_正文"      # 成品正文权威目录
    assert ns["notes"] == "05_笔记"
    assert ns["backup"] == "99_备份"
    for legacy in _LEGACY_DIRS:
        assert legacy not in ns.values(), f"NEW_STRUCTURE 禁止旧名: {legacy}"
