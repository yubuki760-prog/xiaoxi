"""F9 章节超发守卫回归：弧路径落盘必须严格限定请求区间 [start_chapter, end_chapter]。

UX 复现（run8b）：请求「第 1 章 至 第 1 章」仍产 2 章；请求 2 次章节生成产出 4 章正文。
根因：_generate_chapters_by_arc 的 _emit_chapter 收口点（两条生成主路径共用）
无区间边界检查，切分器超产（请求 1 章的弧拆 3 章）即全部落盘。
"""
from types import SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin


class _StubHost(AIControllerHelperMixin):
    """最小宿主：只 stub 协作对象，生成收口走真实 mixin 逻辑。"""

    def __init__(self, arcs, split_chapters):
        self.project_id = None
        self.log_callback = lambda *a, **k: None
        self.current_project_dir_path = ""
        self.outline_manager = SimpleNamespace(get_outline=lambda task_id: {"task_id": task_id})
        self.plot_arc_generator = SimpleNamespace(
            from_outline_manager=lambda outline, volume_num=1: arcs,
            generate_plot_arc=lambda **kw: SimpleNamespace(
                success=True,
                chapters=[f"正文{c['chapter_num']}" for c in split_chapters],
                chapter_splits=split_chapters,
                quality_score=80,
            ),
        )
        self.saved: list[int] = []
        self.chapter_generator = SimpleNamespace(
            _safe_save_chapter=lambda task_id, chap_num, content, quality, plan: (
                self.saved.append(chap_num) or {"filepath": f"ch{chap_num}.txt"}
            ),
        )
        self.posted: list[int] = []

    def _post_chapter_success(self, task_plan, chapter_num, gen_res, inspection, prompt, new_role, new_world, current_score):
        self.posted.append(chapter_num)
        return {"chapter": chapter_num, "success": True, "final_score": current_score}


def _run(start, end, splits):
    arcs = [{"chapter_span": [splits[0]["chapter_num"], splits[-1]["chapter_num"]]}]
    host = _StubHost(arcs, splits)
    plan = {"task_id": "t1", "volume_num": 1, "total_chapters": 10}
    res = host._generate_chapters_by_arc(plan, start, end)
    return host, res


class TestArcRangeGuard:
    def test_oversend_single_chapter_request_emits_one(self):
        """请求「第 1 章 至 第 1 章」，切分器超产 2 章 → 只落 1 章（UX 复现 1）。"""
        splits = [{"chapter_num": 1}, {"chapter_num": 2}]
        host, res = _run(1, 1, splits)
        assert host.saved == [1], f"超发：落盘 {host.saved}"
        assert res["arc_chapters"] == 1

    def test_oversend_two_chapter_request_emits_two(self):
        """请求 2 章，切分器产 4 章 → 只落前 2 章（UX 复现 2）。"""
        splits = [{"chapter_num": n} for n in (1, 2, 3, 4)]
        host, res = _run(1, 2, splits)
        assert host.saved == [1, 2], f"超发：落盘 {host.saved}"
        assert res["arc_chapters"] == 2

    def test_middle_range_drops_out_of_range_both_sides(self):
        """请求 [2,3]，切分器产 1-4 章 → 只落 2、3，区间外两侧都跳过。"""
        splits = [{"chapter_num": n} for n in (1, 2, 3, 4)]
        host, res = _run(2, 3, splits)
        assert host.saved == [2, 3], f"越界落盘：{host.saved}"
        assert res["arc_chapters"] == 2

    def test_exact_match_unchanged(self):
        """切分器产出恰好等于请求区间时行为不变（防回归误伤）。"""
        splits = [{"chapter_num": 1}, {"chapter_num": 2}]
        host, res = _run(1, 2, splits)
        assert host.saved == [1, 2]
        assert res["arc_chapters"] == 2
