"""结构化写作向导不得绕过创作指导包创建；不调用真实 LLM。"""
from __future__ import annotations

import json

from core.writing_project_creation import finish_without_outline


class _Service:
    def _decide_deep_lore(self, spec):
        return False, {}, "flat"

    def _run_deep_lore(self, *args, **kwargs):
        return None

    def post_create_finalize(self, *args, **kwargs):
        return None


def test_wizard_finish_generates_and_saves_missing_guidance_pack(tmp_path, monkeypatch):
    import core.project_guidance_pack as guidance

    calls = []

    def fake_build(prompt, genre_label="", style_keywords=None):
        calls.append((prompt, genre_label))
        return {"version": 1, "source": "fallback", "genre_label": genre_label}

    monkeypatch.setattr(guidance, "build_guidance_pack", fake_build)
    spec = {"genre": "都市悬疑"}

    result = finish_without_outline(
        _Service(), {"task_id": "t1"}, spec, str(tmp_path), "写一本都市悬疑",
        {"project_dir": str(tmp_path)}, "t1",
    )

    path = tmp_path / "03_设定" / "创作指导包.json"
    assert result["status"] == "complete"
    assert path.is_file()
    assert json.loads(path.read_text(encoding="utf-8"))["source"] == "fallback"
    assert spec["guidance_pack"]["source"] == "fallback"
    assert calls == [("写一本都市悬疑", "都市悬疑")]


def test_wizard_finish_does_not_overwrite_existing_pack(tmp_path, monkeypatch):
    import core.project_guidance_pack as guidance

    existing_dir = tmp_path / "02_设定"
    existing_dir.mkdir()
    path = existing_dir / "创作指导包.json"
    original = {"version": 1, "source": "manual", "narrative_guidance": "用户手写"}
    path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")

    def fail_build(*args, **kwargs):
        raise AssertionError("existing pack must not be regenerated")

    monkeypatch.setattr(guidance, "build_guidance_pack", fail_build)
    spec = {}

    finish_without_outline(
        _Service(), {"task_id": "t1"}, spec, str(tmp_path), "新需求",
        {"project_dir": str(tmp_path)}, "t1",
    )

    assert json.loads(path.read_text(encoding="utf-8")) == original


def test_wizard_preserves_legacy_02_setting_pack(tmp_path, monkeypatch):
    import core.project_guidance_pack as guidance

    legacy_dir = tmp_path / "02_设定"
    legacy_dir.mkdir()
    path = legacy_dir / "创作指导包.json"
    original = {"version": 1, "source": "manual", "narrative_guidance": "旧项目手写"}
    path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")

    def fail_build(*args, **kwargs):
        raise AssertionError("legacy existing pack must not be regenerated")

    monkeypatch.setattr(guidance, "build_guidance_pack", fail_build)

    finish_without_outline(
        _Service(), {"task_id": "t1"}, {}, str(tmp_path), "新需求",
        {"project_dir": str(tmp_path)}, "t1",
    )

    assert json.loads(path.read_text(encoding="utf-8")) == original
    assert not (tmp_path / "03_设定" / "创作指导包.json").exists()


def test_wizard_does_not_overwrite_corrupt_existing_pack(tmp_path, monkeypatch):
    import core.project_guidance_pack as guidance

    pack_dir = tmp_path / "02_设定"
    pack_dir.mkdir()
    path = pack_dir / "创作指导包.json"
    path.write_text("{broken user guidance", encoding="utf-8")

    def fail_build(*args, **kwargs):
        raise AssertionError("corrupt existing pack must not be regenerated automatically")

    monkeypatch.setattr(guidance, "build_guidance_pack", fail_build)

    finish_without_outline(
        _Service(), {"task_id": "t1"}, {}, str(tmp_path), "新需求",
        {"project_dir": str(tmp_path)}, "t1",
    )

    assert path.read_text(encoding="utf-8") == "{broken user guidance"
