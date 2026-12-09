"""非致命逐条跳过必须留下可定位的警告，同时继续处理有效记录。"""

from __future__ import annotations

import json
import logging
import threading

from core.chapter_persistence_subscriber import _refresh_volume_summaries
from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager
from core.foreshadowing_seed_crud_mixin import ForeshadowingSeedCrudMixin
from core.outline_repository_mixin import OutlineRepositoryMixin
from core.setting_ledger_manager import get_ledger
from core.timeline_manager import TimelineManager


def test_broken_volume_outline_is_logged_and_valid_one_survives(tmp_path, caplog):
    outline_dir = tmp_path / "outline"
    notes_dir = tmp_path / "notes"
    outline_dir.mkdir()
    notes_dir.mkdir()
    (outline_dir / "volume_01_outline.json").write_text("{", encoding="utf-8")
    (outline_dir / "volume_02_outline.json").write_text(
        json.dumps({"volume_summary": "第二卷梗概"}, ensure_ascii=False),
        encoding="utf-8",
    )
    caplog.set_level(logging.WARNING)

    _refresh_volume_summaries(str(notes_dir), str(outline_dir))

    assert (notes_dir / "卷总结_02.md").is_file()
    assert not (notes_dir / "卷总结_01.md").exists()
    assert "volume_01_outline.json" in caplog.text


def test_corrupt_primary_ledger_is_logged_before_legacy_fallback(tmp_path, caplog):
    system_dir = tmp_path / "system"
    legacy_dir = tmp_path / "03_设定"
    system_dir.mkdir()
    legacy_dir.mkdir()
    (system_dir / "setting_ledger.json").write_text("{", encoding="utf-8")
    legacy_data = {"setting_cards": [{"name": "旧轨卡片"}]}
    (legacy_dir / "setting_ledger.json").write_text(
        json.dumps(legacy_data, ensure_ascii=False), encoding="utf-8"
    )
    caplog.set_level(logging.WARNING)

    assert get_ledger(str(tmp_path)) == legacy_data
    assert "设定总账读取失败" in caplog.text
    assert "system" in caplog.text and "setting_ledger.json" in caplog.text


class _CrudStub(ForeshadowingSeedCrudMixin):
    def __init__(self):
        self._lock = threading.RLock()

    def plant_seed(self, seed):
        if seed.seed_id == "bad-seed":
            msg = "invalid seed"
            raise ValueError(msg)
        return seed.seed_id


def test_bulk_seed_import_logs_failed_seed_and_counts_success(caplog):
    caplog.set_level(logging.WARNING)
    seeds = [
        type("Seed", (), {"seed_id": "bad-seed"})(),
        type("Seed", (), {"seed_id": "good-seed"})(),
    ]

    assert _CrudStub().bulk_import_seeds(seeds) == 1
    assert "bad-seed" in caplog.text


def test_timeline_list_logs_broken_file_and_returns_valid_metadata(tmp_path):
    manager = object.__new__(TimelineManager)
    manager.timeline_dir = str(tmp_path)
    manager.prof_log = False
    manager._lock = threading.RLock()
    messages = []
    manager.log_callback = lambda msg, level="INFO": messages.append((level, msg))
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    (tmp_path / "shape.json").write_text("[]", encoding="utf-8")
    (tmp_path / "good.json").write_text(
        json.dumps({"task_id": "t1", "title": "正常时间线", "events": []}),
        encoding="utf-8",
    )

    rows = manager.list_timelines()

    assert [row["task_id"] for row in rows] == ["t1"]
    assert any(level == "WARN" and "broken.json" in msg for level, msg in messages)
    assert any(level == "WARN" and "shape.json" in msg for level, msg in messages)


def test_broken_foreshadowing_record_is_logged_and_valid_one_loads(caplog):
    class _Record:
        @classmethod
        def from_dict(cls, item):
            if item["id"] == "bad":
                msg = "invalid record"
                raise ValueError(msg)
            return cls()

        @property
        def seed_id(self):
            return "good"

    target = {}
    caplog.set_level(logging.WARNING)

    ForeshadowingPayoffManager._load_records(
        [{"id": "bad"}, {"id": "good"}], _Record, target, "seed_id"
    )

    assert set(target) == {"good"}
    assert "bad" in caplog.text and "invalid record" in caplog.text


