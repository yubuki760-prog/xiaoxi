"""旧设定账本顶层或集合损坏时，迁移应跳过坏项而不是中断。"""

from core.setting_repository_import_mixin import SettingRepositoryImportMixin


def test_none_ledger_collects_no_cards():
    assert SettingRepositoryImportMixin()._ifl_collect_cards(None) == {}


def test_none_and_non_list_collections_are_skipped():
    mixin = SettingRepositoryImportMixin()
    ledger = {
        "setting_cards": None,
        "surface_settings": {"not": "a card list"},
        "deep_settings": ["bad", {"card_id": "core-1", "name": "核心规则"}],
    }

    cards = mixin._ifl_collect_cards(ledger)

    assert set(cards) == {"core-1"}


def test_relations_collection_ignores_bad_rows(monkeypatch):
    mixin = SettingRepositoryImportMixin()
    monkeypatch.setattr(mixin, "_ifl_import_one_relation", lambda *_args: True)

    count = mixin._ifl_import_relations(
        {"relationships": [None, "bad", {"source_id": "a", "target_id": "b"}]},
        {"a": {}, "b": {}},
        "test",
        0,
    )

    assert count == 1
    assert mixin._ifl_import_relations(None, {}, "test", 0) == 0
