"""质检兼容别名的 TypeError 降级不得因缺必选参数二次崩溃。"""

from core.quality_inspector import QualityInspector


class _LegacyInspector(QualityInspector):
    @property
    def _ai_quality_check(self):
        msg = "legacy path unavailable"
        raise AttributeError(msg)

    def inspect_chapter(self, *args, **kwargs):
        if len(args) == 2:
            msg = "legacy positional call unsupported"
            raise TypeError(msg)
        assert args[2] == {"min_words": 100}
        assert args[3] == {"project_dir": "project"}
        assert args[4] is None
        return {"passed": True, "score": 90}


def test_inspect_chapter_fallback_forwards_required_context():
    inspector = object.__new__(_LegacyInspector)

    result = inspector._ai_comprehensive_analysis(
        "正文",
        3,
        task_plan={"project_dir": "project"},
        quality_rules={"min_words": 100},
    )

    assert result["passed"] is True
