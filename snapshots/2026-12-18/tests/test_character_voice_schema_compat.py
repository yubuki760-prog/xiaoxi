"""角色声音指纹旧持久化 schema 兼容回归。"""

import json

from core.character_voice_fingerprint import CharacterVoiceFingerprint, VoiceFingerprint


def test_fingerprint_from_dict_ignores_persisted_envelope_version():
    data = VoiceFingerprint(
        character_id="char_vf_0001",
        character_name="林默",
        catchphrases=["走吧"],
        chapters_analyzed={3},
    ).to_dict()
    data["_version"] = "1.0"

    restored = VoiceFingerprint.from_dict(data)

    assert restored.character_id == "char_vf_0001"
    assert restored.character_name == "林默"
    assert restored.catchphrases == ["走吧"]
    assert restored.chapters_analyzed == {3}


def test_load_persisted_restores_character_file_with_version(tmp_path):
    data = VoiceFingerprint(
        character_id="char_vf_0001",
        character_name="林默",
        total_dialogues_analyzed=8,
    ).to_dict()
    data["_version"] = "1.0"
    (tmp_path / "林默.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )
    instance = object.__new__(CharacterVoiceFingerprint)
    instance._data_dir = tmp_path
    instance._fingerprints = {}
    instance._character_name_to_id = {}
    instance._next_id_counter = 1
    instance._log = lambda message, level="INFO": None

    instance._load_persisted()

    assert set(instance._fingerprints) == {"林默"}
    assert instance._fingerprints["林默"].total_dialogues_analyzed == 8
    assert instance._character_name_to_id["林默"] == "char_vf_0001"


def test_project_instances_and_persistence_are_isolated(tmp_path):
    root_a, root_b = tmp_path / "a", tmp_path / "b"
    voice_a = CharacterVoiceFingerprint(project_dir=root_a)
    voice_b = CharacterVoiceFingerprint(project_dir=root_b)
    try:
        assert voice_a is not voice_b
        assert voice_a._data_dir == root_a / "system" / "voice_fingerprint"
        assert voice_b._data_dir == root_b / "system" / "voice_fingerprint"
        voice_a._fingerprints["林默"] = VoiceFingerprint(character_name="林默", speech_rate=12.0)
        voice_b._fingerprints["林默"] = VoiceFingerprint(character_name="林默", speech_rate=34.0)
        voice_a._persist_fingerprint(voice_a._fingerprints["林默"])
        voice_b._persist_fingerprint(voice_b._fingerprints["林默"])

        CharacterVoiceFingerprint.reset_instance()
        reopened_a = CharacterVoiceFingerprint(project_dir=root_a)
        reopened_b = CharacterVoiceFingerprint(project_dir=root_b)
        assert reopened_a is not voice_a and reopened_b is not voice_b
        assert reopened_a.get_fingerprint("林默").speech_rate == 12.0
        assert reopened_b.get_fingerprint("林默").speech_rate == 34.0
    finally:
        CharacterVoiceFingerprint.reset_instance()


def test_unbound_constructor_keeps_legacy_single_instance():
    CharacterVoiceFingerprint.reset_instance()
    try:
        assert CharacterVoiceFingerprint() is CharacterVoiceFingerprint.get_instance()
    finally:
        CharacterVoiceFingerprint.reset_instance()


def test_writing_planner_passes_project_dir_to_voice(tmp_path):
    from core.chapter_writing_planner import ChapterWritingPlanner

    planner = object.__new__(ChapterWritingPlanner)
    planner._voice_fingerprint = None
    planner.log_callback = None
    voice = planner._get_voice_fingerprint()
    assert voice.project_dir is None
    planner._voice_fingerprint = None
    planner.project_dir = str(tmp_path)
    voice = planner._get_voice_fingerprint()
    assert voice.project_dir == tmp_path.resolve()
    CharacterVoiceFingerprint.reset_instance()


def test_character_lines_use_project_voice_guide(tmp_path):
    from core.context_character_lines_mixin import ContextCharacterLinesMixin

    voice = CharacterVoiceFingerprint(project_dir=tmp_path)
    voice._fingerprints["林默"] = VoiceFingerprint(
        character_name="林默", total_dialogues_analyzed=3,
        sample_dialogs=["“走吧。”", "“知道了。”", "“别问。”"],
    )

    class _Lines(ContextCharacterLinesMixin):
        def _relationship_project_dir(self):
            return str(tmp_path)

    lines = []
    _Lines()._lfc_voice_guide("林默", lines)
    assert any("声音特征" in line for line in lines)
    assert voice._voice_guides["林默"].character_name == "林默"
    CharacterVoiceFingerprint.reset_instance()


def test_quality_voice_dimension_uses_current_task_project(tmp_path, monkeypatch):
    import core.character_voice_fingerprint as voice_module
    from core.quality_dimension_scoring_mixin import QualityDimensionScoringMixin

    captured = []

    class _FakeVoice:
        def __init__(self, project_dir=None):
            captured.append(project_dir)

        def evaluate_dialogue_distinction(self, content):
            return {"overall_score": 40, "suggestions": ["减少相同口癖"]}

    monkeypatch.setattr(voice_module, "CharacterVoiceFingerprint", _FakeVoice)

    class _Scoring(QualityDimensionScoringMixin):
        _current_task_plan = {"project_dir": str(tmp_path)}

        def _log(self, *args, **kwargs):
            return None

    enhanced = {}
    scoring = _Scoring()
    scoring._dim_voice_distinction(enhanced, "对话")
    assert captured == [str(tmp_path)]
    assert enhanced["voice_distinction"]["score"] == 40
    assert enhanced["voice_distinction"]["suggestion"] == "减少相同口癖"
    voice_module.CharacterVoiceFingerprint = type(
        "_HighScoreVoice", (), {"__init__": lambda self, project_dir=None: None,
        "evaluate_dialogue_distinction": lambda self, content: {"overall_score": 90}}
    )
    scoring._dim_voice_distinction(enhanced, "对话")
    assert enhanced["voice_distinction"]["score"] == 40
