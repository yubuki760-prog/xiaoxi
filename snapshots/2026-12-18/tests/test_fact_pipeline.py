# tests/test_fact_pipeline.py
"""P4-1 通用事实管道契约测试。

覆盖：Claim 归一/容器兼容/长度上限、claim_hash 幂等键、T1 证据与否决闸、
批量校验 prompt（kind 分区 + 证据窗口去重）、T2 keep/drop/fail-open、
plan 纯计算（不落盘）、run_pipeline 适配器路由与 dry-run。
"""
import core.fact_pipeline as fp

CONTENT = "李默握紧青锋剑冲向魔将。青锋剑应声崩断。苏晚在阵后低声道：信号丢失了。"


def _claim(**extra):
    base = {
        "kind": "character_entry",
        "subject": "李默",
        "type": "成长",
        "content": "青锋剑崩断",
        "evidence": "青锋剑应声崩断",
        "chapter": 5,
    }
    base.update(extra)
    return base


def _llm(reply, calls=None):
    def fake(**kwargs):
        if calls is not None:
            calls.append(kwargs)
        return {"success": True, "content": reply}
    return fake


class TestNormalize:
    def test_single_and_container(self):
        assert len(fp.normalize_claims([_claim()])) == 1
        assert len(fp.normalize_claims({"claims": [_claim()]})) == 1
        assert len(fp.normalize_claims({"content": "单条"})) == 1
        assert fp.normalize_claims(None) == []

    def test_requires_content_and_caps(self):
        assert fp.normalize_claim({"kind": "hook"}) is None
        claim = fp.normalize_claim({"content": "字" * 500, "detail": "详" * 1000, "chapter": 3})
        assert len(claim["content"]) <= 200 and len(claim["detail"]) <= 800
        assert claim["kind"] == "character_entry" and claim["chapter"] == 3

    def test_subject_alias_from_character(self):
        assert fp.normalize_claim({"content": "x", "character": "苏晚"})["subject"] == "苏晚"


class TestClaimHash:
    def test_stable_and_distinct(self):
        a = fp.claim_hash(fp.normalize_claim(_claim()))
        b = fp.claim_hash(fp.normalize_claim(_claim()))
        c = fp.claim_hash(fp.normalize_claim(_claim(content="另一件事")))
        assert a == b and a != c and len(a) == 16


class TestT1:
    def test_drops_bad_evidence(self):
        result = fp.t1_filter([_claim(evidence="并不存在的原文")], CONTENT)
        assert result["kept"] == []
        assert result["rejected"][0]["reason"] == "evidence_missing"

    def test_keeps_without_evidence(self):
        assert len(fp.t1_filter([_claim(evidence="")], CONTENT)["kept"]) == 1

    def test_quote_punctuation_and_ellipsis_segments_are_exact_evidence(self):
        evidence = '“李默握紧青锋剑……青锋剑应声崩断。”'
        result = fp.t1_filter([_claim(evidence=evidence)], CONTENT)
        assert result["kept"]

    def test_ellipsis_segments_in_reverse_order_are_rejected(self):
        evidence = "青锋剑应声崩断……李默握紧青锋剑冲向魔将"
        result = fp.t1_filter([_claim(evidence=evidence)], CONTENT)
        assert result["kept"] == []
        assert result["rejected"][0]["reason"] == "evidence_missing"

    def test_partial_or_fabricated_evidence_is_still_rejected(self):
        result = fp.t1_filter([_claim(evidence="青锋剑应声崩断；苏晚其实早已知道真相")], CONTENT)
        assert result["kept"] == []

    def test_drops_forbidden_term(self):
        result = fp.t1_filter([_claim(content="李默施展禁术")], CONTENT, forbidden=("禁术",))
        assert result["kept"] == [] and "forbidden" in result["rejected"][0]["reason"]


class TestBatchPrompt:
    def test_kind_sections_and_hints(self):
        claims = [_claim(), _claim(kind="hook", type="伏笔", content="断剑之谜")]
        prompt = fp.build_batch_verify_prompt(claims, CONTENT)
        assert "【character_entry】" in prompt and "【hook】" in prompt
        assert "伏笔" in prompt  # hook 判定要点
        assert '[{"index"' in prompt

    def test_window_deduped_for_same_evidence(self):
        claims = [_claim(), _claim(content="另一条同证据事实")]
        prompt = fp.build_batch_verify_prompt(claims, CONTENT)
        assert prompt.count("青锋剑应声崩断") >= 1
        # 同一证据的正文片段只展开一次，第二条用「同上」
        assert "同上" in prompt

    def test_verify_prompt_uses_json_object_results_compatible_with_json_mode(self):
        prompt = fp.build_batch_verify_prompt([_claim(), _claim(content="另一条")], CONTENT)
        assert '{"results":[' in prompt
        assert "JSON 数组" not in prompt
        assert "逐条覆盖每个编号" in prompt