def test_global_outline_probe_logs_broken_candidate(monkeypatch, tmp_path):
    (tmp_path / "aaa_bad").mkdir()
    (tmp_path / "zzz_good").mkdir()
    (tmp_path / "aaa_bad" / "outline.json").write_text(
        "{broken json with enough bytes to pass size filter", encoding="utf-8"
    )
    (tmp_path / "zzz_good" / "outline.json").write_text(
        json.dumps({"chapters": []}), encoding="utf-8"
    )
    monkeypatch.setattr("core.outline_repository_mixin.config.NOVEL_PROJECTS_DIR", str(tmp_path))
    repo = object.__new__(OutlineRepositoryMixin)
    repo._outline_exists_cache = {}
    repo._outline_content_cache = {}
    messages = []
    repo._log = lambda msg, level="INFO": messages.append((level, msg))

    found, payload = repo._hard_probe_global("task", ["outline.json"], True)

    assert found is True and payload == {"exists": True}
    assert any("aaa_bad" in msg and "outline.json" in msg for _level, msg in messages)


def test_broken_learning_patch_line_is_logged_and_valid_patch_survives(tmp_path, caplog):
    from core.learning_patch_interface import LearningPatchInterface

    patch_file = tmp_path / "data" / "patches" / "learning_patches.jsonl"
    patch_file.parent.mkdir(parents=True)
    valid = json.dumps({"patch_type": "gui_button", "target": "ok"})
    patch_file.write_text(f"{{broken\n{valid}\n", encoding="utf-8")
    caplog.set_level(logging.WARNING)

    patches = LearningPatchInterface(tmp_path).list_patches()

    assert [item["target"] for item in patches] == ["ok"]
    assert "learning_patches.jsonl" in caplog.text and "line=1" in caplog.text


def test_non_dict_ledger_and_state_fall_back_without_save_type_error(tmp_path):
    from core.setting_ledger_manager import SettingLedgerManager
    from core.world_state_manager_v2 import WorldStateManagerV2

    system_dir = tmp_path / "system"
    system_dir.mkdir()
    (system_dir / "setting_ledger.json").write_text("null", encoding="utf-8")
    (system_dir / "world_state.json").write_text("[]", encoding="utf-8")
    messages = []

    def log(msg, level="INFO"):
        messages.append((level, msg))

    ledger = SettingLedgerManager(str(tmp_path), log_callback=log)
    state = WorldStateManagerV2(str(tmp_path), log_callback=log)
    ledger._save()
    state._save()

    assert ledger._load()["categories"] == {}
    assert state._load()["current_time"] == "故事开始前"
    assert (system_dir / "setting_ledger.json").is_file()
    assert (system_dir / "world_state.json").is_file()
    assert sum(level == "WARN" for level, _msg in messages) >= 2


def test_broken_temporary_task_preference_is_logged_and_valid_one_survives(tmp_path):
    from core.preference_learner import PreferenceLearner

    temp_dir = tmp_path / "temporary_preferences"
    temp_dir.mkdir()
    (temp_dir / "pref_task_bad.json").write_text("{", encoding="utf-8")
    (temp_dir / "pref_task_array.json").write_text("[]", encoding="utf-8")
    (temp_dir / "pref_task_good.json").write_text(
        json.dumps({"preference_content": "保留有效要求", "priority": 7}), encoding="utf-8",
    )
    messages = []

    def log(msg, level="INFO"):
        messages.append((level, msg))

    learner = object.__new__(PreferenceLearner)
    learner.log_callback = log
    learner.temporary_prefs_dir = str(temp_dir)
    learner.permanent_prefs_file = str(tmp_path / "permanent_preferences.json")

    preferences = learner.get_preferences_for_task("task")

    assert [item["preference_content"] for item in preferences] == ["保留有效要求"]
    assert any(level == "WARN" and "pref_task_bad.json" in msg for level, msg in messages)
