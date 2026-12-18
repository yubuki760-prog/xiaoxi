"""D7 回归：大纲增强兜底不得造成循环引用（run1 "Circular reference detected" 根因）。

历史事故（2026-12-02 run1，失败项目 都市悬疑短篇_作品_9b8affafdd45）：
OutlineStructureEnhancer.enhance_volume_outline 增强失败时把入参章节对象原样放回
（enhanced_chapters = volume_chapters），outline_manager 合并时
`_ch["_enhanced"] = _ech` 而 `_ech is _ch` → 自引用环 → 后续 json.dumps 抛
ValueError("Circular reference detected") → 整个大纲生成失败。

四道防线（本文件锁定）：
1. 增强失败兜底不得把入参对象当增强结果返回（无数据就返回空 + 显式标注失败）。
2. 两个合并点（_gho_hier_enhance_volume / _ghot_enhance_structure）不得自挂载。
3. 卷级大纲审计的序列化降级必须真正能处理循环引用（default=str 处理不了容器环）。
"""
import json
from types import SimpleNamespace

import pytest

from core.outline_manager import OutlineManager
from core.outline_structure_enhancer import OutlineStructureEnhancer


def _mk_chapters():
    return [
        {"chapter_num": 1, "title": "第一章", "summary": "开篇"},
        {"chapter_num": 2, "title": "第二章", "summary": "推进"},
    ]


def _noop_log(*_args, **_kwargs):
    return None


class _AliasEnhancer:
    """模拟历史兜底行为：增强失败时把入参章节对象原样放回。"""

    def enhance_volume_outline(self, volume_chapters, volume_num=1, volume_goal="推进剧情", genre="通用"):
        return {
            "enhanced_chapters": list(volume_chapters),
            "quality_report": {"overall_score": 0, "issues": ["增强失败: boom"], "chapter_reports": []},
        }


class TestEnhanceVolumeFallbackNoAlias:
    def test_failure_fallback_returns_no_chapter_data(self, monkeypatch):
        enhancer = OutlineStructureEnhancer()

        def _boom(*_args, **_kwargs):
            raise RuntimeError("enhance boom")

        monkeypatch.setattr(enhancer, "enhance_outline", _boom)
        chapters = _mk_chapters()
        res = enhancer.enhance_volume_outline(chapters, volume_num=1, genre="都市悬疑")

        # 无增强数据 → 不得原样回吐入参（否则调用方挂载即自引用）
        assert res["enhanced_chapters"] == []
        assert any("增强失败" in str(i) for i in res["quality_report"]["issues"])
        json.dumps(chapters)  # 入参未被污染

    def test_success_path_still_returns_enhanced_chapters(self, monkeypatch):
        enhanced = [{"chapter_num": 1, "title": "新一"}, {"chapter_num": 2, "title": "新二"}]

        class _FakeEnhancedOutline:
            def to_dict(self):
                return {
                    "original_outline": {"chapters": enhanced},
                    "quality_report": {"overall_score": 88, "issues": [], "chapter_reports": []},
                    "causal_chain": [],
                    "scene_cards": {},
                }

        enhancer = OutlineStructureEnhancer()
        monkeypatch.setattr(enhancer, "enhance_outline", lambda _outline: _FakeEnhancedOutline())
        res = enhancer.enhance_volume_outline(_mk_chapters(), volume_num=1, genre="都市悬疑")

        assert [c["title"] for c in res["enhanced_chapters"]] == ["新一", "新二"]
        assert res["quality_report"]["overall_score"] == 88


class TestOutlineManagerMergeNoSelfAttach:
    def test_enhance_volume_merge_never_creates_cycle(self, monkeypatch, tmp_path):
        import core.outline_structure_enhancer as _ose

        monkeypatch.setattr(_ose, "OutlineStructureEnhancer", _AliasEnhancer)
        om = OutlineManager(log_callback=_noop_log)
        chapters = _mk_chapters()  # 与 _all_chapters 同一批对象（真实调用形态）

        om._gho_hier_enhance_volume(
            1, chapters, {"name": "第一卷", "core_goal": "推进"}, chapters, str(tmp_path), "都市悬疑"
        )

        assert "_enhanced" not in chapters[0], "增强兜底原样回吐时不得把章节对象自挂载（_ch['_enhanced'] = _ch）"
        json.dumps(chapters, ensure_ascii=False)  # RED：现状 _ch["_enhanced"] = _ch → 抛 ValueError

    def test_ghot_enhance_structure_never_creates_cycle(self, monkeypatch, tmp_path):
        import core.outline_structure_enhancer as _ose

        monkeypatch.setattr(_ose, "OutlineStructureEnhancer", _AliasEnhancer)
        om = OutlineManager(log_callback=_noop_log)
        vol_data = _mk_chapters()

        om._ghot_enhance_structure(vol_data, 1, {"core_goal": "推进"}, str(tmp_path), "都市悬疑")

        assert "_enhanced" not in vol_data[0], "第二处合并点同样不得自挂载"
        json.dumps(vol_data, ensure_ascii=False)  # RED：第二处合并点同样会自挂载


