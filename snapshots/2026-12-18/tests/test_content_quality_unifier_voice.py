"""CQU 步骤4只使用当前项目已有的声音指纹，不读取空的旧双源。"""

from core.content_quality_unifier import ContentQualityUnifier


class _Voice:
    def __init__(self, project_dir):
        self.project_dir = project_dir

    def generate_writing_guide(self, novel_id="", **_kwargs):
        return {"guide": f"项目 {self.project_dir} 的声线：简洁、克制。"}


def test_step4_lazy_loads_project_fingerprint_and_injects_guide(monkeypatch, tmp_path):
    unifier = ContentQualityUnifier(enable_prompt_depth=False)
    monkeypatch.setattr(
        "core.character_voice_fingerprint.CharacterVoiceFingerprint", _Voice,
    )
    fragments = []
    plan = {"project_dir": str(tmp_path)}

    result = unifier.enhance_generation_pipeline(
        "原始提示", task_plan=plan, enable_scene_architecture=False,
        enable_emotional_resonance=False, enable_writing_technique=False,
        enable_prompt_depth=False,
    )

    assert any(str(tmp_path) in fragment for fragment in result.enhanced_prompt.split("\n"))
    voice = unifier._character_voice
    assert voice is not None
    assert voice.__dict__["project_dir"] == str(tmp_path)
    assert fragments == []


def test_step4_without_project_or_guided_data_is_explicit_skip():
    unifier = ContentQualityUnifier(enable_prompt_depth=False)
    result = unifier.enhance_generation_pipeline(
        "原始提示", enable_scene_architecture=False,
        enable_emotional_resonance=False, enable_writing_technique=False,
        enable_prompt_depth=False,
    )
    step = next(item for item in result.steps if item.step_name == "角色声音增强")
    assert step.success is True
    assert "无当前项目声音数据" in step.content
