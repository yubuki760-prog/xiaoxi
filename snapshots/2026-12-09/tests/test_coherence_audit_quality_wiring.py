# -*- coding: utf-8 -*-
"""
质量审计死守卫断链（红相目标）

断点：coherence_audit_scheduler._audit_quality 用 hasattr 探测
    run_full_audit / evaluate_chapter —— 两个名字在 QualityAssurancePipeline
    均不存在（唯一契约 run_after_chapter）→ 守卫恒 False →
    质量分/问题清单恒缺，_audit_quality 静默空跑。

真实契约：quality_assurance_pipeline.run_after_chapter(
    chapter_num, chapter_content, context) -> PipelineResult
    （quality_score / issues_found / layer_results[*].errors）
"""
import inspect

import core.coherence_audit_scheduler as cas
from core.quality_assurance_pipeline import PipelineLayerResult, PipelineResult


class _SpyPipeline:
    """只暴露真实契约 run_after_chapter 的替身流水线"""

    def __init__(self, result: PipelineResult):
        self._result = result
        self.calls = []

    def run_after_chapter(self, chapter_num, chapter_content, context):
        self.calls.append((chapter_num, chapter_content, context))
        return self._result


def _pipeline_result() -> PipelineResult:
    return PipelineResult(
        chapter_num=2,
        quality_score=77.5,
        issues_found=2,
        layer_results={
            "L1": PipelineLayerResult(
                layer_name="L1", success=False,
                errors=["设定进化: 设定冲突示例"],
            ),
        },
    )


def _record():
    return cas.AuditRecord(chapter_num=2, level=cas.AuditLevel.LIGHT)


def _scheduler(pipeline):
    sched = cas.CoherenceAuditScheduler.__new__(cas.CoherenceAuditScheduler)
    sched._quality_pipeline = pipeline
    return sched


def test_quality_audit_consumes_real_pipeline_contract():
    """质量审计必须走 run_after_chapter 并回填质量分与问题清单"""
    spy = _SpyPipeline(_pipeline_result())
    sched = _scheduler(spy)
    record = _record()

    sched._audit_quality("沈砚秋推门而入。", 2, record,
                         {"setting_cards": [{"name": "灵脉"}]})

    assert spy.calls, "必须调用真实契约 run_after_chapter（死守卫空跑）"
    chapter_num, _content, context = spy.calls[0]
    assert chapter_num == 2
    assert context.get("setting_cards"), "上下文必须携带设定卡片下传流水线"
    assert record.score_overall == 77.5
    assert record.details.get("quality_issues_found") == 2
    assert any("设定冲突示例" in t for t in record.issues_high), \
        "流水线层级错误必须进 issues_high"


def test_quality_audit_result_types_are_contract_types():
    """流水线返回值必须是真实 PipelineResult（而非调用侧臆造 dict）"""
    spy = _SpyPipeline(_pipeline_result())
    sched = _scheduler(spy)
    record = _record()

    sched._audit_quality("沈砚秋推门而入。", 2, record, {})

    assert isinstance(spy._result, PipelineResult)
    assert record.score_overall == spy._result.quality_score


def test_audit_source_has_no_dead_quality_contract_names():
    """源码级护栏：禁再次出现臆造契约名死守卫"""
    src = inspect.getsource(cas)
    assert "run_full_audit" not in src
    assert "evaluate_chapter" not in src
