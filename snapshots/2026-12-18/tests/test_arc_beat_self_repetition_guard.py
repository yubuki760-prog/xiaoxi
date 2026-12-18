"""Beat 单次响应内部的高置信自我复制不得追加进章节。"""
from __future__ import annotations

from types import SimpleNamespace

from core.plot_flow_session import PlotFlowSession


def _session(generated: str):
    pag = SimpleNamespace(
        _build_continuation_prompt=lambda **kwargs: "prompt",
        _call_llm_for_continuation=lambda prompt, plan: generated,
        _clean_generated_content=lambda text, prompt="": text,
        _is_content_duplicate=lambda old, new: False,
    )
    session = PlotFlowSession.__new__(PlotFlowSession)
    session._pag = pag
    session._task_plan = {}
    session._all = ""
    session._prev_context = ""
    session._beat_arc = {}
    session._arc_outline_for = lambda beat: {}
    session._log = lambda *args, **kwargs: None
    session._should_inject_opening = lambda: False
    return session


def test_exact_duplicate_paragraph_in_one_beat_is_rejected():
    paragraph = (
        "沈砚秋把显影液滴在芯片边缘，蓝光沿着铜纹亮起，受害者的记忆涌入脑海。"
        "她看见一间废弃实验室，看见有人把存储卡塞进通风管，也看见门外那道熟悉的影子。"
        "剧烈的头痛让她扶住桌沿，但她强迫自己记住画面里的编号和时间。"
    )
    bridge = (
        "门外突然响起敲门声，她迅速把芯片藏进抽屉，又用抹布盖住桌面上的蓝色痕迹。"
        "来人没有报出姓名，只把一张搜查通知从门缝下推了进来。"
    )
    duplicated = paragraph + "\n\n" + bridge + "\n\n" + paragraph
    session = _session(duplicated)
    assert session._write_beat({"text": "调查员上门"}, 1) == ""


def test_rewrite_response_with_self_repetition_is_rejected():
    paragraph = (
        "沈砚秋把存储卡塞进读卡器，屏幕上跳出一串残缺编号。"
        "她核对案卷里的时间，发现受害者曾在同一间实验室出现。"
        "门外脚步逼近，她只能先拔下存储卡，把它藏进随身的药盒。"
    )
    bridge = (
        "调查员开始敲门，她把读卡器推进抽屉，又删掉屏幕上的连接记录。"
        "敲门声停下时，门缝下多了一张带有红色印章的传唤通知。"
    )
    session = _session(paragraph + "\n\n" + bridge + "\n\n" + paragraph)
    assert session._rewrite({"text": "调查员上门"}, 1) == ""


def test_real_approximate_paraphrase_pair_is_rejected_before_append():
    first = (
        "沈砚秋站在实验台前，手里紧紧攥着那把螺丝刀，目光扫过那些被强光照射得惨白的墙壁和仪器。"
        "她的视线有些模糊，培养皿中残留的幻象让她分不清哪些是现实，哪些是记忆。"
        "但她知道，只要还有一丝理智，就必须守住这个底线——守住那个女孩临终前的秘密。"
    )
    paraphrase = (
        "沈砚秋没有抱头，也没有投降。她站在实验台前，手里紧紧攥着那把螺丝刀，"
        "目光扫过那些被强光照射得惨白的墙壁和仪器。她的视线有些模糊，"
        "培养皿中残留的幻象让她分不清哪些是现实，哪些是记忆。"
        "但她知道，只要还有一丝理智，就必须守住这个底线——守住那个女孩临终前的秘密。"
    )
    session = _session(first + "\n\n" + paraphrase)
    assert session._write_beat({"text": "调查员破门"}, 1) == ""


def test_arc_rewrite_cannot_append_paraphrase_of_existing_content():
    from core.plot_arc_generator import PlotArcGenerator

    first = (
        "沈砚秋站在实验台前，手里紧紧攥着那把螺丝刀，目光扫过那些被强光照射得惨白的墙壁和仪器。"
        "她的视线有些模糊，培养皿中残留的幻象让她分不清哪些是现实，哪些是记忆。"
        "但她知道，只要还有一丝理智，就必须守住这个底线——守住那个女孩临终前的秘密。"
    )
    paraphrase = (
        "沈砚秋没有抱头，也没有投降。她站在实验台前，手里紧紧攥着那把螺丝刀，"
        "目光扫过那些被强光照射得惨白的墙壁和仪器。她的视线有些模糊，"
        "培养皿中残留的幻象让她分不清哪些是现实，哪些是记忆。"
        "但她知道，只要还有一丝理智，就必须守住这个底线——守住那个女孩临终前的秘密。"
    )
    gen = PlotArcGenerator.__new__(PlotArcGenerator)
    gen._build_continuation_prompt = lambda **kwargs: "prompt"
    gen._call_llm_for_continuation = lambda prompt, plan: paraphrase
    gen._clean_generated_content = lambda text, prompt="": text
    gen._log = lambda *args, **kwargs: None
    result = gen._rewrite_beat_once(
        {"text": "调查员破门"}, {}, {}, first, "", 1,
    )
    assert result == ""


def test_normal_single_passage_is_not_rejected():
    text = (
        "沈砚秋把显影液滴在芯片边缘，蓝光沿着铜纹亮起。"
        "受害者的影像在桌面上一闪而过，她记下画面里的门牌。"
        "门外忽然传来脚步声，她立刻把芯片收进抽屉。"
        "敲门声响了三次，她稳住呼吸，从猫眼看见一张陌生的证件。"
        "对方没有立刻说话，只把一张搜查通知贴在门缝边。"
        "她注意到通知上的编号与存储卡里的旧案卷一致，指尖不由得停住。"
        "如果现在开门，藏起来的芯片可能被找到；如果继续沉默，对方就会申请强制进入。"
        "她先把显影液瓶塞进水槽下方，再用抹布盖住桌面上的蓝色痕迹。"
        "门外的人再次敲门，说出了她以前在刑警队使用的名字。"
    )
    session = _session(text)
    assert session._write_beat({"text": "调查员上门"}, 1) == text
