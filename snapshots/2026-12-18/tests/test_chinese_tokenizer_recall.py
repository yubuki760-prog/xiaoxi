"""中文分词召回与词频排序契约，避免记忆检索漏掉核心词。"""
from __future__ import annotations

import pytest

from core.chinese_semantic_tokenizer import ChineseSemanticTokenizer


@pytest.fixture
def tokenizer():
    ChineseSemanticTokenizer.reset_instance()
    instance = ChineseSemanticTokenizer()
    yield instance
    ChineseSemanticTokenizer.reset_instance()


def test_synonym_group_words_are_tokenizable(tokenizer):
    assert "战斗" in tokenizer._dict
    assert tokenizer.tokenize("战斗开始") == ["战斗"]
    assert "打仗" in tokenizer.tokenize("带兵打仗")


def test_repeated_keyword_gets_higher_frequency_score(tokenizer):
    once = tokenizer.extract_keywords("林越参加战斗", top_k=10)
    repeated = tokenizer.extract_keywords("战斗，战斗，继续战斗", top_k=10)

    once_scores = dict(once)
    repeated_scores = dict(repeated)
    assert "战斗" in once_scores
    assert "战斗" in repeated_scores
    assert repeated_scores["战斗"] > once_scores["战斗"]


def test_custom_character_name_is_recalled(tokenizer):
    tokenizer.add_character_names(["林越"])

    tokens = tokenizer.tokenize("林越推开门")

    assert tokens == ["林越"]
    assert tokenizer.extract_keywords_flat("林越推开门")[:1] == ["林越"]


def test_synonym_rule_matching_still_works(tokenizer):
    assert tokenizer.enhanced_rules_match("主角受伤", "主人公负伤") is True
    assert tokenizer.count_chinese_keyword_matches("战斗", "双方交战") >= 1


def test_empty_and_non_text_inputs_do_not_crash(tokenizer):
    assert tokenizer.tokenize("") == []
    assert tokenizer.extract_keywords("", top_k=10) == []
    assert tokenizer.semantic_similarity("", "战斗") == 0.0


def test_vector_memory_uses_synonym_similarity_without_disk_index(tmp_path, tokenizer):
    from core.vector_memory import VectorMemory

    memory = VectorMemory(project_dir=str(tmp_path))
    query = memory._extract_keywords("双方交战")
    doc = memory._extract_keywords("战斗非常激烈")

    assert "交战" in query
    assert "战斗" in doc
    assert memory._calculate_match_score(query, doc) > 0


def test_permanent_memory_rule_boundary_matches_synonym(tokenizer):
    from core.permanent_memory import PermanentMemory

    matched = PermanentMemory._match_rule_for_context(
        "战斗规则", "双方正在交战", True, tokenizer
    )

    assert matched is True
