"""伏笔自动种植只能来自 accepted 正文，并保留 hash/event 幂等证据。"""
from __future__ import annotations

import hashlib
import json

from core.foreshadowing_models import ForeshadowingSeed
from core.foreshadowing_payoff_manager import ForeshadowingPayoffManager


def _manager(tmp_path, *, accepted=True):
    state_file = tmp_path / "system" / "foreshadowing_state.json"
    manager = ForeshadowingPayoffManager(state_file=state_file)
    content = (
        "她检查完桌上的旧收音机，又把松动的旋钮拧紧，雨声沿着窗缝不断渗入。"
        "她似乎听见门外有人低语，那声音提到一个从未听过的名字，秘密像雨一样贴着窗户。"
        "她没有立刻开门，而是把桌上的芯片收进屏蔽盒，随后站在暗处等待脚步声远去。"
        "桌上的维修记录被风吹开，最后一页缺了一角，残留的编号与旧案照片上的标记完全一致。"
        "她把照片和记录并排放在灯下，终于意识到委托人隐瞒的并不只是一件失窃的旧物。"
        "门外的脚步声再次停住，门缝下多了一张被雨水浸透的纸条，上面只写着她童年时的名字。"
    )
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    chapter_dir = tmp_path / "02_章节" / "第001章"
    (chapter_dir / "system").mkdir(parents=True)
    (chapter_dir / "正文.md").write_text(content, encoding="utf-8")
    (chapter_dir / "system" / "state.json").write_text(json.dumps({
        "accepted_hash": digest if accepted else "",
        "source_status": "accepted_ai" if accepted else "candidate",
        "quality_status": "passed" if accepted else "generating",
    }), encoding="utf-8")
    return manager, content, digest


def test_generated_candidate_does_not_auto_plant_before_acceptance(tmp_path):
    manager, content, _digest = _manager(tmp_path, accepted=False)
    manager._on_chapter_generated(chapter_num=1, content=content)
    assert manager.list_seeds() == []


def test_completed_event_plants_with_hash_and_event_metadata(tmp_path):
    manager, content, digest = _manager(tmp_path)
    manager._on_chapter_written(
        chapter_num=1, content_hash=digest, project_dir=str(tmp_path),
        event_id="task:1:accepted:" + digest,
    )
    seeds = manager.list_seeds()
    assert seeds
    assert all(seed.metadata.get("content_hash") == digest for seed in seeds)
    assert all(seed.metadata.get("event_id") for seed in seeds)

    manager._on_chapter_written(
        chapter_num=1, content=content, content_hash=digest,
        event_id="task:1:accepted:" + digest,
    )
    assert len(manager.list_seeds()) == len(seeds)


def test_completed_event_with_wrong_hash_does_not_plant(tmp_path):
    manager, _content, digest = _manager(tmp_path)
    manager._on_chapter_written(
        chapter_num=1, content_hash="0" * 64, project_dir=str(tmp_path),
        event_id="task:1:late-old-hash",
    )
    assert manager.list_seeds() == []


def test_legacy_unhashed_auto_seed_is_quarantined_from_prompts(tmp_path):
    from core.foreshadowing_models import ForeshadowingSeed

    manager, _content, _digest = _manager(tmp_path)
    manager.plant_seed(ForeshadowingSeed(
        description="旧草稿里的神秘低语", chapter_planted=1,
        metadata={"source": "auto_plant_from_content", "chapter": 1},
    ))
    legacy_id = manager.list_seeds()[0].seed_id
    manager = ForeshadowingPayoffManager(state_file=manager._state_file)
    seed = manager.get_seed(legacy_id)
    assert seed.metadata["source_verification"] == "stale_unverified"
    assert manager.suggest_upcoming_payoffs(1) == []
    assert manager.find_unresolved_seeds() == []


def test_completed_event_without_body_uses_project_dir(tmp_path):
    manager, _content, digest = _manager(tmp_path)
    manager._on_chapter_written(
        chapter_num=1, project_dir=str(tmp_path), content_hash=digest,
        event_id="task:1:accepted:" + digest,
    )
    seeds = manager.list_seeds()
    assert seeds
    assert all(seed.metadata.get("content_hash") == digest for seed in seeds)


def test_completed_event_for_other_project_does_not_plant(tmp_path):
    manager, content, digest = _manager(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    manager._on_chapter_written(
        chapter_num=1, project_dir=str(other), content=content,
        content_hash=digest, event_id="other:1:accepted:" + digest,
    )
    assert manager.list_seeds() == []


def test_new_acceptance_does_not_certify_legacy_unhashed_seed(tmp_path):
    manager, _content, digest = _manager(tmp_path)
    legacy = ForeshadowingSeed(
        description="旧草稿里模糊的低语", chapter_planted=1,
        metadata={"source": "auto_plant_from_content"},
    )
    manager.plant_seed(legacy)
    assert manager._quarantine_legacy_unverified_seeds() == 1
    manager._on_chapter_written(
        chapter_num=1, content_hash=digest, project_dir=str(tmp_path),
        event_id="task:1:accepted:" + digest,
    )
    stored = manager.get_seed(legacy.seed_id)
    assert stored is not None
    assert "content_hash" not in stored.metadata
    assert stored.metadata.get("excluded_from_prompts") is True


def test_real_accepted_event_payload_reaches_foreshadow_subscriber(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import core.chapter_state_store as state_store
    from core.chapter_accepted_effects import publish_accepted_events

    manager, content, digest = _manager(tmp_path)

    class Bus:
        def publish(self, name, **payload):
            if name == "chapter.completed":
                manager._on_chapter_written(**payload)

    class Store:
        def load(self, chapter):
            return SimpleNamespace(published_events={})

    monkeypatch.setattr(state_store, "ChapterStateStore", lambda _root: Store())
    service = SimpleNamespace(
        controller=SimpleNamespace(event_bus=Bus()),
        task_id="task-1",
        task_plan={"project_dir": str(tmp_path)},
    )
    commit = {"content_hash": digest, "state_version": 1}
    publish_accepted_events(service, 1, content, {}, commit)
    first = manager.list_seeds()
    assert first
    assert all(seed.metadata.get("content_hash") == digest for seed in first)
    assert all(seed.metadata.get("event_id") for seed in first)

    publish_accepted_events(service, 1, content, {}, commit)
    assert len(manager.list_seeds()) == len(first)
