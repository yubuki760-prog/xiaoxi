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


def test_multi_chapter_target_stops_when_accumulated_words_reached():
    gen, calls = _generator(["x"])
    content = gen._generate_by_beats({}, {}, 3000, "", _beats(4))
    assert len(calls) == 2, "累计达到目标后应停止，而非把全部区间外事件写完"
    assert len(content) >= 3000
