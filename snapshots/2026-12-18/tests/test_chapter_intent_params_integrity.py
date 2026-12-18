"""章节意图参数不能把 LLM 脏类型带进删稿、评估或批量写作。"""

import pytest

from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin
from core.ai_controller_outline_actions_mixin import AIOutlineActionMixin
from core.intent_analyzer import IntentAnalyzer


def test_merge_normalizes_numeric_strings_and_marks_invalid_batch():
    analyzer = object.__new__(IntentAnalyzer)
    valid = analyzer._merge_params(
        {}, {"target_chapters": ["3", 5], "batch_size": "2"}, "chapter_writing"
    )
    assert valid["target_chapters"] == [3, 5]
    assert valid["batch_size"] == 2
    assert "param_error" not in valid

    invalid = analyzer._merge_params(
        {}, {"batch_size": "bad"}, "chapter_writing"
    )
    assert invalid.get("param_error")
    mode = analyzer._infer_generation_mode(
        "继续写", "continue_generation", invalid
    )
    assert mode == "continue"


@pytest.mark.parametrize(
    ("method_name", "args"),
    [
        ("_handle_chapter_writing", ("写第3章",)),
        ("_handle_chapter_rewrite", ("重写第3章",)),
        ("_handle_chapter_evaluation", ("评估第3章",)),
        ("_handle_batch_generation", ("继续批量写",)),
    ],
)
def test_chapter_actions_reject_invalid_params_before_side_effects(method_name, args):
    host = AIChapterActionHandlerMixin()
    result = getattr(host, method_name)(
        *args, params={"target_chapters": ["bad"], "batch_size": "bad"}
    )

    assert result["action"] == "chat"
    assert result["status"] == "invalid_intent_params"
    assert result.get("need_confirm") is True


class _RangeHost(AIOutlineActionMixin):
    def __init__(self):
        self.current_intent_params = {"target_chapters": ["3", "5"]}

    def _log(self, message, level="INFO", *args, **kwargs):
        del message, level, args, kwargs

    def _get_last_completed_chapter(self, task_plan):
        del task_plan
        return 2


def test_compute_range_normalizes_llm_numeric_strings():
    result = _RangeHost()._compute_chapter_range({"project_dir": ""}, 10)
    assert result == (3, 5)


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("写第三章到第五章", [3, 4, 5]),
        ("帮我把第五章到第八章批量生成", [5, 6, 7, 8]),
        ("写第3至第5章", [3, 4, 5]),
        ("写3-5章", [3, 4, 5]),
    ],
)
def test_chapter_ranges_preserve_chinese_numeric_endpoints(prompt, expected):
    params = object.__new__(IntentAnalyzer)._extract_advanced_params(prompt)
    assert params["target_chapters"] == expected


def test_first_five_chapters_means_prefix_not_chapter_five():
    params = object.__new__(IntentAnalyzer)._extract_advanced_params("写前5章")
    assert params["target_chapters"] == [1, 2, 3, 4, 5]


def test_enumerated_chapters_remain_explicit_selection():
    params = object.__new__(IntentAnalyzer)._extract_advanced_params("写第3、5、8章")
    assert params["target_chapters"] == [3, 5, 8]


def test_noncontiguous_selection_is_rejected_instead_of_generating_fill_chapters():
    host = AIChapterActionHandlerMixin()
    result = host._handle_chapter_writing(
        "写第3、5、8章", params={"target_chapters": [3, 5, 8]}
    )
    assert result["status"] == "noncontiguous_chapter_selection"
    assert result["action"] == "chat"
    assert "3、5、8" in result["explanation"]


def test_noncontiguous_rewrite_is_rejected_before_any_delete(monkeypatch):
    import core.ai_controller_chapter_actions_mixin as actions

    def fail_delete(*args, **kwargs):
        message = "非连续重写在完整重建能力确认前不得删除原稿"
        raise AssertionError(message)

    monkeypatch.setattr(actions, "_delete_chapter_dirs", fail_delete)
    host = AIChapterActionHandlerMixin()
    result = host._handle_chapter_rewrite(
        "重写第3、5、8章", params={"target_chapters": [3, 5, 8]}
    )
    assert result["status"] == "noncontiguous_chapter_selection"
    assert result["target_chapters"] == [3, 5, 8]
