# tests/test_character_arc_tracker.py
# 质量增强批D：人物弧光跨章追踪（RED 测试先行）
# 交接契约（test_output/交接_网文写作方法论调研_20261203/ 交接_质量增强路线图.md 批D）：
#   1) 依托 outline_manager.get_character_growth_trajectory + core/character_timeline_entries 做跨章弧光进度
#   2) 巡检从 warning 升为生成侧软提示（不判罚）
#   3) 无成长线角色不误报
# 验收：设计了成长线的样本中，弧光进度与章纲一致；无成长线的角色不误报。
from __future__ import annotations

import re

from core.ai_controller_helpers import AIControllerHelperMixin

HARD_COMMAND_PATTERN = re.compile(r"必须|每章至少|不少于")

# 样本：林澈有成长线（3 次状态变化，跨 2/5/8 章）；苏婉只出场无状态变化（无成长线）
SAMPLE_TRAJECTORY = [
    {
        "chapter_num": 2, "source": "card_002", "characters": ["林澈", "苏婉"],
        "state_changes": {"林澈": "被逐出宗门"}, "emotional_tone": "压抑", "summary": "开局",
    },
    {
        "chapter_num": 5, "source": "card_005", "characters": ["林澈"],
        "state_changes": {"林澈": "初入江湖"}, "emotional_tone": "蓄势", "summary": "游历",
    },
    {
        "chapter_num": 8, "source": "card_008", "characters": ["林澈", "苏婉"],
        "state_changes": {"林澈": "顿悟剑意"}, "emotional_tone": "高昂", "summary": "突破",
    },
]


class TestArcProgress:
    """弧光进度与章纲一致。"""

    def test_progress_matches_outline(self):
        from core.character_arc_tracker import build_arc_progress

        progress = build_arc_progress(trajectory=SAMPLE_TRAJECTORY, current_chapter=8)
        lin = progress["林澈"]
        assert [s["chapter"] for s in lin["states"]] == [2, 5, 8]
        assert [s["state"] for s in lin["states"]] == ["被逐出宗门", "初入江湖", "顿悟剑意"]
        assert lin["change_count"] == 3
        assert lin["first_chapter"] == 2
        assert lin["last_change_chapter"] == 8
        assert lin["has_growth_line"] is True

    def test_stall_chapters_since_last_change(self):
        from core.character_arc_tracker import build_arc_progress

        progress = build_arc_progress(trajectory=SAMPLE_TRAJECTORY, current_chapter=12)
        assert progress["林澈"]["stall_chapters"] == 4

    def test_timeline_entries_feed_events_and_phases(self):
        from core.character_arc_tracker import build_arc_progress

        timeline = [
            {"chapter_start": 3, "chapter_end": 4, "type": "经历",
             "content": "初试锋芒", "character": "林澈"},
            {"chapter_start": 6, "chapter_end": 6, "type": "成长",
             "content": "心境蜕变", "character": "林澈"},
        ]
        progress = build_arc_progress(
            trajectory=SAMPLE_TRAJECTORY, timeline=timeline, current_chapter=12)
        lin = progress["林澈"]
        assert any(e["content"] == "初试锋芒" for e in lin["events"])
        assert any(e["content"] == "心境蜕变" for e in lin["events"])
        # 连续段合并：状态章 2/5/8 + 时间线段 3-4/6-6 → (2,6)、(8,8)
        assert lin["phases"] == [(2, 6), (8, 8)]

    def test_no_growth_line_character_tracked_not_flagged(self):
        from core.character_arc_tracker import build_arc_progress

        progress = build_arc_progress(trajectory=SAMPLE_TRAJECTORY, current_chapter=12)
        su = progress["苏婉"]
        assert su["has_growth_line"] is False
        assert su["change_count"] == 0
        assert su["states"] == []


