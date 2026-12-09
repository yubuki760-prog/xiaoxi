"""P2 后段修复回归：设定总账单轨化 / project_state 双轨收口+只增不改 /
章节权威名 正文.md / 对账引擎异常不谎报 / 分段生成跳过留痕 / 版本内容判等。

对应缺陷（r5 轮）：
- setting_ledger 双轨并写并读（03_设定 与 system/ 各一份），消费方兜底再加一轨，三处口径漂移
- project_state 全局 task_tracking 单文件存多工程状态，覆盖写无归档
- 章节读写/断点检测仍用旧名 第{N:03d}章.txt，与 ProjectLayout.chapter_text_path（正文.md）漂移
- reconciliation_engine 异常兜底谎报 passed=True（对账失效被"通过"掩盖）
- chunked_generation_engine 段失败/空段静默跳过，无缺口汇总
- output_versioning.link_latest 用 st_size 字节判变更（同大小不同内容残留旧版）
"""
import inspect
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


# =====================================================================
# 1. 设定总账：单轨权威读 + 旧轨迁移回退 + 坏账降级
# =====================================================================

def test_setting_ledger_single_track_read_priority(tmp_path):
    """system/ 权威优先；仅旧轨时迁移回退；坏账（非 dict）一律 None。"""
    from core.setting_ledger_manager import get_ledger

    proj = tmp_path / "工程"
    (proj / "system").mkdir(parents=True)
    (proj / "03_设定").mkdir(parents=True)
    (proj / "system" / "setting_ledger.json").write_text(
        json.dumps({"setting_cards": [{"id": "权威轨"}]}, ensure_ascii=False), encoding="utf-8"
    )
    (proj / "03_设定" / "setting_ledger.json").write_text(
        json.dumps({"setting_cards": [{"id": "旧轨"}]}, ensure_ascii=False), encoding="utf-8"
    )
    data = get_ledger(str(proj))
    assert isinstance(data, dict)
    assert data["setting_cards"][0]["id"] == "权威轨", "system/ 单轨权威必须优先于旧轨"

    # 仅旧轨 → 迁移回退读取（历史工程兼容）
    legacy_only = tmp_path / "旧工程"
    (legacy_only / "03_设定").mkdir(parents=True)
    (legacy_only / "03_设定" / "setting_ledger.json").write_text(
        json.dumps({"setting_cards": [{"id": "旧轨回退"}]}, ensure_ascii=False), encoding="utf-8"
    )
    data2 = get_ledger(str(legacy_only))
    assert isinstance(data2, dict)
    assert data2["setting_cards"][0]["id"] == "旧轨回退"

    # 都没有 → None；坏账 → None（返回约定：调用方按 None 降级）
    assert get_ledger(str(tmp_path / "空工程")) is None
    bad = tmp_path / "坏账本"
    (bad / "system").mkdir(parents=True)
    (bad / "system" / "setting_ledger.json").write_text("[1, 2]", encoding="utf-8")
    assert get_ledger(str(bad)) is None


def test_setting_card_manager_writes_single_track(tmp_path):
    """写端单轨：总账只落 system/；03_设定 仅存人读资产（分层世界观设定.json 等）。"""
    from core.setting_card_manager import SettingCardManager

    proj = tmp_path / "工程"
    proj.mkdir()
    mgr = SettingCardManager(log_callback=None)
    ledger = {
        "setting_cards": [
            {"id": "c1", "name": "灵石体系", "card_type": "worldview",
             "detail": {"summary": "灵石为通用货币"}, "timeline": {"active_from_chapter": 1}},
        ],
        "surface_settings": ["表层设定"],
        "deep_settings": [],
        "writing_requirements": [],
        "user_rejections": [],
        "generation_policy": {},
    }
    result = mgr._persist_ledger(proj, ledger)
    assert result.get("success") is True

    assert (proj / "system" / "setting_ledger.json").is_file(), "总账必须单轨写入 system/"
    assert not (proj / "03_设定" / "setting_ledger.json").exists(), "03_设定 不得再写总账（单轨收口）"
    # 人读资产合法留 03_设定
    assert (proj / "03_设定" / "分层世界观设定.json").is_file()


# =====================================================================
# 2. project_state：权威路径 system/project_state.json + 只增不改归档 + 旧轨回退
# =====================================================================

