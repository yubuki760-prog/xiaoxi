"""设定关系检索只返回有效卡片，路径不得穿过已删除节点。"""
from __future__ import annotations

from core.setting_repository_models import SettingCard
from core.setting_unified_repository import SettingUnifiedRepository


def _repo() -> SettingUnifiedRepository:
    repo = SettingUnifiedRepository()
    repo._data_dir = ""
    repo._persist_relations_locked = lambda: None
    repo._emit_event_locked = lambda _event: None
    repo._log = lambda *_args, **_kwargs: None
    for card_id in ("a", "deleted", "b", "c"):
        repo._cards[card_id] = SettingCard(card_id=card_id, title=card_id, content="x")
    return repo


def test_related_cards_filter_deleted_before_limit():
    repo = _repo()
    repo.add_relation("a", "deleted", weight=1.0)
    repo.add_relation("a", "b", weight=0.2)
    repo._cards["deleted"].is_deleted = True

    result = repo.get_related_cards("a", limit=1)
    assert [item["card"].card_id for item in result] == ["b"]


def test_related_cards_non_positive_limit_is_empty():
    repo = _repo()
    repo.add_relation("a", "b")
    assert repo.get_related_cards("a", limit=0) == []
    assert repo.get_related_cards("a", limit=-1) == []


def test_path_does_not_traverse_deleted_intermediate_card():
    repo = _repo()
    repo.add_relation("a", "deleted")
    repo.add_relation("deleted", "b")
    repo._cards["deleted"].is_deleted = True
    assert repo.find_path("a", "b") == []


def test_path_to_deleted_endpoint_is_empty():
    repo = _repo()
    repo.add_relation("a", "deleted")
    repo._cards["deleted"].is_deleted = True
    assert repo.find_path("a", "deleted") == []
