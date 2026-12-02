# -*- coding: utf-8 -*-
"""
register_strategy 风格适配接入测试（暂缓项落地 2026-10-07）
=========================================================
打地鼠标注：本文件锁定「注册→选中」真实链路，禁止移除任何用例。
接入设计：select_opening_strategy 新增可选参数 custom_strategy（风格适配策略数据），
内部经 register_strategy 完成注册后参与选中，为契约扩展点补上真实调用方。
"""
import inspect

import pytest

from core.opening_chapter_engine import OpeningChapterEngine


@pytest.fixture
def engine():
    return OpeningChapterEngine()


def _custom_strategy(strategy_id: str):
    return {
        "strategy_id": strategy_id,
        "name": "风格适配自定义开篇",
        "beats": [
            {"beat_id": "b1", "beat_name": "风格开场", "position": 0.1,
             "purpose": "以用户风格切入", "key_elements": ["风格语感"], "avoid": ["模板腔"]},
            {"beat_id": "b2", "beat_name": "风格推进", "position": 0.5,
             "purpose": "保持风格连续", "key_elements": ["节奏贴合"], "avoid": ["风格漂移"]},
        ],
    }


class TestRegisterStrategyWired:
    """register_strategy 接入：必须存在真实调用方（非死代码）"""

    def test_select_opening_strategy_calls_register_strategy(self):
        # 🌟 打地鼠防线：register_strategy 必须被 select_opening_strategy 实际调用
        src = inspect.getsource(OpeningChapterEngine.select_opening_strategy)
        assert "register_strategy" in src, "register_strategy 仍无真实调用方(未接入)"

    def test_custom_strategy_registers_and_selected(self, engine):
        # 🌟 注册→选中链路：风格适配策略注册后应被 select_opening_strategy 命中
        cs = _custom_strategy("style_adapted_demo")
        result = engine.select_opening_strategy(
            genre_tags=["都市"], custom_strategy=cs,
        )
        assert result["strategy_id"] == "style_adapted_demo"
        assert result["structure"] == cs["beats"], "注册的 beats 未被消费"

    def test_without_custom_strategy_unchanged(self, engine):
        # 🌟 不传 custom_strategy 时行为零变化(兼容性红线)
        result = engine.select_opening_strategy(genre_tags=["都市"])
        assert result["strategy_id"] == "classic_five_act"
        assert isinstance(result["structure"], list) and len(result["structure"]) > 0

    def test_invalid_custom_strategy_falls_back(self, engine):
        # 🌟 非法风格适配数据不得炸链路，回退内置模板
        result = engine.select_opening_strategy(
            genre_tags=["都市"], custom_strategy={"strategy_id": "bad", "beats": "not-list"},
        )
        assert result["strategy_id"] != "bad"
        assert isinstance(result["structure"], list)

    def test_register_strategy_contract_still_locked(self):
        # 🌟 契约锁定用例(与 test_opening_api_disposition 5d 同口径)
        src = inspect.getsource(OpeningChapterEngine)
        assert "def register_strategy" in src
        assert "beats" in src