class TestVerifyClaims:
    def test_keep_and_drop(self):
        reply = [{"index": 0, "verdict": "keep"}, {"index": 1, "verdict": "drop", "reason": "不支持"}]
        result = fp.verify_claims([_claim(), _claim(content="另一条")], CONTENT, _llm(reply))
        assert result["mode"] == "llm" and result["kept"] == [0]
        assert result["dropped"][0]["reason"] == "不支持"

    def test_invalid_output_fail_open(self):
        result = fp.verify_claims([_claim()], CONTENT, _llm("不是JSON"))
        assert result["mode"] == "fallback" and result["kept"] == [0]

    def test_common_json_containers_are_accepted(self):
        for key in ("results", "verdicts", "items"):
            raw = {key: [{"index": 0, "verdict": "keep"}]}
            result = fp.verify_claims([_claim()], CONTENT, lambda **_kwargs: {"success": True, "content": raw})
            assert result["mode"] == "llm" and result["kept"] == [0]

    def test_single_decision_object_is_accepted_for_single_claim(self):
        raw = {"index": 0, "verdict": "drop", "reason": "证据不支持结论"}
        result = fp.verify_claims([_claim()], CONTENT, _llm(raw))
        assert result["mode"] == "llm" and result["kept"] == []
        assert result["reviewed_indexes"] == [0]
        assert result["dropped"][0]["reason"] == "证据不支持结论"

    def test_partial_decisions_are_not_reported_as_complete_semantic_review(self):
        raw = {"index": 0, "verdict": "keep"}
        result = fp.verify_claims(
            [_claim(), _claim(content="第二条"), _claim(content="第三条")],
            CONTENT, _llm(raw),
        )
        assert result["mode"] == "partial"
        assert result["semantic_status"] == "unverified_partial"
        assert result["reviewed_indexes"] == [0]
        assert result["unreviewed_count"] == 2
        assert len(result["kept"]) == 3

    def test_empty_or_missing_index_reply_is_fallback(self):
        for raw in ([], {"results": []}, {"verdict": "keep"}):
            result = fp.verify_claims([_claim()], CONTENT, _llm(raw))
            assert result["mode"] == "fallback"

    def test_no_llm_skips(self):
        result = fp.verify_claims([_claim()], CONTENT, None)
        assert result["mode"] == "skip" and len(result["kept"]) == 1


class TestPipeline:
    def test_plan_does_not_persist(self):
        plan = fp.plan_pipeline([_claim()], CONTENT, llm_call=None)
        assert plan["kept"] and "persisted" not in plan

    def test_run_persists_via_adapter(self):
        seen = []
        adapters = {"character_entry": lambda claim: seen.append(claim) or True}
        result = fp.run_pipeline([_claim()], CONTENT, adapters=adapters)
        assert len(seen) == 1
        assert seen[0]["_hash"] == fp.claim_hash(seen[0])
        assert result["persisted"][0]["ok"] is True

    def test_dropped_claim_not_persisted(self):
        seen = []
        adapters = {"character_entry": lambda claim: seen.append(claim) or True}
        result = fp.run_pipeline(
            [_claim()], CONTENT, adapters=adapters,
            llm_call=_llm([{"index": 0, "verdict": "drop", "reason": "证据不支持"}]),
        )
        assert seen == [] and result["rejected"][0]["stage"] == "t2"

    def test_unknown_kind_skipped(self):
        result = fp.run_pipeline([_claim(kind="未知类")], CONTENT, adapters={})
        assert result["kept"] and result["persisted"] == []

    def test_dry_run_skips_adapters(self):
        seen = []
        fp.run_pipeline(
            [_claim()], CONTENT, adapters={"character_entry": lambda c: seen.append(c) or True},
            dry_run=True,
        )
        assert seen == []

    def test_adapter_exception_recorded(self):
        def boom(claim):
            raise RuntimeError("write failed")
        result = fp.run_pipeline([_claim()], CONTENT, adapters={"character_entry": boom})
        assert result["persisted"][0]["ok"] is False
