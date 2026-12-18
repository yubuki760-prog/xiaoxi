"""世界观检查中的提前揭露也必须经过同一证据裁决，非 JSON 不得给 100。"""
from __future__ import annotations

from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin


class _Host(QualityAIConsistencyMixin):
    quality_pass_threshold = 60

    def __init__(self, response):
        self.response = response
        self.logs = []

    def _call_model(self, *_args, **_kwargs):
        return self.response

    def _log(self, message, level="INFO"):
        self.logs.append(message)

    def _robust_extract_json(self, raw_text):
        from core.quality_inspector import QualityInspector

        return QualityInspector._robust_extract_json(self, raw_text)


def _outline():
    return {
        "chapters": [{"chapter_num": 1}],
        "world_setting": {"cards": [{"name": "算法熵增税"}]},
        "lore_revelation_boundaries": ["算法熵增税的机制与阈值不得在第一章完全揭露"],
    }


def test_name_only_premature_reveal_does_not_veto_world_consistency():
    response = {
        "is_consistent": False, "score": 92, "contradictions": [],
        "issues": ["第一章就说出名称，主观认为过早"],
        "premature_reveals": ["主角说出算法熵增税名称"],
    }
    result = _Host(response)._check_world_consistency_ai(
        "她念出算法熵增税，却不明白它的含义。", 1, _outline(),
    )
    assert result["passed"] is True
    assert result["confirmed_premature_reveals"] == []
    assert result["unconfirmed_premature_advisory"] is True


def test_confirmed_mechanism_reveal_still_fails():
    content = "她终于明白：修复过载就会扣除信用点，并触发全景观测清洗。"
    response = {
        "is_consistent": True, "score": 90, "contradictions": [], "issues": [],
        "premature_reveals": [{
            "content": "完整解释算法熵增税扣除信用点与全景观测机制",
            "quote": "修复过载就会扣除信用点，并触发全景观测清洗",
        }],
    }
    result = _Host(response)._check_world_consistency_ai(content, 1, _outline())
    assert result["passed"] is False
    assert len(result["confirmed_premature_reveals"]) == 1


def test_invalid_world_json_is_unevaluated_not_perfect():
    result = _Host("not-json")._check_world_consistency_ai("正文", 1, _outline())
    assert result["passed"] is False
    assert result["score"] is None
    assert result["evaluation_status"] == "invalid_response"
