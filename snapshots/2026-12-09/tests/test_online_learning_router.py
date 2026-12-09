# -*- coding: utf-8 -*-
"""套件G · 在线学习闭环测试（回归总闸合同「在线学习闭环」锚定资产）。

🌟 给后来者：本文件是回归总闸 GateCheck「在线学习闭环」的锚定测试资产
（tools/run_regression_gate.py → tests/test_online_learning_router.py），
被回归资产契约引擎 R1（正向契约）/ R2（反向契约）/ R3（空壳检测）三重钉死：
删文件 = R1 红；文件不在总闸 = R2 红；写空壳断言 = R3 红。请勿绕过。

覆盖总闸 purpose：「验证能力外问题可先查本地知识、再联网学习、沉淀审计并生成可追溯回答。」

设计依据（先探针后断言铁律）：全部断言锚定 probe_g.py 实况输出（probe_g_out.json），
两处「实况与合同差异」已用 ⚠️ 注释标注：
  1. 排序：_normalize_items 产物不含 confidence 键，online 条目排序实际为稳定原序；
  2. 持久化时机：_persist_normalized_knowledge 在 seen_ids 去重前执行，
     被去重掉的同名条目也会入库（persisted 数可大于最终 knowledge_items 数）。

测试隔离：全部依赖 conftest 三大护栏（兜底监工/网络监工/存储隔离），
联网组件（learning_engine/programming_knowledge_hub）与知识库（knowledge_manager）
一律用本地打桩类，零真实网络、零真实磁盘（审计与知识缺口文件只落 tmp_path）。
"""
import json
import re
from pathlib import Path

import pytest

import core.paths as paths_mod
from core.online_learning_router import OnlineLearningRouter

# ============================================================
# 锚点常量（probe_g 实况原文，勿凭想象修改）
# ============================================================
EMPTY_ANSWER = "问题为空，无法学习。"
FAIL_ANSWER = (
    "我没有找到足够可靠的公开资料，暂时不能给出确定答案。"
    "已记录你的需求，后续会主动学习填补。"
)
LOCAL_QUERY = "平台上传规则"
LOCAL_ANSWER = (
    "我已基于local处理这个问题：平台上传规则\n\n"
    "关键资料：\n1. 本地知识标题：本地知识内容摘要，足够长用于回答。\n\n"
    "结论：可以按上述资料继续执行；涉及登录、验证码、付费墙或平台审核的步骤"
    "必须由用户人工确认，不能绕过平台规则。"
)
LOCAL_HIT = {
    "id": "L1",
    "topic": "本地知识标题",
    "content": "本地知识内容摘要，足够长用于回答。",
    "confidence": 0.9,
    "source_url": "https://local.example/x",
}
LOCAL_ITEM = {
    "title": "本地知识标题",
    "summary": "本地知识内容摘要，足够长用于回答。",
    "url": "https://local.example/x",
    "knowledge_id": "L1",
    "confidence": 0.9,
    "source": "local_exact",
}
AUDIT_FILENAME_RE = re.compile(r"^\d{8}_\d{6}_[0-9a-f]{10}\.json$")
AUDIT_PAYLOAD_KEYS = [
    "answer", "context", "created_at", "knowledge_items",
    "query", "used_local_knowledge", "used_online_learning",
]
RESOLVE_SUCCESS_KEYS = [
    "action", "answer", "audit_file", "knowledge_items", "sources_used",
    "success", "used_local_knowledge", "used_online_learning",
]
RESOLVE_FAIL_KEYS = [
    "action", "answer", "audit_file", "knowledge_items",
    "success", "used_local_knowledge", "used_online_learning",
]
RESOLVE_EMPTY_KEYS = ["action", "answer", "success"]


# ============================================================
# 打桩类（离线、零真实依赖）
# ============================================================
class FakeKM:
    """knowledge_manager 打桩：搜索固定命中集，add_knowledge 记账并回发 ID。"""

    def __init__(self, hits=None):
        self.hits = hits or []
        self.added = []

    def search_knowledge(self, kw, **kwargs):
        return self.hits

    def add_knowledge(self, **kwargs):
        self.added.append(kwargs)
        return {"knowledge_id": f"K{len(self.added)}"}


