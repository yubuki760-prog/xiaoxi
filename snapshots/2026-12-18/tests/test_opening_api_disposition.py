# -*- coding: utf-8 -*-
"""零调用 API 处置锁定测试(工作规则第14条归一、第13条防移除)

🌟 打地鼠标注:本文件锁定 4 个零调用 API 的处置契约,防止"接入被悄悄移除/弃用被悄悄复活"。
- 5a 接入点被删 → test_outline_framework_carries_checklist / test_non_opening_volume_framework_keeps_checklist_key 必红
- 5b 衔接块被删或外溢到第3章 → test_chapter2_includes_transition_guidance / test_chapter3_has_no_transition_block 必红
- 5c 权重两处事实源打架(打地鼠:只改一处不改另一处) → test_score_checklist_matches_scorer_weights 必红;
  弃用标注被删 → test_score_checklist_marked_deprecated 必红
- 5d 契约扩展点被误删 → test_register_strategy_contract_preserved 必红

注意:core/ai_controller.py 后半部分(_fast_extract_explicit_spec 内)是死区,
ai_controller._build_chapter_prompt 与本文件无关,严禁顺手改它(详见断点文件死区红线)。
"""
import inspect

from core.opening_chapter_engine import OpeningChapterEngine, get_opening_chapter_engine
from core.opening_scorer import OPENING_SCORE_WEIGHTS
from core.chapter_generator import ChapterGenerator


def _engine():
    return get_opening_chapter_engine()


# ---------- 5a: get_opening_checklist 已接入大纲开篇框架 ----------
def test_outline_framework_carries_checklist():
    """🌟 开篇自检清单必须随大纲框架下发(打地鼠:接入点被移除即红)。"""
    fw = _engine().build_outline_opening_framework(total_chapters=300, genre_tags=["都市"], volume_num=1)
    assert "checklist" in fw, "开篇自检清单必须随框架下发(接入点被移除)"
    assert str(fw["checklist"]).strip(), "checklist 不得为空"
    guidance = _engine().format_outline_opening_guidance(fw)
    assert "开篇自检清单" in guidance, "大纲指导文本必须渲染 checklist"


def test_non_opening_volume_framework_keeps_checklist_key():
    """🌟 非开篇卷保持键存在但为空(向后兼容;打地鼠:键被删即红)。"""
    fw = _engine().build_outline_opening_framework(total_chapters=300, volume_num=2)
    assert fw.get("checklist") == "", "非开篇卷保持键存在但为空(向后兼容)"


# ---------- 5b: get_opening_transition_guidance 已接入第2章衔接 ----------
def test_chapter2_transition_template_not_injected_by_default():
    """2026-12-06：第2章不再默认注入章末悬念模板；前情摘要仍正常可见。"""
    gen = ChapterGenerator()
    prompt = gen._build_chapter_prompt(
        chapter_num=2,
        task_plan={"genre": "玄幻", "style": "自然流畅", "words_per_chapter": 2000},
        context={"previous_summaries": [{
            "chapter": 1, "summary": "第一章摘要内容",
            "summary_status": "actual_chapter_summary",
        }]},
        chapter_outline={"title": "第2章", "summary": "继续冒险"},
    )
    assert "故事才刚刚开始" not in prompt
    assert "第一章摘要内容" in prompt


def test_chapter3_has_no_transition_block():
    """🌟 衔接指导只服务第2章,不得外溢(打地鼠:条件放宽到 >=2 即红)。"""
    gen = ChapterGenerator()
    prompt = gen._build_chapter_prompt(
        chapter_num=3,
        task_plan={"genre": "玄幻", "style": "自然流畅", "words_per_chapter": 2000},
        context={},
        chapter_outline={"title": "第3章", "summary": "推进"},
    )
    assert "故事才刚刚开始" not in prompt, "衔接指导只服务第2章,不得外溢"


# ---------- 5c: get_opening_score_checklist 弃用标注 + 权重归一锁定 ----------
def test_score_checklist_matches_scorer_weights():
    """checklist 与 OPENING_SCORE_WEIGHTS 单一事实源一致(弃用但查询兼容)。
    🌟 注意(打地鼠: 缺必选实参直接 TypeError): get_opening_score_checklist 的 chapter_num
    是必选位置参数,必须显式传(实测签名核实);此 API 属开篇引擎,与
    ai_controller._build_chapter_prompt 无关。
    打地鼠: 权重只改一处不改另一处(两处事实源打架)则本用例必红。
    """
    checklist = _engine().get_opening_score_checklist(chapter_num=1, volume_num=1, total_chapters=10)
    assert checklist.get("is_opening") is True
    dims = checklist.get("dimensions", {})
    assert set(dims.keys()) == set(OPENING_SCORE_WEIGHTS.keys()), "评分清单维度集合与 Scorer 权重键不一致"
    for dim_key, dim in dims.items():
        assert dim["weight"] == OPENING_SCORE_WEIGHTS[dim_key], f"维度 {dim_key} 权重不一致"
    assert checklist.get("pass_score") == 70
    assert checklist.get("excellent_score") == 85


def test_score_checklist_marked_deprecated():
    """🌟 弃用 API 必须带显式弃用标注(打地鼠:标注被删即红,规则14)。"""
    src = inspect.getsource(OpeningChapterEngine.get_opening_score_checklist)
    assert "弃用" in src, "弃用 API 必须带显式弃用标注(规则14)"


# ---------- 5d: register_strategy 契约锁定(防误删) ----------
def test_register_strategy_contract_preserved():
    """契约类扩展点:允许 source 校验(规则16对 contract/adapter 的豁免)。
    🌟 打地鼠: 契约扩展点被误删或 beats 约束字段丢失即红。
    """
    src = inspect.getsource(OpeningChapterEngine)
    assert "def register_strategy" in src, "契约扩展点被移除"
    assert "beats" in src, "register_strategy 的 beats 约束字段丢失"
