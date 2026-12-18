"""UpgradeMemory 历史损坏、旧结构兼容与真实校验结果持久化。"""
from __future__ import annotations

import json

import pytest

from core.upgrade_memory import UpgradeMemory


@pytest.mark.parametrize("payload", ["{broken", "[]", '{"history": {}}'])
def test_upgrade_memory_invalid_history_fails_closed_without_overwrite(tmp_path, payload):
    memory = UpgradeMemory(tmp_path)
    memory.path.parent.mkdir(parents=True)
    memory.path.write_text(payload, encoding="utf-8")

    with pytest.raises((ValueError, TypeError), match="升级历史"):
        memory.load()
    with pytest.raises((ValueError, TypeError), match="升级历史"):
        memory.record({"summary": "不得覆盖旧记录"})

    assert memory.path.read_text(encoding="utf-8") == payload


def test_upgrade_memory_without_optional_migrator_preserves_legacy_history(tmp_path):
    memory = UpgradeMemory(tmp_path)
    memory.path.parent.mkdir(parents=True)
    legacy = {"history": [{"summary": "旧版本记录"}], "_data_version": "7.4"}
    memory.path.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")

    assert memory.load() == legacy
    memory.record({"summary": "迁移器缺失时仍可追加"})

    stored = json.loads(memory.path.read_text(encoding="utf-8"))
    assert stored["history"][0] == {"summary": "旧版本记录"}
    assert stored["history"][-1]["summary"] == "迁移器缺失时仍可追加"


def test_upgrade_memory_persists_real_validation_result(tmp_path):
    memory = UpgradeMemory(tmp_path)
    memory.record({
        "applied_count": 1,
        "rejected_count": 0,
        "run_detection": {"success": False, "error": "tests failed"},
    })

    stored = memory.recent(1)[0]
    assert stored["run_detection"]["success"] is False
    assert stored["run_detection"]["error"] == "tests failed"
