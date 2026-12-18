"""Beat 驱动弧写作必须在本次请求目标达标后停止，不能只靠 1.35 倍硬上限。"""
from core.plot_arc_generator import PlotArcGenerator


def _generator(texts):
    gen = PlotArcGenerator.__new__(PlotArcGenerator)
    gen._log = lambda *args, **kwargs: None
    gen._build_continuation_prompt = lambda **kwargs: "prompt"
    gen._clean_generated_content = lambda text, prompt="": text
    gen._is_content_duplicate = lambda old, new: False
    gen._beat_fulfilled = lambda beat, text: True
    calls = []

    def fake_llm(prompt, plan):
        index = len(calls)
        calls.append(index + 1)
        return f"第{index + 1}段：" + "沈砚秋发现异常并决定离开。" * 200

    gen._call_llm_for_continuation = fake_llm
    return gen, calls


def _beats(count):
    return [{"id": f"b{i}", "text": f"事件{i}", "goal": "发现异常"} for i in range(count)]


def test_single_chapter_target_stops_before_next_beat():
    gen, calls = _generator(["x"])
    content = gen._generate_by_beats({}, {}, 2500, "", _beats(3))
    assert len(calls) == 1, "首段已超过2500目标，不得继续写后续事件并拆出第2章"
    assert len(content) >= 2500


def test_target_reached_does_not_append_beat_rewrite():
    gen, calls = _generator(["x"])
    gen._beat_fulfilled = lambda beat, text: False
    rewrites = []
    gen._rewrite_beat_once = lambda *args: rewrites.append(args) or ""
    content = gen._generate_by_beats({}, {}, 2500, "", _beats(3))
    assert len(calls) == 1
    assert rewrites == [], "达到本章目标后追加定点重写会再次超产并触发拆章/丢弃"
    assert len(content) >= 2500


def test_single_chapter_first_segment_below_target_may_continue_to_complete_events():
    gen, calls = _generator(["x"])
    gen._call_llm_for_continuation = lambda prompt, plan: (
        calls.append(len(calls) + 1) or "沈砚秋发现异常并决定离开。" * 120
    )
    content = gen._generate_by_beats({}, {"chapter_span": [2, 2]}, 2500, "", _beats(3))
    assert len(calls) >= 2, "未达目标且后续事件未写时不得为省字数截断章节"
    assert content


def test_real_beat_rewrite_rejects_self_repetition_and_adds_agency_requirement():
    paragraph = "沈砚秋核对戒指上的编号，发现血迹与旧案卷一致。" * 4
    gen, calls = _generator(["x"])
    prompts = []
    gen._call_llm_for_continuation = lambda prompt, plan: prompts.append(prompt) or (
        paragraph + "\n\n" + "门外有人催促，她把编号写入随身记录。" + paragraph
    )
    result = gen._rewrite_beat_once(
        _beats(1)[0], {"core_details": ["主角主动查证"]}, {}, "", "", 1,
    )
    assert result == ""
    assert "主角行动方式" in prompts[0]


def test_required_verification_cannot_stop_at_word_target_without_action():
    from core.chapter_revision_action_policy import verification_action_missing

    gen, calls = _generator(["x"])
    plan = {"core_details": ["一句话故事：主角主动查证"]}
    content = gen._generate_by_beats(plan, {}, 2500, "", _beats(3))
    assert verification_action_missing(content, plan) is True
    assert len(calls) == 2
    assert gen._last_generation_failure == "verification_action_missing"
    result = gen.generate_plot_arc(plan, {"beats": _beats(3)}, 3, 2500, "")
    assert result.success is False
    assert result.issues == ["verification_action_missing"]

    gen, calls = _generator(["x"])

    def verified_llm(prompt, plan):
        calls.append(len(calls) + 1)
        if len(calls) == 1:
            return "沈砚秋发现异常并决定离开。" * 200
        return "她核对执法记录与编号，发现时间矛盾，据此要求查看原始证物。" * 100

    gen._call_llm_for_continuation = verified_llm
    content = gen._generate_by_beats(plan, {}, 2500, "", _beats(3))
    assert len(calls) >= 2
    assert verification_action_missing(content, plan) is False


def test_continuation_retry_seed_is_passed_in_sampling_options():
    from types import SimpleNamespace

    gen = PlotArcGenerator.__new__(PlotArcGenerator)
    captured = []
    gen.chapter_gen = SimpleNamespace(
        _call_model_with_timeout=lambda prompt, options: captured.append(options) or "正文",
    )
    assert gen._call_llm_for_continuation("prompt", {"_llm_seed": 12345}) == "正文"
    assert captured[0]["seed"] == 12345
    assert gen._call_llm_for_continuation("prompt", {}) == "正文"
    assert "seed" not in captured[1]


def test_transitional_fragment_beat_merges_into_previous_action():
    from core.arc_beat_normalization import merge_fragment_beats

    beats = _beats(3)
    beats[0]["text"] = "沈砚秋使用显影液处理芯片"
    beats[1]["text"] = "在处理过程中"
    beats[2]["text"] = "她发现被删除的谋杀影像"
    merged = merge_fragment_beats(beats)
    assert len(merged) == 2
    assert "在处理过程中" in merged[0]["text"]
    assert merged[1]["text"] == "事件2" or merged[1]["text"] == "她发现被删除的谋杀影像"


def test_multi_chapter_target_stops_when_accumulated_words_reached():
    gen, calls = _generator(["x"])
    content = gen._generate_by_beats({}, {"chapter_span": [1, 2]}, 3000, "", _beats(4))
    assert len(calls) == 2, "累计达到目标后应停止，而非把全部区间外事件写完"
    assert len(content) >= 3000
