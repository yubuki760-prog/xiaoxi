"""远古设定整理与活动采集入口的兼容/隐私回归。"""

import sqlite3

from core.setting_organizer import SettingOrganizer
from core.user_activity_collector import UserActivityCollector


def test_organizer_consumes_current_extracted_settings(monkeypatch):
    organizer = SettingOrganizer()
    captured = {}

    def fake_llm(core_details, all_fields, user_prompt):
        captured["core"] = core_details
        captured["fields"] = all_fields
        return organizer._empty_organized_result()

    monkeypatch.setattr(organizer, "_llm_organize_settings", fake_llm)
    spec = {
        "core_details": ["主角叫林默"],
        "all_extracted_settings": [{"category": "主角", "content": "林默"}],
        "forbidden_settings": ["无女主"],
    }

    result = organizer.organize_spec(spec, user_prompt="写悬疑小说")

    assert captured["fields"]["all_extracted_settings"][0]["content"] == "林默"
    assert captured["fields"]["forbidden_settings"] == ["无女主"]
    assert result["organized_settings"]["groups"] == []
    assert "organized_settings" not in spec


def test_organizer_prompt_includes_original_user_requirement():
    prompt = SettingOrganizer()._build_organize_prompt(
        ["设定"], {}, "用户明确要求：无女主、第一人称"
    )

    assert "无女主、第一人称" in prompt
    assert "最高优先级" in prompt


def test_non_maximum_levels_do_not_collect_or_write_summary(tmp_path, monkeypatch):
    collector = UserActivityCollector(tmp_path)

    def forbidden_collection(*_args, **_kwargs):
        message = "minimal 档不得采集窗口、应用或浏览器历史"
        raise AssertionError(message)

    monkeypatch.setattr(collector, "_active_window", forbidden_collection)
    monkeypatch.setattr(collector, "_running_apps", forbidden_collection)
    monkeypatch.setattr(collector, "_browser_history", forbidden_collection)

    for level in ("minimal", "standard", "detailed", "enhanced"):
        result = collector.collect_once(level)
        assert result["skipped"] is True
        assert not collector.summary_file.exists()


def test_maximum_level_still_collects_and_writes_summary(tmp_path, monkeypatch):
    collector = UserActivityCollector(tmp_path)
    monkeypatch.setattr(collector, "_active_window", lambda: {"title": "测试窗口"})
    monkeypatch.setattr(
        collector,
        "_running_apps",
        lambda include_all: [{"name": "steam.exe", "exe": "steam.exe"}],
    )
    monkeypatch.setattr(collector, "_browser_history", list)

    result = collector.collect_once("maximum")

    assert result["active_window"]["title"] == "测试窗口"
    assert result["games"][0]["name"] == "steam.exe"
    assert collector.summary_file.exists()


def test_browser_history_copy_is_removed(tmp_path, monkeypatch):
    collector = UserActivityCollector(tmp_path)
    source = tmp_path / "source_history.sqlite"
    with sqlite3.connect(source) as conn:
        conn.execute("create table urls(url text, title text, last_visit_time integer)")
        conn.execute("insert into urls values(?, ?, ?)", ("https://example.com", "示例", 1))
    monkeypatch.setattr(collector, "_history_paths", lambda: {"Chrome": source})

    rows = collector._read_chromium_history("Chrome", source)

    assert rows[0]["url"] == "https://example.com"
    assert not (tmp_path / "data" / "background" / "chrome_history_copy.sqlite").exists()


def test_activity_snapshot_event_requires_maximum_level(tmp_path):
    from core.daily_behavior_recorder import DailyBehaviorRecorder

    recorder = DailyBehaviorRecorder(tmp_path)
    for level in ("minimal", "standard", "detailed"):
        recorder.set_recording_level(level)
        event = recorder.record_event("auto_activity_snapshot", "不应落盘")
        assert event["meta"]["skipped"] is True
    assert not recorder.events_file.exists()

    recorder.set_recording_level("maximum")
    event = recorder.record_event("auto_activity_snapshot", "最大档摘要")
    assert event["content"] == "最大档摘要"
    assert recorder.events_file.exists()
