"""第五轮缺陷修复回归测试。

覆盖：
  D16 _atomic_write 兜底分支 tmp 清理
  D17-D20 版本号硬编码（规则第19条）
  D21 state_dirty 改为列表追加（只增不改）
  D22 落盘成功后自动推进 project_state.current_chapter
  D23 commit_chapter_files 失败后 mark_state_dirty
  D24 thermal_log 后缀统一为 .jsonl
"""
import json
import os
import shutil
import sys
import tempfile
from typing import ClassVar

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _make_ppm(tmp):
    from project_persistence_manager import ProjectPersistenceManager
    return ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)


def test_atomic_write_no_tmp_leak_on_success():
    """D16：_atomic_write 成功后无 tmp 文件残留。"""
    import project_persistence_manager as ppm_mod
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)
        test_path = os.path.join(tmp, "system", "test_atomic.json")
        os.makedirs(os.path.dirname(test_path), exist_ok=True)

        # safe_utils 分支
        assert ppm._atomic_write(__import__("pathlib").Path(test_path), {"ok": True}) is True
        assert os.path.isfile(test_path)
        assert not os.path.exists(test_path + ".tmp"), "safe_utils 分支成功后不应有 tmp 残留"

        # 兜底分支（临时禁用 safe_utils —— C1 批2b-ii 后 _atomic_write 委托
        # core.atomic_write 统一实现，写开关归属 ppm 实际调用的 write_json_atomic 所在模块）
        aw_mod = sys.modules[ppm_mod.write_json_atomic.__module__]
        old_has = aw_mod._HAS_SAFE_UTILS
        aw_mod._HAS_SAFE_UTILS = False
        try:
            test_path2 = os.path.join(tmp, "system", "test_atomic2.json")
            assert ppm._atomic_write(__import__("pathlib").Path(test_path2), {"ok2": True}) is True
            assert os.path.isfile(test_path2)
            assert not os.path.exists(test_path2 + ".tmp"), "兜底分支成功后不应有 tmp 残留"
        finally:
            aw_mod._HAS_SAFE_UTILS = old_has

        # 全目录无 .tmp 残留
        for _root, _dirs, files in os.walk(tmp):
            for f in files:
                assert not f.endswith(".tmp"), f"不应有 .tmp 残留: {f}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_version_numbers_hardcoded():
    """D17-D20：版本号应硬编码具体值，不引用 self.VERSION。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)

        # 1. project_state
        ppm.save_project_state({"current_chapter": 1})
        state_path = os.path.join(tmp, "system", "project_state.json")
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
        assert state["_persistence_version"] == "1.0.0"
        assert isinstance(state["_persistence_version"], str)

        # 2. task_plan
        ppm.save_task_plan([{"id": "t1", "chapter_num": 1, "status": "completed"}])
        tp_path = os.path.join(tmp, "system", "task_plan_state.json")
        with open(tp_path, encoding="utf-8") as f:
            tp = json.load(f)
        assert tp["_schema_version"] == "1.0.0"

        # 3. project_meta
        ppm.save_project_meta({"name": "测试"})
        meta_path = os.path.join(tmp, "system", "project_meta.json")
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        assert meta["_persistence_version"] == "1.0.0"

        # 4. state_dirty
        ppm.mark_state_dirty({"op": "test_op", "payload": {}})
        dirty_path = os.path.join(tmp, "system", "state_dirty.json")
        with open(dirty_path, encoding="utf-8") as f:
            dirty = json.load(f)
        assert dirty["_schema_version"] == "1.0.0"

        # 验证：修改 PPM 的 VERSION 后，新写入的版本号不会变（硬编码）
        old_ver = ppm.VERSION
        try:
            ppm.VERSION = "99.99.99"
            ppm.save_project_state({"current_chapter": 2})
            with open(state_path, encoding="utf-8") as f:
                state2 = json.load(f)
            assert state2["_persistence_version"] == "1.0.0", \
                f"版本号应硬编码，不应随 self.VERSION 变化: {state2['_persistence_version']}"
        finally:
            ppm.VERSION = old_ver
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_state_dirty_append_only():
    """D21：mark_state_dirty 应追加不覆盖，多条操作都保留。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)

        # 连续标记 3 个不同的 dirty 操作
        ppm.mark_state_dirty({"op": "op_a", "payload": {"n": 1}})
        ppm.mark_state_dirty({"op": "op_b", "payload": {"n": 2}})
        ppm.mark_state_dirty({"op": "op_c", "payload": {"n": 3}})

        # 读文件验证：应有 3 条操作
        dirty_path = os.path.join(tmp, "system", "state_dirty.json")
        with open(dirty_path, encoding="utf-8") as f:
            data = json.load(f)
        assert "ops" in data
        assert len(data["ops"]) == 3, f"应有 3 条操作，实际: {len(data['ops'])}"
        assert data["ops"][0]["op"] == "op_a"
        assert data["ops"][1]["op"] == "op_b"
        assert data["ops"][2]["op"] == "op_c"
        assert data["ops"][0]["payload"]["n"] == 1
        assert data["ops"][2]["payload"]["n"] == 3

        # replay 逐条重放
        results = []
        def handler_a(payload):
            results.append(("a", payload))
            return True
        def handler_b(payload):
            results.append(("b", payload))
            return True
        def handler_c(payload):
            results.append(("c", payload))
            return True

        ok = ppm.replay_dirty_state({
            "op_a": handler_a,
            "op_b": handler_b,
            "op_c": handler_c,
        })
        assert ok is True
        assert len(results) == 3
        assert results[0][0] == "a"
        assert results[1][0] == "b"
        assert results[2][0] == "c"

        # 全部成功后 dirty 文件应被删除
        assert not os.path.exists(dirty_path), "全部重放成功后 state_dirty.json 应被删除"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_state_dirty_partial_success():
    """D21：部分重放成功时，失败的操作应保留。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)

        ppm.mark_state_dirty({"op": "op_ok", "payload": {"id": 1}})
        ppm.mark_state_dirty({"op": "op_fail", "payload": {"id": 2}})
        ppm.mark_state_dirty({"op": "op_ok2", "payload": {"id": 3}})

        ok_count = {"n": 0}
        def ok_handler(payload):
            ok_count["n"] += 1
            return True
        def fail_handler(payload):
            return False

        ok = ppm.replay_dirty_state({
            "op_ok": ok_handler,
            "op_fail": fail_handler,
            "op_ok2": ok_handler,
        })
        assert ok is False
        assert ok_count["n"] == 2

        # 失败的操作应保留
        dirty_path = os.path.join(tmp, "system", "state_dirty.json")
        with open(dirty_path, encoding="utf-8") as f:
            data = json.load(f)
        assert len(data["ops"]) == 1
        assert data["ops"][0]["op"] == "op_fail"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_state_dirty_legacy_format():
    """D21：兼容旧格式（单条 dict）的 state_dirty。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)

        # 手动写入旧格式（单条）
        dirty_path = os.path.join(tmp, "system", "state_dirty.json")
        os.makedirs(os.path.dirname(dirty_path), exist_ok=True)
        with open(dirty_path, "w", encoding="utf-8") as f:
            json.dump({"op": "legacy_op", "payload": {"v": "old"}}, f)

        # mark 新操作，应追加不覆盖
        ppm.mark_state_dirty({"op": "new_op", "payload": {"v": "new"}})

        with open(dirty_path, encoding="utf-8") as f:
            data = json.load(f)
        assert "ops" in data
        assert len(data["ops"]) == 2
        assert data["ops"][0]["op"] == "legacy_op"
        assert data["ops"][1]["op"] == "new_op"

        # replay 都能处理
        results = []
        def legacy_handler(p):
            results.append(("legacy", p))
            return True
        def new_handler(p):
            results.append(("new", p))
            return True

        ok = ppm.replay_dirty_state({"legacy_op": legacy_handler, "new_op": new_handler})
        assert ok is True
        assert len(results) == 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_chapter_persistence_updates_state():
    """D22：章节落盘成功后，project_state.current_chapter 应自动推进。"""
    from chapter_persistence_subscriber import ChapterPersistenceSubscriber
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)
        sub = ChapterPersistenceSubscriber(tmp)

        # 初始状态：第 3 章
        ppm.save_project_state({"current_chapter": 3, "status": "writing"})

        # 生成第 5 章（比当前大，应推进）
        ok = sub.on_chapter_generated(
            chapter_num=5,
            title="第五章 测试",
            content="第五章正文。",
            content_summary="第五章摘要。",
            timestamp="2026-10-08T10:00:00",
        )
        assert ok is True

        # 状态应推进到第 5 章
        state = ppm.load_project_state()
        assert state["current_chapter"] == 5
        assert state["last_generated_chapter"] == 5
        assert state["last_chapter_title"] == "第五章 测试"

        # 再生成第 4 章（比当前小，不应回退）
        ok = sub.on_chapter_generated(
            chapter_num=4,
            title="第四章 补写",
            content="第四章正文。",
            content_summary="第四章摘要。",
            timestamp="2026-10-08T11:00:00",
        )
        assert ok is True

        # 状态应保持第 5 章（只增不改，不后退）
        state = ppm.load_project_state()
        assert state["current_chapter"] == 5, "current_chapter 应只增不减"

        # 只增不改：project_state 应有历史归档（初始 save 1 次 + 推进到第5章 1 次 = 至少 1 份）
        reflections_dir = os.path.join(tmp, "system", "reflections")
        assert os.path.isdir(reflections_dir)
        archives = [f for f in os.listdir(reflections_dir)
                    if "project_state" in f and f.endswith(".json")]
        assert len(archives) >= 1, f"应有至少 1 份历史归档，实际: {len(archives)}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_commit_failure_marks_dirty():
    """D23：commit_chapter_files 失败后，应标记 state_dirty 用于补偿。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)

        # 构造失败场景：第二个目标是目录
        chap_dir = os.path.join(tmp, "02_章节", "第001章")
        os.makedirs(chap_dir, exist_ok=True)

        f1 = os.path.join(chap_dir, "正文.md")
        f2 = chap_dir  # 目录，必失败

        files = [
            (f1, "第一章正文"),
            (f2, "失败内容"),
        ]
        ok = ppm.commit_chapter_files(files)
        assert ok is False

        # 应标记了 state_dirty
        dirty_path = os.path.join(tmp, "system", "state_dirty.json")
        assert os.path.isfile(dirty_path), "commit 失败后应标记 state_dirty"
        with open(dirty_path, encoding="utf-8") as f:
            data = json.load(f)
        assert "ops" in data
        assert len(data["ops"]) >= 1
        ops = data["ops"]
        retry_ops = [o for o in ops if o.get("op") == "retry_commit_chapter_files"]
        assert len(retry_ops) >= 1, "应有 retry_commit_chapter_files 操作"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_thermal_log_suffix_is_jsonl():
    """D24：thermal_log 后缀应统一为 .jsonl（与 JSONL 格式一致）。"""
    from project_layout import ProjectLayout
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout = ProjectLayout(tmp)
        assert layout.thermal_log_path.endswith(".jsonl"), \
            f"thermal_log 后缀应为 .jsonl，实际: {layout.thermal_log_path}"

        # 也验证 generation_log 和 error_log 都是 jsonl（保持一致）
        assert layout.generation_log_path.endswith(".jsonl")
        assert layout.error_log_path.endswith(".jsonl")

        # PPM 实际写入也用 .jsonl 路径
        ppm = _make_ppm(tmp)
        ppm.append_thermal_log(level="normal", cpu_temp=40.0, gpu_temp=50.0, action="none")
        assert os.path.isfile(layout.thermal_log_path), \
            f"thermal_log 应写入 layout 路径: {layout.thermal_log_path}"

        # 内容是 JSONL 格式（每行一个 JSON）
        with open(layout.thermal_log_path, encoding="utf-8") as f:
            lines = [line for line in f if line.strip()]
        assert len(lines) == 1
        rec = json.loads(lines[0])
        assert rec["type"] == "thermal"
        assert rec["cpu_temp"] == 40.0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# 第六轮：写作全流程回顾修复回归（设定约束执行器 / 质检 / 大纲约束包）
# ===========================================================================

def _assert_enforcer_empty_defense(enf, cards):
    """E1 空值防御：空正文不报违规，空设定覆盖率 0。"""
    assert enf.check_violations_batch("", cards)["violations"] == []
    assert enf.check_violations_batch("正文", [])["coverage_score"] == 0.0


def test_setting_enforcer_check_violations_batch_contract():
    """E1：SettingConstraintEnforcer.check_violations_batch 必须存在且契约正确。

    此前 quality_inspector 调用该方法但全库无定义 → AttributeError 被吞，
    "设定准确性/设定覆盖率"两个质检维度从未执行。
    """
    from core.setting_constraint_enforcer import SettingConstraintEnforcer
    enf = SettingConstraintEnforcer()
    assert hasattr(enf, "check_violations_batch")

    cards = [
        {"name": "林远", "entity_type": "character",
         "description": "林远今年25岁。", "forbidden": ["背叛师门"]},
        {"name": "青云门", "entity_type": "faction", "summary": "正道大派。"},
    ]
    rep = enf.check_violations_batch("林远今年26岁，背叛师门。", cards, 1)
    assert isinstance(rep, dict)
    assert "violations" in rep
    assert "coverage_score" in rep
    sev = {v["severity"] for v in rep["violations"]}
    assert "ERROR" in sev, f"应检出禁止项: {rep}"
    assert "WARNING" in sev, f"应检出数值不一致: {rep}"
    assert 0.0 <= rep["coverage_score"] <= 1.0

    # 空值防御
    _assert_enforcer_empty_defense(enf, cards)


def test_setting_enforcer_red_line_reads_all_conflicts_key():
    """E2：红线复用冲突引擎时必须读 all_conflicts 键（旧代码读 conflicts 恒为空）。"""
    from core.setting_constraint_enforcer import SettingConstraintEnforcer

    class _FakeEngine:
        def detect_conflicts(self, setting_ledger, task_plan=None):
            return {"all_conflicts": [
                {"severity": "critical", "description": "时间线矛盾：主角已死又登场"},
            ]}

    enf = SettingConstraintEnforcer()
    enf._conflict_engine = _FakeEngine()
    red_lines = enf.get_red_line_constraints()
    texts = [r.get("constraint_text", "") for r in red_lines]
    assert any("时间线矛盾" in t for t in texts), f"未提取 critical 冲突红线: {red_lines}"


def test_quality_inspector_setting_compliance_fail_close_on_bad_payload():
    """E3：非 dict 响应必须拒绝采纳，并显式标记未评估而非伪造50分。"""
    from core.quality_inspector import QualityInspector
    inspector = QualityInspector(log_callback=lambda *a, **k: None)
    inspector._call_model = lambda *a, **k: "这不是 JSON 字典"
    result = inspector._check_setting_compliance_ai(
        "正文内容", 1,
        {"core_details": ["设定A"], "forbidden_settings": [], "main_character": "主角"},
    )
    assert result["passed"] is False, f"非 dict 返回应 fail-closed: {result}"
    assert result["score"] is None
    assert result["not_evaluated"] is True
    assert result["evaluation_status"] == "invalid_response"


def test_outline_manager_has_explicit_value_sentinel():
    """E4：显式设定判定不得把默认值 30/2500 当作"未设定"。"""
    from core.outline_manager import OutlineManager
    assert OutlineManager._has_explicit_value(30) is True
    assert OutlineManager._has_explicit_value("2500") is True
    assert OutlineManager._has_explicit_value(None) is False
    assert OutlineManager._has_explicit_value("") is False
    assert OutlineManager._has_explicit_value(0) is False


def test_outline_constraint_packet_safety_lines_survive_truncation():
    """E5：约束包渲染截断后，安全红线必须仍在（原实现把它排在末尾会被截掉）。"""
    from core.outline_manager import OutlineManager
    mgr = OutlineManager(log_callback=None, ai_controller=None)
    big_cards = [{"name": f"设定{i}", "description": "说明" * 200} for i in range(18)]
    task_plan = {
        "title": "测试书", "genre": "玄幻", "main_character": "林远",
        "total_chapters": 100, "words_per_chapter": 3000,
        "core_details": ["细节" * 300 for _ in range(40)],
        "setting_ledger": {
            "setting_cards": big_cards,
            "surface_settings": [{"name": f"表层{i}", "content": "内容" * 100} for i in range(24)],
            "deep_settings": [{"content": "深层" * 100} for _ in range(24)],
        },
    }
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        packet = mgr._build_outline_constraint_packet(task_plan, tmp)
        rendered = packet["_rendered"]
        assert "content_safety_hard_lines" in rendered, "安全红线被截断丢失"
        assert "不得生成涉及未成年人的性内容" in rendered, "未成年人保护红线被截断丢失"
        assert "outline_generation_rules" in rendered, "大纲执行规则被截断丢失"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_deep_lore_context_prefers_project_dir_over_glob(tmp_path, monkeypatch):
    """E6（缺陷5）：深度世界观加载必须优先 project_dir 的 03_设定。

    原实现用 list(set(...)) 打乱候选目录顺序（str 哈希受 PYTHONHASHSEED 随机化），
    多候选命中时会随机读到 novel_projects/<pid> 的非权威目录，造成设定串味。
    """
    from core.chapter_generator import ChapterGenerator

    pid = "projX"
    auth = tmp_path / "authoritative"
    (auth / "03_设定").mkdir(parents=True)
    (auth / "03_设定" / "前史时间线.json").write_text(
        json.dumps([{"time": "元年", "event": "权威事件"}], ensure_ascii=False),
        encoding="utf-8")

    wrong = tmp_path / "novel_projects" / pid / "03_设定"
    wrong.mkdir(parents=True)
    (wrong / "前史时间线.json").write_text(
        json.dumps([{"time": "元年", "event": "串味事件"}], ensure_ascii=False),
        encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    gen = ChapterGenerator(log_callback=lambda *a, **k: None, project_id=None)
    out = gen._load_deep_lore_context(
        "t1", 1, {"project_dir": str(auth), "project_id": pid})
    assert "权威事件" in out, f"未读取权威目录: {out}"
    assert "串味事件" not in out, f"读取到非权威目录（优先级被打乱）: {out}"


def test_coherence_audit_quality_records_error_when_pipeline_missing():
    """E7（缺陷6）：质量组件缺失时 _audit_quality 必须留痕，不得静默跳过。"""
    from core.coherence_audit_scheduler import AuditLevel, AuditRecord, CoherenceAuditScheduler

    sched = CoherenceAuditScheduler(log_callback=lambda *a, **k: None)
    assert sched._quality_pipeline is None

    rec = AuditRecord(chapter_num=1, level=AuditLevel.LIGHT)
    sched._audit_quality("正文内容", 1, rec)
    assert rec.details.get("quality_pipeline_available") is False, rec.details
    assert "quality_pipeline" in str(rec.details.get("quality_error", "")), rec.details

    # 正向对照：组件可用时正常写入评分，且不得误留 quality_error
    class _Res:
        quality_score = 88.5
        issues_found = 2
        layer_results: ClassVar[dict] = {}

    class _Pipe:
        def run_after_chapter(self, chapter_num, chapter_content, context):
            return _Res()

    sched._quality_pipeline = _Pipe()
    rec2 = AuditRecord(chapter_num=2, level=AuditLevel.LIGHT)
    sched._audit_quality("正文", 2, rec2)
    assert rec2.score_overall == 88.5, rec2.score_overall
    assert rec2.details.get("quality_issues_found") == 2, rec2.details
    assert "quality_error" not in rec2.details, rec2.details


def test_outline_explicit_chapter_count_not_overridden_by_long_form(tmp_path):
    """E8（缺陷3，行为级）：用户显式 30 章/2500 字不得被 long_form_policy 覆盖。

    原实现用 total_chapters==30 / words_per_chapter==2500 当"未设定"哨兵，
    用户明确要 30 章时会被 long_form_policy.estimated_chapters 静默改成别的值。
    """
    from core.outline_manager import OutlineManager

    mgr = OutlineManager(log_callback=None, ai_controller=None)
    captured = {}

    def _fake_volume_only(**kwargs):
        captured.clear()
        captured.update(kwargs)
        return {"success": True, "volume_only": True}

    mgr._generate_volume_only_outline = _fake_volume_only

    # 显式 30/2500，long_form 给 50/1000 → 必须保留用户值
    mgr.generate_hierarchical_outline({
        "task_id": "t-explicit", "project_dir": str(tmp_path),
        "title": "T", "genre": "G", "main_character": "M",
        "total_chapters": 30, "words_per_chapter": 2500,
        "volume_only_outline": True,
        "long_form_policy": {"estimated_chapters": 50, "words_per_chapter": 1000},
    })
    assert captured.get("total_chapters") == 30, f"显式30章被覆盖: {captured}"
    assert captured.get("words_per_chapter") == 2500, f"显式2500字被覆盖: {captured}"

    # 未设定 → 允许从 long_form 回退
    mgr.generate_hierarchical_outline({
        "task_id": "t-unset", "project_dir": str(tmp_path),
        "title": "T", "genre": "G", "main_character": "M",
        "volume_only_outline": True,
        "long_form_policy": {"estimated_chapters": 50, "words_per_chapter": 1000},
    })
    assert captured.get("total_chapters") == 50, f"未设定时未回退: {captured}"


# ===========================================================================
# 第七轮：全流程回顾修复回归（审计评分 / 故事类型 / 约束包兜底 / 上下文时序）
# ===========================================================================

def test_setting_consistency_severity_enum_does_not_drop_issues():
    """E9：设定一致性审计的严重度比较不得因 Enum.value 为字符串而抛异常丢问题。

    原实现 `sev.value <= 1` 在 value 为 "high" 时抛 TypeError，被外层 except 吞掉，
    导致本章后续所有设定一致性问题全部丢失（只记 setting_error）。
    """
    from enum import Enum

    from core.coherence_audit_scheduler import AuditLevel, AuditRecord, CoherenceAuditScheduler

    class _Sev(Enum):
        HIGH = "high"
        MEDIUM = "medium"
        LOW = "low"

    class _Issue:
        def __init__(self, sev, msg):
            self.severity = sev
            self.message = msg

    class _Res:
        consistency_score = 0.8
        issues: ClassVar[list] = [_Issue(_Sev.HIGH, "设定冲突A"),
                  _Issue(_Sev.MEDIUM, "设定冲突B"),
                  _Issue(_Sev.LOW, "设定冲突C")]

    class _Auditor:
        def audit_chapter(self, chapter_content, setting_cards, chapter_num):
            return _Res()

    sched = CoherenceAuditScheduler(log_callback=lambda *a, **k: None)
    sched._setting_auditor = _Auditor()
    rec = AuditRecord(chapter_num=1, level=AuditLevel.LIGHT)
    sched._audit_setting_consistency("正文", [{"name": "灵脉"}], 1, rec)

    assert "setting_error" not in rec.details, rec.details
    assert rec.issues_high == ["设定冲突A"], rec.issues_high
    assert rec.issues_medium == ["设定冲突B"], rec.issues_medium
    assert rec.issues_low == ["设定冲突C"], rec.issues_low
    assert rec.score_setting == 80.0


def test_overall_score_includes_quality_and_excludes_unmeasured():
    """E10：综合评分须纳入质量维度；未测量维度不得被当作满分计入。

    原实现：(a) 只平均 setting+coherence，质量分被覆盖丢弃；
    (b) 未执行维度默认 100 分被计入，制造"未审计却高分"假象。
    """
    from core.coherence_audit_scheduler import CoherenceAuditScheduler

    class _Res:
        quality_score = 88.5
        issues_found = 1
        layer_results: ClassVar[dict] = {}

    class _Pipe:
        def run_after_chapter(self, chapter_num, chapter_content, context):
            return _Res()

    sched = CoherenceAuditScheduler(log_callback=lambda *a, **k: None)
    sched._components_ready = True          # 阻止惰性初始化覆盖替身
    sched._quality_pipeline = _Pipe()
    sched._setting_auditor = None           # 设定维度未测量
    sched._coherence_engine = None          # 连贯维度未测量
    sched._save_record = lambda rec: None

    rec = sched.on_chapter_completed(1, "正文内容", context={})
    assert rec is not None
    assert rec.score_setting is None, f"未测量维度不得记满分: {rec.score_setting}"
    assert rec.score_coherence is None, f"未测量维度不得记满分: {rec.score_coherence}"
    assert rec.score_overall == 88.5, f"质量维度必须纳入综合评分: {rec.score_overall}"


def test_pacing_conflict_uses_substring_story_type():
    """E11：多线索拼接 story_type（如 "悬疑解谜|成长冒险"）必须命中节奏分支。

    原实现用精确相等比较，拼接串永不命中 → 节奏/冲突退化为默认三幕式。
    """
    from core.story_driven_outline_generator import StoryAnalysis, StoryDrivenOutlineGenerator

    gen = StoryDrivenOutlineGenerator(log_callback=None)
    analysis = StoryAnalysis()
    analysis.story_type = "悬疑解谜|成长冒险"

    # 悬疑解谜 @0.1 → ("slow","medium")；默认三幕式 @0.1 → ("normal","low")
    pacing, conflict = gen._determine_pacing_and_conflict(analysis, 0.1)
    assert (pacing, conflict) == ("slow", "medium"), f"未命中悬疑分支: {pacing}/{conflict}"


def test_constraint_packet_empty_ledger_falls_back_to_disk(tmp_path, monkeypatch):
    """E12：账本来源返回空 dict 时必须走磁盘兜底（原空 dict 为 falsy 被跳过）。"""
    import core.setting_ledger_manager as slm
    from core.outline_manager import OutlineManager

    sys_dir = tmp_path / "system"
    sys_dir.mkdir()
    (sys_dir / "setting_ledger.json").write_text(
        json.dumps({"setting_cards": [{"name": "磁盘权威设定卡"}]}, ensure_ascii=False),
        encoding="utf-8")

    # 强制账本来源返回空（模拟内存权威副本缺失）
    monkeypatch.setattr(slm, "get_ledger", lambda pd: {})

    mgr = OutlineManager(log_callback=None, ai_controller=None)
    packet = mgr._build_outline_constraint_packet(
        {"title": "T", "genre": "G", "main_character": "M"}, str(tmp_path))
    blob = json.dumps(packet, ensure_ascii=False)
    assert "磁盘权威设定卡" in blob, "空账本未触发磁盘兜底，约束包丢失设定"


def test_build_context_with_cards_exposes_state_data_to_char_extraction():
    """E13：state_data 必须在角色提取前并入 context（原时序缺陷致该角色源永久为空）。"""
    from core.chapter_generator import ChapterGenerator

    gen = ChapterGenerator(log_callback=lambda *a, **k: None, project_id=None)
    captured = {}

    def _spy(task_id, chapter, context=None):
        captured["ctx"] = dict(context or {})
        return []

    gen._get_relevant_characters_for_chapter = _spy
    gen._build_context_with_cards(
        "t1", 2, {"state_data": {"characters": [{"name": "林晚秋"}]}})

    sd = captured.get("ctx", {}).get("state_data") or {}
    assert sd.get("characters"), "内部角色提取看不到 state_data（时序缺陷未修）"


