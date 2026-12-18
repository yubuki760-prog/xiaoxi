"""题材软化 P2 · 兜底/默认值中性化契约测试（RED 先行 → GREEN）

依据 test_output/设计_题材软化为动态指导.md §3-P2、§4、§7（不变量 N1-N6、R4）：
- writing_constants 题材默认值 → 通用常量（题材数据降级资料，仅检索不驱动）；
- genre_awareness.get_genre_default_names/settings 语义降级：仅供兜底+标注，不主动注入；
- ai_controller 默认主角名/默认设定消费点 → 记录软标签，不按题材定制。
"""
from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(rel_path: str) -> str:
    with open(os.path.join(ROOT, rel_path), encoding="utf-8") as f:
        return f.read()


def _func_body(rel_path: str, func_name: str) -> str:
    """截取 def <func_name> 到下一个顶层 def 之间的源码（源码级锁用）。"""
    src = _read(rel_path)
    marker = f"def {func_name}("
    start = src.index(marker)
    end = src.find("\ndef ", start + 1)
    if end == -1:
        end = src.find("\nclass ", start + 1)
    return src[start:] if end == -1 else src[start:end]


class TestStyleParamsNeutral:
    """题材风格参数默认值中性化：不随题材变。"""

    def test_style_params_identical_across_genres(self):
        from core.writing_constants import get_genre_style_params

        assert get_genre_style_params("玄幻") == get_genre_style_params("言情")
        assert get_genre_style_params("玄幻") == get_genre_style_params("")

    def test_style_params_default_pacing_neutral(self):
        from core.writing_constants import get_genre_style_params

        assert get_genre_style_params("玄幻")["pacing_speed"] == "medium"

    def test_is_genre_fast_paced_neutral(self):
        from core.writing_constants import is_genre_fast_paced, is_genre_slow_paced

        assert is_genre_fast_paced("玄幻") is False
        assert is_genre_slow_paced("言情") is False


class TestGenreValueLookupsNeutral:
    """题材→值查询中性化：钩子偏好/节奏档不再按题材分。"""

    def test_hook_preferences_universal(self):
        from core.writing_constants import get_genre_hook_preferences

        universal = ["悬念钩子", "人物钩子", "反转钩子"]
        assert get_genre_hook_preferences("悬疑") == universal
        assert get_genre_hook_preferences("言情") == universal

    def test_pacing_tier_neutral(self):
        from core.writing_constants import get_genre_pacing_tier

        assert get_genre_pacing_tier("言情") == "medium"
        assert get_genre_pacing_tier("玄幻") == "medium"


class TestGenreDefaultsDowngrade:
    """genre_awareness 两函数语义降级：仅供兜底 + 显式标注（N3）。"""

    def test_default_settings_fallback_annotation(self):
        from core.genre_awareness import get_genre_default_settings

        settings = get_genre_default_settings("玄幻", "主角")
        assert settings.get("_source") == "genre_reference_fallback"
        assert settings.get("_genre_soft_label") == "玄幻"

    def test_default_settings_no_internal_pollution(self):
        from core.genre_awareness import get_genre_default_settings

        s1 = get_genre_default_settings("玄幻", "主角")
        s2 = get_genre_default_settings("言情", "主角")
        assert s1 is not s2  # 标注不得写穿内部共享模板

    def test_r4_reference_names_retained(self):
        # R4：题材知识不删除——名库仍可作资料查询
        from core.genre_awareness import get_genre_default_names

        names = get_genre_default_names("玄幻")
        assert isinstance(names, list) and len(names) > 0


class TestAiControllerNeutralDefaults:
    """ai_controller 消费点改记录软标签：默认值不随题材变。"""

    def test_default_protagonist_name_neutral(self):
        from core.ai_controller import _generate_default_protagonist_name

        assert _generate_default_protagonist_name("玄幻") == _generate_default_protagonist_name("言情")
        assert _generate_default_protagonist_name("玄幻") == _generate_default_protagonist_name("")

    def test_genre_aware_defaults_neutral(self):
        from core.ai_controller import _generate_genre_aware_defaults

        assert _generate_genre_aware_defaults("玄幻", "林澈") == _generate_genre_aware_defaults("言情", "林澈")
        assert _generate_genre_aware_defaults("玄幻", "林澈") == _generate_genre_aware_defaults("", "林澈")


class TestSourceLevelLock:
    """源码级锁：防题材硬分支回潮 + R4 资料保留锁。"""

    def test_style_params_getter_no_genre_index(self):
        body = _func_body("core/writing_constants.py", "get_genre_style_params")
        assert "_GENRE_STYLE_PARAMS[" not in body
        assert "_DEFAULT_STYLE_PARAMS" in body

    def test_no_active_injection_of_genre_default_names(self):
        body = _func_body("core/ai_controller_creation_helpers.py", "_generate_default_protagonist_name")
        # 调用式断言：禁止调用注入（docstring 提及接口名不算注入）
        assert "get_genre_default_names(" not in body

    def test_no_active_injection_of_genre_default_settings(self):
        body = _func_body("core/ai_controller_creation_helpers.py", "_generate_genre_aware_defaults")
        # 调用式断言：禁止调用注入（docstring 提及接口名不算注入）
        assert "get_genre_default_settings(" not in body

    def test_r4_genre_data_retained(self):
        wc = _read("core/writing_constants.py")
        assert "_GENRE_STYLE_PARAMS = {" in wc
        assert '"玄幻"' in wc  # 题材资料数据不删除（R4）
        assert "GENRE_HOOK_PREFERENCES" in wc
        assert "GENRE_PACING_TIER" in wc
        ga = _read("core/genre_awareness.py")
        assert "def get_genre_default_names(" in ga
        assert "def get_genre_default_settings(" in ga
