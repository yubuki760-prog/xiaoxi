"""题材软约束查询对缺失标签安全，且不暴露非有限权重。"""
import math

from core import genre_paradigm_builtins as builtins


def test_none_tags_and_genre_use_neutral_defaults():
    assert builtins.is_subversive_record_only(None) is False
    assert builtins.get_dimension_exemptions(None) == {}
    weights = builtins.get_soft_constraint_weights(None)
    assert weights == builtins.DEFAULT_SOFT_CONSTRAINT_WEIGHTS


def test_subversive_and_dimension_rules_still_match_real_tags():
    assert builtins.is_subversive_record_only("反套路") is True
    exemptions = builtins.get_dimension_exemptions("无CP，群像")
    assert exemptions["心动瞬间"]
    assert exemptions["单主角锁定"]


def test_non_finite_paradigm_weight_is_not_returned(monkeypatch):
    paradigm = builtins.BUILTIN_PARADIGMS[0]
    monkeypatch.setitem(paradigm.soft_constraint_weights, "hook_rate_floor", float("nan"))
    weights = builtins.get_soft_constraint_weights(paradigm.genre)
    assert math.isfinite(weights["hook_rate_floor"])
    assert weights["hook_rate_floor"] == builtins.DEFAULT_SOFT_CONSTRAINT_WEIGHTS["hook_rate_floor"]
