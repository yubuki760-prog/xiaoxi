"""B1/B2.2 工程完整性契约回归（50w 工程文件缺口补全批次，2026-12-02）。

覆盖缺口：
1. project_plan.json 必含 project_name/genre/total_words/status（save_plan 收口规范化 + created/updated）
2. plan_history 历史归位 system/backups/plan_history（不再散落工程根）
3. revision_snapshots 快照归位 system/backups/revision_snapshots
4. 工程目录树必含 logs/（ProjectLayout.ensure_base_tree 权威树）
5. _log 兜底镜像写工程 logs/ai_controller_fallback.log
6. 章节落盘订阅方镜像 04_正文/第NNN章.md + 聚合 05_笔记 三件（评分记录/批注总览/卷总结）
7. tools/project_integrity_check.py 新工具自身回归（合格工程 PASS / 半残工程 FAIL / --fix 迁移归位）
8. 结构审查小批回归（2026-12-02）：错误消息/迁移记录路径正斜杠统一（_norm）；编号撞车前缀由
   AUTHORITATIVE_ROOT_DIRS 单源推导（00_ 前缀计撞车、非权威前缀不计）
"""
import importlib.util
import json
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from core.ai_controller_helpers import AIControllerHelperMixin
from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber
from core.novel_revision_manager import NovelRevisionManager
from core.project_layout import ProjectLayout
from core.project_plan_builder import ProjectPlanBuilder

_TOOL_PATH = os.path.join(_ROOT, "tools", "project_integrity_check.py")


