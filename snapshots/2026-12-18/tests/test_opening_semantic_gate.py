# -*- coding: utf-8 -*-
"""LLM 真语义层开关闸门锁定(二期决策,2026-10-07:真语义层已实现并默认启用)。

一期决策(默认关闭、不实现)已于二期升级推翻,详见
docs/superpowers/specs/2026-10-07-opening-semantic-llm-layer-design.md。
关闸行为(不调 LLM、纯规则近似)由 tests/test_opening_semantic_llm.py
的 test_score_opening_switch_off_never_calls_llm 活体锁定,本文件只锁闸门本身。

🌟 打地鼠标注(本文件为防移除锁,逐条说明):
 1. test_semantic_llm_layer_enabled_by_default: 防止有人把开关默认关回 False
    静默失效真语义层;二期决策 = 默认启用(LLM 失败自动降级,规则6已保障)。
 2. test_semantic_gate_stays_a_boolean_switch: 防止有人删掉闸门或把闸门改成
    恒真常量——必须保留可切断的行为开关(规则14:处置决策可溯)。
 3. test_semantic_gate_decision_is_documented: 防止有人删掉决策注释,
    开关的启用/降级语义必须留档可溯(规则6:降级必标注)。
"""
import inspect

import core.opening_scorer as osc


def test_semantic_llm_layer_enabled_by_default():
    """🌟 打地鼠: 有人把默认值关回 False 静默失效真语义层 → 本测试红。"""
    assert osc.SEMANTIC_LLM_LAYER_ENABLED is True, (
        "LLM 真语义层二期已实现并启用,开关默认必须 True(失败自动降级为规则近似)"
    )


def test_semantic_gate_stays_a_boolean_switch():
    """🌟 打地鼠: 有人删闸门或改成恒真常量 → 本测试红。"""
    assert hasattr(osc, "SEMANTIC_LLM_LAYER_ENABLED"), "行为闸门必须存在"
    assert isinstance(osc.SEMANTIC_LLM_LAYER_ENABLED, bool), "闸门必须是布尔开关,可切断 LLM 通道"


def test_semantic_gate_decision_is_documented():
    """🌟 打地鼠: 有人删决策注释 → 本测试红。"""
    src = inspect.getsource(osc)
    assert "SEMANTIC_LLM_LAYER_ENABLED" in src
    assert "降级" in src, "开关必须留有降级保障决策注释(规则6:降级必标注)"
    assert "闸门" in src, "开关必须标注其行为闸门语义(规则14:决策可溯)"