class TestArcHints:
    """生成侧软提示：纯 L2 不判罚、无成长线不误报。"""

    def test_no_false_positive_without_growth_line(self):
        from core.character_arc_tracker import build_arc_hints, build_arc_progress

        progress = build_arc_progress(trajectory=SAMPLE_TRAJECTORY, current_chapter=20)
        hints = build_arc_hints(progress, current_chapter=20)
        assert all(h["character"] != "苏婉" for h in hints)

    def test_stall_hint_soft_l2_three_part(self):
        from core.character_arc_tracker import build_arc_hints, build_arc_progress

        progress = build_arc_progress(trajectory=SAMPLE_TRAJECTORY, current_chapter=14)
        hints = build_arc_hints(progress, current_chapter=14)
        lin = [h for h in hints if h["character"] == "林澈"]
        assert lin, "成长线停滞应产出软提示"
        h = lin[0]
        assert h["level"] == "L2"
        assert h["punishable"] is False
        for part in ("意图", "参考带", "容忍"):
            assert part in h["description"], f"三段句式缺「{part}」"

    def test_hint_text_no_hard_commands(self):
        from core.character_arc_tracker import build_arc_hints, build_arc_progress

        progress = build_arc_progress(trajectory=SAMPLE_TRAJECTORY, current_chapter=14)
        for h in build_arc_hints(progress, current_chapter=14):
            assert not HARD_COMMAND_PATTERN.search(h["description"])
            assert not HARD_COMMAND_PATTERN.search(str(h.get("action", "")))

    def test_fresh_change_no_hint(self):
        from core.character_arc_tracker import build_arc_hints, build_arc_progress

        # 第 12 章：距第 8 章变化仅 4 章，参考带内 → 不提示
        progress = build_arc_progress(trajectory=SAMPLE_TRAJECTORY, current_chapter=12)
        hints = build_arc_hints(progress, current_chapter=12)
        assert all(h["character"] != "林澈" for h in hints)


class _MismatchStub:
    """最小桩：喂给 AIControllerHelperMixin._rhc_char_mismatch。"""

    def __init__(self, trajectory):
        self._trajectory = trajectory

        class _WS:
            @staticmethod
            def get_characters():
                # 对齐真实 API：world_state_manager.get_characters() 返 list[dict]
                return [{"id": "c1", "name": "林澈"}, {"id": "c2", "name": "苏婉"}]

        class _OM:
            def __init__(self, traj):
                self._traj = traj

            def get_character_growth_trajectory(self, task_id):
                return self._traj

        self.world_state = _WS()
        self.outline_manager = _OM(trajectory)

    @staticmethod
    def _rhc_char_pair(cid, current_chapter):
        return ("昏迷", "苏醒")  # 一律判为不一致

    @staticmethod
    def _log(msg, level="INFO"):
        pass


class TestInspectionUpgrade:
    """巡检升级：warning → 生成侧软提示（不判罚）。"""

    def test_mismatch_becomes_generation_soft_hint(self):
        check_result = {"warnings": [], "success": True}
        stub = _MismatchStub(SAMPLE_TRAJECTORY)
        AIControllerHelperMixin._rhc_char_mismatch(stub, check_result, 12, True, task_id="t1")
        assert check_result["warnings"] == [], "升级后不再走 warning 通道"
        hints = check_result.get("generation_soft_hints", [])
        assert [h["character"] for h in hints] == ["林澈"], "无成长线的苏婉不误报"
        for h in hints:
            assert h["level"] == "L2"
            assert h["punishable"] is False
            assert not HARD_COMMAND_PATTERN.search(h.get("description", ""))

    def test_no_growth_evidence_no_output(self):
        # 无轨迹（task_id 缺失）→ 无成长线证据 → 不警告也不提示（不误报）
        check_result = {"warnings": [], "success": True}
        stub = _MismatchStub(SAMPLE_TRAJECTORY)
        AIControllerHelperMixin._rhc_char_mismatch(stub, check_result, 12, True)
        assert check_result.get("generation_soft_hints", []) == []
        assert check_result["warnings"] == []
