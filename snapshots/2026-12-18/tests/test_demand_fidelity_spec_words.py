"""需求漂移修复批1 RED：spec 字数/章数保真（交接_需求漂移问题与解决方案.md 问题1+2+3）。

- 问题1：双提取 max() 静默放大 → 锚点优先 + 分歧>10% 告警；
- 问题2：提取失败兜底硬编码 10w → 正则回收用户字数 / 回收不到标待确认（绝不冒充 100000）；
- 问题3：用户显式章数被重算覆盖 → 显式章数保留 + 两显式值冲突进裁决文案。
"""
from core.ai_controller import (
    AIController,
    _ies_apply_fallback,
    _spec_extract_merge_numbers,
    _word_count_target_consume,
)


class _StubLog:
    """模块级函数所需最小 self（仅 _log）。"""

    def __init__(self):
        self.logs = []

    def _log(self, msg, **kwargs):
        self.logs.append(str(msg))


class _StubController:
    """_apc_unify_word_counts / _apc_merge_spec_into_task_plan 所需最小 self。"""

    def __init__(self):
        self.logs = []

    def _log(self, msg, **kwargs):
        self.logs.append(str(msg))

    @staticmethod
    def _safe_int(value, default=0):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return default

    class _StubPlanner:
        def _save_plan(self, plan):
            return None

    task_planner = _StubPlanner()


# ---------- 问题 1：双提取合并锚点优先，禁 max() 放大 ----------

def test_p1_anchor_beats_max_and_divergence_warns():
    spec1 = {"total_word_count": 100000, "words_per_chapter": 2500}
    spec2 = {"total_word_count": 500000, "words_per_chapter": 3000}
    merged, warnings = _spec_extract_merge_numbers(
        spec1, spec2, "帮我写一本10万字的小说"
    )
    # 用户显式锚点「10万字」一票优先，绝不被 500000 放大
    assert merged["total_word_count"] == 100000
    # 两路分歧 >10% 参考带 → 必告警不静默
    assert any("total_word_count" in w for w in warnings), warnings


def test_p1_no_anchor_takes_conservative_min_and_warns():
    spec1 = {"total_word_count": 100000, "words_per_chapter": 2500}
    spec2 = {"total_word_count": 500000, "words_per_chapter": 3000}
    merged, warnings = _spec_extract_merge_numbers(spec1, spec2, "帮我写个故事")
    # 无锚点且分歧大 → 取保守值 min，不取 max
    assert merged["total_word_count"] == 100000
    assert merged["words_per_chapter"] == 2500
    assert any("total_word_count" in w for w in warnings), warnings


# ---------- 问题 2：兜底不冒充 10w ----------

def test_p2_fallback_recovers_user_word_count():
    stub = _StubLog()
    spec = {}
    _ies_apply_fallback(stub, spec, "写一个30w字的科幻小说", "书名", [])
    assert spec["total_word_count"] == 300000
    assert spec["total_word_count"] != 100000


def test_p2_fallback_without_number_marks_pending_not_100000():
    stub = _StubLog()
    spec = {}
    _ies_apply_fallback(stub, spec, "写一个有趣的故事", "书名", [])
    # 回收不到 → 待确认（0 + 标记），绝不硬编码 100000
    assert spec["total_word_count"] != 100000
    assert spec.get("_extraction_fallback") is True
    assert spec.get("_word_count_pending_confirm") is True


# ---------- 问题 3：显式章数保留 + 冲突裁决 ----------

def test_p3_explicit_chapters_preserved():
    stub = _StubController()
    spec = {"total_chapters": 30}
    out, total_words, wpc, chapters = AIController._apc_unify_word_counts(stub, spec)
    # 用户显式「写30章」→ 章数保留不重算，期望总字数=章数×每章字数（期望推导）
    assert chapters == 30
    assert spec["total_chapters"] == 30
    assert total_words == 30 * wpc


def test_p3_explicit_chapters_and_words_trigger_adjudication():
    stub = _StubController()
    spec = {"total_chapters": 30, "total_word_count": 100000}
    out, total_words, wpc, chapters = AIController._apc_unify_word_counts(stub, spec)
    # 两个显式值都保留，乘积(30×2500=7.5万)与 10 万分歧 >15% → 裁决文案交用户
    assert chapters == 30
    assert total_words == 100000
    adjudication = spec.get("_word_count_adjudication") or ""
    assert "按哪个为准" in adjudication, adjudication


def test_p3_derived_spec_value_not_overwrite_explicit_task_plan():
    stub = _StubController()
    task_plan = {"task_id": "t1", "total_chapters": 30}
    spec = {"total_chapters": 40, "_derived_fields": ["total_chapters"]}
    AIController._apc_merge_spec_into_task_plan(stub, spec, task_plan, "t1")
    # spec 推导值不得覆盖 task_plan 显式值
    assert task_plan["total_chapters"] == 30


# ---------- §4① 死链路补消费：中途字数目标写入任务计划 ----------

class _StubDemandController:
    def __init__(self, task_plan):
        self.current_task_id = "t1"
        self._task_plan = task_plan
        self.logs = []
        outer = self

        class _Planner:
            def get_plan(self, task_id):
                return outer._task_plan

            def _save_plan(self, plan):
                outer.saved = plan

        self.task_planner = _Planner()

    def _log(self, msg, **kwargs):
        self.logs.append(str(msg))


def test_p4_word_count_target_consumed_into_task_plan():
    task_plan = {"task_id": "t1", "total_word_count": 100000}
    stub = _StubDemandController(task_plan)
    _word_count_target_consume(stub, {"word_count": 300000})
    # 用户中途「改字数」不再只记日志：任务计划字数目标被补消费更新
    assert task_plan["total_word_count"] == 300000
