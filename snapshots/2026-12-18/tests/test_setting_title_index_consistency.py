"""设定标题索引在新增、删除、全量重建后必须一致，空标题不得产生空键。"""
from __future__ import annotations

from core.setting_repository_models import SettingCard
from core.setting_repository_storage_mixin import SettingRepositoryStorageMixin


class _Repo(SettingRepositoryStorageMixin):
    def __init__(self):
        self._cards = {}
        self._relations = {}
        self._title_index = {}
        self._category_index = {}
        self._type_index = {}
        self._tag_index = {}
        self._out_edges = {}
        self._in_edges = {}


def _card(card_id: str, title: str) -> SettingCard:
    return SettingCard(card_id=card_id, title=title, content="内容")


def _index_after_rebuild(repo: _Repo) -> dict[str, list[str]]:
    repo._rebuild_indexes_locked()
    return {key: list(value) for key, value in repo._title_index.items()}


def test_single_character_title_has_same_index_in_all_paths():
    repo = _Repo()
    card = _card("c1", "林")
    repo._cards["c1"] = card

    repo._update_index_for_card_locked(card, is_new=True)
    incremental = {key: list(value) for key, value in repo._title_index.items()}
    rebuilt = _index_after_rebuild(repo)
    assert incremental == rebuilt == {"林": ["c1"]}

    repo._remove_card_from_indexes_locked("c1")
    assert repo._title_index == {}


def test_empty_title_creates_no_empty_key():
    repo = _Repo()
    card = _card("empty", "")
    repo._cards["empty"] = card

    repo._update_index_for_card_locked(card, is_new=True)
    assert "" not in repo._title_index

    repo._rebuild_indexes_locked()
    assert "" not in repo._title_index


def test_multi_character_title_keeps_bigram_behavior_and_dedupes():
    repo = _Repo()
    card = _card("c1", "林远")
    repo._cards["c1"] = card

    repo._update_index_for_card_locked(card, is_new=True)
    repo._update_index_for_card_locked(card, is_new=True)

    assert repo._title_index == {"林远": ["c1"]}
    assert _index_after_rebuild(repo) == {"林远": ["c1"]}
