"""宏录制/回放统一使用单调时钟，并兼容旧记录中的非法时间。"""


def _recorder():
    from core.macro_recorder import MacroRecorder

    recorder = object.__new__(MacroRecorder)
    recorder.is_playing = True
    recorder.is_recording = False
    recorder.recording_data = []
    recorder.recording_start_time = None
    return recorder


def test_playback_uses_recorded_relative_seconds(tmp_path, monkeypatch):
    from core import macro_recorder as module

    recorder = _recorder()
    recorder.recording_data = [{"type": "noop", "time": 2.0}]
    sleeps = []
    ticks = iter([100.0, 100.5])
    monkeypatch.setattr(module.time, "perf_counter", lambda: next(ticks))
    monkeypatch.setattr(module.time, "sleep", sleeps.append)

    recorder._playback_single()

    assert sleeps == [1.5]


def test_playback_legacy_invalid_time_does_not_crash(tmp_path, monkeypatch):
    from core import macro_recorder as module

    recorder = _recorder()
    recorder.recording_data = [
        {"type": "noop", "time": None},
        {"type": "noop", "time": "bad"},
        {"type": "noop", "time": float("nan")},
        {"type": "noop", "time": float("inf")},
    ]
    monkeypatch.setattr(module.time, "perf_counter", lambda: 10.0)
    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)

    recorder._playback_single()

    assert len(recorder.recording_data) == 4


def test_recording_event_without_start_uses_monotonic_fallback(monkeypatch):
    from core import macro_recorder as module

    recorder = _recorder()
    recorder.is_playing = False
    recorder.is_recording = True
    ticks = iter([20.0, 20.0])
    monkeypatch.setattr(module.time, "perf_counter", lambda: next(ticks))

    recorder._on_move(1, 2)

    assert recorder.recording_start_time == 20.0
    assert recorder.recording_data[0]["time"] == 0.0