def _load_checker():
    spec = importlib.util.spec_from_file_location("project_integrity_check", _TOOL_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_project(base, *, name="都市_作品_abc123def456", with_logs=True,
                  with_readme=True, plan_fields=True, body_chars=1200,
                  body=True, stubs=True, manuscript=None):
    """构造工程夹具：返回工程目录。manuscript=None 时跟随 body。"""
    proj = os.path.join(base, name)
    for sub in ("01_大纲", "02_章节", "03_设定", "04_正文"):
        os.makedirs(os.path.join(proj, sub), exist_ok=True)
    if with_logs:
        os.makedirs(os.path.join(proj, "logs"), exist_ok=True)
    if with_readme:
        with open(os.path.join(proj, "README_项目说明.txt"), "w", encoding="utf-8") as f:
            f.write("# 测试创作项目\n- 题材：都市\n")
    plan = {"title": "测试书", "chapter_count": 2, "words_per_chapter": 3000}
    if plan_fields:
        plan.update({"project_name": "测试书", "genre": "都市",
                     "total_words": 6000, "status": "planned"})
    with open(os.path.join(proj, "project_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False)
    chap = os.path.join(proj, "02_章节", "第001章")
    os.makedirs(chap, exist_ok=True)
    if stubs:
        with open(os.path.join(chap, "chapter_01.txt"), "w", encoding="utf-8") as f:
            f.write("第一章 楔子\n\n主角出场。\n")
    if body:
        with open(os.path.join(chap, "正文.md"), "w", encoding="utf-8") as f:
            f.write("# 第001章\n\n" + "正文内容。" * (body_chars // 5))
    write_manuscript = body if manuscript is None else manuscript
    if write_manuscript:
        with open(os.path.join(proj, "04_正文", "第001章.md"), "w", encoding="utf-8") as f:
            f.write("# 第001章\n\n" + "正文内容。" * (body_chars // 5))
    return proj


# ────────────────────────── 1. project_plan 关键字段规范化 ──────────────────────────

def test_save_plan_normalizes_identity_fields(tmp_path):
    builder = ProjectPlanBuilder()
    builder.save_plan({"title": "测试书", "chapter_count": 3, "words_per_chapter": 3000},
                      str(tmp_path))
    with open(os.path.join(str(tmp_path), "project_plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    assert plan["project_name"] == "测试书"
    assert plan["genre"] == "通用"
    assert plan["total_words"] == 9000
    assert plan["status"] == "planned"
    assert plan.get("created")
    assert plan.get("updated")


def test_save_plan_keeps_existing_identity_fields(tmp_path):
    builder = ProjectPlanBuilder()
    builder.save_plan({"project_name": "既有名", "genre": "悬疑",
                       "total_words": 12345, "status": "writing"},
                      str(tmp_path))
    with open(os.path.join(str(tmp_path), "project_plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    assert plan["project_name"] == "既有名"
    assert plan["genre"] == "悬疑"
    assert plan["total_words"] == 12345
    assert plan["status"] == "writing"


# ────────────────────────── 2. plan_history 归位 system/backups ──────────────────────────

def test_save_plan_history_lands_in_system_backups(tmp_path):
    builder = ProjectPlanBuilder()
    builder.save_plan({"title": "测试书"}, str(tmp_path))
    builder.save_plan({"title": "测试书", "status": "writing"}, str(tmp_path))
    hist = os.path.join(str(tmp_path), "system", "backups", "plan_history")
    assert os.path.isdir(hist), "plan_history 应归位 system/backups/plan_history"
    assert any(f.startswith("plan_v") for f in os.listdir(hist))
    assert not os.path.exists(os.path.join(str(tmp_path), "plan_history")), \
        "工程根不得再散落 plan_history"


# ────────────────────────── 3. revision_snapshots 归位 system/backups ──────────────────────────

def test_revision_snapshot_lands_in_system_backups(tmp_path):
    mgr = NovelRevisionManager()
    path = mgr.snapshot_data({"spec": "x"}, str(tmp_path), "setting_spec")
    assert path, "快照应成功返回路径"
    assert os.path.isfile(path)
    norm = path.replace("\\", "/")
    assert "/system/backups/revision_snapshots/" in norm, \
        f"快照应归位 system/backups/revision_snapshots，实际: {norm}"
    assert not os.path.exists(os.path.join(str(tmp_path), "revision_snapshots")), \
        "工程根不得再散落 revision_snapshots"


# ────────────────────────── 4. 工程目录树含 logs/ ──────────────────────────

def test_full_tree_creates_logs_dir(tmp_path):
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_full_tree({"total_chapters": 3})
    assert os.path.isdir(os.path.join(str(tmp_path), "logs"))


# ────────────────────────── 5. 兜底日志镜像进工程 ──────────────────────────

class _StubController(AIControllerHelperMixin):
    def __init__(self, project_dir):
        self.current_project_dir = project_dir
        self.log_callback = None
        self.project_id = "test"


def test_fallback_log_mirrors_into_project(tmp_path, monkeypatch):
    import core.paths as paths_mod
    monkeypatch.setattr(paths_mod, "DEFAULT_SAVE_DIR", str(tmp_path / "global"))
    proj = str(tmp_path / "proj")
    os.makedirs(proj, exist_ok=True)
    _StubController(proj)._log("缺口补全镜像测试")
    mirrored = os.path.join(proj, "logs", "ai_controller_fallback.log")
    assert os.path.isfile(mirrored)
    with open(mirrored, encoding="utf-8") as f:
        assert "缺口补全镜像测试" in f.read()


def test_fallback_log_without_project_writes_global_only(tmp_path, monkeypatch):
    import core.paths as paths_mod
    monkeypatch.setattr(paths_mod, "DEFAULT_SAVE_DIR", str(tmp_path / "global"))
    _StubController("")._log("无工程不应崩溃")
    assert os.path.isfile(os.path.join(str(tmp_path / "global"), "logs", "ai_controller_fallback.log"))


# ────────────────────────── 6. 订阅方镜像正文 + 聚合笔记 ──────────────────────────

def test_subscriber_syncs_manuscript_and_notes(tmp_path):
    proj = _make_project(str(tmp_path), name="都市_作品_sub00sub00sub",
                         body=False, stubs=False, manuscript=False)
    vol_path = os.path.join(proj, "01_大纲", "volume_01_outline.json")
    with open(vol_path, "w", encoding="utf-8") as f:
        json.dump({"volume_num": 1, "volume_summary": "第一卷概要：主角初入江湖。"}, f, ensure_ascii=False)

    sub = ChapterPersistenceSubscriber(proj)
    ok = sub.on_chapter_generated(
        chapter_num=1,
        content="这是第一章正文，主角在雨夜醒来。" * 30,
        content_summary="主角雨夜醒来，卷入谜案。",
        title="第一章 雨夜",
    )
    assert ok, "六件套落盘应成功"

    # 04_正文 镜像（发布插件消费位）
    manuscript = os.path.join(proj, "04_正文", "第001章.md")
    assert os.path.isfile(manuscript), "落盘成功后应镜像 04_正文/第001章.md"
    with open(manuscript, encoding="utf-8") as f:
        assert "主角在雨夜醒来" in f.read()

    # 05_笔记 三件聚合
    notes = os.path.join(proj, "05_笔记")
    score_path = os.path.join(notes, "评分记录.json")
    assert os.path.isfile(score_path), "应聚合 05_笔记/评分记录.json"
    with open(score_path, encoding="utf-8") as f:
        records = json.load(f)
    assert isinstance(records, list) and records, "评分记录应为非空列表"
    assert records[-1].get("chapter_num") == 1

    overview = os.path.join(notes, "批注总览.md")
    assert os.path.isfile(overview), "应聚合 05_笔记/批注总览.md"
    with open(overview, encoding="utf-8") as f:
        assert "第1章" in f.read() or "第001章" in f.read()

    vol_summary = os.path.join(notes, "卷总结_01.md")
    assert os.path.isfile(vol_summary), "应镜像 05_笔记/卷总结_01.md"
    with open(vol_summary, encoding="utf-8") as f:
        assert "第一卷概要" in f.read()


# ────────────────────────── 7. B2.2 检查工具自身回归 ──────────────────────────

def test_checker_passes_complete_project(tmp_path):
    checker = _load_checker()
    proj = _make_project(str(tmp_path))
    report = checker.check_project(proj)
    assert report["ok"], report["errors"]
    assert not report["errors"]


def test_checker_flags_semiparished_project(tmp_path):
    checker = _load_checker()
    proj = _make_project(str(tmp_path), name="半残_作品_fff000fff000",
                         with_logs=False, plan_fields=False,
                         body=False, body_chars=100)
    report = checker.check_project(proj)
    assert not report["ok"]
    codes = {e["code"] for e in report["errors"]}
    assert "E_NO_LOGS_DIR" in codes
    assert "E_PLAN_FIELDS" in codes
    assert "E_NO_BODY" in codes


def test_checker_flags_short_body_and_bad_naming(tmp_path):
    checker = _load_checker()
    proj = _make_project(str(tmp_path), name="badname",
                         body=True, body_chars=100)
    report = checker.check_project(proj)
    codes = {e["code"] for e in report["errors"]}
    assert "E_PROJECT_NAME" in codes
    assert "E_SHORT_BODY" in codes


def test_checker_flags_missing_readme_and_few_dirs(tmp_path):
    checker = _load_checker()
    proj = os.path.join(str(tmp_path), "都市_作品_few0few0few0")
    for sub in ("01_大纲", "02_章节"):
        os.makedirs(os.path.join(proj, sub), exist_ok=True)
    os.makedirs(os.path.join(proj, "logs"), exist_ok=True)
    report = checker.check_project(proj)
    codes = {e["code"] for e in report["errors"]}
    assert "E_NO_README" in codes
    assert "E_TOO_FEW_DIRS" in codes
    warn_codes = {w["code"] for w in report.get("warnings", [])}
    assert "E_NO_OUTLINE" in warn_codes, "空 01_大纲 应给 E_NO_OUTLINE 警告"


def test_checker_flags_manuscript_gap(tmp_path):
    checker = _load_checker()
    # 02_章节 有正文但 04_正文 未镜像 → E_NO_MANUSCRIPT
    proj = _make_project(str(tmp_path), name="都市_作品_gap00gap00ga",
                         body=True, manuscript=False)
    report = checker.check_project(proj)
    codes = {e["code"] for e in report["errors"]}
    assert "E_NO_MANUSCRIPT" in codes


def test_checker_fix_migrates_foreign_dirs(tmp_path):
    checker = _load_checker()
    proj = _make_project(str(tmp_path), name="都市_作品_fix00fix00fx")
    # 注入外来目录（含编号撞车 05_宣传 vs 05_笔记、03_设定杂项）
    for rel, fname in [("00_封面", "cover.png"), ("05_宣传", "promo.md"),
                       ("revision_snapshots", "x.json"), ("plan_history", "plan_v001.json")]:
        d = os.path.join(proj, rel)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, fname), "w", encoding="utf-8") as f:
            f.write("x")
    junk = os.path.join(proj, "03_设定", "杂七杂八")
    os.makedirs(junk, exist_ok=True)
    with open(os.path.join(junk, "note.txt"), "w", encoding="utf-8") as f:
        f.write("x")

    before = checker.check_project(proj)
    before_codes = {e["code"] for e in before["errors"]}
    assert "E_FOREIGN_DIR" in before_codes
    assert "E_NUMBER_COLLISION" in before_codes
    assert "E_SETTING_JUNK" in before_codes
    assert not before["ok"]

    assert checker.main([proj, "--fix"]) == 0, "--fix 迁移后工程应复检通过"

    # 只移不删：全部归位到权威位
    assert os.path.isfile(os.path.join(proj, "07_素材", "封面", "cover.png"))
    assert os.path.isfile(os.path.join(proj, "07_素材", "宣传", "promo.md"))
    assert os.path.isfile(os.path.join(proj, "system", "backups", "revision_snapshots", "x.json"))
    assert os.path.isfile(os.path.join(proj, "system", "backups", "plan_history", "plan_v001.json"))
    assert os.path.isfile(os.path.join(proj, "99_备份", "外来目录归档", "杂七杂八", "note.txt"))
    # 原位清除
    for rel in ("00_封面", "05_宣传", "revision_snapshots", "plan_history"):
        assert not os.path.exists(os.path.join(proj, rel)), f"{rel} 原位应清除"
    assert not os.path.exists(os.path.join(proj, "03_设定", "杂七杂八"))
    # 迁移留痕
    assert os.path.isfile(os.path.join(proj, "system", "外来目录迁移记录.json"))


def test_checker_cli_exit_codes(tmp_path):
    checker = _load_checker()
    good = _make_project(str(tmp_path), name="都市_作品_good00good00")
    bad = _make_project(str(tmp_path), name="都市_作品_bad000bad000",
                        with_logs=False, body=False)
    assert checker.main([good]) == 0
    assert checker.main([bad]) == 1


def test_checker_help_short_circuits_before_fix(monkeypatch, capsys):
    checker = _load_checker()

    def forbidden_report(*args, **kwargs):
        raise AssertionError("help 不得进入 fix/check 流程")

    monkeypatch.setattr(checker, "_report_one", forbidden_report)
    assert checker.main(["some-project", "--fix", "--help"]) == 0
    assert "用法:" in capsys.readouterr().out
    assert checker.main(["-h"]) == 0


def test_checker_missing_path_is_structured_error(tmp_path, capsys):
    checker = _load_checker()
    missing = str(tmp_path / "missing-project")
    assert checker.main([missing]) == 1
    output = capsys.readouterr().out
    assert "E_PROJECT_NOT_FOUND" in output
    assert os.path.abspath(missing) in output

    report = checker.check_project(missing)
    assert not report["ok"]
    assert [e["code"] for e in report["errors"]] == ["E_PROJECT_NOT_FOUND"]


def test_missing_path_with_fix_never_calls_fix(tmp_path, monkeypatch, capsys):
    checker = _load_checker()
    missing = str(tmp_path / "missing-project")
    direct = checker.fix_project(missing)
    assert direct["moved"] == []
    assert direct["errors"][0]["code"] == "E_PROJECT_NOT_FOUND"
    assert not os.path.exists(missing)

    def forbidden_fix(path):
        raise AssertionError("无效路径不得进入 --fix 迁移")

    monkeypatch.setattr(checker, "fix_project", forbidden_fix)
    assert checker.main([missing, "--fix"]) == 1
    assert "E_PROJECT_NOT_FOUND" in capsys.readouterr().out


def test_checker_no_args_keeps_usage_exit_one(capsys):
    checker = _load_checker()
    assert checker.main([]) == 1
    assert "用法:" in capsys.readouterr().out


# ────────────── 8. 结构审查小批回归（路径口径 + 编号撞车单源推导） ──────────────

def test_checker_msg_and_migration_log_use_forward_slash(tmp_path):
    """E_FOREIGN_DIR 消息权威位与迁移记录 from/to 统一正斜杠（显示层 _norm 同口径）。"""
    checker = _load_checker()
    proj = _make_project(str(tmp_path), name="都市_作品_slash00slash")
    os.makedirs(os.path.join(proj, "05_宣传"), exist_ok=True)
    with open(os.path.join(proj, "05_宣传", "promo.md"), "w", encoding="utf-8") as f:
        f.write("x")

    report = checker.check_project(proj)
    foreign = [e for e in report["errors"] if e["code"] == "E_FOREIGN_DIR"]
    assert foreign, "05_宣传 应报 E_FOREIGN_DIR"
    for e in foreign:
        assert "\\" not in e["msg"], f"错误消息不得混用反斜杠: {e['msg']}"

    checker.main([proj, "--fix"])
    with open(os.path.join(proj, "system", "外来目录迁移记录.json"), encoding="utf-8") as f:
        log = json.load(f)
    assert log, "迁移记录不应为空"
    for rec in log:
        assert "\\" not in rec["from"], f"迁移记录 from 应正斜杠: {rec}"
        assert "\\" not in rec["to"], f"迁移记录 to 应正斜杠: {rec}"


def test_number_collision_derived_from_authoritative_prefixes(tmp_path):
    """编号撞车前缀 = 权威目录 NN_ 前缀单源推导：00_ 撞 00_世界管理 计撞车；非权威前缀不计。"""
    checker = _load_checker()
    proj = _make_project(str(tmp_path), name="都市_作品_col000col000")
    for rel in ("00_封面", "88_杂项"):
        os.makedirs(os.path.join(proj, rel), exist_ok=True)
        with open(os.path.join(proj, rel, "x.txt"), "w", encoding="utf-8") as f:
            f.write("x")

    report = checker.check_project(proj)
    collisions = [e["msg"] for e in report["errors"] if e["code"] == "E_NUMBER_COLLISION"]
    assert any("00_封面" in m for m in collisions), "00_封面 与 00_世界管理 撞号应计撞车"
    assert not any("88_杂项" in m for m in collisions), "88_杂项 无权威同号不应计撞车"
