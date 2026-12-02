"""人格适应回路接线护栏（2026-10-07 死守卫修复 #2）。

背景：core/training.py 的 reflect_and_learn 第 3 步原以
hasattr(personality, "adapt_from_learning") 守卫调用，但 PersonalityManager
根本没有该方法——守卫恒 False，人格适应参数从未更新过（回路饿死，
同 WritingQualityTracker 断点家族）。降级分支
hasattr(personality, "set_context") 全项目同样无任何实现，属死代码。

修复契约：
1. PersonalityManager.adapt_from_learning(summary) 真实存在，把偏好学习摘要
   映射进人格数据层（user_preferences / memory），经 save_personality
   唯一写入口落盘（契约测试锁定委托，不得旁路第二个写盘路径）；
2. reflect_and_learn 直接调用，禁止 hasattr 静默守卫（打地鼠标注：
   禁止用 hasattr/getattr 包裹来掩盖方法缺失——缺方法必须当场炸出来）；
3. 只动数据层，get_context() 的 prompt 组装逻辑不动
   （红线：小说生成质量不受影响）；
4. 适配失败不上抛、不毁 reflect_and_learn 的返回值。
"""

from __future__ import annotations

import copy
import inspect
import json
import threading

from core.personality import PersonalityManager
from core.training import TrainingManager

FIXED_SUMMARY = {
    "total_entries": 6,
    "total_feedback": 1,
    "categories": {
        "name": {
            "count": 1,
            "top_values": [{"value": "小明", "frequency": 3}],
            "avg_confidence": 0.8,
        },
        "preference": {
            "count": 2,
            "top_values": [
                {"value": "科幻", "frequency": 5},
                {"value": "历史", "frequency": 2},
            ],
            "avg_confidence": 0.7,
        },
        "habit": {
            "count": 1,
            "top_values": [{"value": "晚上写作", "frequency": 4}],
            "avg_confidence": 0.6,
        },
        "goal": {
            "count": 1,
            "top_values": [{"value": "出版长篇", "frequency": 2}],
            "avg_confidence": 0.5,
        },
        "emotion": {
            "count": 1,
            "top_values": [{"value": "焦虑", "frequency": 1}],
            "avg_confidence": 0.4,
        },
    },
    "top_preferences": [],
    "derived_rules": [],
    "learning_state": {},
}


class _StubPref:
    """UserPreferenceTraining 的最小替身（只喂 summary，不碰磁盘）。"""

    def __init__(self, summary=None):
        self.summary = FIXED_SUMMARY if summary is None else summary
        self.trained: list[str] = []

    def consolidate_preferences(self):
        return {"merged": 0}

    def train_user_preferences(self, text):
        self.trained.append(text)

    def get_preference_summary(self):
        return self.summary


def _make_pm(tmp_path):
    """最小构造 PersonalityManager，绕过 __init__ 的磁盘/加载副作用。"""
    pm = PersonalityManager.__new__(PersonalityManager)
    pm.personality_file = tmp_path / "personality.json"
    pm.backup_file = tmp_path / "personality.json.bak"
    pm._lock = threading.RLock()
    pm.log_callback = lambda msg: None
    pm.personality = copy.deepcopy(PersonalityManager.DEFAULT_PERSONALITY)
    return pm


def _make_trainer(summary=None):
    """最小构造 TrainingManager，绕过 __init__ 的磁盘副作用。"""
    t = TrainingManager.__new__(TrainingManager)
    t._lock = threading.Lock()
    t._session_history = [{"user_text": "u", "ai_text": "你好"} for _ in range(3)]
    t._last_reflect_time = 0.0
    t._reflect_cooldown = 0.0
    t._log = lambda msg, level="INFO": None
    t._preference_engine = _StubPref(summary)
    return t


class _RecordingPersonality:
    def __init__(self):
        self.received = None
        self.calls = 0

    def adapt_from_learning(self, summary):
        self.calls += 1
        self.received = summary


