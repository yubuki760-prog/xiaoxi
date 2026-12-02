# -*- coding: utf-8 -*-
"""P4 契约：A 组知识库下线为资料库（红→绿）。

设计依据：test_output/设计_题材软化为动态指导.md §3-P4 + §7 验收标准 1。
R4：genre_narrative_paradigm / dynamic_genre_adapter / genre_paradigm_builtins
不删库，但**不再进生成链**——6 个生成链消费点全部改为通用规则（N1）。

两类断言：
1. 源码锁定（防回潮）：6 个消费文件中禁止出现 A 组调用与「按题材 X 则 Y」
   硬编码应对手段字面量；
2. 行为契约：展开策略恒通用、默认书名无题材后缀、阅读流指导无题材专属要点。
"""
import inspect
from types import SimpleNamespace

import core.configurable_parameters as cp
import core.deep_lore_expander as dle
import core.hierarchical_outline_engine as hoe
import core.outline_manager as om
import core.quality_scoring_rules as qsr
import core.reader_experience_optimizer as reo


# ---------------------------------------------------------------------------
# 1. 源码锁定：A 组符号 + 题材硬编码应对手段不得出现在生成链消费文件
# ---------------------------------------------------------------------------

def test_hierarchical_outline_no_paradigm_injection():
    src = inspect.getsource(hoe)
    assert "get_genre_paradigm_or_generic" not in src, (
        "hierarchical_outline_engine 禁止调用 genre_narrative_paradigm（已下线为资料库）"
    )
    assert "genre_paradigm_section" not in src, (
        "范式注入段必须整体下线，不得残留 genre_paradigm_section 占位"
    )
    assert "核心爽点" not in src, "范式字段（核心爽点等）不得再进 master outline prompt"


def test_deep_lore_no_genre_strategy_hardcode():
    src = inspect.getsource(dle)
    assert "dynamic_genre_adapter" not in src, (
        "deep_lore_expander 禁止调用 dynamic_genre_adapter（已下线为资料库）"
    )
    assert "predefined_strategies" not in src, "12 题材预编策略表必须下线"
    assert "cultivation_system" not in src, "题材应对手段硬编码（仙侠→cultivation_system）必须清除"


def test_reader_optimizer_no_genre_tips_in_prompt():
    src = inspect.getsource(reo)
    assert "dynamic_genre_adapter" not in src, (
        "reader_experience_optimizer 禁止调用 dynamic_genre_adapter（已下线为资料库）"
    )
    assert "_get_genre_reading_tips" not in src, "题材专属阅读要点 map 必须下线（进章节 prompt）"
    assert "读者期待" not in src, "「X 读者期待…注意」按题材应对手段不得再进阅读流 prompt"


def test_outline_manager_no_genre_title_suffix():
    src = inspect.getsource(om)
    assert "dynamic_genre_adapter" not in src, (
        "outline_manager 禁止调用 dynamic_genre_adapter（已下线为资料库）"
    )
    assert "_gdt_genre_suffix" not in src and "_gdt_adapter_suffix" not in src, (
        "题材书名后缀（_gdt_*）必须整体下线"
    )
    assert "修仙之路" not in src, "题材应对手段硬编码（仙侠→的修仙之路）必须清除"


def test_configurable_parameters_no_dynamic_override():
    src = inspect.getsource(cp)
    assert "dynamic_genre_adapter" not in src, (
        "configurable_parameters 禁止调用 dynamic_genre_adapter（已下线为资料库）"
    )
    assert "get_genre_override" not in src, "动态题材参数回落必须下线（参数恒通用默认）"


def test_quality_scoring_no_dynamic_modifier():
    src = inspect.getsource(qsr)
    assert "dynamic_genre_adapter" not in src, (
        "quality_scoring_rules 禁止调用 dynamic_genre_adapter（已下线为资料库）"
    )
    assert "_gdd_dynamic_genre_fallback" not in src, "动态题材修正器回落必须下线"
    assert "get_genre_modifier" not in src, "adapter.get_genre_modifier 调用必须清除"


# ---------------------------------------------------------------------------
# 2. 行为契约：不分题材不分种类，按普通小说通用规则走（N1）
# ---------------------------------------------------------------------------

def test_deep_lore_strategy_is_always_generic(tmp_path):
    exp = dle.DeepLoreExpander(
        str(tmp_path), {"genre": "仙侠", "title": "测试", "total_word_count": 50000}
    )
    strategy = exp._get_expansion_strategy()
    assert strategy["name"] == "generic", (
        f"展开策略必须恒为通用（不得按题材返回预编/动态策略）: {strategy['name']}"
    )
    assert "境界体系" not in strategy["focus"], f"focus 不得含题材专属展开方向: {strategy['focus']}"


def test_default_title_has_no_genre_suffix():
    title = om.OutlineManager._generate_default_title(SimpleNamespace(), "李玄", "仙侠", "")
    assert title == "李玄的传奇故事", f"默认书名必须通用化: {title!r}"
    assert "修仙" not in title and "仙侠" not in title, "默认书名不得夹带题材后缀"


def test_reading_flow_tips_contain_no_genre_rules():
    opt = reo.create_reader_experience_optimizer()
    tips = opt._flow_genre_tips("玄幻")
    joined = "\n".join(str(t) for t in tips)
    assert "读者期待" not in joined, f"阅读流指导不得含「X 读者期待」题材应对手段: {joined!r}"
    assert "玄幻" not in joined, f"阅读流指导不得按题材分派专属要点: {joined!r}"
