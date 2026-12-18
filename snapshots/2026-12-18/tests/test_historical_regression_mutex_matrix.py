# -*- coding: utf-8 -*-
"""历史互斥回归矩阵（总闸第3道合同测试）。

验证历轮修复同时存在时不互相破坏：
  链路1 设定卡片（SettingCardManager / SettingUnifiedRepository，LLM 打桩）
  链路2 时间线（TimelineManager，LLM 打桩）
  链路3 状态持久化（ProjectStateManager 单例）
  链路4 上下文抽取（ContextBuilder）
  链路5 世界真相读取（WorldStateManager + UnifiedWorldStateService 空壳）
  链路6 补丁链路（PatchOrchestrator）

执行模式：逐链路独立、每条断言先读源码后落笔；任一链路失败不污染其他链路。
落盘隔离依赖 tests/conftest.py 全局护栏（chdir 到 tmp workspace + 三常量重定向）。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest


# ============================================================
# 链路1：设定卡片 —— ensure_cards / retrieve_cards /
#        _normalize_card / _trim_card_history
# ============================================================
class TestMutex1SettingCards:
    """链路1：设定卡片生成、召回、规范化、历史裁剪。"""

    @pytest.fixture(autouse=True)
    def _stub_llm_for_contract(self, monkeypatch):
        """链路1 合同测试统一打桩 call_ollama_safe（conftest 联网约定）。

        根因溯源：spec 只给 1-2 张卡 < min_cards=5 时，ensure_cards 会走
        创意引擎（call_ollama_safe timeout=90，分批×最多2次重试）+ 卡片充实
        （timeout=60/张）真实调用本地 Ollama——曾致单用例 306s/522s，
        整矩阵越过总闸 600s 上限 → returncode=124 超时闸红。
        本矩阵只验合同契约（5键/落盘/召回/normalize/trim），LLM 产出质量
        由 test_50w 全量质量闸覆盖，故按链路2/链路4 同一约定打桩。
        """
        def _stub(*args, **kwargs):
            return {"content": "[]"}

        monkeypatch.setattr("core.config.call_ollama_safe", _stub)

    def test_ensure_cards_returns_five_key_contract(self, tmp_path):
        """ensure_cards 返回 5 键契约，卡片文件落盘在传入的 project_dir 内。"""
        from core.setting_card_manager import SettingCardManager

        mgr = SettingCardManager(log_callback=None)
        spec = {
            "genre": "玄幻",
            "main_character": "林远",
            "setting_cards": [
                {"entity_type": "worldview", "name": "灵能体系",
                 "summary": "世界由灵能驱动，灵能分为九个层级。"},
                {"entity_type": "character", "name": "林远",
                 "summary": "主角，可驾驭灵能。"},
            ],
        }
        result = mgr.ensure_cards(tmp_path, spec)

        # 契约：5 键齐全（success/card_count/ledger/index/files_written）
        assert isinstance(result, dict), "ensure_cards 必须返回 dict"
        for key in ("success", "card_count", "ledger", "index", "files_written"):
            assert key in result, f"ensure_cards 缺少契约键: {key}"
        assert result["success"] is True
        assert isinstance(result["card_count"], int) and result["card_count"] >= 1
        assert len(result["files_written"]) >= 1

        # 落盘隔离：文件必须写进传入的 tmp project_dir，而非仓库真实目录
        setting_dir = Path(tmp_path) / "03_设定"
        assert setting_dir.is_dir(), "03_设定 目录应创建在传入的 project_dir 下"
        card_files = list(setting_dir.rglob("*.json"))
        assert len(card_files) >= 1, "ensure_cards 应实际写出卡片 JSON 文件"

    def test_retrieve_cards_structure_after_ensure(self, tmp_path):
        """retrieve_cards 返回 5 键结构，且能从刚落盘的账本中召回卡片。"""
        from core.setting_card_manager import SettingCardManager

        mgr = SettingCardManager(log_callback=None)
        spec = {
            "genre": "玄幻",
            "main_character": "林远",
            "setting_cards": [
                {"entity_type": "worldview", "name": "灵能体系",
                 "summary": "世界由灵能驱动，灵能分为九个层级。"},
            ],
        }
        mgr.ensure_cards(tmp_path, spec)

        result = mgr.retrieve_cards(tmp_path, query="灵能体系", chapter_num=1)
        assert isinstance(result, dict), "retrieve_cards 必须返回 dict"
        for key in ("cards", "card_count", "query", "chapter_num", "purposes"):
            assert key in result, f"retrieve_cards 缺少契约键: {key}"
        assert isinstance(result["cards"], list)
        assert isinstance(result["purposes"], list)
        assert result["card_count"] == len(result["cards"])
        # ensure 刚写入的卡必须可被召回（常驻核心卡 + 文本命中双重路径）
        assert result["card_count"] >= 1, "刚落盘的设定卡应至少召回 1 张"

    def test_normalize_card_contract(self):
        """_normalize_card：非 dict 返 None；str 降级；dict 规范化为 schema v2。"""
        from core.setting_card_manager import SettingCardManager

        mgr = SettingCardManager(log_callback=None)

        # 非法输入 → None
        assert mgr._normalize_card(None) is None
        assert mgr._normalize_card(123) is None
        assert mgr._normalize_card(["a"]) is None

        # 字符串输入 → 降级为 other 类型卡
        card_from_str = mgr._normalize_card("这是一条纯文本设定")
        assert isinstance(card_from_str, dict)
        assert card_from_str["card_type"] == "other"
        assert card_from_str["name"]

        # dict 输入 → schema_version=2，必填字段齐全
        card = mgr._normalize_card(
            {"entity_type": "worldview", "name": "灵能体系", "summary": "九层灵能"},
            genre="玄幻",
        )
        assert isinstance(card, dict)
        assert card["schema_version"] == 2
        assert card["name"] == "灵能体系"
        assert card["card_type"] == "worldview"
        assert card["id"], "规范化后必须有 id"
        assert isinstance(card["timeline"], dict)
        assert isinstance(card["retrieval"], dict)

    def test_trim_card_history_caps_history_lists(self, tmp_path):
        """_trim_card_history：evolution_log 超限截断保留首5+近N，timeline.events 截尾。"""
        from core.setting_card_manager import SettingCardManager

        mgr = SettingCardManager(log_callback=None)
        card = {
            "name": "超长历史卡",
            "evolution_log": [{"chapter": i, "note": f"事件{i}"} for i in range(120)],
            "timeline": {"events": [{"chapter": i} for i in range(60)]},
        }
        trimmed = mgr._trim_card_history(card, max_evolution_log=100, max_timeline_events=50)

        # 截断结果：100 条 = 最早 5 + 最近 95
        assert len(trimmed["evolution_log"]) == 100
        assert "_trim_note" in trimmed, "截断后应生成 _trim_note 审计记录"
        # timeline.events 截尾保留最近 50 条
        assert len(trimmed["timeline"]["events"]) == 50
        assert trimmed["timeline"]["events"][-1]["chapter"] == 59
        # 原对象不被修改（浅拷贝语义）
        assert len(card["evolution_log"]) == 120, "不应原地修改入参"
        # 未超限的卡原样返回
        small = {"name": "短历史卡", "evolution_log": [{"chapter": 1}]}
        out = mgr._trim_card_history(small, max_evolution_log=100, max_timeline_events=50)
        assert "_trim_note" not in out


# ============================================================
# 链路2：时间线 —— save/load/update_timeline_event 原子写闭环
#        + generate_timeline LLM 打桩三路
# ============================================================
class TestMutex2Timeline:
    """链路2：时间线落盘闭环与 LLM 打桩路径。"""

    def test_timeline_save_load_roundtrip(self, tmp_path):
        """save_timeline → load_timeline 闭环：契约字段注入、空 id 拒绝、缺文件返 None。"""
        import os

        from core.timeline_manager import TimelineManager

        tm = TimelineManager(log_callback=None)

        # 落盘隔离护栏：timeline_dir 不得位于仓库真实目录内
        repo_root = str(Path(__file__).resolve().parents[1])
        assert not str(Path(tm.timeline_dir).resolve()).startswith(
            repo_root + os.sep
        ) or "pytest" in str(tm.timeline_dir) or "tmp" in str(tm.timeline_dir), \
            "timeline_dir 必须隔离到测试临时目录"

        timeline = {"title": "测试书", "events": [
            {"chapter": 1, "summary": "开局"},
            {"chapter": 2, "summary": "冲突"},
        ]}
        assert tm.save_timeline(timeline, "mutex_tl_1") is True

        loaded = tm.load_timeline("mutex_tl_1")
        assert isinstance(loaded, dict), "load_timeline 应返回 dict"
        assert loaded["task_id"] == "mutex_tl_1", "save 应注入 task_id"
        assert loaded["updated_at"], "save 应注入 updated_at"
        assert len(loaded["events"]) == 2

        # 空 task_id 拒绝；缺文件返 None
        assert tm.save_timeline({}, "") is False
        assert tm.load_timeline("") is None
        assert tm.load_timeline("no_such_task") is None

    def test_timeline_update_event_merge_and_append(self, tmp_path):
        """update_timeline_event：已有章节合并更新保留原字段，新章节追加并排序。"""
        from core.timeline_manager import TimelineManager

        tm = TimelineManager(log_callback=None)
        tm.save_timeline({"title": "书", "events": [
            {"chapter": 1, "title": "A", "keep": "orig"},
        ]}, "mutex_tl_2")

        # 1) 已有章节 → 合并：新值覆盖同名字段，异名字段保留，chapter 不被覆盖
        assert tm.update_timeline_event(
            "mutex_tl_2", 1, {"title": "B", "chapter": 999}) is True
        loaded = tm.load_timeline("mutex_tl_2")
        ev1 = loaded["events"][0]
        assert ev1["title"] == "B", "新值应覆盖同名字段"
        assert ev1["keep"] == "orig", "原字段应保留"
        assert ev1["chapter"] == 1, "chapter 不应被事件内容覆盖"

        # 2) 新章节 → 追加并按 chapter 排序
        assert tm.update_timeline_event(
            "mutex_tl_2", 3, {"title": "C"}) is True
        loaded = tm.load_timeline("mutex_tl_2")
        chapters = [e.get("chapter") for e in loaded["events"]]
        assert chapters == sorted(chapters), "事件应按 chapter 排序"
        assert 3 in chapters

        # 3) 空 id / 缺文件 → False
        assert tm.update_timeline_event("", 1, {}) is False
        assert tm.update_timeline_event("no_such_task", 1, {}) is False

    def test_generate_timeline_stubbed_llm(self, monkeypatch):
        """generate_timeline：LLM 打桩三路（正常 JSON / 坏输出 / 抛异常）均返回 5 键。"""
        from core import timeline_manager as tm_mod

        calls = {"n": 0}

        def _good(messages):
            calls["n"] += 1
            return {"content": json.dumps({
                "title": "桩返回书名",
                "events": [{"chapter": 1, "time": "早晨",
                            "summary": "开篇事件", "characters": ["林远"],
                            "location": "青云城"}],
            }, ensure_ascii=False)}

        monkeypatch.setattr(tm_mod, "call_ollama_safe", _good)
        tm = tm_mod.TimelineManager(log_callback=None)

        plan = {"task_id": "tp1", "title": "默认书名",
                "chapters": [{"title": "启程", "summary": "主角离村"}]}
        out = tm.generate_timeline(plan, chapter_num=1)

        # 正常路：LLM 返回被解析，5 键齐全
        for key in ("task_id", "title", "created_at", "updated_at", "events"):
            assert key in out, f"generate_timeline 缺少契约键: {key}"
        assert out["task_id"] == "tp1"
        assert out["title"] == "桩返回书名", "title 应取 LLM 解析结果"
        assert len(out["events"]) == 1
        assert out["events"][0]["chapter"] == 1
        assert calls["n"] == 1

        # 坏输出路：解析失败降级 events=[]，title 回落默认，不抛异常
        monkeypatch.setattr(
            tm_mod, "call_ollama_safe",
            lambda messages: {"content": "这不是JSON"})
        out2 = tm.generate_timeline(plan)
        assert out2["events"] == [], "坏输出应降级为空事件"
        assert out2["title"] == "默认书名"

        # 异常路：LLM 抛错 → except 分支仍返回 5 键空结构
        def _boom(messages):
            raise RuntimeError("桩注入的连接失败")

        monkeypatch.setattr(tm_mod, "call_ollama_safe", _boom)
        out3 = tm.generate_timeline(plan)
        for key in ("task_id", "title", "created_at", "updated_at", "events"):
            assert key in out3, f"异常路也须返回契约键: {key}"
        assert out3["events"] == []


# ============================================================
# 链路3：状态持久化 —— 单例护栏 / 合法链 / 非法拒绝 /
#        持久化闭环（STATE_STORAGE_DIR 已由 conftest 重定向）
# ============================================================
class TestMutex3ProjectState:
    """链路3：ProjectStateManager 单例、状态机校验、原子持久化。"""

    def test_psm_singleton_and_constructor_guard(self):
        """单例唯一性 + 直接构造抛 RuntimeError 的护栏。"""
        from core.project_state_manager import ProjectStateManager

        ProjectStateManager.reset_instance_for_test()
        try:
            a = ProjectStateManager.get_instance()
            b = ProjectStateManager.get_instance()
            assert a is b, "get_instance 必须返回同一单例"

            # _instance 非 None 时直接构造必须被拒
            with pytest.raises(RuntimeError):
                ProjectStateManager()
        finally:
            ProjectStateManager.reset_instance_for_test()

    def test_psm_legal_transition_chain(self):
        """合法链逐级推进：NONE→…→IN_PROGRESS→COMPLETED→IN_PROGRESS，历史如实记录。"""
        from core.project_state_manager import (
            ProjectStateManager, ProjectStatus,
        )

        ProjectStateManager.reset_instance_for_test()
        try:
            psm = ProjectStateManager.get_instance()
            assert psm._state.status is ProjectStatus.NONE, "初始状态应为 NONE"

            chain = [
                ProjectStatus.PLANNING, ProjectStatus.SPEC_CONFIRMED,
                ProjectStatus.OUTLINE_GENERATING, ProjectStatus.OUTLINE_GENERATED,
                ProjectStatus.OUTLINE_CONFIRMED, ProjectStatus.IN_PROGRESS,
                ProjectStatus.COMPLETED,
                # 实况：COMPLETED→IN_PROGRESS 是合法回炉
                ProjectStatus.IN_PROGRESS,
            ]
            for target in chain:
                ok = psm.transition_to(target, reason="回归测试推进",
                                       source="mutex_test")
                assert ok is True, f"合法转换 {target.name} 应成功"

            assert psm._state.status is ProjectStatus.IN_PROGRESS
            # 同状态重复转换返回 True 且不追加历史
            history_len = len(psm._state.status_history)
            assert psm.transition_to(ProjectStatus.IN_PROGRESS,
                                     source="mutex_test") is True
            assert len(psm._state.status_history) == history_len, \
                "同状态转换不应追加历史"
            # 历史如实记录 from/to
            assert len(psm._state.status_history) == 8
            first = psm._state.status_history[0]
            assert first["from"] == "none" and first["to"] == "planning", \
                f"历史应记录枚举 value，实得 from={first['from']} to={first['to']}"
        finally:
            ProjectStateManager.reset_instance_for_test()

    def test_psm_illegal_transition_rejected(self):
        """非法转换被拒且状态/历史不变；force 可跳过校验。"""
        from core.project_state_manager import (
            ProjectStateManager, ProjectStatus,
        )

        ProjectStateManager.reset_instance_for_test()
        try:
            psm = ProjectStateManager.get_instance()

            # NONE 只允许 → PLANNING，直接跳 IN_PROGRESS 非法
            assert psm.transition_to(ProjectStatus.IN_PROGRESS,
                                     reason="非法跳级",
                                     source="mutex_test") is False
            assert psm._state.status is ProjectStatus.NONE, \
                "被拒后状态不得改变"
            assert psm._state.status_history == [], "被拒后不得写历史"

            # force=True 跳过状态机校验（特殊恢复场景）
            assert psm.transition_to(ProjectStatus.IN_PROGRESS,
                                     reason="强制恢复",
                                     source="mutex_test",
                                     force=True) is True
            assert psm._state.status is ProjectStatus.IN_PROGRESS
            assert len(psm._state.status_history) == 1
        finally:
            ProjectStateManager.reset_instance_for_test()

    def test_psm_persist_load_roundtrip(self, tmp_path):
        """set_project_info + transition 原子落盘 → 新实例 load_state 还原。"""
        import os

        from core import project_state_manager as psm_mod
        from core.project_state_manager import ProjectStateManager, ProjectStatus

        ProjectStateManager.reset_instance_for_test()
        try:
            # 落盘隔离护栏：STATE_STORAGE_DIR 必须在测试临时目录内
            storage = Path(psm_mod.STATE_STORAGE_DIR)
            assert "pytest" in str(storage) or "tmp" in str(storage), \
                f"STATE_STORAGE_DIR 未隔离到临时目录: {storage}"

            psm = ProjectStateManager.get_instance()
            # 空 project_id 不写盘（_persist_locked 直接 return）
            psm._persist_locked()
            assert not any(Path(storage).glob("project_*.json")), \
                "空 project_id 不应产生状态文件"

            psm.set_project_info(project_id="mutex_psm_r1",
                                 title="回归验证书", genre="玄幻",
                                 source="mutex_test")
            assert psm.transition_to(ProjectStatus.PLANNING,
                                     reason="开始规划",
                                     source="mutex_test") is True

            state_file = storage / "project_mutex_psm_r1.json"
            assert state_file.is_file(), "状态文件应原子写入隔离目录"

            # 新实例加载还原
            ProjectStateManager.reset_instance_for_test()
            psm2 = ProjectStateManager.get_instance()
            assert psm2.load_state("mutex_psm_r1") is True
            assert psm2._state.status is ProjectStatus.PLANNING
            assert psm2._state.title == "回归验证书"
            # 缺文件 → False
            assert psm2.load_state("绝对不存在的项目") is False
        finally:
            ProjectStateManager.reset_instance_for_test()


class TestMutex4ContextBuilder:
    """链路4：上下文抽取（ContextBuilder）合同。

    源码锚点 core/context_builder.py（全部实读核对）：
      - build_chapter_context：9 核心键 + _injection_status（11键含 timestamp）
        + _context_metrics；最小依赖路径零 LLM、零网络
        （LLM 路全部被拦截：设定重组@493 需 task_plan；前情叙述@1515
        summaries 空早退；_evaluate_setting_reveal 只经
        _load_and_filter_settings@443 的 project_dir 门进入）
      - _format_semantic_setting_context@1606：无 task_plan → ""；渲染 >6000
        → _smart_truncate 智能截断（尾缀「（智能截断）」）
      - _evaluate_setting_reveal@1835：无约束 → 早退（零 LLM）；有约束 →
        LLM 数组；异常/无数组 → 兜底 list(constraints_map.keys())
    """

    CORE_KEYS = (
        "task_id", "current_chapter", "previous_summaries", "characters",
        "world_setting", "last_chapter_key_events", "outline_context",
        "chapter_outline", "previous_context",
    )

    def test_build_chapter_context_minimal_contract(self, monkeypatch):
        """最小依赖构造：9核心键 + 注入状态11键 + token指标，且零 LLM 调用。"""
        from core.context_builder import ContextBuilder

        # 记录器：任何 LLM 调用都必须留痕（正常应为零次），并记录调用来源
        llm_calls = []

        def _rec_safe(*args, **kwargs):
            import traceback as _tb
            _stack = _tb.extract_stack()
            # 记录调用链（去掉本记录器帧），定位是谁触发的 LLM
            _frames = [f"{f.filename}:{f.lineno}:{f.name}" for f in _stack[:-1]]
            llm_calls.append("call_ollama_safe <- " + " | ".join(_frames[-20:]))
            return {"success": False, "content": ""}

        def _rec_json(*args, **kwargs):
            llm_calls.append("call_ollama_json")
            return {"success": False, "content": {}}

        monkeypatch.setattr("core.config.call_ollama_safe", _rec_safe)
        monkeypatch.setattr("core.llm_utils.call_ollama_json", _rec_json)
        # 题材缓存隔离（确定性化）：get_param→动态题材适配读 data/genre_cache，
        # 其 7 天 TTL 过期即触发 LLM 推断，使「零 LLM 调用」契约随时间假红。
        # 以固定缓存桩喂回热态配置，隔离外部磁盘状态与时钟；其余断言不变。
        monkeypatch.setattr(
            "core.dynamic_genre_adapter._load_cached_config",
            lambda _genre: {"genre_override": {}, "writing_tips": [],
                            "quality_weights": {}, "features": {}},
        )

        # 捕获内部日志：KUVARS 失败回退原因需要在断言失败时可见
        logs = []
        cb = ContextBuilder(log_callback=lambda m: logs.append(str(m)))
        # 存储隔离护栏：context_cache 必须落在 pytest 临时目录
        assert "pytest" in cb.context_cache_dir or "tmp" in cb.context_cache_dir, \
            f"context_cache_dir 未隔离到临时目录: {cb.context_cache_dir}"

        ctx = cb.build_chapter_context("mutex_cb_t1", 1)

        for key in self.CORE_KEYS:
            assert key in ctx, f"缺少核心键 {key}"
        assert ctx["task_id"] == "mutex_cb_t1"
        assert ctx["current_chapter"] == 1
        # progress_tracker=None → 前文摘要为空（LLM 前情路在 @1515 被早退拦截）
        assert ctx["previous_summaries"] == []

        status = ctx["_injection_status"]
        assert isinstance(status, dict) and len(status) == 11, \
            f"_injection_status 必须为11键，实得 {len(status)}"
        assert isinstance(status["timestamp"], float), "timestamp 必须为浮点时间戳"

        metrics = ctx["_context_metrics"]
        for key in ("estimated_chars", "estimated_tokens", "max_tokens", "truncation_applied"):
            assert key in metrics, f"_context_metrics 缺少 {key}"
        assert metrics["truncation_applied"] is False, "最小上下文不应触发截断"

        if llm_calls:
            kuv_logs = [x for x in logs if "KUVARS" in x or "回退" in x or "失败" in x]
            raise AssertionError(
                f"最小路径不应调用 LLM，实调 {llm_calls}；KUVARS相关日志={kuv_logs}"
            )

    def test_format_semantic_setting_context_contract(self):
        """语义设定上下文：无 task_plan → 空；超大 ledger → 6000 智能截断。"""
        from core.context_builder import ContextBuilder

        cb = ContextBuilder()
        # 空路径：__init__ 不设 task_plan → hasattr 守卫 → ""
        assert cb._format_semantic_setting_context(1) == ""

        # 小 ledger：不截断，payload 完整渲染
        cb.task_plan = {"setting_ledger": {"surface_settings": ["小设定条目"]}}
        small = cb._format_semantic_setting_context(1)
        assert small.startswith("【🧭 语义设定账本上下文（本章必须遵守）】")
        assert "current_chapter" in small and "（智能截断）" not in small

        # 超大 ledger：不设 project_dir（避开 SettingCardManager/设定集检索），
        # 渲染 >6000 → _smart_truncate 智能截断
        big_lines = [
            f"第{i}条核心禁忌设定：" + "禁止在第3章前揭露深层真相。" * 50
            for i in range(12)
        ]
        cb.task_plan = {"setting_ledger": {"surface_settings": big_lines}}
        big = cb._format_semantic_setting_context(1)
        assert big.startswith("【🧭 语义设定账本上下文（本章必须遵守）】")
        assert "（智能截断）" in big, "超6000必须走智能截断而非硬截断"
        # 头部说明(~90字) + 6000 正文 + 尾缀 → 总长必须收敛
        assert len(big) < 6300, f"截断后总长失控: {len(big)}"

    def test_evaluate_setting_reveal_no_constraint_zero_llm(self, monkeypatch):
        """无揭露约束 → 早退全量概念，且零 LLM 调用。"""
        from core.context_builder import ContextBuilder

        llm_calls = []
        monkeypatch.setattr(
            "core.config.call_ollama_safe",
            lambda *a, **k: llm_calls.append("called") or {"content": "[]"},
        )

        cb = ContextBuilder()
        candidates = [
            {"concept": "概念A", "layers": [{"reveal_constraints": ""}]},
            {"concept": "概念B", "layers": []},
        ]
        assert cb._evaluate_setting_reveal(candidates, "第1章大纲") == ["概念A", "概念B"]
        assert llm_calls == [], "无约束路径必须早退，不得调用 LLM"

    def test_evaluate_setting_reveal_llm_and_fallback(self, monkeypatch):
        """有约束三路：LLM 数组 / LLM 异常兜底 / 无数组兜底 → 全量注入。"""
        from core.context_builder import ContextBuilder

        cb = ContextBuilder()
        candidates = [
            {"concept": "概念A", "layers": [{"reveal_constraints": "第3章后才可揭露"}]},
            {"concept": "概念B", "layers": [{"reveal_constraints": "主角亲眼见证后揭露"}]},
        ]

        # 路1：LLM 返回合法数组 → 精确采纳
        monkeypatch.setattr(
            "core.config.call_ollama_safe",
            lambda *a, **k: {"content": '判定结果 ["概念B"]'},
        )
        assert cb._evaluate_setting_reveal(candidates, "大纲") == ["概念B"]

        # 路2：LLM 抛异常 → 兜底 list(constraints_map.keys())，保持插入序
        def _boom(*args, **kwargs):
            raise RuntimeError("LLM 不可用")
        monkeypatch.setattr("core.config.call_ollama_safe", _boom)
        assert cb._evaluate_setting_reveal(candidates, "大纲") == ["概念A", "概念B"]

        # 路3：返回无数组文本 → 同样兜底全量注入
        monkeypatch.setattr(
            "core.config.call_ollama_safe",
            lambda *a, **k: {"content": "no array here"},
        )
        assert cb._evaluate_setting_reveal(candidates, "大纲") == ["概念A", "概念B"]


# ============================================================
# 链路5：世界真相读取 —— WorldStateManager（目录重定向 +
#        真实 world_states 护栏）/ 真相层级 / USS 三空壳
# ============================================================
class TestMutex5WorldTruth:
    """链路5：世界真相层级读取、设定可见性过滤、USS 空壳如实性。

    存储护栏：WorldStateManager.__init__ 把 state_dir 指向**真实项目根**
    的 world_states/（基于 __file__，不受 conftest chdir 影响），构造后
    必须立即重定向到 tmp_path，否则测试写入会污染真实数据目录。
    """

    REAL_ROOT = Path(__file__).resolve().parents[1]

    @staticmethod
    def _snapshot_json(root: Path) -> dict:
        """快照 root 下所有 .json 文件的 (size, mtime_ns)，用于篡改护栏。"""
        if not root.exists():
            return {}
        out = {}
        for p in root.rglob("*.json"):
            st = p.stat()
            out[str(p.relative_to(root))] = (st.st_size, st.st_mtime_ns)
        return out

    @staticmethod
    def _redirect(wsm, tmp_path) -> Path:
        """构造后立即把三处落盘目录重定向到 tmp（state/backup/事务日志）。"""
        state_root = tmp_path / "world_states"
        wsm.state_dir = str(state_root)
        wsm.backup_dir = str(state_root / "backups")
        wsm._transaction_log_dir = str(state_root / "transaction_logs")
        for d in (wsm.state_dir, wsm.backup_dir, wsm._transaction_log_dir):
            Path(d).mkdir(parents=True, exist_ok=True)
        return state_root

    def test_state_dir_redirect_and_real_world_states_untouched(self, tmp_path):
        """构造即重定向 → 写入只落 tmp；真实 world_states 的 .json 指纹不变。"""
        real_ws = self.REAL_ROOT / "world_states"
        before = self._snapshot_json(real_ws)

        from core.world_state_manager import WorldStateManager
        wsm = WorldStateManager(log_callback=lambda *a, **k: None)
        state_root = self._redirect(wsm, tmp_path)

        # current_project_id=None → 落 global/settings.json（_get_state_file_path 实况）
        wsm.add_setting({"name": "护栏设定"})
        assert (state_root / "global" / "settings.json").exists()

        after = self._snapshot_json(real_ws)
        assert after == before, f"真实 world_states 被测试篡改: {before} -> {after}"

    def test_add_setting_get_settings_visibility_contract(self, tmp_path):
        """add_setting 补默认字段；get_settings 四重过滤 + priority 降序。"""
        from core.world_state_manager import WorldStateManager
        wsm = WorldStateManager(log_callback=lambda *a, **k: None)
        self._redirect(wsm, tmp_path)

        sid = wsm.add_setting(
            {"name": "A设定", "truth_level": 2, "unlock_chapter": 5, "priority": 8}
        )
        assert len(sid) == 12 and sid.isalnum()
        # 无参默认（chapter=0, max_level=3）下先验证默认字段补齐
        loaded = wsm._load_state("settings")["data"][0]
        assert loaded["status"] == "active" and loaded["world_id"] == "_main"

        # 章节未到 → unlock_chapter=5 > 0 → 不可见
        assert wsm.get_settings(current_chapter=0, max_truth_level=3) == []
        # 章节够但层级超限 → truth_level=2 > 1 → 不可见
        assert wsm.get_settings(current_chapter=5, max_truth_level=1) == []
        # 条件满足 → 可见
        visible = wsm.get_settings(current_chapter=5, max_truth_level=2)
        assert [s["name"] for s in visible] == ["A设定"]

        # priority 降序：B(3) 后加，A(8) 应排前
        wsm.add_setting({"name": "B设定", "priority": 3})
        names = [s["name"] for s in wsm.get_settings(current_chapter=5, max_truth_level=2)]
        assert names == ["A设定", "B设定"]

    def test_truth_levels_and_premature_reveal_contract(self, tmp_path):
        """真相层级创建/读取；check_premature_reveal 按 reveal_plan 分章判定。"""
        from core.world_state_manager import WorldStateManager
        wsm = WorldStateManager(log_callback=lambda *a, **k: None)
        self._redirect(wsm, tmp_path)

        levels = {
            "level_1": "公开常识",
            "level_2": "机密关键词XYZ",
            "reveal_plan": [{"chapter": 3, "level": 2}],
        }
        cid = wsm.create_world_truth_levels("w_test", levels)
        assert len(cid) == 12
        # 检查按 current_world_id 取层级 → 必须先切世界
        wsm.set_current_world("w_test")
        assert wsm.get_world_truth_levels() == levels
        assert wsm.get_world_truth_levels("w_unknown") is None

        # 第1章：reveal_plan 尚未生效 → current_level=1 → level_2 属更高层 → 泄露
        r = wsm.check_premature_reveal("他提到了机密关键词XYZ", chapter_num=1)
        assert r["success"] is False and r["premature_reveal"] is True
        assert r["found_keywords"] == ["机密关键词XYZ"] and r["current_level"] == 1

        # 无关键词 → 通过
        r2 = wsm.check_premature_reveal("今天天气不错", chapter_num=1)
        assert r2["success"] is True and r2["premature_reveal"] is False

        # 第3章：reveal_plan 生效 → current_level=2 → level_2 非更高层 → 不算泄露
        r3 = wsm.check_premature_reveal("他提到了机密关键词XYZ", chapter_num=3)
        assert r3["success"] is True and r3["current_level"] == 2

        # 未配置层级的世界 → 固定早退文案
        wsm.set_current_world("w_empty")
        assert wsm.check_premature_reveal("任意", chapter_num=1) == {
            "success": True, "message": "无真相层级设定",
        }

    def test_unified_service_three_methods_delegate_to_legacy_manager(self, tmp_path):
        """USS 三方法已转接（V1.39.08 P1）：set_world_truth/add_foreshadow/
        payoff_foreshadow 委托 legacy WorldStateManager 真实现，
        不再是只打日志的空壳。"""
        from core.unified_world_state_service import UnifiedWorldStateService

        logs = []
        svc = UnifiedWorldStateService(
            project_id="stub_probe",
            project_dir=None,  # 不触发结构适配器与 v2 懒加载
            log_callback=lambda *a, **k: logs.append(" ".join(str(x) for x in a)),
        )
        assert svc._legacy_manager is None and svc.v2_manager is None

        assert svc.legacy_manager is not None
        self._redirect(svc._legacy_manager, tmp_path)
        svc._legacy_manager.set_current_project("uss_delegation_probe")
        fid = svc.add_foreshadow("P1转接验证伏笔", "验证回收")
        svc.set_world_truth("w_p1", "level_2", "P1真相内容")
        ok = svc.payoff_foreshadow(fid, "P1已回收")

        # 转接证据1：懒加载管理器已被触发（空壳时代保持 None）
        assert svc._legacy_manager is not None
        # 转接证据2：写入真实落盘——真相层级可回读
        assert svc.legacy_manager.get_world_truth_levels("w_p1") == {
            "level_2": "P1真相内容",
        }
        # 转接证据3：伏笔真实入库且回收成功
        assert ok is True
        pending_ids = [f.get("id") for f in
                       svc.legacy_manager.get_pending_foreshadowing()]
        assert fid and fid not in pending_ids  # 已回收 → 不在待办
        # 日志仍照常发出
        joined = "\n".join(logs)
        for marker in ("设置世界真相", "添加伏笔", "回收伏笔"):
            assert marker in joined, f"未发日志: {marker} 不在 {joined!r}"
        # legacy 已创建 → 统一信息包含 legacy_info 键
        info = svc.get_world_state_info()
        assert info["project_id"] == "stub_probe"
        assert "legacy_info" in info


# ============================================================
# 链路6：补丁链路 —— PatchOrchestrator（五分类 /
#        review_checkpoint / 落盘与经验）
# ============================================================
class TestMutex6PatchOrchestrator:
    """链路6：补丁编排器分类决策、检查点记录、reflection 落盘契约。

    落盘位置实况：_reflection_dir = project_dir（或 cwd）下
    system/reflections；conftest chdir 护栏保证 project_dir 为空时
    也只落 pytest 临时目录。
    """

    @staticmethod
    def _ctx(**kw):
        from core.patch_orchestrator import PatchContext
        base = dict(stage="chapter_generation", event="failure_seen")
        base.update(kw)
        return PatchContext(**base)

    def test_safe_construction_and_review_checkpoint(self, tmp_path):
        """全参数默认（log_callback=None）必须可构造；
        review_checkpoint → review_recorded + 双文件落盘 + 历史追加。"""
        from core.patch_orchestrator import PatchContext, PatchOrchestrator

        orch = PatchOrchestrator()  # 零参构造：_log 对 None 早退
        proj = tmp_path / "proj"
        ctx = PatchContext(stage="outline_generation", event="checkpoint",
                           project_dir=str(proj))
        r = orch.review_checkpoint(ctx)
        assert r.success is True and r.action == "review_recorded"
        assert r.patch_type == "reflection" and r.patch_id.startswith("patch_")

        refl = proj / "system" / "reflections"
        # reflection_report.json 必写；outline_generation 属 stage 白名单
        # → outline_patch.json 同写（review_checkpoint@136 实况）
        report = json.loads((refl / "reflection_report.json").read_text(encoding="utf-8"))
        assert report["status"] == "reviewed_no_patch_needed"
        assert (refl / "outline_patch.json").exists()
        hist = [json.loads(x) for x in
                (refl / "patch_history.jsonl").read_text(encoding="utf-8").splitlines()]
        assert hist[-1]["operation"] == "review_checkpoint"

    def test_handle_failure_five_classification(self, tmp_path):
        """_classify 五分类与源码分支一一对应：
        L5止损 / L1状态免重试 / L1确定性可重试 / L2带补丁重试 / L3诊断重试。"""
        from core.patch_orchestrator import PatchOrchestrator
        orch = PatchOrchestrator()

        # L5：HIGH_RISK_TYPES → stop_and_preserve，不可继续不可重试
        c5 = orch._classify(self._ctx(error_type="state_unrecoverable"))
        assert c5["level"] == "L5" and c5["action"] == "stop_and_preserve"
        assert c5["safe_to_continue"] is False and c5["retry_allowed"] is False
        assert c5["patch_type"] == "safety_stop"
        # risk_level=high 同样触发 L5（与 error_type 无关）
        assert orch._classify(
            self._ctx(risk_level="high", error_type="whatever"))["level"] == "L5"

        # L1-state：state_* 阶段**优先于** error_type 分支 → 状态修复且不许重试
        cs = orch._classify(self._ctx(stage="state_repair", error_type="json_parse_failed"))
        assert cs["level"] == "L1" and cs["action"] == "apply_deterministic_state_repair"
        assert cs["retry_allowed"] is False and cs["patch_type"] == "state_patch"

        # L1-det：确定性修复，可重试，不开 LLM
        cd = orch._classify(self._ctx(stage="outline_generation", error_type="json_parse_failed"))
        assert cd["level"] == "L1" and cd["action"] == "apply_deterministic_repair"
        assert cd["retry_allowed"] is True and cd["allow_llm_advice"] is False
        assert cd["patch_type"] == "outline_patch"

        # L2：content_too_short 不开 LLM；critic_rejected 开 LLM（@251 实况）
        cl = orch._classify(self._ctx(error_type="content_too_short"))
        assert cl["level"] == "L2" and cl["action"] == "retry_with_patch"
        assert cl["retry_allowed"] is True and cl["allow_llm_advice"] is False
        assert orch._classify(
            self._ctx(error_type="critic_rejected"))["allow_llm_advice"] is True

        # L3 兜底：未知错误 → diagnose_then_retry，可重试，开 LLM
        cf = orch._classify(self._ctx(error_type="unknown_boom"))
        assert cf["level"] == "L3" and cf["action"] == "diagnose_then_retry"
        assert cf["retry_allowed"] is True and cf["allow_llm_advice"] is True

    def test_handle_failure_writes_reflection_files_and_history(self, tmp_path):
        """handle_failure 落盘四件套：stage补丁 + reflection报告 +
        patch_history + patch_experience；未注入引擎不触外部经验库。"""
        from core.patch_orchestrator import PatchOrchestrator
        orch = PatchOrchestrator()
        ctx = self._ctx(stage="chapter_generation", error_type="content_too_short",
                        project_dir=str(tmp_path))
        r = orch.handle_failure(ctx)
        assert r.success is True and r.action == "retry_with_patch"
        assert r.safe_to_continue is True and r.retry_allowed is True

        refl = tmp_path / "system" / "reflections"
        # stage 补丁文件名查 STAGE_PATCH_FILES 表：chapter_generation → chapter_patch.json
        patch = json.loads((refl / "chapter_patch.json").read_text(encoding="utf-8"))
        assert patch["error_type"] == "content_too_short"
        assert patch["classification"]["level"] == "L2"
        report = json.loads((refl / "reflection_report.json").read_text(encoding="utf-8"))
        assert report["status"] == "reviewed_with_patch"
        assert report["patch_file"] == "chapter_patch.json"

        hist = (refl / "patch_history.jsonl").read_text(encoding="utf-8").splitlines()
        exp = (refl / "patch_experience.jsonl").read_text(encoding="utf-8").splitlines()
        assert json.loads(hist[-1])["operation"] == "handle_failure"
        # 经验 success 取的是 safe_to_continue（@193 实况），L2 下为 True
        assert json.loads(exp[-1])["success"] is True
        # 未注入 learning_engine → engine is None 分支，不写外部经验库
        assert orch.learning_engine is None
        assert set(r.files_written) == {
            str(refl / "chapter_patch.json"),
            str(refl / "reflection_report.json"),
        }

    def test_retry_guard_and_llm_advisor_paths(self, tmp_path):
        """retry_guard 默认3次；advisor 三路：未注入/正常/异常。"""
        from core.patch_orchestrator import PatchOrchestrator

        orch = PatchOrchestrator()
        # max_attempts or 3 / attempt or 0 / allow = attempt < max（@384 实况）
        assert orch._retry_guard(self._ctx()) == {
            "attempt": 0, "max_attempts": 3, "allow_retry": True}
        assert orch._retry_guard(self._ctx(attempt=3))["allow_retry"] is False
        assert orch._retry_guard(self._ctx(attempt=1, max_attempts=5)) == {
            "attempt": 1, "max_attempts": 5, "allow_retry": True}

        ctx = self._ctx(error_type="unknown_boom", project_dir=str(tmp_path))
        # 路1：advisor 未注入 → L3 也不产生 llm_advice 键
        assert "llm_advice" not in orch.handle_failure(ctx).instructions
        # 路2：注入 advisor → L3 allow_llm_advice=True → 进 instructions
        orch2 = PatchOrchestrator(llm_advisor=lambda c: {"tip": "先查大纲锚点"})
        assert orch2.handle_failure(ctx).instructions["llm_advice"] == {
            "tip": "先查大纲锚点"}
        # 路3：advisor 抛异常 → advisor_error 键，不中断主流程
        orch3 = PatchOrchestrator(llm_advisor=lambda c: 1 / 0)
        r3 = orch3.handle_failure(ctx)
        assert r3.success is True
        assert "advisor_error" in r3.instructions["llm_advice"]