def test_project_state_authoritative_path_and_archive():
    """PPM 保存项目状态落 system/project_state.json；覆盖前旧版归档 reflections/（只增不改）。"""
    from project_layout import ProjectLayout
    from project_persistence_manager import ProjectPersistenceManager

    tmp = tempfile.mkdtemp(prefix="p2_state_")
    try:
        ppm = ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)
        layout = ProjectLayout(tmp)

        assert ppm.save_project_state({"current_chapter": 1, "novel_name": "甲"})
        assert os.path.isfile(layout.project_state_path), "项目状态必须落 system/project_state.json（权威）"
        with open(layout.project_state_path, encoding="utf-8") as f:
            assert json.load(f)["novel_name"] == "甲"

        # 第二次保存触发只增不改：旧版必须归档，不得静默覆盖
        assert ppm.save_project_state({"current_chapter": 2, "novel_name": "乙"})
        refl = os.path.join(tmp, "system", "reflections")
        archives = [n for n in os.listdir(refl) if n.startswith("project_state_")] if os.path.isdir(refl) else []
        assert archives, "覆盖前旧版必须归档到 system/reflections/（只增不改）"
        # 归档内容是被覆盖前的旧版
        with open(os.path.join(refl, archives[0]), encoding="utf-8") as f:
            assert json.load(f)["novel_name"] == "甲"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_project_state_dual_track_paths_and_legacy_load():
    """psm 路径解析：工程可解析→system/project_state.json；load 旧轨回退读取历史状态。"""
    # 包限定导入（core.*）：与生产消费方同一模块实例；顶层导入会绕过包初始化，
    # 使 load_state 内部相对导入失效（历史坑）。
    from core.project_state_manager import STATE_STORAGE_DIR, ProjectStateManager

    tmp = tempfile.mkdtemp(prefix="p2_psm_")
    proj = os.path.join(tmp, "旧工程X")
    os.makedirs(os.path.join(proj, "system"), exist_ok=True)
    psm = ProjectStateManager.get_instance()
    legacy_name = "project_旧工程X.json"
    legacy_file = os.path.join(str(STATE_STORAGE_DIR), legacy_name)
    created_legacy = False
    try:
        # 权威路径解析：工程目录可解析 → {root}/system/project_state.json
        assert psm._state_file_path(proj).endswith(os.path.join("system", "project_state.json"))
        # 历史兼容路径（仅供 load 回退读）
        assert psm._legacy_state_file_path(proj) == legacy_file

        # 旧轨存在、权威轨缺失 → load_state 走迁移回退读取
        os.makedirs(str(STATE_STORAGE_DIR), exist_ok=True)
        with open(legacy_file, "w", encoding="utf-8") as f:
            json.dump({"project_id": proj, "novel_name": "旧轨小说", "current_chapter": 7}, f, ensure_ascii=False)
        created_legacy = True
        assert psm.load_state(proj) is True, "旧轨状态必须可迁移回退读取"
        assert psm.get_state().current_chapter == 7, "旧轨状态内容必须真实恢复"
    finally:
        if created_legacy and os.path.exists(legacy_file):
            os.remove(legacy_file)
        shutil.rmtree(tmp, ignore_errors=True)


# =====================================================================
# 3. 章节权威名：正文.md（ProjectLayout.chapter_text_path 唯一名）
# =====================================================================

