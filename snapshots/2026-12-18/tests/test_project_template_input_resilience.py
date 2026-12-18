"""P398: project bootstrap must reject corrupt metadata before writing.

The generator is the first write path for a new novel.  Malformed LLM JSON or
conversation rows must not abort blueprint validation, allocate billions of
outline rows or serialize non-text identity fields into incompatible paths.
"""
from __future__ import annotations

from typing import Any, cast

import pytest

from core.project_template_generator import ProjectTemplateGenerator


@pytest.fixture
def generator(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> ProjectTemplateGenerator:
    instance = ProjectTemplateGenerator(log_callback=lambda _message: None)
    monkeypatch.setattr(instance, "base_dir", tmp_path)
    monkeypatch.setattr(
        "core.project_template_generator.KNOWLEDGE_BASE_DIR", str(tmp_path / "kb")
    )
    return instance


def test_conversation_rows_normalized(
    generator: ProjectTemplateGenerator, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "core.llm_utils.llm_call", lambda **_kwargs: {"success": False}
    )
    history: list[Any] = [None, "bad", {"role": None, "content": 7}]
    history.extend({"role": "user", "content": f"设定{i}"} for i in range(9))
    empty = generator._purify_long_conversation(cast(Any, history[:2]))
    assert empty == ""
    text = generator._purify_long_conversation(cast(Any, history))
    assert "user: 7" in text
    assert "user: 设定8" in text


@pytest.mark.parametrize("chapters", [None, "many", float("nan"), -4, 0])
def test_blueprint_bad_chapter_count_uses_default(
    generator: ProjectTemplateGenerator, chapters: Any
) -> None:
    result = generator._validate_project_blueprint(
        "写小说", {"total_chapters": chapters, "words_per_chapter": 3000}
    )
    assert result["status"] == "valid"
    assert isinstance(result["warnings"], list)


def test_blueprint_large_numbers_are_finite(generator: ProjectTemplateGenerator) -> None:
    result = generator._validate_project_blueprint(
        "写小说", {"total_chapters": 501, "words_per_chapter": float("inf")}
    )
    assert result["warnings"]
    assert all(isinstance(item, str) for item in result["warnings"])


@pytest.mark.parametrize("total", [None, "bad", float("nan"), -3, 0, 10**100])
def test_synthetic_outline_invalid_total_uses_safe_default(
    generator: ProjectTemplateGenerator, total: Any
) -> None:
    outline = generator._synthetic_fallback_outline({
        "title": "书", "genre": "玄幻", "total_chapters": total,
        "words_per_chapter": 2500,
    })
    assert outline["total_chapters"] == 10
    assert len(outline["chapter_outlines"]) == 10


@pytest.mark.parametrize("total", [5001, 9999])
def test_synthetic_outline_rejects_unsupported_large_total(
    generator: ProjectTemplateGenerator, total: Any
) -> None:
    with pytest.raises(ValueError, match="5000"):
        generator._synthetic_fallback_outline({"total_chapters": total})


def test_synthetic_outline_bad_width_uses_default(
    generator: ProjectTemplateGenerator,
) -> None:
    outline = generator._synthetic_fallback_outline({
        "total_chapters": 2, "words_per_chapter": None,
    })
    assert outline["words_per_chapter"] == 2500


def test_project_identity_and_request_normalized(
    generator: ProjectTemplateGenerator, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: dict[str, Any] = {}

    def fake_dir(project_id: str, **_kwargs: Any) -> str:
        path = tmp_path / "project"
        (path / "system").mkdir(parents=True, exist_ok=True)
        created["id"] = project_id
        return str(path)

    monkeypatch.setattr(
        "core.project_template_generator.ensure_project_dir", fake_dir
    )
    monkeypatch.setattr(
        generator, "_create_directory_structure", lambda _dir, _info: ["system"]
    )
    monkeypatch.setattr(generator, "_create_initial_files", lambda _dir, _info: [])
    result = generator.create_novel_project(
        cast(Any, None),
        {
            "genre": None,
            "world_type": None,
            "title": 7,
            "main_character": None,
            "total_chapters": "bad",
            "words_per_chapter": float("nan"),
        },
    )
    assert result["success"] is True
    assert result["genre"] == "未知"
    assert result["title"] == "未命名"
    assert result["main_character"] == "未知"
    assert result["total_chapters"] == 100
    assert created["id"]
