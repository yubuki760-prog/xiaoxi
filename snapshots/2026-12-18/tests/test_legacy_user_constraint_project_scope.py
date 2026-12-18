"""User constraints must be scoped to the selected writing project."""

from __future__ import annotations

import json

import pytest

from core.user_constraint_ledger import UserConstraintLedger


@pytest.fixture
def ledger():
    UserConstraintLedger.reset_instance_for_test()
    instance = UserConstraintLedger()
    yield instance
    UserConstraintLedger.reset_instance_for_test()


def test_switch_to_empty_project_does_not_leak_old_constraints(ledger, tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    ledger.set_project_dir(str(first))
    ledger.absorb("不要出现超凡元素，主角叫林舟")

    assert ledger.get_forbidden_settings()
    assert ledger.get_positive_requirements()
    assert ledger.get_user_messages()

    ledger.set_project_dir(str(second))

    assert ledger.get_forbidden_settings() == []
    assert ledger.get_positive_requirements() == []
    assert ledger.get_user_messages() == []
    assert ledger.get_summary()["source_count"] == 0
    assert not (second / "system" / "user_constraints.json").exists()


def test_switch_back_restores_only_saved_project_messages(ledger, tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    ledger.set_project_dir(str(first))
    ledger.absorb("不要出现超凡元素")
    ledger.set_project_dir(str(second))
    ledger.absorb("都市背景，主角叫陈默")

    ledger.set_project_dir(str(first))

    assert len(ledger.get_user_messages()) == 1
    assert "超凡" in ledger.get_user_messages()[0]
    assert all("陈默" not in msg for msg in ledger.get_user_messages())
    assert ledger.get_forbidden_settings()


def test_clear_binding_detaches_memory_without_deleting_archive(ledger, tmp_path):
    project = tmp_path / "first"
    ledger.set_project_dir(str(project))
    ledger.absorb("不要出现超凡元素")
    archive = project / "system" / "user_constraints.json"
    assert archive.is_file()

    ledger.set_project_dir("")

    assert ledger.get_user_messages() == []
    assert ledger.get_forbidden_settings() == []
    assert archive.is_file()

    ledger.set_project_dir(str(project))
    assert len(ledger.get_user_messages()) == 1


def test_initial_binding_migrates_pre_project_requirements_once(ledger, tmp_path):
    project = tmp_path / "created"
    ledger.absorb("不要出现超凡元素")
    pending_messages = ledger.get_user_messages()

    ledger.set_project_dir(str(project))

    assert ledger.get_user_messages() == pending_messages
    archive = json.loads((project / "system" / "user_constraints.json").read_text(encoding="utf-8"))
    assert archive["user_messages"] == pending_messages

    ledger.absorb("都市背景")
    ledger.set_project_dir(str(project))
    assert len(ledger.get_user_messages()) == 2


def test_requirements_while_unbound_migrate_to_next_new_project(ledger, tmp_path):
    old_project = tmp_path / "old"
    new_project = tmp_path / "new"
    ledger.set_project_dir(str(old_project))
    ledger.absorb("都市背景")
    ledger.set_project_dir("")
    ledger.absorb("不要出现超凡元素")

    ledger.set_project_dir(str(new_project))

    assert ledger.get_user_messages() == ["不要出现超凡元素"]
    assert ledger.get_positive_requirements() == []


def test_real_project_switch_and_clear_bind_ledger(tmp_path, monkeypatch):
    from tests.test_writing_controller_adapter import _host

    host, paths = _host(tmp_path)
    binds = []

    class Ledger:
        @staticmethod
        def set_project_dir(path):
            binds.append(path)

    monkeypatch.setattr("core.user_constraint_ledger.get_constraint_ledger", lambda: Ledger())

    switched = host.switch_writing_project(project_id="p2")
    assert switched["ok"] is True
    assert binds == [str(paths[1])]

    cleared = host.clear_writing_project()
    assert cleared["ok"] is True
    assert binds == [str(paths[1]), ""]


def test_prompt_block_excludes_transient_chat_without_deleting_history(ledger, tmp_path):
    ledger.set_project_dir(str(tmp_path / "project"))
    for message in ("你好", "现在几点？", "今天天气怎么样", "主角叫林默，不要出现超凡元素"):
        ledger.absorb(message)

    block = ledger.build_user_message_block()

    assert "林默" in block
    assert "超凡元素" in block
    assert "你好" not in block
    assert "现在几点" not in block
    assert "今天天气怎么样" not in block
    assert len(ledger.get_user_messages()) == 4


def test_prompt_block_does_not_treat_old_chatter_as_current_plot_order(ledger, tmp_path):
    ledger.set_project_dir(str(tmp_path / "project"))
    ledger.absorb("主角叫林默")

    block = ledger.build_user_message_block()

    assert "只有明确属于本书创作要求" in block
    assert "不得写成剧情事实" in block
    assert "不得覆盖本轮用户明确指令" in block
    assert "优先级高于一切模板" not in block


def test_corrupt_archive_starts_empty_without_cross_project_leak(ledger, tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    ledger.set_project_dir(str(first))
    ledger.absorb("不要出现超凡元素")
    bad = second / "system" / "user_constraints.json"
    bad.parent.mkdir(parents=True)
    bad.write_text("{broken", encoding="utf-8")

    ledger.set_project_dir(str(second))

    assert ledger.get_user_messages() == []
    assert ledger.get_forbidden_settings() == []
    assert bad.read_text(encoding="utf-8") == "{broken"
