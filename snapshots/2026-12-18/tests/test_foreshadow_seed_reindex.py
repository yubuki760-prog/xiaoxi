"""更新伏笔的章节/类型/标签后，筛选索引必须同步迁移。"""

from core.foreshadowing_models import ForeshadowingSeed
from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager


def _manager(tmp_path):
    manager = ForeshadowingPayoffManager(state_file=tmp_path / "foreshadow.json")
    manager._config["enable_event_bus"] = False
    return manager


def _seed(manager):
    seed_id = manager.plant_seed(ForeshadowingSeed(
        description="旧线索",
        seed_type="object",
        chapter_planted=1,
        tags=["旧标签"],
    ))
    assert seed_id
    return seed_id


def test_chapter_update_moves_chapter_index(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)

    assert manager.update_seed(seed_id, chapter_planted=8)

    assert manager.list_seeds(chapter_min=1, chapter_max=3) == []
    assert [seed.seed_id for seed in manager.list_seeds(chapter_min=8, chapter_max=8)] == [seed_id]


def test_type_and_tag_updates_move_filter_indexes(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)

    assert manager.update_seed(seed_id, seed_type="character", tags=["新标签"])

    assert manager.list_seeds(type_filter="object") == []
    assert [seed.seed_id for seed in manager.list_seeds(type_filter="character")] == [seed_id]
    assert manager.list_seeds(tag_filter="旧标签") == []
    assert [seed.seed_id for seed in manager.list_seeds(tag_filter="新标签")] == [seed_id]


def test_status_update_still_moves_status_index(tmp_path):
    manager = _manager(tmp_path)
    seed_id = _seed(manager)

    assert manager.update_seed(seed_id, status="reinforced")

    assert manager.list_seeds(status_filter="planted") == []
    assert [seed.seed_id for seed in manager.list_seeds(status_filter="reinforced")] == [seed_id]