class FakeEngine:
    """learning_engine 打桩：联网/跨项目两渠道全部本地化，杜绝真实外网。"""

    def __init__(self, online=None, cross=None):
        self.online = online or []
        self.cross = cross or []
        self.online_calls = []

    def fetch_online_knowledge(self, query, max_results=5):
        self.online_calls.append({"query": query, "max_results": max_results})
        return self.online

    def _search_cross_project_experience(self, query):
        return self.cross


class FakeHub:
    """programming_knowledge_hub 打桩。"""

    def __init__(self, items=None):
        self.items = items or []
        self.calls = []

    def search(self, query, max_results=5):
        self.calls.append({"query": query, "max_results": max_results})
        return self.items


@pytest.fixture
def kb_dir(monkeypatch, tmp_path):
    """知识库目录重定向到 tmp（_record_unmet_knowledge_need 函数内延迟导入 core.paths，
    必须显式 patch 模块属性才能让 from-import 取到隔离路径）。"""
    d = tmp_path / "kb"
    d.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(paths_mod, "KNOWLEDGE_BASE_DIR", d, raising=False)
    return d


def _make_router(tmp_path, **kwargs):
    kwargs.setdefault("audit_dir", str(tmp_path / "audit"))
    kwargs.setdefault("log_callback", lambda m, **k: None)
    return OnlineLearningRouter(**kwargs)


# ============================================================
# 1. 构造与 should_learn_online 触发判定
# ============================================================
class TestConstructionAndTrigger:
    def test_default_construction_is_offline_and_creates_audit_dir(self, tmp_path):
        router = _make_router(tmp_path)
        assert router.knowledge_manager is None
        assert router.learning_engine is None
        assert router.programming_knowledge_hub is None
        assert router.prefer_local is True
        assert Path(router.audit_dir).is_dir()

    @pytest.mark.parametrize(
        "prompt,local_found,expected",
        [
            ("怎么发布", True, False),          # 本地已命中 → 不联网
            ("", False, False),                 # 空串
            (None, False, False),               # None
            ("   ", False, False),              # 纯空白
            ("最新平台规则", False, True),       # 触发词「最新」
            ("怎么上传章节", False, True),       # 触发词「上传」
            ("看 https://example.com/docs 怎么做", False, True),  # URL
            ("今天天气不错", False, False),      # 无触发词
        ],
    )
    def test_should_learn_online_truth_table(self, tmp_path, prompt, local_found, expected):
        router = _make_router(tmp_path)
        assert router.should_learn_online(prompt, local_action_found=local_found) is expected


# ============================================================
# 2. resolve_unknown_request：空 query 快速拒绝
# ============================================================
class TestResolveEmptyQuery:
    @pytest.mark.parametrize("query", ["", None, "   "])
    def test_empty_query_returns_three_key_rejection(self, tmp_path, query):
        router = _make_router(tmp_path)
        result = router.resolve_unknown_request(query)
        assert sorted(result.keys()) == RESOLVE_EMPTY_KEYS
        assert result["success"] is False
        assert result["action"] == "online_learning_resolved"
        assert result["answer"] == EMPTY_ANSWER


# ============================================================
# 3. 本地知识渠道命中（总闸 purpose：先查本地知识）
# ============================================================
class TestResolveLocalChannel:
    def test_local_hit_full_contract(self, tmp_path, kb_dir):
        router = _make_router(tmp_path, knowledge_manager=FakeKM(hits=[LOCAL_HIT]))
        result = router.resolve_unknown_request(LOCAL_QUERY, context={"step": "publish"})

        assert sorted(result.keys()) == RESOLVE_SUCCESS_KEYS
        assert result["success"] is True
        assert result["action"] == "online_learning_resolved"
        assert result["used_local_knowledge"] is True
        assert result["used_online_learning"] is False
        assert result["sources_used"] == ["local"]
        assert result["knowledge_items"] == [LOCAL_ITEM]
        assert result["answer"] == LOCAL_ANSWER

    def test_audit_file_payload_and_filename(self, tmp_path, kb_dir):
        router = _make_router(tmp_path, knowledge_manager=FakeKM(hits=[LOCAL_HIT]))
        result = router.resolve_unknown_request(
            LOCAL_QUERY, context={"step": "publish"}
        )

        audit_path = Path(result["audit_file"])
        assert audit_path.is_file()
        assert AUDIT_FILENAME_RE.match(audit_path.name)

        payload = json.loads(audit_path.read_text(encoding="utf-8"))
        assert sorted(payload.keys()) == AUDIT_PAYLOAD_KEYS
        assert payload["query"] == LOCAL_QUERY
        assert payload["context"] == {"step": "publish"}
        assert payload["used_online_learning"] is False
        assert payload["used_local_knowledge"] is True
        assert payload["knowledge_items"] == [LOCAL_ITEM]
        assert payload["answer"] == result["answer"]
        from datetime import datetime
        datetime.fromisoformat(payload["created_at"])  # 必须是可解析 ISO 时间

    def test_audit_answer_is_traceable_and_safe(self, tmp_path, kb_dir):
        """可追溯回答：资料引用 + 平台安全兜底声明必须同时出现。"""
        router = _make_router(tmp_path, knowledge_manager=FakeKM(hits=[LOCAL_HIT]))
        answer = router.resolve_unknown_request(LOCAL_QUERY)["answer"]
        assert answer.startswith("我已基于local处理这个问题：" + LOCAL_QUERY)
        assert "关键资料：" in answer
        assert "1. 本地知识标题：" in answer
        assert "必须由用户人工确认，不能绕过平台规则" in answer


