"""N3 生产信号模块契约：span、豁免、unavailable、零评分/零 blocked。"""

import json
from pathlib import Path

from core.prose_text_signals import RULE_VERSION, analyze_text


def _active(result):
    return [s for s in result["signals"] if not s["exempted"]]


def test_contrast_cluster_span_and_required_fields():
    text = "那不是恐惧，而是排斥。不是死亡，而是删除。不是熄灭，而是失联。"
    result = analyze_text(text, genre="都市")
    assert result["status"] == "ok"
    hits = [s for s in _active(result) if s["signal_type"] == "contrast_cluster"]
    assert len(hits) == 1
    hit = hits[0]
    assert (hit["start"], hit["end"]) == (0, len(text))
    assert hit["evidence"] == text
    for key in ("signal_type", "severity_hint", "evidence", "start", "end", "explanation"):
        assert key in hit
    assert "quality_score" not in result
    assert "blocked" not in result


def test_system_panel_exempt_but_visible():
    text = "【系统提示】不是攻击，是清理。不是删除，是回收。不是终点，是开始。"
    result = analyze_text(text, genre="系统流")
    panels = [s for s in result["signals"] if s["signal_type"] == "contrast_cluster"]
    assert panels and panels[0]["exempted"]
    assert panels[0]["exemption_reason"] == "system_panel"
    assert not any(s["signal_type"] == "contrast_cluster" for s in _active(result))


def test_empty_and_broken_input_are_unavailable_or_ok_without_crash():
    empty = analyze_text("  \n", genre="都市")
    assert empty["status"] == "unavailable" and empty["signals"] == []
    broken_text = "“他说，走。\n她没有回答，只是看着远处。"
    broken = analyze_text(broken_text, genre="悬疑")
    assert broken["status"] == "ok"
    for signal in broken["signals"]:
        assert signal["evidence"] == broken_text[signal["start"]:signal["end"]]
        assert 0 <= signal["start"] <= signal["end"]


def test_ascii_quote_mismatch_is_mechanical_not_ai_score():
    text = "“滴、滴、滴……\"\n\n他没有回答。"
    result = analyze_text(text, genre="都市")
    hits = [s for s in result["signals"] if s["signal_type"] == "quote_delimiter_mismatch"]
    assert len(hits) == 1
    assert hits[0]["category"] == "mechanical_punctuation"
    assert hits[0]["evidence"] == text[hits[0]["start"]:hits[0]["end"]]


def test_core_setting_distinction_requires_explicit_scene_tag_not_keyword_guess():
    text = "它们不是被摧毁了，而是从现实的记录中被删除了。不是物理破坏，而是信息抹除。"
    untagged = analyze_text(text, genre="都市")
    assert any(s["signal_type"] == "contrast_cluster" and not s["exempted"] for s in untagged["signals"])
    tagged = analyze_text(text, genre="都市", paragraph_tags={0: {"core_setting"}})
    clusters = [s for s in tagged["signals"] if s["signal_type"] == "contrast_cluster"]
    assert clusters and all(s["exempted"] for s in clusters)
    assert clusters[0]["exemption_reason"] == "core_setting_distinction"


def _contrast_clusters(result):
    return [s for s in result["signals"] if s["signal_type"] == "contrast_cluster"]


def test_verse_and_document_labels_exempt_only_their_marked_paragraph():
    text = (
        "【诗歌】不是熄灭，而是燃烧。不是沉默，而是回响。不是终点，而是出发。\n\n"
        "【书信】不是拒绝，而是等待。不是遗忘，而是珍藏。不是结束，而是开始。\n\n"
        "他抬起头。她转过身。"
    )
    result = analyze_text(text, genre="都市")
    clusters = _contrast_clusters(result)
    assert len(clusters) == 2
    assert all(s["exempted"] for s in clusters)
    assert {s["exemption_reason"] for s in clusters} == {"poetry_verse", "document_letter"}
    assert not _active(result)


def test_explicit_humor_tag_exempts_repetition_without_keyword_guessing():
    text = "他不是在跑，而是在逃。不是在逃，而是在追。不是在追，而是在绕圈。"
    untagged = analyze_text(text, genre="都市")
    assert _contrast_clusters(untagged)
    assert any(not s["exempted"] for s in _contrast_clusters(untagged))
    tagged = analyze_text(text, genre="都市", paragraph_tags={0: {"humor"}})
    clusters = _contrast_clusters(tagged)
    assert clusters and all(s["exempted"] for s in clusters)
    assert clusters[0]["exemption_reason"] == "humor_repetition"


def test_effective_single_concept_analogy_is_not_a_cluster_by_itself():
    text = "就像你在文档里选中了一段文字按下删除键，剩下的空白处只会留下光标闪烁的提示音。"
    result = analyze_text(text, genre="都市")
    assert not [s for s in result["signals"] if s["signal_type"] == "simile_cluster"]


def test_synthetic_exhaustive_gold_precision_recall_and_exemptions():
    gold_path = Path(__file__).parent / "fixtures" / "prose_signal_synthetic_gold.json"
    gold = json.loads(gold_path.read_text(encoding="utf-8"))
    true_positive = false_positive = false_negative = 0
    for case in gold["cases"]:
        result = analyze_text(
            case["text"], case.get("genre", ""), case.get("paragraph_tags"),
        )
        if case.get("expected_status"):
            assert result["status"] == case["expected_status"], case["id"]
        actual = {
            (signal["signal_type"], signal["evidence"])
            for signal in result["signals"] if not signal["exempted"]
            if signal["signal_type"] in {
                "contrast_cluster", "simile_cluster", "quote_delimiter_mismatch",
            }
        }
        expected = {
            (item["signal_type"], item["evidence"])
            for item in case["expected_active"]
        }
        true_positive += len(actual & expected)
        false_positive += len(actual - expected)
        false_negative += len(expected - actual)
        assert actual == expected, (case["id"], "active", actual ^ expected)
        for item in case["expected_exempt"]:
            matches = [
                signal for signal in result["signals"]
                if signal["signal_type"] == item["signal_type"]
                and signal["evidence"] == item["evidence"]
                and signal["exempted"]
                and signal["exemption_reason"] == item["reason"]
            ]
            assert matches, (case["id"], "missing exemption", item)
    precision = true_positive / max(true_positive + false_positive, 1)
    recall = true_positive / max(true_positive + false_negative, 1)
    assert (true_positive, false_positive, false_negative) == (5, 0, 0)
    assert precision == 1.0 and recall == 1.0


def test_all_signal_spans_match_source():
    text = (
        "他冲出去。风像刀，雨像针，雷声仿佛鼓点。\n\n"
        "“别动。”他说，声音很平。“坐下。”他说，语气很淡。"
        "“闭嘴。”他说，语调没有起伏。\n\n这一夜很长。\n"
    )
    result = analyze_text(text, genre="悬疑")
    assert result["schema_version"] == RULE_VERSION
    for signal in result["signals"]:
        assert signal["evidence"] == text[signal["start"]:signal["end"]]
        assert signal["severity_hint"] in {"low", "medium", "high"}
        assert not signal.get("blocked", False)
