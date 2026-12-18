"""分卷 LLM 载荷中的坏卷项不得中断整书大纲或生成零卷假成功。"""

from core.outline_volume_generator_mixin import OutlineVolumeGeneratorMixin


class _Host(OutlineVolumeGeneratorMixin):
    def __init__(self):
        self.logs = []

    def _log(self, msg: str, level: str = "INFO") -> None:
        self.logs.append((level, msg))

    def _safe_int(self, val, default=0) -> int:
        try:
            return int(val)
        except (TypeError, ValueError):
            return default


def test_single_volume_breakdown_filters_non_dict_entries():
    host = _Host()
    result = host._gvo_single_volume_breakdown(
        {"volume_breakdown": ["bad", {"name": "第一卷"}, None, {"name": "第二卷"}]},
        expected_volumes=2,
        total_chapters=40,
        title="长夜",
        genre="悬疑",
    )

    assert [item["name"] for item in result] == ["第一卷", "第二卷"]


def test_all_invalid_volumes_fall_back_to_single_volume_not_zero():
    host = _Host()
    result = host._gvo_single_volume_breakdown(
        {"volume_breakdown": ["bad", None]},
        expected_volumes=2,
        total_chapters=40,
        title="长夜",
        genre="悬疑",
    )

    assert len(result) == 1
    assert result[0]["name"] == "长夜"
    assert result[0]["estimated_chapters"] == 40


def test_prepare_context_skips_non_dict_previous_volumes():
    host = _Host()
    values = host._gvo_prepare_volume_context(
        2,
        {"name": "第二卷", "estimated_chapters": 20},
        None,
        ["bad", {"vol": 1, "name": "第一卷", "core_goal": "启程"}],
        {},
        "悬疑",
        20,
    )

    assert "第一卷" in values[5]
    assert "bad" not in values[5]