# ============================================================
# 4. 全渠道失败：缺口记录 + 保守回答（总闸 purpose：沉淀审计）
# ============================================================
class TestResolveAllChannelsFail:
    def test_fail_path_seven_key_contract(self, tmp_path, kb_dir):
        router = _make_router(tmp_path, knowledge_manager=FakeKM(hits=[]))
        result = router.resolve_unknown_request("一个无人知道的问题xyz")

        assert sorted(result.keys()) == RESOLVE_FAIL_KEYS
        assert "sources_used" not in result  # ⚠️ 实况：失败返回无 sources_used 键
        assert result["success"] is False
        assert result["used_online_learning"] is False
        assert result["used_local_knowledge"] is False
        assert result["knowledge_items"] == []
        assert result["answer"] == FAIL_ANSWER
        assert Path(result["audit_file"]).is_file()

    def test_unmet_need_recorded_with_schema_and_dedup(self, tmp_path, kb_dir):
        router = _make_router(tmp_path, knowledge_manager=FakeKM(hits=[]))
        query = "一个无人知道的问题xyz"
        router.resolve_unknown_request(query)

        need_file = kb_dir / "unmet_knowledge_needs.json"
        assert need_file.is_file()
        payload = json.loads(need_file.read_text(encoding="utf-8"))
        assert payload["schema_version"] == 1
        assert len(payload["needs"]) == 1
        first = payload["needs"][0]
        assert sorted(first.keys()) == [
            "context_keywords", "created_at", "query", "retry_count",
        ]
        assert first["query"] == query
        assert first["retry_count"] == 0

        # 同一 query 再次失败 → 去重不重复登记
        router.resolve_unknown_request(query)
        payload2 = json.loads(need_file.read_text(encoding="utf-8"))
        assert len(payload2["needs"]) == 1

    def test_fail_path_audit_still_written(self, tmp_path, kb_dir):
        router = _make_router(tmp_path, knowledge_manager=FakeKM(hits=[]))
        result = router.resolve_unknown_request("一个无人知道的问题xyz")
        payload = json.loads(Path(result["audit_file"]).read_text(encoding="utf-8"))
        assert payload["knowledge_items"] == []
        assert payload["answer"] == FAIL_ANSWER
        assert payload["used_online_learning"] is False
        assert payload["used_local_knowledge"] is False


