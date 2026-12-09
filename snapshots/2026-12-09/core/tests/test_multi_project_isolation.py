"""多工程隔离性 + 断点续接 综合测试。

模拟真实多工程场景，验证：
  1. PPM 单例按工程目录隔离，不串扰
  2. 章节落盘只落到对应工程，不窜到其他工程
  3. 事件总线模式下归属校验生效
  4. 断点续接：保存状态 → 重新加载 → 状态正确
  5. state_dirty 补偿机制多工程隔离
  6. 只增不改归档各工程独立
  7. 日志各工程独立
  8. 工程目录销毁后重建不串
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _make_ppm(project_dir):
    from project_persistence_manager import ProjectPersistenceManager
    return ProjectPersistenceManager(project_dir, log_callback=lambda *a, **k: None)


def _make_sub(project_dir):
    from chapter_persistence_subscriber import ChapterPersistenceSubscriber
    return ChapterPersistenceSubscriber(project_dir)


def test_ppm_singleton_per_project():
    """PPM 单例以工程目录为 key，两个工程各有独立实例。"""
    from project_persistence_manager import get_persistence_manager
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm_a1 = get_persistence_manager(tmp_a)
        ppm_a2 = get_persistence_manager(tmp_a)
        ppm_b = get_persistence_manager(tmp_b)

        # 同一工程是同一实例
        assert ppm_a1 is ppm_a2, "同一工程的 PPM 应是单例"

        # 不同工程是不同实例
        assert ppm_a1 is not ppm_b, "不同工程的 PPM 应是不同实例"

        # 实例的 project_dir 正确
        assert os.path.abspath(str(ppm_a1.project_dir)) == os.path.abspath(tmp_a)
        assert os.path.abspath(str(ppm_b.project_dir)) == os.path.abspath(tmp_b)
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_chapter_persistence_no_crosstalk():
    """工程 A 落盘章节，不应出现在工程 B 的目录里。"""
    from project_layout import ProjectLayout
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout_a = ProjectLayout(tmp_a)
        layout_b = ProjectLayout(tmp_b)

        sub_a = _make_sub(tmp_a)
        _make_sub(tmp_b)

        # 工程 A 生成第 5 章
        ok = sub_a.on_chapter_generated(
            chapter_num=5,
            title="工程A 第五章",
            content="这是工程A的第五章正文。",
            content_summary="工程A第五章摘要。",
            timestamp="2026-10-08T10:00:00",
            quality={"overall_score": 90},
            annotations=[],
        )
        assert ok is True

        # 工程 A 应有第5章
        chap_a = layout_a.chapter_dir(5)
        assert os.path.isdir(chap_a), f"工程A应有第5章: {chap_a}"
        assert os.path.isfile(layout_a.chapter_text_path(5))

        with open(layout_a.chapter_text_path(5), encoding="utf-8") as f:
            content_a = f.read()
        assert "工程A" in content_a

        # 工程 B 不应有第5章
        chap_b = layout_b.chapter_dir(5)
        assert not os.path.exists(chap_b), f"工程B不应有第5章: {chap_b}"

        # 工程 B 整个 02_章节 目录要么不存在，要么为空
        chap_dir_b = os.path.join(tmp_b, "02_章节")
        if os.path.isdir(chap_dir_b):
            contents = os.listdir(chap_dir_b)
            assert len(contents) == 0, f"工程B的02_章节应是空的，实际有: {contents}"
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_project_state_no_crosstalk():
    """工程 A 修改状态，不应影响工程 B 的状态。"""
    from project_layout import ProjectLayout
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout_a = ProjectLayout(tmp_a)
        layout_b = ProjectLayout(tmp_b)

        ppm_a = _make_ppm(tmp_a)
        ppm_b = _make_ppm(tmp_b)

        # 工程A 写状态
        ppm_a.save_project_state({"current_chapter": 10, "novel_name": "工程A小说"})
        # 工程B 写状态
        ppm_b.save_project_state({"current_chapter": 3, "novel_name": "工程B小说"})

        # 重新加载验证
        state_a = ppm_a.load_project_state()
        state_b = ppm_b.load_project_state()

        assert state_a["current_chapter"] == 10
        assert state_a["novel_name"] == "工程A小说"
        assert state_b["current_chapter"] == 3
        assert state_b["novel_name"] == "工程B小说"

        # 物理文件也验证
        with open(layout_a.project_state_path, encoding="utf-8") as f:
            assert json.load(f)["novel_name"] == "工程A小说"
        with open(layout_b.project_state_path, encoding="utf-8") as f:
            assert json.load(f)["novel_name"] == "工程B小说"
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_task_plan_no_crosstalk():
    """工程 A 的任务计划，不应出现在工程 B 里。"""
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm_a = _make_ppm(tmp_a)
        ppm_b = _make_ppm(tmp_b)

        ppm_a.save_task_plan([
            {"id": "a1", "chapter_num": 1, "status": "completed", "title": "A的第一章"},
            {"id": "a2", "chapter_num": 2, "status": "in_progress", "title": "A的第二章"},
        ])
        ppm_b.save_task_plan([
            {"id": "b1", "chapter_num": 1, "status": "completed", "title": "B的第一章"},
        ])

        tasks_a = ppm_a.load_task_plan()
        tasks_b = ppm_b.load_task_plan()

        assert len(tasks_a) == 2
        assert tasks_a[0]["title"] == "A的第一章"
        assert len(tasks_b) == 1
        assert tasks_b[0]["title"] == "B的第一章"
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_logs_no_crosstalk():
    """工程 A 的日志，不应出现在工程 B 里。"""
    from project_layout import ProjectLayout
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout_a = ProjectLayout(tmp_a)
        layout_b = ProjectLayout(tmp_b)

        ppm_a = _make_ppm(tmp_a)
        ppm_b = _make_ppm(tmp_b)

        ppm_a.append_generation_log(
            phase="test", action="action_a", details={"from": "A"}
        )
        ppm_b.append_generation_log(
            phase="test", action="action_b", details={"from": "B"}
        )

        # 工程A日志只有A的内容
        with open(layout_a.generation_log_path, encoding="utf-8") as f:
            lines_a = [json.loads(line) for line in f if line.strip()]
        assert len(lines_a) == 1
        assert lines_a[0]["details"]["from"] == "A"
        assert "action_a" in lines_a[0]["action"]

        # 工程B日志只有B的内容
        with open(layout_b.generation_log_path, encoding="utf-8") as f:
            lines_b = [json.loads(line) for line in f if line.strip()]
        assert len(lines_b) == 1
        assert lines_b[0]["details"]["from"] == "B"
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_state_dirty_no_crosstalk():
    """工程 A 的 dirty 补偿，不应影响工程 B。"""
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm_a = _make_ppm(tmp_a)
        ppm_b = _make_ppm(tmp_b)

        ppm_a.mark_state_dirty({
            "op": "op_from_a",
            "payload": {"data": "from_project_a"},
        })

        # 工程B重放，不应触发任何东西
        called_b = {"count": 0}
        def handler_b(payload):
            called_b["count"] += 1
            return True

        result_b = ppm_b.replay_dirty_state({"op_from_a": handler_b})
        assert result_b is True
        assert called_b["count"] == 0, "工程B的replay不应触发工程A的handler"

        # 工程A重放，应触发
        called_a = {"count": 0, "payload": None}
        def handler_a(payload):
            called_a["count"] += 1
            called_a["payload"] = payload
            return True

        result_a = ppm_a.replay_dirty_state({"op_from_a": handler_a})
        assert result_a is True
        assert called_a["count"] == 1
        assert called_a["payload"]["data"] == "from_project_a"
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_reflections_no_crosstalk():
    """只增不改的历史归档各工程独立。"""
    from project_layout import ProjectLayout
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout_a = ProjectLayout(tmp_a)
        layout_b = ProjectLayout(tmp_b)

        ppm_a = _make_ppm(tmp_a)
        ppm_b = _make_ppm(tmp_b)

        # 工程A写3次状态，应有2份归档
        ppm_a.save_project_state({"v": 1, "source": "A"})
        ppm_a.save_project_state({"v": 2, "source": "A"})
        ppm_a.save_project_state({"v": 3, "source": "A"})

        # 工程B只写1次，应有0份归档（第一次没旧版）
        ppm_b.save_project_state({"v": 1, "source": "B"})

        # 工程A的归档数 >= 2
        ref_a = layout_a.reflections_dir
        if os.path.isdir(ref_a):
            archives_a = [f for f in os.listdir(ref_a)
                          if "project_state" in f and f.endswith(".json")]
            assert len(archives_a) >= 2, f"工程A应有至少2份历史归档，实际: {len(archives_a)}"
        else:
            msg = "工程A应有reflections目录"
            raise AssertionError(msg)

        # 工程B的归档数 = 0 或没有 reflections 目录
        ref_b = layout_b.reflections_dir
        if os.path.isdir(ref_b):
            archives_b = [f for f in os.listdir(ref_b)
                          if "project_state" in f and f.endswith(".json")]
            assert len(archives_b) == 0, f"工程B不应有历史归档，实际: {len(archives_b)}"

        # 归档内容验证：都是工程A的
        for f in os.listdir(ref_a):
            if "project_state" in f and f.endswith(".json"):
                with open(os.path.join(ref_a, f), encoding="utf-8") as fh:
                    data = json.load(fh)
                assert data.get("source") == "A", f"归档 {f} 的内容应来自工程A"
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)


def test_event_bus_isolation_via_registration():
    """事件总线注册模式下，归属校验防止跨工程串扰。
    
    场景：工程A和工程B都注册了chapter.generated事件，
          发布工程A的事件 → 只有A的订阅方落盘，B的跳过。
    """
    from chapter_persistence_subscriber import _subscribers as _cps_cache
    from chapter_persistence_subscriber import register
    from event_bus import get_event_bus
    from project_layout import ProjectLayout
    tmp_a = tempfile.mkdtemp(dir=os.getcwd())
    tmp_b = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout_a = ProjectLayout(tmp_a)
        layout_b = ProjectLayout(tmp_b)

        # 获取全局事件总线
        bus = get_event_bus("isolation_test")

        # 两个工程都注册到事件总线
        register(bus, tmp_a)
        register(bus, tmp_b)

        # 发布一个归属工程A的事件（带 project_dir）
        bus.publish("chapter.generated",
                    chapter_num=7,
                    content="这是工程A的第七章。",
                    content_summary="摘要A",
                    timestamp="2026-10-08T11:00:00",
                    project_dir=tmp_a)  # 关键：带归属

        # 等待异步事件处理（事件总线是后台线程消费）
        import time
        time.sleep(0.5)

        # 工程A应有第7章
        assert os.path.isfile(layout_a.chapter_text_path(7)), \
            "工程A的事件应触发工程A的落盘"
        with open(layout_a.chapter_text_path(7), encoding="utf-8") as f:
            assert "工程A" in f.read()

        # 工程B不应有第7章（归属校验拦截）
        assert not os.path.exists(layout_b.chapter_dir(7)), \
            "工程B不应有第7章（归属校验应拦截跨工程事件）"
    finally:
        shutil.rmtree(tmp_a, ignore_errors=True)
        shutil.rmtree(tmp_b, ignore_errors=True)
        # 清理缓存
        for p in [os.path.abspath(tmp_a), os.path.abspath(tmp_b)]:
            if p in _cps_cache:
                del _cps_cache[p]


def test_breakpoint_resume():
    """断点续接：保存工程状态 → 销毁PPM → 重新加载 → 状态完整恢复。"""
    from project_layout import ProjectLayout
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout = ProjectLayout(tmp)

        # 第一轮：完整写入
        ppm1 = _make_ppm(tmp)
        ppm1.save_project_meta({
            "name": "断点续接测试小说",
            "author": "筱溪",
        })
        ppm1.save_project_state({
            "current_chapter": 15,
            "status": "paused",
            "current_volume": 2,
            "last_generated_at": "2026-10-08T10:00:00",
        })
        ppm1.save_task_plan([
            {"id": "t1", "chapter_num": 14, "status": "completed", "title": "第十四章"},
            {"id": "t2", "chapter_num": 15, "status": "in_progress", "title": "第十五章"},
            {"id": "t3", "chapter_num": 16, "status": "planned", "title": "第十六章"},
        ])
        ppm1.append_generation_log(
            phase="chapter_15", action="partial_write",
            details={"chapter": 15, "progress": 0.5},
        )
        # 标记一个 dirty 状态（模拟中途崩溃）
        ppm1.mark_state_dirty({
            "op": "finalize_chapter_15",
            "payload": {"chapter_num": 15, "step": "quality_check"},
        })

        # 模拟进程退出：删除 PPM 引用（垃圾回收）
        del ppm1

        # 第二轮：重新加载，验证断点续接
        ppm2 = _make_ppm(tmp)

        # 工程元数据
        meta = ppm2.load_project_meta()
        assert meta is not None
        assert meta["name"] == "断点续接测试小说"
        assert meta["author"] == "筱溪"

        # 工程状态
        state = ppm2.load_project_state()
        assert state is not None
        assert state["current_chapter"] == 15
        assert state["status"] == "paused"
        assert state["current_volume"] == 2

        # 任务计划
        tasks = ppm2.load_task_plan()
        assert len(tasks) == 3
        assert tasks[0]["status"] == "completed"
        assert tasks[1]["status"] == "in_progress"
        assert tasks[2]["chapter_num"] == 16

        # 日志
        with open(layout.generation_log_path, encoding="utf-8") as f:
            log_lines = [json.loads(line) for line in f if line.strip()]
        assert len(log_lines) >= 1
        assert log_lines[0]["phase"] == "chapter_15"

        # dirty 状态重放（补偿机制）
        replay_result = {"called": False, "payload": None}
        def replay_handler(payload):
            replay_result["called"] = True
            replay_result["payload"] = payload
            return True

        ok = ppm2.replay_dirty_state({"finalize_chapter_15": replay_handler})
        assert ok is True
        assert replay_result["called"] is True
        assert replay_result["payload"]["chapter_num"] == 15
        assert replay_result["payload"]["step"] == "quality_check"

        print(f"\n✅ 断点续接测试通过！工程目录: {tmp}")
        print("   恢复状态：第15章 / 暂停 / 第2卷")
        print("   任务计划：3章（1已完成+1进行中+1待写）")
        print("   Dirty补偿：finalize_chapter_15 成功重放")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_three_projects_simultaneous():
    """三个工程同时操作，互不干扰。"""
    from project_layout import ProjectLayout
    tmp_1 = tempfile.mkdtemp(dir=os.getcwd())
    tmp_2 = tempfile.mkdtemp(dir=os.getcwd())
    tmp_3 = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm1 = _make_ppm(tmp_1)
        ppm2 = _make_ppm(tmp_2)
        ppm3 = _make_ppm(tmp_3)

        sub1 = _make_sub(tmp_1)
        sub2 = _make_sub(tmp_2)
        sub3 = _make_sub(tmp_3)

        # 三个工程各写各的
        ppm1.save_project_state({"current_chapter": 1, "book": "洪荒录"})
        ppm2.save_project_state({"current_chapter": 50, "book": "星辰变"})
        ppm3.save_project_state({"current_chapter": 100, "book": "剑王朝"})

        sub1.on_chapter_generated(chapter_num=1, title="洪荒录 第一章",
                                  content="洪荒录正文", content_summary="洪荒摘要",
                                  timestamp="2026-10-08T01:00:00")
        sub2.on_chapter_generated(chapter_num=50, title="星辰变 第五十章",
                                  content="星辰变正文", content_summary="星辰摘要",
                                  timestamp="2026-10-08T02:00:00")
        sub3.on_chapter_generated(chapter_num=100, title="剑王朝 第一百章",
                                  content="剑王朝正文", content_summary="剑王朝摘要",
                                  timestamp="2026-10-08T03:00:00")

        # 验证每个工程只有自己的章节
        layout1 = ProjectLayout(tmp_1)
        layout2 = ProjectLayout(tmp_2)
        layout3 = ProjectLayout(tmp_3)

        assert os.path.isfile(layout1.chapter_text_path(1))
        assert not os.path.exists(layout1.chapter_dir(50))
        assert not os.path.exists(layout1.chapter_dir(100))

        assert os.path.isfile(layout2.chapter_text_path(50))
        assert not os.path.exists(layout2.chapter_dir(1))
        assert not os.path.exists(layout2.chapter_dir(100))

        assert os.path.isfile(layout3.chapter_text_path(100))
        assert not os.path.exists(layout3.chapter_dir(1))
        assert not os.path.exists(layout3.chapter_dir(50))

        # 验证内容不串
        with open(layout1.chapter_text_path(1), encoding="utf-8") as f:
            assert "洪荒录" in f.read()
        with open(layout2.chapter_text_path(50), encoding="utf-8") as f:
            assert "星辰变" in f.read()
        with open(layout3.chapter_text_path(100), encoding="utf-8") as f:
            assert "剑王朝" in f.read()

        # 状态不串
        assert ppm1.load_project_state()["book"] == "洪荒录"
        assert ppm2.load_project_state()["book"] == "星辰变"
        assert ppm3.load_project_state()["book"] == "剑王朝"
    finally:
        shutil.rmtree(tmp_1, ignore_errors=True)
        shutil.rmtree(tmp_2, ignore_errors=True)
        shutil.rmtree(tmp_3, ignore_errors=True)


def test_subscriber_cache_key_normalization():
    """register 函数缓存 key 归一化：相对路径和绝对路径应指向同一实例。"""
    from chapter_persistence_subscriber import _subscribers, register
    from event_bus import get_event_bus
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        bus = get_event_bus("cache_test")

        # 先清缓存
        abs_path = os.path.abspath(tmp)
        if abs_path in _subscribers:
            del _subscribers[abs_path]

        # 用相对路径注册
        rel_path = os.path.relpath(tmp, os.getcwd())
        sub1 = register(bus, rel_path)

        # 缓存 key 应是绝对路径
        assert abs_path in _subscribers, \
            f"缓存key应是绝对路径，实际缓存: {list(_subscribers.keys())[:5]}..."
        assert _subscribers[abs_path] is sub1

        # 再用绝对路径注册，应返回同一实例（幂等）
        sub2 = register(bus, abs_path)
        assert sub2 is sub1, "同一工程目录的 register 应返回同一实例（幂等）"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        abs_path = os.path.abspath(tmp)
        if abs_path in _subscribers:
            del _subscribers[abs_path]


def _get_event_bus():
    """获取事件总线实例。"""
    from event_bus import get_enhanced_event_bus
    return get_enhanced_event_bus()