def test_chapter_text_authoritative_name_guard(tmp_path):
    """章节正文权威名为 正文.md：布局权威 + 写盘/断点检测源码护栏。"""
    from project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    assert os.path.basename(layout.chapter_text_path(5)) == "正文.md", "章节正文权威名必须为 正文.md"

    import core.ai_controller as ac
    import core.chapter_generator as cg
    import core.project_layout as pl
    cg_src = inspect.getsource(cg)
    layout_src = inspect.getsource(pl)
    resume_src = inspect.getsource(ac.AIController._get_last_completed_chapter)
    # 写盘目标必须用权威名
    assert '"正文.md"' in cg_src, "chapter_generator 写盘必须使用权威名 正文.md"
    assert "第{ch['chapter']:03d}章.txt" in cg_src, "导出命名含章号（导出目录多章唯一，非工程内权威名）"
    # 断点顺延已随 AIController 拆分迁移；直接检查真实方法，避免绑定旧文件路径。
    assert "last_written_chapter" in resume_src, "断点顺延检测必须复用 project_layout.last_written_chapter"
    assert "def chapter_body_path" in layout_src, "最大已写章号判定必须复用 chapter_body_path"
    assert '"正文.md"' in layout_src, "正文路径权威实现必须认 正文.md（旧名仅回退）"

    class _EmptyProgress:
        def get_completed_chapters(self, _task_id):
            return 0

    class _Host:
        progress_tracker = _EmptyProgress()

    project_dir = tmp_path / "断点工程"
    chapter_dir = project_dir / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    plan = {"task_id": "task-1", "project_dir": str(project_dir)}
    get_last = ac.AIController._get_last_completed_chapter
    assert get_last(_Host(), plan) == 0
    (chapter_dir / "chapter_01.txt").write_text("这是章节大纲，不是正文。", encoding="utf-8")
    assert get_last(_Host(), plan) == 0, "只有大纲时不得据此顺延"
    (chapter_dir / "正文.md").write_text("这是已经写入的章节正文。", encoding="utf-8")
    assert get_last(_Host(), plan) == 1, "权威正文存在时必须识别为已写章节"


# =====================================================================
# 4. 对账引擎：异常不得谎报"通过"
# =====================================================================

class _BoomContent:
    """`in` 运算即抛异常的 content，用于制造对账异常路径。"""

    def __contains__(self, item):
        msg = "对账内容运算异常"
        raise RuntimeError(msg)


def test_reconciliation_exception_not_reported_pass():
    """reconcile / check_content_consistency 异常降级必须显式 checked=False，不得谎报通过。"""
    from core.reconciliation_engine import ReconciliationEngine

    eng = ReconciliationEngine(log_callback=None)

    res = eng.reconcile(_BoomContent(), settings={"e": {"name": "实体", "attr": "值"}})
    assert res["passed"] is False, "异常不得谎报 passed=True"
    assert res.get("checked") is False
    assert res.get("error"), "降级结果必须显式给出 error 留痕"

    res2 = eng.check_content_consistency(
        _BoomContent(), world_state={"characters": {"主角": {"personality": "坚毅"}}}
    )
    assert res2["consistent"] is False, "异常不得谎报 consistent=True"
    assert res2.get("checked") is False
    assert res2.get("error")

    # 无设定可对比 → 通过是合法语义（非谎报）
    assert eng.reconcile("正文", settings=None)["passed"] is True


# =====================================================================
# 5. 分段生成：跳过段必须留痕汇总（禁止静默少段交付）
# =====================================================================

def test_chunked_skip_trace_and_summary():
    """段失败/空段不得静默跳过：逐段留痕 + last_report 缺口汇总。"""
    from core.chunked_generation_engine import ChunkedGenerationEngine

    logs = []
    eng = ChunkedGenerationEngine(log_callback=lambda msg=None, *a, **k: logs.append(str(msg)))

    def gen(idx, words, ctx):
        if idx == 2:
            msg = "第二段炸了"
            raise RuntimeError(msg)
        if idx == 3:
            return ""
        return "甲" * 10

    out = eng.generate_long_text(3800, gen)  # 1500+1500+800 → 3 段
    assert out == "甲" * 10  # 仅第一段成功拼接

    rep = eng.last_report
    assert rep["total"] == 3
    assert rep["ok"] == 1
    assert rep["failed"] == 1
    assert rep["failed_chunks"] == [2]
    assert rep["empty"] == 1
    assert rep["empty_chunks"] == [3]
    assert rep["complete"] is False, "缺段结果不得标记完整"

    joined = " ".join(logs)
    assert "第2段失败" in joined, "失败段必须逐段留痕"
    assert "返回空文本" in joined, "空段必须留痕（字数缺口）"
    assert "不完整" in joined, "尾部必须汇总缺口"

    # 全段成功 → complete=True 且无缺口
    ok_eng = ChunkedGenerationEngine(log_callback=lambda msg=None, *a, **k: None)
    ok_eng.generate_long_text(3000, lambda i, w, c: "乙" * 5)
    assert ok_eng.last_report["complete"] is True
    assert ok_eng.last_report["ok"] == 2


