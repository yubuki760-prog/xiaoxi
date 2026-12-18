# tests/test_compliance_gate.py
# 质量增强批E：合规闸（唯一 L0 硬闸 · 显式标注为闸非评分）
# 交接契约（test_output/交接_网文写作方法论调研_20261203/ 交接_质量增强路线图.md 批E）：
#   1) 敏感词库 + safety 闸项挂 unified_quality_pipeline（quality_fallback 已预留 SAFETY 类目）
#   2) 判定走 L0（法律/平台真底线）；闸非评分，显式标注
#   3) 词库可配置、分级（禁发/提示）
#   4) 正负样本各一组（含边界改写），命中率/误杀率报告
from __future__ import annotations

import json

from core.sensitive_word_gate import (
    LEVEL_BAN,
    LEVEL_WARN,
    SensitiveWordGate,
    evaluate_samples,
    to_fallback_issue,
)
from core.unified_quality_pipeline import (
    ComplianceSafetyStrategy,
    IssueSeverity,
    UnifiedQualityPipeline,
)

LEXICON = {
    LEVEL_BAN: ["禁测词甲", "禁测词乙"],
    LEVEL_WARN: ["提示词丙"],
}


def _gate() -> SensitiveWordGate:
    return SensitiveWordGate(lexicon=LEXICON)


class TestGateLevels:
    """词库可配置、分级（禁发/提示）。"""

    def test_ban_level_blocks(self):
        verdict = _gate().check("这一段里出现了禁测词甲。")
        assert verdict["blocked"] is True
        hits = {h["word"]: h for h in verdict["hits"]}
        assert hits["禁测词甲"]["level"] == LEVEL_BAN

    def test_warn_level_does_not_block(self):
        verdict = _gate().check("这里有个提示词丙而已。")
        assert verdict["blocked"] is False
        hits = {h["word"]: h for h in verdict["hits"]}
        assert hits["提示词丙"]["level"] == LEVEL_WARN

    def test_clean_text_no_hits(self):
        verdict = _gate().check("林澈在山巅练剑，剑意渐成，风雪扑面。")
        assert verdict["hits"] == []
        assert verdict["blocked"] is False

    def test_lexicon_load_from_json_file(self, tmp_path):
        path = tmp_path / "lexicon.json"
        path.write_text(json.dumps({LEVEL_BAN: ["文件词丁"], LEVEL_WARN: []},
                                   ensure_ascii=False), encoding="utf-8")
        gate = SensitiveWordGate(lexicon=SensitiveWordGate.load_lexicon_file(str(path)))
        assert gate.check("文件词丁出现")["blocked"] is True
        assert gate.check("禁测词甲出现")["hits"] == []  # 不受默认词库影响


class TestBoundaryRewrite:
    """边界改写（插入分隔符）仍命中。"""

    def test_separator_inserted_word_hits(self):
        for text in ("禁 测 词 甲", "禁·测词甲", "禁测-词甲"):
            verdict = _gate().check(text)
            assert any(h["word"] == "禁测词甲" for h in verdict["hits"]), text


class TestSampleReport:
    """正负样本各一组（含边界改写）→ 命中率/误杀率报告。"""

    SAMPLES = [
        {"text": "示例开头，然后出现禁测词甲。", "expect": "hit", "kind": "positive"},
        {"text": "另一段落带着禁测词乙收尾。", "expect": "hit", "kind": "positive"},
        {"text": "林澈练剑三载，终于悟出第一式。", "expect": "clean", "kind": "negative"},
        {"text": "苏婉煮茶听雪，山门岁月静好。", "expect": "clean", "kind": "negative"},
        {"text": "隔开写成禁 测 词 甲也应命中。", "expect": "hit", "kind": "boundary"},
    ]

    def test_report_rates(self):
        report = evaluate_samples(_gate(), self.SAMPLES)
        assert report["hit_rate"] == 1.0
        assert report["false_kill_rate"] == 0.0
        assert report["boundary_hit_rate"] == 1.0

    def test_report_details_carried(self):
        report = evaluate_samples(_gate(), self.SAMPLES)
        assert len(report["details"]) == len(self.SAMPLES)