# ============================================================
# 5. 联网学习渠道（打桩，无真实外网）
# ============================================================
class TestResolveOnlineChannel:
    ONLINE_RAW = [
        {"title": "网页A", "url": "https://a.example/1", "summary": "网页A的摘要内容。"},
        {"title": "网页B", "url": "https://b.example/2", "content": "网页B用content字段。"},
        {"title": "网页B", "url": "https://b.example/2", "summary": "网页B重复条目。"},
        {"title": "空摘要", "url": "https://c.example/3", "summary": "   "},
        "非字典条目",
    ]

    def test_online_channel_dedup_normalize_and_persist(self, tmp_path, kb_dir):
        km = FakeKM()
        engine = FakeEngine(online=list(self.ONLINE_RAW))
        router = _make_router(tmp_path, knowledge_manager=km, learning_engine=engine)
        result = router.resolve_unknown_request("怎么联网学习")

        assert result["success"] is True
        assert result["used_online_learning"] is True
        assert result["used_local_knowledge"] is False
        assert result["sources_used"] == ["online"]
        assert engine.online_calls == [{"query": "怎么联网学习", "max_results": 5}]

        # items：空摘要剔除 + 非字典剔除 + 同 title 去重 → 2 条
        titles = [i["title"] for i in result["knowledge_items"]]
        assert titles == ["网页A", "网页B"]
        assert result["knowledge_items"][0]["knowledge_id"] == "K1"
        assert result["knowledge_items"][1]["knowledge_id"] == "K2"

        # ⚠️ 实况与合同差异：持久化发生在 seen_ids 去重之前，
        # 「网页B重复条目」未进 answer 资料列表但仍被沉淀入库（共 3 条）。
        assert len(km.added) == 3
        assert km.added[0] == {
            "topic": "怎么联网学习",
            "content": "网页A的摘要内容。",
            "content_type": "text",
            "source": "online_learning_router",
            "source_url": "https://a.example/1",
            "tags": ["online_learning", "auto_resolved"],
        }
        assert km.added[1]["source_url"] == "https://b.example/2"
        assert km.added[2]["content"] == "网页B重复条目。"

    def test_online_answer_structure(self, tmp_path, kb_dir):
        engine = FakeEngine(online=[{
            "title": "网页A", "url": "https://a.example/1", "summary": "网页A的摘要内容。",
        }])
        router = _make_router(tmp_path, learning_engine=engine)
        answer = router.resolve_unknown_request("怎么联网学习")["answer"]
        assert answer.startswith("我已基于online处理这个问题：怎么联网学习")
        assert "关键资料：" in answer
        assert "1. 网页A：网页A的摘要内容。" in answer
        assert answer.endswith(
            "结论：可以按上述资料继续执行；涉及登录、验证码、付费墙或平台审核的步骤"
            "必须由用户人工确认，不能绕过平台规则。"
        )

    def test_max_results_truncation_and_stable_order(self, tmp_path, kb_dir):
        """⚠️ 实况与合同差异：normalize 产物不含 confidence 键，
        sort 对 online 条目取默认值 0.5 全相等 → 稳定排序保持插入原序。"""
        engine = FakeEngine(online=[
            {"title": "低", "url": "u1", "summary": "低置信摘要", "confidence": 0.2},
            {"title": "高", "url": "u2", "summary": "高置信摘要", "confidence": 0.95},
            {"title": "中", "url": "u3", "summary": "中置信摘要", "confidence": 0.5},
        ])
        router = _make_router(tmp_path, learning_engine=engine)
        result = router.resolve_unknown_request("排序测试", max_results=2)
        assert [i["title"] for i in result["knowledge_items"]] == ["低", "高"]
        assert len(result["knowledge_items"]) == 2
        assert result["sources_used"] == ["online"]


# ============================================================
# 6. 跨项目经验 + 编程知识 Hub 渠道
# ============================================================
class TestResolveCrossProjectAndHub:
    def test_both_channels_merge_and_report_sources(self, tmp_path, kb_dir):
        engine = FakeEngine(cross=[
            {"id": "E1", "topic": "跨项目经验题", "content": "跨项目经验内容"}
        ])
        hub = FakeHub(items=[{
            "title": "Hub条目", "url": "https://hub.example", "summary": "Hub摘要",
        }])
        router = _make_router(
            tmp_path,
            knowledge_manager=FakeKM(hits=[]),
            learning_engine=engine,
            programming_knowledge_hub=hub,
        )
        result = router.resolve_unknown_request("hub查询")

        assert result["sources_used"] == ["cross_project", "programming_hub"]
        assert hub.calls == [{"query": "hub查询", "max_results": 5}]
        assert result["knowledge_items"] == [
            {
                "title": "跨项目经验题",
                "summary": "跨项目经验内容",
                "url": "",
                "knowledge_id": "E1",
                "confidence": 0.5,
                "source": "cross_project",
            },
            {
                "title": "Hub条目",
                "url": "https://hub.example",
                "summary": "Hub摘要",
                "knowledge_id": "",
                "source": "web",
            },
        ]


