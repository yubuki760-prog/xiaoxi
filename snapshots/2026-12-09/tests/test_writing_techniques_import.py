# -*- coding: utf-8 -*-
"""批0 回归：网文技法知识库导入（45 条）+ 写作常识注入通道整段文案契约。

守住四件事（交接_质量增强执行交接 §2 批0）：
1. 知识库 md 解析保真：45 条全量解析，注入文案逐字整段（禁改写成硬命令）。
2. 导入落库保真：writing_common_sense 建表 + 整段 content 落库（禁截断）+ 幂等。
3. 映射契约：通配→「通用」（恒匹配），题材限定保留原文（题材豁免经匹配度生效），L1→A / L2→B。
4. 注入通道不截断：_wcs_assemble_must/optional 整段输出文案（原 content[:100]/[:80] 截断已废）。
"""
from __future__ import annotations

import importlib.util
import re
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
KB_MD = ROOT / "test_output" / "交接_网文写作方法论调研_20261203" / "知识库_网文技法条目.md"

# 软约束语义红线：禁硬数字硬命令（模式与交接 §5 验收 rg 自查一致）
HARD_CMD = re.compile(r"必须|每章至少|不少于")


def _load_importer():
    spec = importlib.util.spec_from_file_location(
        "import_writing_techniques", ROOT / "tools" / "import_writing_techniques.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_builder_cls():
    from core.context_builder import ContextBuilder

    return ContextBuilder


class TestParse:
    def test_parse_all_45_entries(self):
        mod = _load_importer()
        entries = mod.parse_knowledge_base(KB_MD)
        assert len(entries) == 45, f"应解析 45 条，实际 {len(entries)}"
        for e in entries:
            assert re.match(r"^\[[^\]]+\] .+", e["topic"]), f"topic 格式异常: {e['topic']}"
            assert len(e["content"]) > 40, f"注入文案过短疑似解析错误: {e['topic']}"

    def test_level_distribution_l1_33_l2_12(self):
        mod = _load_importer()
        entries = mod.parse_knowledge_base(KB_MD)
        l1 = sum(1 for e in entries if e["level"] == "L1")
        l2 = sum(1 for e in entries if e["level"] == "L2")
        assert (l1, l2) == (33, 12), f"L1/L2 分布应为 33/12，实际 {l1}/{l2}"

    def test_content_verbatim_and_no_hard_command(self):
        mod = _load_importer()
        entries = mod.parse_knowledge_base(KB_MD)
        raw = KB_MD.read_text(encoding="utf-8")
        for e in entries:
            # 逐字契约：注入文案原样出现在源文件（未被改写）
            assert e["content"] in raw, f"注入文案非逐字: {e['topic']}"
            # 软约束红线：禁硬命令（必须/每章至少/不少于）
            assert not HARD_CMD.search(e["content"]), f"注入文案含硬命令: {e['topic']}"
        # 两个已知逐字锚点（防解析错位取到条目内容）
        by_topic = {e["topic"]: e for e in entries}
        assert "三章内至少形成一个期待感锚点" in by_topic["[开篇-05] 开篇锚点广义化"]["content"]
        assert "本条整体豁免" in by_topic["[文笔-05] 言情 Show 三词"]["content"]


class TestMapping:
    def test_category_and_importance_mapping(self):
        mod = _load_importer()
        assert mod.map_category("通配") == "通用"
        assert mod.map_category("通配（密度调档随题材）") == "通用"
        assert mod.map_category("通配（影子型尤适悬疑／反转流）") == "通用"
        # 题材限定保留原文，题材豁免经匹配度生效
        assert mod.map_category("升级流／玄幻／武侠／无限流") == "升级流／玄幻／武侠／无限流"
        assert mod.map_category("言情／含感情线题材") == "言情／含感情线题材"
        assert mod.map_importance("L1") == "A"
        assert mod.map_importance("L2") == "B"

    def test_parsed_category_mapping_applied(self):
        mod = _load_importer()
        entries = {e["topic"]: e for e in mod.parse_knowledge_base(KB_MD)}
        assert entries["[结构-05] 爽点密度滑窗参考带"]["category"] == "通用"
        assert entries["[文笔-05] 言情 Show 三词"]["category"] == "言情／含感情线题材"
        assert entries["[文笔-04] 打斗描写两遍法"]["category"] == "升级流／玄幻／武侠／无限流"
        assert entries["[开篇-01] 黄金三章逐章任务"]["importance"] == "A"
        assert entries["[爽点-03] 爽点三类型"]["importance"] == "B"


class TestImportDb:
    def test_import_full_content_and_idempotent(self, tmp_path):
        mod = _load_importer()
        entries = mod.parse_knowledge_base(KB_MD)
        db = tmp_path / "t.db"
        n = mod.import_entries(entries, db)
        assert n == 45
        with sqlite3.connect(db) as conn:
            rows = conn.execute(
                "SELECT topic, category, importance, content FROM writing_common_sense"
            ).fetchall()
        assert len(rows) == 45
        by_topic = {r[0]: r for r in rows}
        for e in entries:
            row = by_topic.get(e["topic"])
            assert row is not None, f"落库缺失: {e['topic']}"
            assert row[3] == e["content"], f"content 被截断/改写: {e['topic']}"
        # 幂等：重复导入行数不变、内容不变
        n2 = mod.import_entries(entries, db)
        assert n2 == 45
        with sqlite3.connect(db) as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM writing_common_sense").fetchone()[0]
        assert cnt == 45


class TestInjectionNoTruncation:
    def _cb(self):
        cls = _load_builder_cls()
        return cls.__new__(cls)

    def test_assemble_must_outputs_full_content(self):
        cb = self._cb()
        long_content = "前缀" + "技" * 140 + "结尾标记"
        must = [("A", "[测试-01] 长文案条目", long_content, 0.9)]
        text, n = cb._wcs_assemble_must("", 0, must)
        assert "结尾标记" in text, "必须参考被截断（content[:100] 残留）"
        assert long_content in text
        assert n == 1

    def test_assemble_optional_outputs_full_content(self):
        cb = self._cb()
        long_content = "前缀" + "技" * 140 + "结尾标记"
        opt = [("B", "[测试-02] 长可选条目", long_content, 0.5)]
        text, n = cb._wcs_assemble_optional("", 0, opt)
        assert "结尾标记" in text, "可选参考被截断（content[:80] 残留）"
        assert long_content in text
        assert n == 1


class TestSelectionCoverage:
    def test_selection_covers_all_sections(self):
        """容量平衡选择须覆盖知识库九章（防 topic 字典序垄断，开篇/爽点/文笔饿死）。"""
        mod = _load_importer()
        entries = mod.parse_knowledge_base(KB_MD)
        cls = _load_builder_cls()
        cb = cls.__new__(cls)
        must = [(e["importance"], e["topic"], e["content"], 0.9) for e in entries]
        groups = cb._wcs_group_by_genre(must)
        selected = cb._wcs_select_balanced(groups)
        assert len(selected) == 15
        sections = {cb._wcs_genre_key(t) for _, t, _, _ in selected}
        assert len(sections) >= 8, f"注入选择应覆盖至少 8 个章节，实际 {sections}"


class TestGenreExemption:
    def _cb(self):
        cls = _load_builder_cls()
        return cls.__new__(cls)

    def test_genre_limited_category_match(self):
        cb = self._cb()
        # 言情条目：言情项目高匹配（进必须参考），非言情项目低于 0.7（题材豁免生效）
        assert cb._calculate_genre_match_score("言情", "言情／含感情线题材") >= 0.7
        assert cb._calculate_genre_match_score("都市悬疑", "言情／含感情线题材") < 0.7
        # 打斗条目：玄幻/武侠项目高匹配，都市项目豁免
        assert cb._calculate_genre_match_score("玄幻", "升级流／玄幻／武侠／无限流") >= 0.7
        assert cb._calculate_genre_match_score("都市", "升级流／玄幻／武侠／无限流") < 0.7
        # 通配条目恒匹配
        assert cb._calculate_genre_match_score("都市悬疑", "通用") == 1.0


if __name__ == "__main__":
    pytest.main([__file__, "--tb=short"])
