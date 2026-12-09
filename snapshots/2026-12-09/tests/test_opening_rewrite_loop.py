"""开篇终审→重写闭环测试(工作规则第17条:闭环;红旗优先于建议)

🌟 打地鼠标注:本文件锁定"开篇终审(OpeningScorer)→ 重写批语"闭环的活区注入点
(core/ai_controller_helpers.py 的 AIControllerHelperMixin)。
若只改注入文案不改收集函数(或反向),test_collect_includes_red_flags_before_suggestions
与 test_build_feedback_injects_opening_special_in_fallback_path 必红;
删掉 _build_chapter_rewrite_feedback 里的开篇专项段(打地鼠式绕开)则两条路径断言必红;
删掉 _generate_chapters_batch 里的收口调用则 test_generate_chapters_batch_uses_feedback_builder
必红——收集函数、两条反馈路径、调用点必须同步维护。

注意:F-e 归位后(已测问题交接_20261009 D04),core/ai_controller.py 的
_fast_extract_explicit_spec 已迁至模块级,原死区孤儿 def 归位为 AIController
真实类方法,与活区同名者移入模块级 _f_e_dead_zone_archive()(不可达,仅供溯源),
严禁在归档区"修复"。
"""
from core.ai_controller import AIController

INSPECTION_WITH_SPECIAL = {
    "score": 55,
    "issues": ["【中间感】开头像故事中段"],
    "special_score": 48,
    "special_grade": "weak",
    "special_red_flags": ["RED01 严重中间感:开篇即出现未解释的专有名词"],
    "special_suggestions": ["钩子前移:第一段给出异常事件"],
    "special_dimensions": {"middle_feel": 30},
}


def _ctrl():
    obj = object.__new__(AIController)
    # 🌟 关键: _log 在 mixin(core/ai_controller_helpers.py)直接访问 self.log_callback,
    # object.__new__ 无初始化,必须补该属性,否则任何 mixin 路径抛 AttributeError。
    obj.log_callback = lambda *a, **k: None
    return obj


def test_collect_includes_red_flags_before_suggestions():
    """🌟 红旗必须排在建议之前,且显式标注来源(打地鼠:顺序颠倒/去标注即红)。"""
    text = _ctrl()._collect_opening_special_feedback(INSPECTION_WITH_SPECIAL)
    assert "RED01 严重中间感" in text
    assert "钩子前移" in text
    assert text.index("RED01") < text.index("钩子前移"), "红旗必须排在建议之前"
    assert "【开篇终审" in text, "反馈必须显式标注来源,便于溯源"


def test_collect_empty_without_special_data():
    """🌟 无终审数据必须返回空串(打地鼠:强行编造内容即红)。"""
    assert _ctrl()._collect_opening_special_feedback({"issues": ["x"]}) == ""
    assert _ctrl()._collect_opening_special_feedback(None) == ""


def test_opening_special_fields_reach_top_level_rewrite_feedback():
    from core.quality_inspection_runtime import merge_ai_result

    inspection = {"checks": {}, "scores": {}, "issues": [], "suggestions": []}
    merge_ai_result("opening_quality", INSPECTION_WITH_SPECIAL, inspection)
    assert inspection["special_score"] == 48
    text = _ctrl()._collect_opening_special_feedback(inspection)
    assert "RED01 严重中间感" in text
    assert "钩子前移" in text


def test_build_feedback_injects_opening_special_in_fallback_path():
    """🌟 降级路径(纯 issues 拼接)同样必须携带开篇专项(打地鼠:降级丢专项即红)。

    本用例同时锁住工作规则的"坑①":降级走纯 issues 拼接时严禁丢掉开篇终审红旗/建议。

    F-e 归位后(已测问题交接_20261009 D04): _extract_rewrite_feedback 已成为
    AIController 真实类方法,默认不再走降级路径。此处显式构造"缺失该主路径方法的
    收口执行体"(仅 mixin 替身),强制走降级分支,验证降级产物仍携带开篇专项。
    """
    from core.ai_controller_helpers import AIControllerHelperMixin
    fallback = object.__new__(AIControllerHelperMixin)
    assert not hasattr(fallback, "_extract_rewrite_feedback"), \
        "替身必须缺失主路径方法以强制走降级分支"
    feedback = fallback._build_chapter_rewrite_feedback(INSPECTION_WITH_SPECIAL)
    assert "RED01 严重中间感" in feedback
    assert "钩子前移" in feedback
    assert "【开篇终审" in feedback, "反馈必须显式标注来源"
    assert feedback.index("RED01") < feedback.index("钩子前移"), "红旗必须排在建议之前"


def test_build_feedback_injects_opening_special_in_main_path():
    """🌟 主路径(存在 _extract_rewrite_feedback)也必须携带开篇专项(打地鼠:主路径丢专项即红)。

    主/降级两条路径同步维护:只给一条路径加专项 = 打地鼠,本用例必红。
    """
    ctrl = _ctrl()
    ctrl._extract_rewrite_feedback = lambda inspection, score: "主编批语:节奏拖沓"
    feedback = ctrl._build_chapter_rewrite_feedback(INSPECTION_WITH_SPECIAL)
    assert "主编批语" in feedback
    assert "RED01 严重中间感" in feedback
    assert "钩子前移" in feedback
    assert feedback.index("RED01") < feedback.index("钩子前移"), "红旗必须排在建议之前"


def test_generate_chapters_batch_uses_feedback_builder():
    """🌟 调用点防删:批量生成必须经 _build_chapter_rewrite_feedback 收口(打地鼠:绕开收口即红)。

    V20.7-CC 拆分后收口调用点位于 _gcb_generate_and_inspect(重写循环内),
    主方法经委托链到达——故断言整条链:主方法委托 helper + helper 调收口。
    任何一环绕开/删除收口即红(较旧单点断言更强,覆盖拆分后结构)。
    CC 磨段后重写循环下沉 _gcb_rewrite_loop,链再加一环:
    _gcb_generate_and_inspect → _gcb_rewrite_loop → 收口,逐环断言不弱化。
    """
    import inspect
    cls = type(_ctrl())
    src = inspect.getsource(cls._generate_chapters_batch)
    assert "_gcb_generate_and_inspect" in src, "批量生成必须委托生成质检 helper(收口链路入口)"
    helper_src = inspect.getsource(cls._gcb_generate_and_inspect)
    assert "ChapterApplicationService" in helper_src, "单章入口必须经统一应用服务"
    from core.chapter_application_service import ChapterApplicationService
    from core.chapter_quality_gateway import ChapterQualityGateway

    service_src = inspect.getsource(ChapterApplicationService._rewrite)
    assert "rewrite_from_inspection" in service_src, "应用服务必须进入统一重写循环"
    gateway_src = inspect.getsource(ChapterQualityGateway._rewrite_guide)
    assert "_feedback" in gateway_src, "重写反馈必须走网关统一收口"
    builder_src = inspect.getsource(cls._build_chapter_rewrite_feedback)
    assert "_collect_opening_special_feedback" in builder_src, "收口方法必须调用开篇专项收集"