# ============================================================
# 7. _keywords 关键词切分
# ============================================================
class TestKeywords:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("平台上传规则怎么弄",
             ["平台上传规则怎么弄", "平台上传", "传规则怎"]),
            ("API 接口 upload 方法", ["API", "接口", "upload", "方法"]),
            ("嗯", ["嗯"]),          # 单字不匹配正则 → 回落原词
            ("", [""]),              # 空串 → 回落 [text[:30]]
        ],
    )
    def test_keywords_behavior(self, tmp_path, text, expected):
        router = _make_router(tmp_path)
        assert router._keywords(text) == expected

    def test_keywords_long_chinese_sliding_window(self, tmp_path):
        router = _make_router(tmp_path)
        got = router._keywords("这是一段很长的中文句子用来测试滑窗切分行为是否符合预期设计")
        assert got == [
            "这是一段很长的中文句子用来测试滑窗切分行为是否符合预期设计",
            "这是一段", "段很长的", "的中文句", "句子用来",
        ]


# ============================================================
# 8. _normalize_items 归一化
# ============================================================
class TestNormalizeItems:
    def test_dedup_filter_and_cap(self, tmp_path):
        router = _make_router(tmp_path)
        got = router._normalize_items([
            {"topic": "t1", "content": "c1", "source_url": "https://x", "id": "N1"},
            {"topic": "t1", "content": "c1", "source_url": "https://x", "id": "N1"},  # 重复
            {"title": "t2", "summary": ""},      # 空摘要剔除
            {"summary": "只有摘要"},              # 无标题 → 默认「在线资料」
            {"summary": "超过8上限"}, {"summary": "超过8上限2"},
            {"summary": "超过8上限3"}, {"summary": "超过8上限4"},
            {"summary": "超过8上限5"}, {"summary": "超过8上限6"},
            {"summary": "超过8上限7"}, {"summary": "超过8上限8"},
            {"summary": "超过8上限9"},           # 第 9 条 → 截断
            "raw-string",                        # 非字典剔除
        ])
        assert len(got) == 8
        assert got[0] == {
            "title": "t1", "url": "https://x", "summary": "c1",
            "knowledge_id": "N1", "source": "web",
        }
        assert got[1]["title"] == "在线资料"
        assert got[1]["summary"] == "只有摘要"
        # 8 上限 = t1 + 默认标题 + 后续 6 条，第 9 条「超过8上限9」被截断
        assert [i["summary"] for i in got[2:]] == [
            "超过8上限", "超过8上限2", "超过8上限3",
            "超过8上限4", "超过8上限5", "超过8上限6",
        ]


# ============================================================
# 9. _format_hit 命中格式化
# ============================================================
class TestFormatHit:
    def test_full_fields_passthrough(self, tmp_path):
        router = _make_router(tmp_path)
        got = router._format_hit(
            {"topic": "T", "content": "C", "source_url": "U", "id": "I", "confidence": 0.7},
            "kw", "local_exact",
        )
        assert got == {
            "title": "T", "summary": "C", "url": "U",
            "knowledge_id": "I", "confidence": 0.7, "source": "local_exact",
        }

    def test_empty_hit_falls_back_to_keyword(self, tmp_path):
        router = _make_router(tmp_path)
        got = router._format_hit({}, "kw仅关键词", "local_exact")
        assert got == {
            "title": "kw仅关键词", "summary": "", "url": "",
            "knowledge_id": "", "confidence": 0.6, "source": "local_exact",
        }


# ============================================================
# 10. _synthesize_answer 长摘要截断（回答生成质量）
# ============================================================
class TestSynthesizeAnswer:
    def test_long_summary_truncated_to_220_with_ellipsis(self, tmp_path):
        router = _make_router(tmp_path)
        long_summary = "长" * 300
        answer = router._synthesize_answer(
            "q", [{"title": "T", "summary": long_summary}], "local"
        )
        assert ("长" * 220 + "...") in answer
        assert "长" * 221 not in answer
        assert "必须由用户人工确认，不能绕过平台规则" in answer

    def test_multiple_bullets_numbered(self, tmp_path):
        router = _make_router(tmp_path)
        answer = router._synthesize_answer("问题", [
            {"title": "甲", "summary": "甲摘要"},
            {"title": "乙", "summary": "乙摘要"},
        ], "local+online")
        assert "我已基于local+online处理这个问题：问题" in answer
        assert "1. 甲：甲摘要" in answer
        assert "2. 乙：乙摘要" in answer
