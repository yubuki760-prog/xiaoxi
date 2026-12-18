"""P2 中段（大纲→分卷→章纲→任务规划）缺陷修复回归测试。

覆盖本轮修复：
1. ChapterWritingPlanner 幂等守卫 name-mangled bug（__initialized 永不命中）
2. ChapterWritingPlanner / TaskPlanner 多工程隔离（规划数据落 <project>/system/...）
3. UnifiedOutlinePipeline 单例字典化（多工程隔离 + 跨工程复用拒绝）
4. PlotProgressionEngine 按 persistence_dir 分键（get_singleton 首参锁死修复）
   + _save_data 无持久化路径时的一次性丢数据告警（静默吞异常治理）
5. StoryDrivenOutlineGenerator 分卷章号 start_chapter 偏移（全局连续章号）
   + 多线索拼接 story_type 的模板子串匹配可达性
6. OutlineManager 截断日志数字谎言修复 + 补章重编号章号平移守卫
7. HierarchicalOutlineEngine 补章/截断留痕（禁止静默改写章节数据）
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

CORE_DIR = Path(__file__).resolve().parent.parent


def _core_import(name: str):
    """双兼容导入：优先包上下文 core.<name>（生产同款），回退平铺导入。"""
    try:
        return __import__(f"core.{name}", fromlist=[name])
    except ImportError:
        return __import__(name)


# ----------------------------------------------------------------------
# 1. ChapterWritingPlanner 幂等守卫（name-mangled bug 修复）
# ----------------------------------------------------------------------
def test_chapter_writing_planner_idempotent_guard():
    """__init__ 幂等守卫必须生效：二次构造不得重跑 __init__ 清空缓存。

    原 bug：getattr(self, "__initialized") 取未 mangled 字符串，
    永远命中不了 __new__ 里存储的 _ChapterWritingPlanner__initialized，
    导致每次构造都重跑 __init__（内存缓存被清、事件总线被重置）。
    """
    chapter_writing_planner_cls = _core_import("chapter_writing_planner").ChapterWritingPlanner

    saved_instances = dict(chapter_writing_planner_cls._instances)
    saved_unbound = chapter_writing_planner_cls._unbound_instance
    tmp = None
    import tempfile

    tmp = tempfile.mkdtemp(prefix="cwp_guard_")
    try:
        p = chapter_writing_planner_cls(project_dir=tmp)
        # 构造完成后幂等标志必须立起（非 mangled 属性名）
        assert getattr(p, "_initialized", False) is True

        # 模拟运行期积累的内存缓存
        p._plans = {"sentinel_plan": object()}

        # 同工程二次构造：__new__ 返回同实例，__init__ 必须 early-return
        p2 = chapter_writing_planner_cls(project_dir=tmp)
        assert p2 is p
        assert "sentinel_plan" in p2._plans, "幂等守卫失效：二次构造重跑 __init__ 清空了内存缓存"

        # 直接二次调用 __init__ 同样必须 early-return（守卫在方法入口）
        p.__init__(project_dir=tmp)
        assert "sentinel_plan" in p._plans, "幂等守卫失效：__init__ 重入清空了内存缓存"
    finally:
        chapter_writing_planner_cls._instances = saved_instances
        chapter_writing_planner_cls._unbound_instance = saved_unbound
        import shutil

        shutil.rmtree(tmp, ignore_errors=True)


# ----------------------------------------------------------------------
# 2. ChapterWritingPlanner 多工程隔离
# ----------------------------------------------------------------------
def test_chapter_writing_planner_multi_project_isolation():
    """不同工程必须实例分离、规划数据落各自 <project>/system/writing_planner。"""
    chapter_writing_planner_cls = _core_import("chapter_writing_planner").ChapterWritingPlanner

    saved_instances = dict(chapter_writing_planner_cls._instances)
    saved_unbound = chapter_writing_planner_cls._unbound_instance
    import shutil
    import tempfile

    tmp_a = tempfile.mkdtemp(prefix="cwp_iso_a_")
    tmp_b = tempfile.mkdtemp(prefix="cwp_iso_b_")
    try:
        pa = chapter_writing_planner_cls(project_dir=tmp_a)
        pb = chapter_writing_planner_cls(project_dir=tmp_b)
        assert pa is not pb, "多工程隔离失效：不同工程拿到同一实例"

        expect_a = Path(tmp_a) / "system" / "writing_planner" / "plans.json"
        expect_b = Path(tmp_b) / "system" / "writing_planner" / "plans.json"
        assert pa._plans_file == expect_a, f"A 工程规划文件错位: {pa._plans_file}"
        assert pb._plans_file == expect_b, f"B 工程规划文件错位: {pb._plans_file}"
        assert pa._plans_file != pb._plans_file
        # 历史索引与评估文件同样按工程隔离
        assert pa._history_index_file.parent == expect_a.parent
        assert pa._assessments_file.parent == expect_a.parent

        # 同工程重复获取必须同实例
        assert chapter_writing_planner_cls(project_dir=tmp_a) is pa
    finally:
        chapter_writing_planner_cls._instances = saved_instances
        chapter_writing_planner_cls._unbound_instance = saved_unbound
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_chapter_writing_planner_foreshadow_scope(monkeypatch, tmp_path):
    """伏笔约束只能读取 planner 当前工程，禁止落入全局种子库。"""
    import core.foreshadowing_payoff_manager as foreshadow_module

    observed = []

    class ProjectForeshadowManager:
        def suggest_upcoming_payoffs(self, chapter_num):
            return [{"seed_id": "fs-project-only"}]

        def suggest_seeds_for_phase(self, phase):
            return []

    def fake_get_manager(project_dir=None):
        observed.append(project_dir)
        return ProjectForeshadowManager()

    monkeypatch.setattr(foreshadow_module, "get_foreshadowing_manager", fake_get_manager)
    planner = object.__new__(_core_import("chapter_writing_planner").ChapterWritingPlanner)
    planner.project_dir = str(tmp_path)
    constraints = []
    planner._ccs_foreshadowing_constraints(
        3, constraints,
        lambda kind, severity, message, source: {"message": message},
    )
    assert observed == [str(tmp_path)]
    assert len(constraints) == 1
    assert "fs-project-only" in constraints[0]["message"]


# ----------------------------------------------------------------------
# 3. TaskPlanner 计划目录多工程隔离
# ----------------------------------------------------------------------
def test_task_planner_plans_dir_per_project():
    """任务计划文件必须落 <project>/system/task_plans，不得混存全局目录。"""
    task_planner_cls = _core_import("task_planner").TaskPlanner

    import shutil
    import tempfile

    tmp_a = tempfile.mkdtemp(prefix="tp_iso_a_")
    tmp_b = tempfile.mkdtemp(prefix="tp_iso_b_")
    try:
        ta = task_planner_cls(None, None, project_dir=tmp_a)
        tb = task_planner_cls(None, None, project_dir=tmp_b)
        expect_a = os.path.join(tmp_a, "system", "task_plans")
        expect_b = os.path.join(tmp_b, "system", "task_plans")
        assert ta.plans_dir == expect_a, f"A 工程计划目录错位: {ta.plans_dir}"
        assert tb.plans_dir == expect_b, f"B 工程计划目录错位: {tb.plans_dir}"
        assert ta.plans_dir != tb.plans_dir
        # 计划文件路径跟随工程目录
        assert ta._plan_path("t1") == os.path.join(expect_a, "t1.json")
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


# ----------------------------------------------------------------------
# 4. UnifiedOutlinePipeline 单例字典化 + 跨工程拒绝守卫
# ----------------------------------------------------------------------
def test_unified_outline_pipeline_multi_project_isolation():
    """统一大纲流水线必须按工程分键，且拒绝跨工程复用（防大纲数据串工程）。"""
    _uop = _core_import("unified_outline_pipeline")
    unified_outline_pipeline_cls = _uop.UnifiedOutlinePipeline
    get_outline_pipeline = _uop.get_outline_pipeline

    saved_instances = dict(unified_outline_pipeline_cls._instances)
    saved_unbound = unified_outline_pipeline_cls._unbound_instance
    import shutil
    import tempfile

    tmp_a = tempfile.mkdtemp(prefix="uop_iso_a_")
    tmp_b = tempfile.mkdtemp(prefix="uop_iso_b_")
    try:
        ia = unified_outline_pipeline_cls.get_instance(tmp_a)
        ib = unified_outline_pipeline_cls.get_instance(tmp_b)
        assert ia is not ib, "多工程隔离失效：不同工程拿到同一大纲流水线实例"
        assert unified_outline_pipeline_cls.get_instance(tmp_a) is ia
        # 便捷函数透传工程目录
        assert get_outline_pipeline(tmp_a) is ia

        # 跨工程复用拒绝守卫：A 工程实例拒绝被 B 工程 initialize 复用
        ia._initialized = True
        ia._project_dir = tmp_a
        ok = ia.initialize(tmp_b)
        assert ok is False, "跨工程拒绝守卫失效：已绑定 A 工程的实例被 B 工程复用"
    finally:
        unified_outline_pipeline_cls._instances = saved_instances
        unified_outline_pipeline_cls._unbound_instance = saved_unbound
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


# ----------------------------------------------------------------------
# 5. PlotProgressionEngine 按 persistence_dir 分键 + 丢数据告警
# ----------------------------------------------------------------------
def test_plot_progression_engine_persistence_dir_isolation():
    """剧情进展引擎必须按持久化目录分键（修复 get_singleton 首参锁死）。"""
    _ppe = _core_import("plot_progression_engine")
    plot_progression_engine_cls = _ppe.PlotProgressionEngine
    get_plot_progression_engine = _ppe.get_plot_progression_engine

    saved_instances = dict(plot_progression_engine_cls._instances)
    saved_unbound = plot_progression_engine_cls._unbound_instance
    import shutil
    import tempfile

    tmp_a = tempfile.mkdtemp(prefix="ppe_iso_a_")
    tmp_b = tempfile.mkdtemp(prefix="ppe_iso_b_")
    try:
        pa = get_plot_progression_engine(persistence_dir=Path(tmp_a))
        pb = get_plot_progression_engine(persistence_dir=Path(tmp_b))
        assert pa is not pb, "多工程隔离失效：不同持久化目录拿到同一剧情引擎实例"
        assert get_plot_progression_engine(persistence_dir=Path(tmp_a)) is pa
        assert pa._data_file is not None
        assert tmp_a in str(pa._data_file)

        # 无持久化路径的惰性挂载实例：数据仅驻留内存，保存必须一次性告警而非静默丢数据
        unbound = get_plot_progression_engine()
        assert unbound._data_file is None
        assert unbound._warned_no_data_file is False
        unbound._save_data()  # 不应抛异常
        assert unbound._warned_no_data_file is True, "静默吞异常治理失效：无持久化路径的丢数据未告警"
    finally:
        plot_progression_engine_cls._instances = saved_instances
        plot_progression_engine_cls._unbound_instance = saved_unbound
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


# ----------------------------------------------------------------------
# 6. StoryDrivenOutlineGenerator 章号偏移 + 模板子串匹配
# ----------------------------------------------------------------------
def _make_analysis(story_type: str):
    return _core_import("story_driven_outline_generator").StoryAnalysis(
        story_type=story_type,
        conflict_type="人与人",
        pacing_style="快节奏",
        genre="测试题材",
        key_elements=["要素A"],
        unique_features=["特点A"],
    )


def test_story_driven_start_chapter_offset():
    """分卷章纲必须用全局章号（start_chapter + i），不得每卷从 1 重数。"""
    story_driven_outline_generator_cls = _core_import(
        "story_driven_outline_generator"
    ).StoryDrivenOutlineGenerator

    gen = story_driven_outline_generator_cls()
    chapters = gen.generate_chapter_summaries(
        _make_analysis("成长冒险"), main_character="林越", volume_num=3,
        chapter_count=5, params={}, start_chapter=61,
    )
    nums = [c["chapter_num"] for c in chapters]
    assert nums == [61, 62, 63, 64, 65], f"分卷章号错位（应为全局连续章号）: {nums}"


def test_story_driven_template_branch_substring():
    """多线索拼接 story_type（如 "悬疑解谜|都市"）必须命中对应模板（子串匹配）。"""
    story_driven_outline_generator_cls = _core_import(
        "story_driven_outline_generator"
    ).StoryDrivenOutlineGenerator

    gen = story_driven_outline_generator_cls()
    multi = gen.generate_chapter_summaries(
        _make_analysis("悬疑解谜|都市异能"), main_character="陈默", volume_num=1,
        chapter_count=5, params={}, start_chapter=1,
    )
    single = gen.generate_chapter_summaries(
        _make_analysis("悬疑解谜"), main_character="陈默", volume_num=1,
        chapter_count=5, params={}, start_chapter=1,
    )
    urban = gen.generate_chapter_summaries(
        _make_analysis("都市异能"), main_character="陈默", volume_num=1,
        chapter_count=5, params={}, start_chapter=1,
    )
    # 拼接串与单一悬疑串必须走同一模板（修复前精确相等比较永远匹配不上）
    assert [c["summary"] for c in multi] == [c["summary"] for c in single], \
        "模板可达性失效：多线索拼接 story_type 未命中悬疑模板"
    # 且确实与都市模板不同（证明分支有区分度）
    assert [c["summary"] for c in multi] != [c["summary"] for c in urban]
    assert any("案件" in c["summary"] or "线索" in c["summary"] for c in multi)


# ----------------------------------------------------------------------
# 7. OutlineManager 日志数字修复 + 章号平移守卫（源码断言）
# ----------------------------------------------------------------------
def test_outline_manager_truncation_log_and_shift_guard():
    """截断日志必须报告真实原始章数（修复数字谎言）+ 补章重编号必须有平移守卫。"""
    # 拆分后生成方法位于独立 Mixin；源码锁需覆盖 OutlineManager 的全部实现模块。
    outline_sources = (
        "outline_manager.py",
        "outline_generation_orchestration_mixin.py",
        "outline_traditional_generator_mixin.py",
        "outline_volume_generator_mixin.py",
        "outline_integrity_mixin.py",
        "outline_capacity_mixin.py",
    )
    assert all((CORE_DIR / name).is_file() for name in outline_sources)
    src = "\n".join(
        (CORE_DIR / name).read_text(encoding="utf-8") for name in outline_sources
    )

    # 修复前的谎言公式：截断后 len(vol_data)==expected，恒等于"生成expected章超出expected章"
    assert "len(vol_data) + (len(vol_data) - expected)" not in src, \
        "截断日志数字谎言修复被回退"
    # 截断前必须记录原始数量
    assert "overflow_count" in src, "截断日志修复缺失：未在截断前记录原始章数"
    # 补章重编号必须有章号平移守卫（下游章节目录/伏笔引用依赖旧章号）
    assert "章号平移" in src, "补章重编号章号平移守卫缺失"
    assert "chapter_num\"] = idx + 1" in src  # 重编号逻辑仍在（连续无洞契约）


# ----------------------------------------------------------------------
# 8. HierarchicalOutlineEngine 补章/截断留痕（源码断言）
# ----------------------------------------------------------------------
def test_hierarchical_clean_batch_audit_logs():
    """章节清洗的兜底补章与截断禁止静默执行，必须 WARN 留痕。"""
    src = (CORE_DIR / "hierarchical_outline_engine.py").read_text(encoding="utf-8")

    assert "fill_fallback" in src, "兜底补章留痕缺失（_generated_by=fill_fallback 标注）"
    assert "章节清洗" in src, "截断留痕缺失（静默吞异常）"
    assert "已截断" in src, "截断留痕缺失（静默吞异常）"
    # 兜底补章的 WARN 留痕
    assert "不足" in src, "补章留痕缺失（静默吞异常）"
    assert "兜底模板补全" in src, "补章留痕缺失（静默吞异常）"
