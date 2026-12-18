# -*- coding: utf-8 -*-
"""
AI 套路词三源收口测试（#2）
============================

病灶：AI 套路词表存在三个手写来源，内容不同步，改词易漏改：
  1. genre_awareness.AI_CLICHE_TERMS（权威源，60 词）
  2. chapter_generator._get_extended_ai_cliche_words 本地 base/emotion/transition
     三份过时副本（35 词，正常路径已被权威源覆盖，仅降级路径暴露）
  3. writing_constants.AI_CLICHE_WORDS（质检子集，19 词，含"换言之"×3 脏重复）
     —— quality_inspector._check_ai_style 逐词条 content.count(w) 求和，
        重复词条使"换言之"被三倍计数扣分（真实评分 bug）
  另有死口 writing_constants.add_ai_cliche_words（全库零调用者，误导维护者）。

收口方向（单一权威源 + 行为红线）：
  - genre_awareness.AI_CLICHE_TERMS 为唯一手写词表
  - chapter_generator 只取权威表，不再保留本地副本（正常路径行为零变化）
  - AI_CLICHE_WORDS 去重（修正"换言之"三倍计数 bug，词表范围不变）
  - 死口 add_ai_cliche_words 删除
  - 三源一致性护栏：AI_CLICHE_WORDS ⊆ AI_CLICHE_TERMS ∪ {"换言之来说"}，防再度分叉

TDD 红绿闭环：Red（本文件先失败）→ Green（收口重构）→ 全量回归。
"""
import inspect
import os
import sys
from typing import List, Set

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.writing_constants import AI_CLICHE_WORDS  # noqa: E402


# ==================== 工具 ====================

def _genre_terms() -> List[str]:
    from core.genre_awareness import AI_CLICHE_TERMS
    return list(AI_CLICHE_TERMS)


def _chapter_generator_src() -> str:
    import core.chapter_generator as cg
    return inspect.getsource(cg)


# ==================== 1. 脏重复（三倍计数 bug 根因） ====================

class TestAiClicheWordsNoDuplicates:
    """AI_CLICHE_WORDS 不得有重复词条。

    quality_inspector._check_ai_style 逐词条 content.count(w) 后求和，
    重复词条让同一词被重复计数扣分。
    """

    def test_no_duplicate_words(self):
        assert len(AI_CLICHE_WORDS) == len(set(AI_CLICHE_WORDS)), \
            f"AI_CLICHE_WORDS 存在重复词条（会导致质检三倍计数）: {AI_CLICHE_WORDS}"

    def test_check_ai_style_counts_word_once(self):
        """同一词出现 N 次应计 N（而非 N×词条重复次数）。"""
        from core.quality_inspector import QualityInspector

        insp = QualityInspector.__new__(QualityInspector)
        insp.quality_pass_threshold = 60
        result = insp._check_ai_style("他停顿了一下，换言之，事情没那么简单。", {'enabled': True})
        total = sum(c['count'] for c in result.get('cliches_found', []))
        assert total == 1, f"1 个套路词应计 1，实计 {total}（词条重复导致重复计数）"


# ==================== 2. 死口清理 ====================

class TestDeadApiRemoved:
    """writing_constants 死扩展口必须移除（全库零调用者）。"""

    def test_add_ai_cliche_words_not_defined(self):
        import core.writing_constants as wc
        assert not hasattr(wc, "add_ai_cliche_words"), \
            "add_ai_cliche_words 是零调用死口，必须删除（误导弹射器）"

    def test_source_guard_no_def(self):
        import core.writing_constants as wc
        src = inspect.getsource(wc)
        assert "def add_ai_cliche_words" not in src, \
            "writing_constants 源码不得再定义 add_ai_cliche_words"


# ==================== 3. 本地过时副本清除 ====================

class TestNoLocalClicheCopies:
    """chapter_generator 不得保留本地套路词副本（单一权威源）。"""

    def test_no_local_fallback_lists_in_source(self):
        src = _chapter_generator_src()
        leaked = [w for w in ("心中五味杂陈", "话音刚落", "果不其然", "暗自思忖", "心里一紧")
                  if w in src]
        assert not leaked, \
            f"chapter_generator 仍含本地过时套路词副本字面量: {leaked}"

    def test_extended_words_equals_authority(self):
        """_get_extended_ai_cliche_words 必须精确等于权威表。"""
        import core.chapter_generator as cg

        gen = cg.ChapterGenerator.__new__(cg.ChapterGenerator)
        words = gen._get_extended_ai_cliche_words()
        assert words == _genre_terms(), \
            "_get_extended_ai_cliche_words 必须精确返回 genre_awareness.AI_CLICHE_TERMS"


# ==================== 4. 三源一致性（防再度分叉） ====================

class TestThreeSourcesConsistent:
    """质检子集必须是权威表子集（+ 既有独有词"换言之来说"）。"""

    def test_quality_subset_of_authority(self):
        allowed: Set[str] = set(_genre_terms()) | {"换言之来说"}
        stray = sorted(set(AI_CLICHE_WORDS) - allowed)
        assert not stray, \
            f"AI_CLICHE_WORDS 含权威表之外的分叉词条（新增词必须先进 AI_CLICHE_TERMS）: {stray}"


def test_new_project_plan_does_not_invent_forbidden_words():
    from core.project_plan_builder import ProjectPlanBuilder

    builder = ProjectPlanBuilder(log_callback=lambda *args, **kwargs: None)
    spec = {
        "title": "测试项目", "genre": "都市", "main_character": "角色甲",
        "setting_ledger": {"user_rejections": ["明确拒绝的内容"]},
    }
    plan = {
        "writing_constraints": {
            "forbidden_words": ["模型自编词", "另一个自编词"],
        },
    }
    builder._apply_author_forbidden_words(plan, spec)
    assert plan["writing_constraints"]["forbidden_words"] == []
    spec["forbidden_words"] = ["作者明确拒绝的表达"]
    builder._apply_author_forbidden_words(plan, spec)
    assert plan["writing_constraints"]["forbidden_words"] == ["作者明确拒绝的表达"]

    fallback = builder._build_semantic_fallback_plan({**spec, "forbidden_words": []})
    constraints = fallback["writing_constraints"]
    assert constraints["forbidden_words"] == []
    assert constraints["semantic_setting_rules"]["user_rejections"] == ["明确拒绝的内容"]

    import inspect
    from core import project_plan_builder
    source = inspect.getsource(project_plan_builder)
    assert "推演 5-10 个绝对禁止" not in source
    assert '"forbidden_words": ["禁用词1"' not in source

    from pathlib import Path
    template = Path(project_plan_builder.__file__).parent / "prompt_templates" / "project_plan.txt"
    template_text = template.read_text(encoding="utf-8")
    assert "推演 5-10 个绝对禁止" not in template_text
    assert '"forbidden_words": []' in template_text

