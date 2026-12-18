"""P1 共享地基修复回归：archive_dir 移出正文目录 / CPS 双兼容导入 / 幽灵调用收口 /
PPM 归档语义（失败即中止覆盖）/ .bak_rollback 移入章节归档 / 清单权威名 / 章节记录权威命名。"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

_TH2_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _make_ppm(tmp):
    """构造 PPM 实例（包导入路径，生产同款）"""
    from core.project_persistence_manager import ProjectPersistenceManager
    return ProjectPersistenceManager(tmp)


def test_cps_package_import_production_context():
    """CPS 双兼容导入：生产上下文（工程根为包根、core/ 不在 sys.path）必须可导入。

    原缺陷：平铺导入 from project_layout import ... 在生产包上下文必崩。
    用子进程隔离 sys.modules 缓存，真实还原生产导入环境。
    """
    code = (
        "import sys; "
        "sys.path = [p for p in sys.path if not p.rstrip('\\\\/').endswith('core')]; "
        "import core.chapter_persistence_subscriber; "
        "print('CPS_IMPORT_OK')"
    )
    r = subprocess.run(  # nosec B603
        [sys.executable, "-c", code],
        cwd=_TH2_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, (
        f"生产上下文导入 CPS 失败（平铺导入回归）: {r.stderr[-500:]}"
    )
    assert "CPS_IMPORT_OK" in r.stdout, (
        f"生产上下文导入 CPS 失败（平铺导入回归）: {r.stderr[-500:]}"
    )


def test_ensure_quality_rules_contract():
    """幽灵调用收口：_ensure_quality_rules 按 quality_inspector 消费契约补默认结构。"""
    from core.task_executor import TaskExecutor

    # 1) 空 plan → 补全套默认键
    plan = {}
    TaskExecutor._ensure_quality_rules(plan)
    qr = plan["quality_rules"]
    assert qr["word_count"]["min"] == 1000
    assert qr["word_count"]["max"] == 4000
    assert qr["style_check"]["enabled"] is True
    assert qr["highlight_directive"] == ""
    assert qr["quality_inspector_mode"] == ""

    # 2) 已有值只补缺不覆盖
    plan2 = {"quality_rules": {"word_count": {"min": 500}, "style_check": {"enabled": False},
                               "highlight_directive": "高光", "quality_inspector_mode": "safe"}}
    TaskExecutor._ensure_quality_rules(plan2)
    qr2 = plan2["quality_rules"]
    assert qr2["word_count"]["min"] == 500, "已有值不得被覆盖"
    assert qr2["word_count"]["max"] == 4000, "缺省键应补齐"
    assert qr2["style_check"]["enabled"] is False, "已有值不得被覆盖"
    assert qr2["highlight_directive"] == "高光"
    assert qr2["quality_inspector_mode"] == "safe"

    # 3) 空值防御：非法输入不抛异常
    TaskExecutor._ensure_quality_rules(None)
    TaskExecutor._ensure_quality_rules("bad")
    TaskExecutor._ensure_quality_rules({"quality_rules": "bad"})


def test_no_ghost_generate_quality_rules():
    """源码护栏：task_executor 不得再存在 generate_quality_rules 调用或定义（幽灵方法）。"""
    import inspect

    import core.task_executor as te
    src = inspect.getsource(te)
    assert ".generate_quality_rules(" not in src, "幽灵调用 generate_quality_rules 应已收口"
    assert "def generate_quality_rules" not in src, "幽灵定义 generate_quality_rules 不应存在"
    assert "_ensure_quality_rules" in src


def test_archive_failure_aborts_overwrite():
    """归档语义硬约束：旧版存在但归档失败 → 调用方必须中止覆盖，旧版不得丢失。"""
    tmp = tempfile.mkdtemp()
    try:
        pm = _make_ppm(tmp)
        # 首次写入成功
        assert pm.save_task_plan([{"id": 1}]) is True
        tp_path = pm._task_plan_path()
        old_content = tp_path.read_text(encoding="utf-8")

        # 故障注入：reflections_dir 被同名文件占位 → 归档必失败
        blocker = os.path.join(tmp, "blocker")
        with open(blocker, "w", encoding="utf-8") as f:
            f.write("x")
        pm.reflections_dir = type(pm.reflections_dir)(blocker)

        result = pm.save_task_plan([{"id": 2}])
        assert result is False, "归档失败必须中止覆盖（只增不改）"
        assert tp_path.read_text(encoding="utf-8") == old_content, "归档失败后旧版必须原样保留"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_commit_moves_bak_rollback_to_archive_dir():
    """commit 成功后旧版移入 system/backups/章节归档/第NNN章/，章节目录不留 .bak_rollback。"""
    tmp = tempfile.mkdtemp()
    try:
        pm = _make_ppm(tmp)
        from core.project_layout import ProjectLayout
        layout = ProjectLayout(tmp)

        chapter_dir = os.path.join(tmp, "02_章节", "第001章")
        os.makedirs(chapter_dir, exist_ok=True)
        text_path = os.path.join(chapter_dir, "正文.md")

        # 第一次提交（新建，无旧版）
        assert pm.commit_chapter_files([(text_path, "第一版正文")]) is True
        # 第二次提交（覆盖旧版 → 应归档）
        assert pm.commit_chapter_files([(text_path, "第二版正文")]) is True

        with open(text_path, encoding="utf-8") as f:
            assert f.read() == "第二版正文"

        # 章节目录无 .bak_rollback 残留
        for fname in os.listdir(chapter_dir):
            assert not fname.endswith(".bak_rollback"), f"章节目录不得残留回滚备份: {fname}"

        # 旧版已入归档目录（只增不改）
        archive_dir = layout.archive_dir(1)
        assert os.path.isdir(archive_dir), "旧版应归档到 system/backups/章节归档/第001章/"
        archived = os.listdir(archive_dir)
        assert archived, "归档目录应有旧版本文件"
        found_old = False
        for name in archived:
            p = os.path.join(archive_dir, name)
            with open(p, encoding="utf-8") as f:
                if f.read() == "第一版正文":
                    found_old = True
        assert found_old, "归档文件应保留第一版正文"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_save_chapter_record_authority_names():
    """章节记录命名收口：合成记录 → chapter_NNN.json，质量报告 → 质检报告.json。"""
    tmp = tempfile.mkdtemp()
    try:
        pm = _make_ppm(tmp)
        from core.project_layout import ProjectLayout
        layout = ProjectLayout(tmp)

        assert pm.save_chapter_record(5, {"note": "v1"}) is True
        assert pm.save_chapter_quality_report(5, {"score": 90}) is True

        chapter_dir = layout.chapter_dir(5)
        names = os.listdir(chapter_dir)
        assert os.path.basename(layout.chapter_json_path(5)) in names, "合成记录应写 chapter_005.json"
        assert os.path.basename(layout.chapter_quality_json_path(5)) in names, "质量报告应写 质检报告.json"
        assert not any(n.endswith("_合成记录.json") for n in names), "第三套命名已收口"
        assert not any(n.endswith("_质量报告.json") for n in names), "第三套命名已收口"

        # 覆盖写入走只增不改：旧版入 reflections
        assert pm.save_chapter_record(5, {"note": "v2"}) is True
        refl = os.listdir(pm.reflections_dir)
        assert any(n.startswith("chapter_record_") for n in refl), "覆盖前旧版应归档到 reflections/"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_backup_and_readiness_lists_use_authority_names():
    """源码护栏：auto_backup / check_recovery_readiness 清单必须用 ProjectLayout 权威名。"""
    import inspect

    import core.project_persistence_manager as ppm
    src = inspect.getsource(ppm)

    # 只扫两段清单块（避免误伤兜底分支里的合法文件名）
    def _list_block(marker):
        i = src.index(marker)
        j = src.index("]", i)
        return src[i:j]

    blocks = _list_block("files_to_backup = [") + _list_block("required_files = [")

    # 权威名必须在清单中
    for name in ['"system/character_states.json"', '"system/task_plan_state.json"',
                 '"system/setting_ledger.json"', '"system/project_meta.json"']:
        assert name in blocks, f"清单缺少权威名 {name}"
    # 旧错名不得再出现在清单中（带引号精确匹配，避免误伤复数形式）
    for bad in ['"system/character_state.json"', '"system/task_plan.json"',
                '"03_设定/setting_ledger.json"', '"project_meta.json"']:
        assert bad not in blocks, f"清单残留旧错名 {bad}"
    # 归属正确项保留
    assert '"03_设定/lore_index.json"' in blocks, "lore_index 归属 03_设定 正确，应保留"
    assert '"project_plan.json"' in blocks, "project_plan.json 在工程根正确，应保留"


def test_archive_before_overwrite_semantics():
    """_archive_before_overwrite 返回值语义：无旧版/归档成功 → True；归档失败 → False。"""
    tmp = tempfile.mkdtemp()
    try:
        pm = _make_ppm(tmp)
        from pathlib import Path
        target = Path(tmp) / "x.json"

        # 无旧版 → True
        assert pm._archive_before_overwrite(target) is True
        # 有旧版且归档成功 → True，reflections 留档
        target.write_text("old", encoding="utf-8")
        assert pm._archive_before_overwrite(target, prefix="t_") is True
        assert any(n.startswith("t_") for n in os.listdir(pm.reflections_dir))
        # 归档失败 → False
        blocker = os.path.join(tmp, "blocker2")
        with open(blocker, "w", encoding="utf-8") as f:
            f.write("x")
        pm.reflections_dir = type(pm.reflections_dir)(blocker)
        assert pm._archive_before_overwrite(target, prefix="t_") is False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
