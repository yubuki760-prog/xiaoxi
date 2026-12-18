"""OOC 成长豁免只能作用于明确归属的角色。"""
from core.ooc_growth_attribution import filter_growth_attributed
from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin


def test_one_growing_character_does_not_clear_other_character_issues():
    issues = ["林川这次改变有铺垫", "苏晚行为异常", {"character": "苏晚", "issue": "动机断裂"}]
    suggestions = ["让林川的成长更自然", "补苏晚的动机"]

    kept_issues, kept_suggestions, names = filter_growth_attributed(
        issues, suggestions, ["林川"],
    )

    assert kept_issues == ["苏晚行为异常", {"character": "苏晚", "issue": "动机断裂"}]
    assert kept_suggestions == ["补苏晚的动机"]
    assert names == ["林川"]


def test_unattributed_and_unknown_entries_are_conservatively_kept():
    issues = ["主角行为异常", {"issue": "没有角色字段"}]
    suggestions = ["检查角色动机"]

    assert filter_growth_attributed(issues, suggestions, []) == (issues, suggestions, [])
    assert filter_growth_attributed(issues, suggestions, ["林川"]) == (issues, suggestions, ["林川"])


def test_only_matching_character_entries_are_removed():
    issues = [
        {"character_name": "林川", "issue": "成长过快"},
        {"name": "苏晚", "issue": "台词不符"},
        "林川与苏晚的对手戏需要调整",
    ]

    kept, _suggestions, _names = filter_growth_attributed(
        issues, [], ["林川"], other_character_names=["苏晚"],
    )

    assert kept == [
        {"name": "苏晚", "issue": "台词不符"},
        "林川与苏晚的对手戏需要调整",
    ]


class _GuardHost(QualityAIConsistencyMixin):
    def __init__(self, analysis):
        self.analysis = analysis
        self.logs = []

    def _log(self, message, level="INFO"):
        self.logs.append((level, message))


class _FakeGuard:
    def __init__(self, analysis):
        self.analysis = analysis

    def analyze_ooc_suspicion(self, **_kwargs):
        return self.analysis


def _patch_guard(monkeypatch, analysis):
    import core.ooc_safe_guard as safe_guard

    monkeypatch.setattr(safe_guard, "get_ooc_safe_guard", lambda: _FakeGuard(analysis))


def test_guard_caller_keeps_other_character_failure(monkeypatch):
    analysis = {"is_likely_growth": True, "confidence": 0.9, "matched_characters": ["林川"]}
    _patch_guard(monkeypatch, analysis)
    host = _GuardHost(analysis)
    issues = ["林川成长过快", "苏晚行为异常"]
    suggestions = ["让林川的转变更自然", "补充苏晚的动机"]

    result = host._apply_ooc_guard(
        "正文", 1, [{"name": "林川"}, {"name": "苏晚"}],
        False, 55, issues, suggestions,
    )

    consistent, score, kept_issues, kept_suggestions = result
    assert consistent is False
    assert score == 55
    assert kept_issues == ["苏晚行为异常"]
    assert kept_suggestions == ["补充苏晚的动机"]


def test_guard_caller_restores_only_when_all_attributed_issues_cleared(monkeypatch):
    analysis = {"is_likely_growth": True, "confidence": 0.9, "matched_characters": ["林川"]}
    _patch_guard(monkeypatch, analysis)
    host = _GuardHost(analysis)

    result = host._apply_ooc_guard(
        "正文", 1, [{"name": "林川"}], False, 55,
        ["林川成长过快"], ["铺垫林川的变化"],
    )

    assert result == (True, 65, [], [])
