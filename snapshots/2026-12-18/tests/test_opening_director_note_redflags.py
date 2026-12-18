"""真实 run_012：导演笔记与正常雨夜动作不得触发开篇误报。"""

import core.opening_scorer as osc


def test_real_director_note_scene_and_protagonist_do_not_create_false_redflags(monkeypatch):
    """真实 run_012 call_0163：导演笔记不是首段；雨夜/工作台/沈砚秋动作必须被识别。"""
    monkeypatch.setattr(osc, "SEMANTIC_LLM_LAYER_ENABLED", False)
    content = (
        "<director_note>节奏：由静转急，以热为引。视角：严格第三人称限知。</director_note>\n\n"
        "第 1 章 故障的体温\n\n"
        "雨夜的湿气顺着旧物回廊的缝隙渗进来，落在沈砚秋的肩头。"
        "工作台上的台灯发出低鸣，将机械义肢照得泛着冷光。\n\n"
        "沈砚秋没有戴手套。她伸出手指，捏住义肢的接口盖。\n\n"
        "“该死。”她低骂一声。\n\n"
        "电流窜入神经接口，她猛地咬破舌尖，冷汗浸透后背。\n\n"
        "门外忽然传来脚步声。沈砚秋关掉台灯，把发烫的义肢推到工作台深处，"
        "指尖仍在发抖。她知道今晚不能再留在这里，却也没有立刻去开门。"
        "雨水从屋檐落下来，打在铁皮雨棚上，盖住了门外那阵短暂的停顿。"
        "她把维修记录塞进抽屉，又将断掉的接口线缠回原位，尽量让这里看起来和平时一样。"
    )
    result = osc.OpeningScorer().score_opening(content, 1, 1, ["悬疑"], 8, {})
    assert result["red_flags"] == []
    assert "开篇前五段缺少明确的主角形象" not in result["issues"]
    assert "开篇缺少明确的时空场景描写" not in result["issues"]
    assert "首段过短" not in "".join(result["issues"])
