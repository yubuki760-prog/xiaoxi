"""PersonalityManager 锁重入死锁回归。

根因（2026-12-02 RTE-11 取证实锤）：self._lock = threading.Lock() 非重入，
update_emotion/add_memory/increment_* 等持锁方法内部调 save_personality（:92 再取
self._lock）→ 同线程重入 = 永久自死锁。表现为 ask_ai 闲聊链挂死（RTE-11 超时 120s），
栈转储指向 personality.py:92 save_personality 阻塞在 with self._lock。

契约：持锁方法内调用 save_personality 不得死锁，必须在有限时间内返回。
"""
import threading

import core.personality as _personality


def _make_pm(tmp_path):
    pm = _personality.PersonalityManager()
    pm.personality = {}
    pm.personality_file = str(tmp_path / "personality.json")
    return pm


def _run_with_timeout(fn, timeout=3):
    """daemon 线程 + join(timeout)：超时判死锁（线程仍 alive）。"""
    box = {}

    def _target():
        try:
            box["ret"] = fn()
        except BaseException as e:  # noqa: BLE001
            box["err"] = e

    t = threading.Thread(target=_target, daemon=True)
    t.start()
    t.join(timeout)
    return t, box


def test_update_emotion_no_deadlock(tmp_path):
    """update_emotion 持锁调 save_personality 不得死锁。"""
    pm = _make_pm(tmp_path)
    t, box = _run_with_timeout(lambda: pm.update_emotion("happy"))
    assert not t.is_alive(), (
        "update_emotion 死锁：3s 未返回（save_personality 重入 self._lock）"
    )
    assert "err" not in box, f"update_emotion 应无异常，实际 {box.get('err')}"


def test_add_memory_no_deadlock(tmp_path):
    """add_memory 持锁调 save_personality 不得死锁。"""
    pm = _make_pm(tmp_path)
    t, box = _run_with_timeout(lambda: pm.add_memory("test", {"a": 1}))
    assert not t.is_alive(), "add_memory 死锁：3s 未返回（save_personality 重入 self._lock）"
    assert "err" not in box, f"add_memory 应无异常，实际 {box.get('err')}"


def test_increment_conversation_no_deadlock(tmp_path):
    """increment_conversation 持锁调 save_personality 不得死锁。"""
    pm = _make_pm(tmp_path)
    t, box = _run_with_timeout(lambda: pm.increment_conversation())
    assert not t.is_alive(), (
        "increment_conversation 死锁：3s 未返回（save_personality 重入 self._lock）"
    )
    assert "err" not in box, f"increment_conversation 应无异常，实际 {box.get('err')}"
