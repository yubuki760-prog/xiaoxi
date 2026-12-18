"""信息密度与对话区分度的检出能力及缺失语义。"""
from core.quality_density_findings import density_findings


def test_dense_scene_has_no_thin_finding():
    content = "他发现城门失守，立即决定带人离开。她拒绝放弃伤员，转身冲向街口，拔刀挡住追兵。众人得知真相后选择结盟，连夜踏上前往北境的路。\n" * 3
    result = density_findings(content)
    assert result["status"] == "evaluated"
    assert result["findings"] == []


def test_repetitive_long_description_locates_thin_paragraph():
    paragraph = (
        "夜色笼罩着城市，灯光在街道上投下昏暗的影子，风从远处吹来，树叶轻轻摇晃。"
        "他站在窗边看着远处的天空，心中想着许多事情，却没有说话，也没有移动。"
    ) * 4
    result = density_findings("正常推进的一段。\n\n" + paragraph)
    assert result["findings"]
    finding = result["findings"][0]
    assert finding["position"]["paragraph_index"] == 2
    assert finding["advisory"] is True and finding["requires_review"] is True
    assert finding["evidence"]


def test_empty_content_is_unverified_not_zero_score():
    result = density_findings("")
    assert result["status"] == "not_evaluated"
    assert result["findings"] == [] and result["overall"] == {}


def test_advisory_density_does_not_enter_scores_but_reaches_findings():
    from core.quality_inspector import QualityInspector

    finding = {"code": "info_density_thin_segment"}
    enhanced = {"info_density_advisory": {
        "status": "evaluated", "advisory": True, "score": 10, "findings": [finding],
    }}

    class Harness:
        def _collect_enhanced_dimensions(self, *_args):
            return enhanced

        def _merge_enhanced_l0(self, *_args):
            return None

        _merge_enhanced_scores = staticmethod(QualityInspector._merge_enhanced_scores)
        _attach_enhanced_extras = QualityInspector._attach_enhanced_extras

        def _log(self, *_args, **_kwargs):
            return None

    inspection = {"scores": {"plot": 80}, "issues": [], "suggestions": []}
    QualityInspector._merge_enhanced_dimensions(Harness(), "正文", 1, {}, inspection)
    assert inspection["scores"] == {"plot": 80}
    assert inspection["advisory_findings"] == [finding]
    assert inspection["_enhanced_dimensions"]["info_density_advisory"]["findings"] == [finding]


def test_voice_dimension_records_real_score_and_uses_no_default_100():
    from core.quality_dimension_scoring_mixin import QualityDimensionScoringMixin

    class Voice:
        def evaluate_dialogue_distinction(self, _content):
            return {"overall_score": 88, "suggestions": []}

    class Harness(QualityDimensionScoringMixin):
        _current_task_plan = {}

        @property
        def ai_controller(self):
            return None

    import core.character_voice_fingerprint as voice_module
    original = voice_module.CharacterVoiceFingerprint
    voice_module.CharacterVoiceFingerprint = lambda **_kwargs: Voice()
    try:
        enhanced = {}
        Harness()._dim_voice_distinction(enhanced, "对话正文")
        assert enhanced["voice_distinction"]["score"] == 88
        assert enhanced["voice_distinction"]["status"] == "evaluated"
    finally:
        voice_module.CharacterVoiceFingerprint = original


def test_voice_missing_score_is_not_100_or_zero():
    from core.quality_dimension_scoring_mixin import QualityDimensionScoringMixin

    class Voice:
        def evaluate_dialogue_distinction(self, _content):
            return {"suggestions": []}

    class Harness(QualityDimensionScoringMixin):
        _current_task_plan = {}
        ai_controller = None

    import core.character_voice_fingerprint as voice_module
    original = voice_module.CharacterVoiceFingerprint
    voice_module.CharacterVoiceFingerprint = lambda **_kwargs: Voice()
    try:
        enhanced = {}
        Harness()._dim_voice_distinction(enhanced, "对话正文")
        assert enhanced["voice_distinction"]["status"] == "not_evaluated"
        assert "score" not in enhanced["voice_distinction"]
    finally:
        voice_module.CharacterVoiceFingerprint = original
