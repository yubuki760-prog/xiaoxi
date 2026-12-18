"""端到端集成测试：完整生成一个工程的所有文件，验证完整性。

走真实代码路径，不 mock，生成实际文件。
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _make_ppm(tmp):
    from project_persistence_manager import ProjectPersistenceManager
    return ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)


def _e2e_check_project_meta(ppm, layout):
    """阶段1：工程元数据写入与字段。"""
    assert ppm.save_project_meta({
        "name": "测试小说",
        "author": "筱溪",
        "genre": "玄幻",
        "total_chapters": 100,
    }) is True
    assert os.path.isfile(layout.project_meta_path)
    with open(layout.project_meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    assert meta["name"] == "测试小说"
    assert "_persistence_version" in meta
    assert "_created_at" in meta


def _e2e_check_project_state(ppm, layout):
    """阶段2：工程状态写入与"只增不改"历史归档。"""
    assert ppm.save_project_state({
        "current_chapter": 3,
        "status": "writing",
        "current_volume": 1,
        "current_arc": "觉醒篇",
    }) is True
    assert os.path.isfile(layout.project_state_path)
    with open(layout.project_state_path, encoding="utf-8") as f:
        state = json.load(f)
    assert state["current_chapter"] == 3

    # 只增不改：第二次写入后应有历史归档
    assert ppm.save_project_state({
        "current_chapter": 5,
        "status": "writing",
        "current_volume": 1,
    }) is True
    reflections_dir = layout.reflections_dir
    history_files = [f for f in os.listdir(reflections_dir)
                     if "project_state" in f and f.endswith(".json")]
    assert len(history_files) >= 1, f"只增不改：应至少有 1 份历史归档，实际 {len(history_files)}"


def _e2e_check_task_plan(ppm, layout):
    """阶段3：任务计划保存与读取。"""
    tasks = [
        {"id": "t1", "chapter_num": 1, "status": "completed", "title": "开篇"},
        {"id": "t2", "chapter_num": 2, "status": "completed", "title": "觉醒"},
        {"id": "t3", "chapter_num": 3, "status": "in_progress", "title": "下山"},
    ]
    assert ppm.save_task_plan(tasks) is True
    assert os.path.isfile(layout.task_plan_state_path)
    with open(layout.task_plan_state_path, encoding="utf-8") as f:
        tp_data = json.load(f)
    assert "tasks" in tp_data
    assert len(tp_data["tasks"]) == 3
    assert tp_data["tasks"][0]["chapter_num"] == 1

    loaded = ppm.load_task_plan()
    assert len(loaded) == 3
    assert loaded[1]["status"] == "completed"


def _e2e_check_logs(ppm, layout):
    """阶段4：generation/error/thermal 三种日志及 JSONL 格式。"""
    assert ppm.append_generation_log(
        phase="chapter_generation",
        action="generate",
        details={"chapter": 3, "tokens": 3000},
        duration_secs=42.5,
    ) is True
    assert ppm.append_error_log(
        phase="test",
        error_type="TestError",
        error_message="测试错误",
        traceback_str="traceback here",
    ) is True
    assert ppm.append_thermal_log(
        level="normal",
        cpu_temp=45.0,
        gpu_temp=60.0,
        action="none",
    ) is True

    assert os.path.isfile(layout.generation_log_path)
    assert os.path.isfile(layout.error_log_path)
    assert os.path.isfile(layout.thermal_log_path)

    # JSONL 格式验证
    with open(layout.generation_log_path, encoding="utf-8") as f:
        line = f.readline().strip()
        rec = json.loads(line)
    assert rec["type"] == "generation"
    assert rec["phase"] == "chapter_generation"
    assert rec["duration_secs"] == 42.5


def _e2e_check_dirty_replay(ppm, layout):
    """阶段5：state_dirty 补偿机制与重放后清理。"""
    assert ppm.mark_state_dirty({
        "op": "update_chapter_status",
        "payload": {"chapter_num": 3, "new_status": "completed"},
    }) is True
    assert os.path.isfile(layout.state_dirty_path)

    replay_result = {"called": False, "payload": None}

    def fake_handler(payload):
        replay_result["called"] = True
        replay_result["payload"] = payload
        return True

    assert ppm.replay_dirty_state({"update_chapter_status": fake_handler}) is True
    assert replay_result["called"] is True
    assert replay_result["payload"]["chapter_num"] == 3
    assert not os.path.exists(layout.state_dirty_path), "重放成功后 dirty 文件应删除"


def _e2e_check_chapter_files(tmp, layout):
    """阶段6：章节六件套落盘、正文/元数据/质检/前情/批注内容校验；返回 subscriber。"""
    from chapter_persistence_subscriber import ChapterPersistenceSubscriber

    sub = ChapterPersistenceSubscriber(tmp)
    ok = sub.on_chapter_generated(
        chapter_num=3,
        title="第三章 下山",
        content="# 第三章 下山\n\n筱溪踏上了下山的路……",
        content_summary="筱溪告别师父，正式踏入修仙界。",
        timestamp="2026-10-08T22:00:00",
        setting_hits=[{"name": "修仙体系", "status": "命中"}],
        foreshadow_hits=[{"name": "神秘玉佩", "status": "回收"}],
        outgoing_foreshadow=[{"name": "神秘老人", "setup": "老人身份成谜"}],
        quality={
            "overall_score": 85,
            "plot_score": 80,
            "character_score": 90,
            "issues": [],
        },
        annotations=[
            {"type": "setting_hit", "name": "修仙体系", "status": "命中"},
            {"type": "plot_gap", "severity": "轻微", "text": "下山理由略显仓促"},
        ],
    )
    assert ok is True

    chap_dir = layout.chapter_dir(3)
    assert os.path.isdir(chap_dir), f"章节目录应存在: {chap_dir}"

    # 验证六件套全部生成
    chapter_files = {
        "正文.md": layout.chapter_text_path(3),
        "前情叙述.txt": layout.chapter_recap_path(3),
        "批注笔记.md": layout.chapter_annotation_path(3),
        "质检报告.md": layout.chapter_quality_md_path(3),
        "质检报告.json": layout.chapter_quality_json_path(3),
        "chapter_003.json": layout.chapter_json_path(3),
    }
    for name, path in chapter_files.items():
        assert os.path.isfile(path), f"章节文件应存在: {name} ({path})"

    # 正文内容验证
    with open(layout.chapter_text_path(3), encoding="utf-8") as f:
        body = f.read()
    assert "第三章 下山" in body
    assert "筱溪踏上了下山的路" in body

    # JSON 元数据验证
    with open(layout.chapter_json_path(3), encoding="utf-8") as f:
        chap_data = json.load(f)
    assert chap_data["chapter_num"] == 3
    assert chap_data["title"] == "第三章 下山"
    assert "summary" in chap_data
    assert "words" in chap_data
    assert chap_data["summary"] == "筱溪告别师父，正式踏入修仙界。"
    assert chap_data["words"] > 0
    assert len(chap_data["setting_hits"]) >= 1
    assert len(chap_data["outgoing_foreshadow"]) >= 1

    # 质检报告验证
    with open(layout.chapter_quality_json_path(3), encoding="utf-8") as f:
        q_data = json.load(f)
    assert "scores" in q_data
    assert q_data["scores"]["overall_score"] == 85
    assert q_data["scores"]["plot_score"] == 80
    assert len(q_data["annotations"]) >= 1

    # 前情叙述验证
    with open(layout.chapter_recap_path(3), encoding="utf-8") as f:
        fore = f.read()
    assert "前情叙述" in fore or "第3章" in fore or "第三章" in fore

    # 批注笔记验证
    with open(layout.chapter_annotation_path(3), encoding="utf-8") as f:
        note = f.read()
    assert "批注笔记" in note
    assert "修仙体系" in note
    assert "下山理由略显仓促" in note

    # 质检报告 md 验证
    with open(layout.chapter_quality_md_path(3), encoding="utf-8") as f:
        qmd = f.read()
    assert "质检报告" in qmd or "质量" in qmd
    assert "85" in qmd
    return sub


def _e2e_check_backup(ppm):
    """阶段7：自动备份落在 system/backups 下。"""
    backup_result = ppm.auto_backup("test_full_backup")
    assert backup_result is not None, "auto_backup 应返回备份目录"
    backup_path = str(backup_result)
    assert "system" in backup_path.replace("\\", "/"), \
        f"备份应在 system/backups/ 下，实际: {backup_path}"
    assert "backups" in backup_path.replace("\\", "/"), \
        f"备份应在 system/backups/ 下，实际: {backup_path}"


def _e2e_check_two_layers(tmp, layout):
    """阶段8：程序状态文件位于 system/，工程根不出现状态 json。"""
    state_files_in_system = [
        layout.project_state_path,
        layout.task_plan_state_path,
        layout.project_meta_path,
        layout.generation_log_path,
        layout.error_log_path,
        layout.state_dirty_path,
    ]
    for sp in state_files_in_system:
        assert layout.system_dir in sp.replace("\\", "/") or layout.system_dir in sp.replace("/", "\\"), \
            f"状态文件应在 system/ 下: {sp}"

    # 工程根不应有程序状态 json
    root_files = os.listdir(tmp)
    forbidden_in_root = [
        "project_meta.json",
        "project_state.json",
        "task_plan.json",
        "generation_log.jsonl",
        "error_log.jsonl",
        "state_dirty.json",
    ]
    for fname in root_files:
        assert fname not in forbidden_in_root, \
            f"工程根不应有程序状态文件: {fname}"


def _e2e_check_project_isolation(layout):
    """阶段9：两个工程的状态互不干扰（tmp2 自动清理）。"""
    from project_layout import ProjectLayout

    tmp2 = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm2 = _make_ppm(tmp2)
        assert ppm2.save_project_state({"current_chapter": 10, "status": "test"}) is True

        # 工程2的状态应是 10，工程1的状态仍应是 5
        with open(layout.project_state_path, encoding="utf-8") as f:
            assert json.load(f)["current_chapter"] == 5, "工程1状态不应被工程2影响"

        layout2 = ProjectLayout(tmp2)
        with open(layout2.project_state_path, encoding="utf-8") as f:
            assert json.load(f)["current_chapter"] == 10, "工程2状态应正确写入"
    finally:
        shutil.rmtree(tmp2, ignore_errors=True)


def test_full_project_e2e_all_files_generated():
    """端到端：生成完整工程的所有文件，验证每个文件都存在且格式正确。"""
    from project_layout import ProjectLayout

    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout = ProjectLayout(tmp)
        ppm = _make_ppm(tmp)

        _e2e_check_project_meta(ppm, layout)       # 1. 工程元数据
        _e2e_check_project_state(ppm, layout)      # 2. 工程状态 + 历史归档
        _e2e_check_task_plan(ppm, layout)          # 3. 任务计划
        _e2e_check_logs(ppm, layout)              # 4. 三种日志
        _e2e_check_dirty_replay(ppm, layout)      # 5. state_dirty 补偿
        sub = _e2e_check_chapter_files(tmp, layout)  # 6. 章节六件套（核心）
        _e2e_check_backup(ppm)                     # 7. 自动备份
        _e2e_check_two_layers(tmp, layout)         # 8. 两层分离
        _e2e_check_project_isolation(layout)       # 9. 工程隔离

        # ── 10. 属性校验：project_path 存在（归属校验用） ──
        assert hasattr(sub, "project_path")
        assert os.path.abspath(str(sub.project_path)) == os.path.abspath(tmp)

        print(f"\n✅ 端到端测试通过！工程目录: {tmp}")
        print("   生成文件总数: 2+ 元数据 + 6 章节目录六件套 + 3 日志 + 历史归档 + 备份")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_chapter_rollback_restores_old():
    """端到端：章节重写场景下，commit 失败应恢复旧版内容。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)
        chap_dir = os.path.join(tmp, "02_章节", "第005章")
        os.makedirs(chap_dir, exist_ok=True)

        # 预置旧版
        f1 = os.path.join(chap_dir, "正文.md")
        old_content = "这是旧版正文"
        with open(f1, "w", encoding="utf-8") as f:
            f.write(old_content)

        # 尝试 commit，第二个文件目标设为目录让它失败
        files = [
            (f1, "这是新版正文"),
            (chap_dir, "失败内容"),  # 目标是目录，必失败
        ]
        ok = ppm.commit_chapter_files(files)
        assert ok is False

        # 旧版应恢复
        assert os.path.isfile(f1)
        with open(f1, encoding="utf-8") as f:
            assert f.read() == old_content, "回滚后应恢复旧版内容"

        # 无 tmp 残留
        for _root, _dirs, files_list in os.walk(tmp):
            for fname in files_list:
                assert not fname.endswith(".tmp"), f"tmp 文件残留: {fname}"
                assert not fname.endswith(".bak_rollback"), f"bak 文件残留: {fname}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
