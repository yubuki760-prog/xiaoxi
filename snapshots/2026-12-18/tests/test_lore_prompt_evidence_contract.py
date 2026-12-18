"""揭露/设定合规提示必须携带权威事实并要求可定位引文。"""
from __future__ import annotations

import ast
import inspect
from pathlib import Path

from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin


def _function_source(func: object) -> str:
    """Read the named function from disk instead of trusting stale linecache rows."""
    source_path = inspect.getsourcefile(func)
    assert source_path is not None
    source = Path(source_path).read_text(encoding="utf-8")
    tree = ast.parse(source)
    node = next(
        item for item in ast.walk(tree)
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
        and item.name == func.__name__
    )
    segment = ast.get_source_segment(source, node)
    assert segment is not None
    return segment


def test_lore_prompt_requires_verbatim_quote_and_forbids_invented_schedule():
    from core.quality_lore_prompt import build_lore_prompt

    prompt = build_lore_prompt(
        "正文", 1, {"chapters": [{"chapter_num": 1, "summary": "她听到警报"}]},
    )
    assert "quote" in prompt
    assert "不得从下一章摘要自行推断时间表" in prompt
    assert "无权威下一章揭露计划" in prompt


def test_setting_compliance_prompt_wires_authorized_context():
    delegate = _function_source(QualityAIConsistencyMixin._check_setting_compliance_ai)
    assert "check_setting_compliance_ai" in delegate
    from core.setting_compliance_review import check_setting_compliance_ai

    source = _function_source(check_setting_compliance_ai)
    assert "authorized_context" in source
    assert "既有授权" in source
