from __future__ import annotations

import pytest

from core.unified_outline_pipeline import UnifiedOutlinePipeline


@pytest.fixture
def pipe(tmp_path):
    pipeline = UnifiedOutlinePipeline()
    assert pipeline.initialize(str(tmp_path / "outline_proj")) is True
    return pipeline


@pytest.mark.parametrize("volumes", [None, "bad", {"vol": 1}, [None, "bad", 42]])
def test_non_list_or_malformed_volumes_do_not_abort_import(pipe, volumes):
    result = pipe.import_from_outline_manager(
        {"title": "书", "genre": "悬疑", "chapters": [], "volumes": volumes},
        outline_id="o1",
    )

    assert result["success"] is True
    assert result["volumes_imported"] == 0


def test_valid_and_non_mapping_volumes_are_filtered_together(pipe):
    result = pipe.import_from_outline_manager(
        {
            "title": "书",
            "chapters": [],
            "volumes": [None, {"vol": 2, "name": "第二卷"}, "bad"],
        },
        outline_id="o1",
    )

    assert result["success"] is True
    assert result["volumes_imported"] == 1
    outline = pipe.get_outline("o1")
    assert outline is not None
    assert outline["volumes"][0]["name"] == "第二卷"


def test_non_mapping_enhanced_and_meta_do_not_abort_chapter_import(pipe):
    result = pipe.import_from_outline_manager(
        {
            "title": "书",
            "chapters": [{"title": "第一章", "summary": "开端", "_enhanced": "bad"}],
            "world_truth_levels": "bad",
            "deep_settings": 123,
            "_hierarchical_meta": "bad",
        },
        outline_id="o1",
    )

    assert result["success"] is True
    assert result["chapters_imported"] == 1
