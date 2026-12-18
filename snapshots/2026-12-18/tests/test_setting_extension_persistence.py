import json

from core.setting_repository_models import SelfHealLevel
from core.setting_unified_repository import SettingUnifiedRepository


def _repo(tmp_path):
    repo = SettingUnifiedRepository()
    assert repo.initialize(str(tmp_path), self_heal_level=SelfHealLevel.CONSERVATIVE)
    return repo


def _card(repo, title="角色卡"):
    card = repo.add_card(title=title, content="内容", card_type="character")
    assert card is not None
    return card.card_id


def test_register_extension_defaults_survive_restart(tmp_path):
    repo = _repo(tmp_path)
    card_id = _card(repo)

    repo.register_extension_field("plugin_state", {"enabled": True})

    reloaded = _repo(tmp_path)
    reloaded.register_extension_field("plugin_state", {"enabled": True})
    card = reloaded.get_card(card_id)
    assert card is not None
    assert card.extensions["plugin_state"] == {"enabled": True}


def test_self_heal_restores_missing_extension_and_persists(tmp_path):
    repo = _repo(tmp_path)
    card_id = _card(repo)
    repo.register_extension_field("plugin_state", "default")

    path = tmp_path / "settings" / "cards" / f"{card_id}.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["extensions"].pop("plugin_state")
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    damaged = _repo(tmp_path)
    # 模拟插件已完成注册、但磁盘卡片随后损坏缺字段；不再走注册时的立即修复。
    damaged._card_extension_fields["plugin_state"] = "default"
    result = damaged.self_heal(SelfHealLevel.CONSERVATIVE)
    assert result["issues_found"] >= 1

    reloaded = _repo(tmp_path)
    card = reloaded.get_card(card_id)
    assert card is not None
    assert card.extensions["plugin_state"] == "default"