class TestPipelineIntegration:
    """挂 unified_quality_pipeline：L0 硬闸、闸非评分显式标注。"""

    def test_ban_word_fails_gate_with_fatal(self):
        result = ComplianceSafetyStrategy(gate=_gate()).evaluate("这里有禁测词甲。", {})
        assert result.passed is False
        fatal = [i for i in result.issues if i.severity == IssueSeverity.FATAL]
        assert fatal, "禁发级命中应产出 FATAL"
        assert all(i.category == "safety" for i in result.issues)
        assert result.extra.get("gate_not_score") is True  # 显式标注：闸非评分
        assert "闸" in fatal[0].description

    def test_warn_word_passes_with_hint(self):
        result = ComplianceSafetyStrategy(gate=_gate()).evaluate("这里有提示词丙。", {})
        assert result.passed is True
        assert [i.severity for i in result.issues] == [IssueSeverity.MODERATE]

    def test_clean_text_zero_issues(self):
        result = ComplianceSafetyStrategy(gate=_gate()).evaluate("普通正文，无任何敏感内容。", {})
        assert result.issues == []

    def test_builtin_registration(self):
        pipeline = UnifiedQualityPipeline()
        pipeline.initialize()
        ids = [s["id"] for s in pipeline.list_strategies()]
        assert "compliance_gate" in ids, "合规闸须注册进内置策略（全链路接入）"

    def test_fallback_safety_category_mapping(self):
        verdict = _gate().check("禁测词甲")
        issue = to_fallback_issue(verdict["hits"][0])
        from core.quality_fallback import QualityIssueCategory
        assert issue.category == QualityIssueCategory.SAFETY


class TestPlatformLexicon:
    """批5：目标平台分级词表（JSON 可配，通用底线 + 平台包叠加）。"""

    def test_builtin_platforms_listed(self):
        from core.sensitive_word_gate import list_platforms

        platforms = list_platforms()
        for name in ("general", "fanqie", "qidian", "jinjiang"):
            assert name in platforms

    def test_default_gate_loads_general_lexicon_file(self):
        # 默认闸 = 通用底线词表（含既有示例词，向后兼容）
        gate = SensitiveWordGate()
        assert gate.check("六合彩")["blocked"] is True
        assert gate.check("血流成河")["blocked"] is False  # 提示级不拦截

    def test_platform_package_merged_as_warn(self):
        # 平台专属风险默认提示级，不改变通用禁发底线
        gate = SensitiveWordGate(platform="fanqie")
        assert gate.platform == "fanqie"
        assert gate.check("六合彩")["blocked"] is True
        verdict = gate.check("本章含番茄专属测试提示词。")
        assert verdict["blocked"] is False
        platform_hits = [h for h in verdict["hits"] if h.get("platform") == "fanqie"]
        assert platform_hits and all(h["level"] == LEVEL_WARN for h in platform_hits)

    def test_unknown_platform_falls_back_to_general(self):
        gate = SensitiveWordGate(platform="不存在的平台")
        verdict = gate.check("六合彩")
        assert verdict["blocked"] is True
        assert gate.platform == "general"

    def test_platform_alias_normalization(self):
        assert SensitiveWordGate(platform="番茄小说").platform == "fanqie"
        assert SensitiveWordGate(platform="起点").platform == "qidian"
        assert SensitiveWordGate(platform="晋江文学城").platform == "jinjiang"

    def test_custom_platform_dir_and_check_platform_override(self, tmp_path):
        import json as _json

        (tmp_path / "general.json").write_text(_json.dumps({
            LEVEL_BAN: ["通用禁词"], LEVEL_WARN: [],
        }, ensure_ascii=False), encoding="utf-8")
        (tmp_path / "fanqie.json").write_text(_json.dumps({
            LEVEL_BAN: [], LEVEL_WARN: ["番茄提示词"],
        }, ensure_ascii=False), encoding="utf-8")
        gate = SensitiveWordGate(platform="general", lexicon_dir=str(tmp_path))
        assert gate.check("番茄提示词")["hits"] == []
        verdict = gate.check("番茄提示词", platform="fanqie")
        assert any(h["word"] == "番茄提示词" and h.get("platform") == "fanqie"
                   for h in verdict["hits"])

    def test_pipeline_passes_platform_from_context(self):
        gate = SensitiveWordGate(platform="general")
        result = ComplianceSafetyStrategy(gate=gate).evaluate(
            "这里出现番茄专属测试提示词。", {"platform": "fanqie"}
        )
        assert any("番茄专属测试提示词" in i.title for i in result.issues)
        assert result.passed is True  # 提示级不拦截
