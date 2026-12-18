"""Legacy setting records must materialize dataclass default factories."""

from __future__ import annotations

import pytest

from core.setting_repository_models import (
    SettingCard,
    SettingRelationship,
    SettingVersionRecord,
)


def test_card_missing_optional_fields_get_independent_defaults():
    base = {"card_id": "c1", "title": "人物", "content": "设定"}
    first = SettingCard.from_dict(base)
    second = SettingCard.from_dict(base)

    assert first.tags == []
    assert first.extensions == {}
    assert isinstance(first.created_at, str)
    assert first.created_at
    assert isinstance(first.updated_at, str)
    assert first.updated_at

    first.tags.append("主角")
    first.extensions["source"] = "test"
    assert second.tags == []
    assert second.extensions == {}


def test_relationship_missing_timestamps_get_strings():
    rel = SettingRelationship.from_dict({
        "rel_id": "r1",
        "source_id": "c1",
        "target_id": "c2",
    })

    assert isinstance(rel.created_at, str)
    assert rel.created_at
    assert isinstance(rel.updated_at, str)
    assert rel.updated_at


def test_version_missing_timestamp_gets_string():
    version = SettingVersionRecord.from_dict({
        "version_id": "v1",
        "card_id": "c1",
        "version_number": 1,
        "title_snapshot": "人物",
        "content_snapshot": "旧设定",
        "change_type": "update",
    })

    assert isinstance(version.changed_at, str)
    assert version.changed_at


@pytest.mark.parametrize("payload", [
    {},
    {"card_id": "c1", "title": "缺正文"},
])
def test_card_missing_required_fields_is_rejected(payload):
    with pytest.raises(TypeError):
        SettingCard.from_dict(payload)


def test_relationship_missing_required_field_is_rejected():
    with pytest.raises(TypeError):
        SettingRelationship.from_dict({"rel_id": "r1", "source_id": "c1"})


def test_version_missing_required_field_is_rejected():
    with pytest.raises(TypeError):
        SettingVersionRecord.from_dict({
            "version_id": "v1",
            "card_id": "c1",
            "version_number": 1,
        })


def _version_dir(tmp_path, names):
    directory = tmp_path / "versions" / "c1"
    directory.mkdir(parents=True)
    for name in names:
        (directory / name).write_text("{}", encoding="utf-8")
    return directory


def test_version_gap_detection_uses_numeric_order_and_ignores_non_version_json(tmp_path):
    from core.setting_repository_self_heal_mixin import SettingRepositorySelfHealMixin

    names = [f"v{i}.json" for i in range(1, 11)] + ["manifest.json"]
    _version_dir(tmp_path, names)
    host = SettingRepositorySelfHealMixin()
    host._data_dir = str(tmp_path)  # ty: ignore[unresolved-attribute]
    host._cards = {"c1": object()}  # ty: ignore[unresolved-attribute]

    assert host._shl_detect_version_gaps() == 0


def test_duplicate_version_numbers_are_not_renamed_automatically(tmp_path):
    from core.setting_repository_models import SelfHealLevel
    from core.setting_repository_self_heal_mixin import SettingRepositorySelfHealMixin

    directory = _version_dir(tmp_path, ["v1.json", "v000001.json"])
    (directory / "v1.json").write_text('{"source":"legacy"}', encoding="utf-8")
    (directory / "v000001.json").write_text('{"source":"canonical"}', encoding="utf-8")
    host = SettingRepositorySelfHealMixin()
    host._data_dir = str(tmp_path)  # ty: ignore[unresolved-attribute]
    host._cards = {"c1": object()}  # ty: ignore[unresolved-attribute]
    fixes = []

    _issues, applied = host._shl_renumber_versions(
        1, SelfHealLevel.MODERATE, fixes, 0, 0,
    )

    assert applied == 0
    assert any("重复" in message for message in fixes)
    assert (directory / "v1.json").read_text(encoding="utf-8") == '{"source":"legacy"}'
    assert (directory / "v000001.json").read_text(encoding="utf-8") == '{"source":"canonical"}'


def test_version_history_limit_selects_numeric_latest_not_lexicographic(tmp_path):
    import json
    import threading

    from core.setting_repository_governance_mixin import SettingRepositoryGovernanceMixin

    directory = _version_dir(tmp_path, [f"v{i}.json" for i in range(1, 11)])
    for i in range(1, 11):
        (directory / f"v{i}.json").write_text(json.dumps({
            "version_id": f"v{i}", "card_id": "c1", "version_number": i,
            "title_snapshot": "人物", "content_snapshot": f"内容{i}",
            "change_type": "update",
        }), encoding="utf-8")
    host = SettingRepositoryGovernanceMixin()
    host._data_dir = str(tmp_path)  # ty: ignore[unresolved-attribute]
    host._cards = {"c1": object()}  # ty: ignore[unresolved-attribute]
    host._lock = threading.RLock()  # ty: ignore[unresolved-attribute]

    history = host.get_version_history("c1", limit=2)

    assert [record.version_number for record in history] == [10, 9]