class TestAuditSerializationCycleSafe:
    def test_audit_survives_cyclic_chapters(self, tmp_path):
        om = OutlineManager(log_callback=_noop_log)
        seen = []
        om.ai_controller = SimpleNamespace(
            _llm_audit_setting_coverage=lambda text, plan, phase: seen.append(text)
        )
        chapter = {"chapter_num": 1, "title": "环", "summary": "s"}
        chapter["_enhanced"] = chapter  # 人为造环（历史事故产物）

        om._gho_hier_volume_audit(1, [chapter], {"task_id": ""}, str(tmp_path))

        # RED：现状 default=str 二次抛 ValueError 直接击穿；修复后应降级为轻量摘要
        assert seen and "chapter_num" in seen[0]


class TestShortOutlineFunctionSequences:
    def test_short_sequences_keep_exact_length_and_core_beats(self):
        enhancer = OutlineStructureEnhancer()
        required = {"setup", "inciting", "climax", "resolution"}

        for total in range(1, 8):
            assignments = enhancer.assign_chapter_functions(total, "悬疑")
            assert len(assignments) == total
            assert [item.chapter_num for item in assignments] == list(range(1, total + 1))
            covered = {
                function
                for item in assignments
                for function in (item.function_type, *item.secondary_functions)
            }
            assert required <= covered, (total, covered)

    @pytest.mark.parametrize("total", [0, -1])
    def test_non_positive_chapter_count_is_rejected(self, total):
        enhancer = OutlineStructureEnhancer()
        with pytest.raises(ValueError, match=f"总章节数必须至少为1，当前: {total}"):
            enhancer.assign_chapter_functions(total)

    def test_three_chapter_enhancement_keeps_required_beats(self):
        enhancer = OutlineStructureEnhancer()
        enhancer._auto_save = False
        raw_outline = {
            "outline_id": "short-three-chapters",
            "genre": "悬疑",
            "chapters": [
                {"chapter_num": number, "title": f"第{number}章", "summary": "调查推进并发现新的线索"}
                for number in range(1, 4)
            ],
        }

        result = enhancer.enhance_volume_outline(raw_outline["chapters"], genre="悬疑")

        assert len(result["enhanced_chapters"]) == 3
        assert not any("增强失败" in str(item) for item in result["quality_report"]["issues"])
        existing = set()
        for chapter in result["enhanced_chapters"]:
            existing.add(chapter["function_type"])
            existing.update(chapter["secondary_functions"])
        assert {"setup", "inciting", "climax", "resolution"} <= existing
        assert enhancer._evaluate_structure(result["enhanced_chapters"]) == 100

        outline_id = next(reversed(enhancer._enhanced_outlines))
        valid, issues = enhancer.validate_outline_structure(outline_id)
        assert valid, issues


class TestFailedVolumeMustNotLogSuccess:
    def test_hierarchical_failure_is_reported_as_warning(self, monkeypatch, tmp_path):
        import core.outline_structure_enhancer as _ose

        monkeypatch.setattr(_ose, "OutlineStructureEnhancer", _AliasEnhancer)
        om = OutlineManager(log_callback=_noop_log)
        messages = []
        om._log = lambda message, level="INFO": messages.append((message, level))
        chapters = _mk_chapters()

        om._gho_hier_enhance_volume(
            1, chapters, {"name": "第一卷", "core_goal": "推进"}, chapters, str(tmp_path), "悬疑"
        )

        assert not any(level == "INFO" and "结构增强完成" in text for text, level in messages)
        assert any(level == "WARN" and "增强失败" in text for text, level in messages)

    def test_traditional_failure_is_reported_as_warning(self, monkeypatch, tmp_path):
        import core.outline_structure_enhancer as _ose

        monkeypatch.setattr(_ose, "OutlineStructureEnhancer", _AliasEnhancer)
        om = OutlineManager(log_callback=_noop_log)
        messages = []
        om._log = lambda message, level="INFO": messages.append((message, level))

        om._ghot_enhance_structure(_mk_chapters(), 1, {"core_goal": "推进"}, str(tmp_path), "悬疑")

        assert not any(level == "INFO" and "结构增强完成" in text for text, level in messages)
        assert any(level == "WARN" and "增强失败" in text for text, level in messages)