# =====================================================================
# 6. 版本输出：内容判等走实质摘要（回归 st_size 字节判变更）
# =====================================================================

def test_output_versioning_same_size_content_change(tmp_path):
    """同大小不同内容必须更新 latest（st_size 判等会残留旧版）。"""
    from core.output_versioning import write_versioned_text

    base = tmp_path / "out.txt"
    write_versioned_text("AAAA", base, "run1")
    assert base.read_text(encoding="utf-8") == "AAAA"

    # 同为 4 字节、内容不同 → latest 必须更新为新内容
    write_versioned_text("BBBB", base, "run2")
    assert base.read_text(encoding="utf-8") == "BBBB", "同大小不同内容不得误判相同而残留旧版"

    # 相同内容重链幂等：不破坏 latest
    write_versioned_text("BBBB", base, "run3")
    assert base.read_text(encoding="utf-8") == "BBBB"


def test_sequence_counter_corruption_does_not_overwrite_versions(tmp_path, capsys):
    from core.output_versioning import VersionedOutputManager

    first_mgr = VersionedOutputManager(tmp_path, naming="sequence")
    first = first_mgr.write("旧版本", "out.txt")
    (tmp_path / ".version_meta" / "_sequence.json").write_text("{坏JSON", encoding="utf-8")

    recovered_mgr = VersionedOutputManager(tmp_path, naming="sequence")
    second = recovered_mgr.write("新版本", "out.txt")

    assert first["timestamped"] != second["timestamped"]
    assert Path(first["timestamped"]).read_text(encoding="utf-8") == "旧版本"
    assert Path(second["timestamped"]).read_text(encoding="utf-8") == "新版本"
    assert "序列状态不可读或无效" in capsys.readouterr().out


def test_sequence_ids_remain_contiguous(tmp_path):
    from core.output_versioning import VersionedOutputManager

    mgr = VersionedOutputManager(tmp_path, naming="sequence")
    first = mgr.write("一", "out.txt")
    second = mgr.write("二", "out.txt")

    assert first["run_id"] == "v000001"
    assert second["run_id"] == "v000002"


def test_output_read_io_failure_is_not_silent(tmp_path, monkeypatch, capsys):
    from core.output_versioning import VersionedOutputManager

    mgr = VersionedOutputManager(tmp_path)
    latest = tmp_path / "out.txt"
    latest.write_text("内容", encoding="utf-8")
    original_read_text = type(latest).read_text

    def fail_latest_read(self, *args, **kwargs):
        if self == latest:
            raise OSError("文件被占用")
        return original_read_text(self, *args, **kwargs)

    monkeypatch.setattr(type(latest), "read_text", fail_latest_read)
    assert mgr.read_latest("out.txt") is None
    assert "读取失败" in capsys.readouterr().out


def test_cleanup_reports_delete_failure(tmp_path, monkeypatch, capsys):
    from core.output_versioning import VersionedOutputManager

    mgr = VersionedOutputManager(tmp_path)
    old = tmp_path / "out_old.txt"
    new = tmp_path / "out_new.txt"
    old.write_text("旧", encoding="utf-8")
    new.write_text("新", encoding="utf-8")
    old_time = time.time() - 10 * 86400
    os.utime(old, (old_time, old_time))
    original_unlink = type(old).unlink

    def fail_old_unlink(self, *args, **kwargs):
        if self == old:
            raise PermissionError("文件被占用")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(type(old), "unlink", fail_old_unlink)
    result = mgr.cleanup("out.txt", keep=1)

    assert result["deleted"] == 0
    assert result.get("failed") == ["out_old.txt"]
    assert old.exists()
    assert "清理失败" in capsys.readouterr().out


def test_invalid_metadata_shape_does_not_abort_version_list(tmp_path, capsys):
    from core.output_versioning import VersionedOutputManager

    mgr = VersionedOutputManager(tmp_path)
    (tmp_path / "out_bad.txt").write_text("内容", encoding="utf-8")
    (tmp_path / ".version_meta" / "bad.json").write_text("[]", encoding="utf-8")

    versions = mgr.list_versions("out.txt")

    assert [item["run_id"] for item in versions] == ["bad"]
    assert versions[0]["metadata"] is None
    assert "元数据结构无效" in capsys.readouterr().out