class _BoomPersonality:
    def adapt_from_learning(self, summary):
        raise RuntimeError("adapt boom")


def test_adapt_from_learning_maps_summary_categories_into_personality_data(tmp_path):
    """行为测试：摘要分类映射进人格数据层，且不动 get_context 的 prompt 组装。"""
    pm = _make_pm(tmp_path)
    result = pm.adapt_from_learning(copy.deepcopy(FIXED_SUMMARY))

    assert pm.personality["memory"]["user_name"] == "小明"
    assert pm.personality["user_preferences"]["favorite_topics"] == ["科幻", "历史"]
    assert "晚上写作" in pm.personality["memory"]["user_habits"]
    assert pm.personality["user_preferences"]["learned_goals"] == ["出版长篇"]

    assert result["changed"] is True
    assert "emotion" in result["skipped"]  # emotion 不映射，诚实记录跳过

    # 契约③：只动数据层——get_context 的 prompt 组装逻辑禁止改动
    src = inspect.getsource(PersonalityManager.get_context)
    assert "adapt" not in src


def test_adapt_from_learning_persists_via_save_personality_sink(tmp_path):
    """行为测试：映射结果真实落盘（personality.json 可读回）。"""
    pm = _make_pm(tmp_path)
    pm.adapt_from_learning(copy.deepcopy(FIXED_SUMMARY))

    data = json.loads(pm.personality_file.read_text(encoding="utf-8"))
    assert data["user_preferences"]["favorite_topics"] == ["科幻", "历史"]
    assert data["memory"]["user_name"] == "小明"
    assert data["user_preferences"]["learned_goals"] == ["出版长篇"]


def test_adapt_from_learning_delegates_writes_and_skips_when_unchanged(tmp_path):
    """契约测试①：写盘唯一入口是 save_personality；
    重复同摘要幂等去重、无变化不写盘（防每轮反思都刷磁盘）。"""
    pm = _make_pm(tmp_path)
    calls: list[int] = []
    pm.save_personality = lambda: calls.append(1)

    pm.adapt_from_learning(copy.deepcopy(FIXED_SUMMARY))
    assert calls == [1]

    # 第二次同样摘要：无新值 → 不重复、不写盘
    second = pm.adapt_from_learning(copy.deepcopy(FIXED_SUMMARY))
    assert calls == [1]
    assert second["changed"] is False
    assert pm.personality["user_preferences"]["favorite_topics"] == ["科幻", "历史"]

    # 空摘要：不写盘
    third = pm.adapt_from_learning({})
    assert calls == [1]
    assert third["changed"] is False


def test_reflect_and_learn_wired_without_silent_guard():
    """契约测试②（打地鼠标注）：reflect_and_learn 直接调用
    adapt_from_learning；禁止 hasattr 静默守卫（含双引号/单引号样式）；
    死代码降级分支 set_context（全项目无实现）不得残留。"""
    src = inspect.getsource(TrainingManager.reflect_and_learn)
    assert ".adapt_from_learning(" in src
    assert 'hasattr(personality, "adapt_from_learning")' not in src
    assert "hasattr(personality, 'adapt_from_learning')" not in src
    assert 'hasattr(personality, "set_context")' not in src
    assert "hasattr(personality, 'set_context')" not in src


def test_reflect_and_learn_passes_summary_and_reports_adapted():
    """接线行为测试：reflect_and_learn 把学习摘要传给人格并回报已适配。"""
    trainer = _make_trainer()
    personality = _RecordingPersonality()

    result = trainer.reflect_and_learn(personality)

    assert result["success"] is True
    assert result["personality_adapted"] is True
    assert personality.calls == 1
    assert personality.received == FIXED_SUMMARY


def test_adapt_failure_never_breaks_reflect_and_learn():
    """稳健性测试：人格适配抛异常不得毁掉反思学习整体结果。"""
    trainer = _make_trainer()
    result = trainer.reflect_and_learn(_BoomPersonality())

    assert result["success"] is True
    assert result["personality_adapted"] is False
    assert result["sessions_processed"] == 3
