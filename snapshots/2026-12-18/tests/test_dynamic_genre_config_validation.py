"""动态题材 LLM 配置必须结构安全，非法权重不得进入缓存。"""
import math

import pytest

from core.dynamic_genre_adapter import DynamicGenreAdapter


@pytest.fixture
def adapter():
    return DynamicGenreAdapter()


def test_non_mapping_features_and_weights_fall_back_to_generic(adapter):
    generic = adapter._get_generic_config("测试")
    config = adapter._standardize_config("测试", {"features": [], "quality_weights": []})
    assert config["features"] == generic["features"]
    assert config["quality_weights"] == generic["quality_weights"]


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), True, "0.2"])
def test_invalid_weight_values_are_not_trusted(adapter, bad_value):
    config = adapter._standardize_config("测试", {
        "features": {},
        "quality_weights": {"plot_pacing_and_structure": bad_value},
    })
    weights = config["quality_weights"]
    assert weights["plot_pacing_and_structure"] == pytest.approx(0.15)
    assert all(isinstance(value, float) and math.isfinite(value) for value in weights.values())


def test_list_fields_normalize_to_lists_and_related_genre_is_usable(adapter):
    config = adapter._standardize_config("测试", {
        "features": {}, "quality_weights": {},
        "keywords": "手机", "related_genres": "悬疑",
        "forbidden_words": None, "writing_tips": 123,
    })
    assert config["keywords"] == ["手机"]
    assert config["related_genres"] == ["悬疑"]
    assert config["forbidden_words"] == []
    assert config["writing_tips"] == []
