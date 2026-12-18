"""P378: 设定仓库批量 API、服务与旧账本导入对坏输入安全。"""
from __future__ import annotations

import threading
from typing import Any

from core.setting_unified_repository import SettingUnifiedRepository


class _Repo:
    def __init__(self) -> None:
        self._stats = {"total_cards": 0}
        self._lock = threading.RLock()
        self._services: dict[str, Any] = {}
        self._service_order: list[str] = []
        self._subscribers: dict[str, Any] = {}
        self.added: list[dict[str, Any]] = []
        self.updated: list[tuple[str, dict[str, Any]]] = []
        self.deleted: list[Any] = []

    def __getattr__(self, name: str) -> Any:
        method = getattr(SettingUnifiedRepository, name)
        return method.__get__(self, _Repo)

    def _log(self, message: str, level: str = "INFO") -> None:
        return None

    def add_card(self, **kwargs: Any) -> dict[str, Any]:
        self.added.append(kwargs)
        return kwargs

    def update_card(self, card_id: str, **kwargs: Any) -> bool:
        self.updated.append((card_id, kwargs))
        return True

    def delete_card(self, card_id: Any, **kwargs: Any) -> bool:
        self.deleted.append(card_id)
        return bool(card_id)

    def get_card(self, card_id: Any) -> Any:
        return None


def test_batch_apis_skip_non_mapping_and_do_not_mutate_updates() -> None:
    repo = _Repo()
    assert repo.batch_add_cards(None) == []
    assert repo.batch_add_cards([None, "bad", {"title": "甲"}]) == [{"title": "甲", "source": "batch_api"}]

    update = {"card_id": "c1", "title": "新"}
    assert repo.batch_update_cards([None, "bad", update]) == 1
    assert update == {"card_id": "c1", "title": "新"}
    assert repo.updated[0][0] == "c1"

    assert repo.batch_delete_cards(None) == 0
    assert repo.batch_delete_cards([None, "", "c1", 7, "c2"]) == 2


def test_subscribe_and_service_registration_reject_bad_objects() -> None:
    repo = _Repo()
    repo.subscribe(None, None)
    repo.unsubscribe(None)
    assert repo.get_service(None) is None
    assert repo.unregister_service(None) is False
    assert repo.register_service(None) is False


def test_import_cards_skips_bad_rows_and_non_mapping_extensions() -> None:
    repo = _Repo()
    rows = [
        None,
        "bad",
        {"title": "甲", "extensions": None, "tags": None},
        {"title": "乙", "extensions": {"keep": 1}, "unknown_field": {"x": 1}},
    ]
    assert repo.import_cards_from_dict_list(rows) == 2
    assert repo.added[0]["extensions"] == {}
    assert repo.added[1]["extensions"]["keep"] == 1
    assert "migrated_unknown_field" in repo.added[1]["extensions"]


def test_initialize_rejects_missing_project_dir_without_creating_cwd(tmp_path: Any) -> None:
    repo = SettingUnifiedRepository()
    assert repo.initialize(None) is False
    assert repo._initialized is False
    assert repo.initialize(str(tmp_path / "project")) is True


def test_import_from_ledger_non_mapping_returns_zero() -> None:
    repo = _Repo()
    result = repo.import_from_ledger(None)
    assert result["imported"] == 0
    assert result["relations"] == 0
