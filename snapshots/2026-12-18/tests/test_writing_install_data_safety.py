"""安装/升级/卸载与迁移恢复的用户数据保护演练，全部使用临时目录。"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(relative: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = _load("xiaoxi_user_data_guard.py", "xiaoxi_user_data_guard_under_test")
uninstaller = _load("packaging/xiaoxi_uninstaller.py", "xiaoxi_uninstaller_under_test")
installer = _load("xiaoxi_public_installer.py", "xiaoxi_public_installer_under_test")
UserDataProtectionError = installer.UserDataProtectionError
backup_user_data = installer.backup_user_data
ensure_safe_payload_members = installer.ensure_safe_payload_members


def _hash_tree(root: Path) -> dict[str, str]:
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def _user_files(root: Path) -> None:
    (root / "novel_projects" / "book" / "chapters").mkdir(parents=True)
    (root / "novel_projects" / "book" / "chapters" / "001.md").write_text("用户正文", encoding="utf-8")
    (root / "data" / "runtime").mkdir(parents=True)
    (root / "data" / "runtime" / "workspace.json").write_text("{}", encoding="utf-8")
    (root / "exports").mkdir()
    (root / "exports" / "book.txt").write_text("正式导出", encoding="utf-8")
    (root / "reports").mkdir()
    (root / "reports" / "audit.json").write_text("{}", encoding="utf-8")
    (root / ".env").write_text("MODEL=local\n", encoding="utf-8")


def test_upgrade_backup_and_restore_keep_manuscript_hashes(tmp_path):
    install = tmp_path / "install"
    install.mkdir()
    _user_files(install)
    before = _hash_tree(install)
    manifest = backup_user_data(install, reason="upgrade")
    backup = Path(manifest["backup_dir"])
    assert backup.is_dir()
    assert manifest["files"]
    assert (backup / "novel_projects/book/chapters/001.md").read_text(encoding="utf-8") == "用户正文"

    # 模拟升级误覆盖与配置重置；恢复不得删除备份后新增的书稿。
    (install / "novel_projects" / "book" / "chapters" / "001.md").write_text("被覆盖", encoding="utf-8")
    (install / ".env").write_text("MODEL=changed\n", encoding="utf-8")
    added = install / "novel_projects" / "book" / "chapters" / "002.md"
    added.write_text("备份后新增", encoding="utf-8")
    restored = guard.restore_user_data(manifest, install)
    assert len(restored) == len(manifest["files"])
    after = _hash_tree(install)
    assert all(after[relative] == digest for relative, digest in before.items())
    assert added.read_text(encoding="utf-8") == "备份后新增"


def test_upgrade_without_new_model_preserves_existing_settings(tmp_path):
    install = tmp_path / "install"
    (install / "data" / "config").mkdir(parents=True)
    env = install / ".env"
    original = "LLM_PROVIDER=local_gguf\nXIAOXI_NOVEL_PROJECTS_DIR=D:/books\n"
    env.write_text(original, encoding="utf-8")
    installer.write_runtime_files(install, "")
    updated = env.read_text(encoding="utf-8")
    assert all(line in updated.splitlines() for line in original.splitlines())


def test_payload_cannot_overwrite_protected_user_data(tmp_path):
    payload = tmp_path / "payload.zip"
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("xiaoxi.exe", "app")
        archive.writestr("novel_projects/book/chapters/001.md", "malicious")
    with pytest.raises(UserDataProtectionError, match="novel_projects"):
        ensure_safe_payload_members(payload)

    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("xiaoxi.exe", "app")
        archive.writestr("assets/readme.txt", "ok")
    assert ensure_safe_payload_members(payload) == ["xiaoxi.exe", "assets/readme.txt"]


def test_uninstall_moves_all_user_data_before_program_cleanup(tmp_path, monkeypatch):
    install = tmp_path / "install"
    install.mkdir()
    _user_files(install)
    app = object.__new__(uninstaller.UninstallerApp)
    app.dir = install
    app.keep_data = type("Var", (), {"get": lambda self: True})()
    app.progress = type("Progress", (), {"__setitem__": lambda self, key, value: None})()
    messages = []
    monkeypatch.setattr(uninstaller.messagebox, "askyesno", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(uninstaller.messagebox, "showinfo", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(uninstaller, "remove_shortcuts", lambda: None)
    monkeypatch.setattr(uninstaller, "unregister", lambda: None)
    monkeypatch.setattr(uninstaller, "schedule_self_delete", lambda path: messages.append(str(path)))
    app.root = type("Root", (), {"destroy": lambda self: None})()
    app.uninstall()
    backup_root = tmp_path / "XiaoxiAI_UserData_Backup"
    index = json.loads((backup_root / "last_uninstall_backup.json").read_text(encoding="utf-8"))
    backup = Path(index["backup_dir"])
    assert (backup / "novel_projects/book/chapters/001.md").is_file()
    assert (backup / "data/runtime/workspace.json").is_file()
    assert (backup / "exports/book.txt").is_file()
    assert (backup / "reports/audit.json").is_file()
    assert (backup / ".env").is_file()
    assert messages == [str(install)]
    manifest = json.loads((backup / "backup_manifest.json").read_text(encoding="utf-8"))
    assert manifest["reason"] == "uninstall"


def test_external_novel_root_is_backed_up_without_nested_path_collision(tmp_path):
    install = tmp_path / "install"
    external = tmp_path / "external_novels"
    install.mkdir()
    external.mkdir()
    (external / "external-book.md").write_text("外部书稿", encoding="utf-8")
    manifest = backup_user_data(install, reason="upgrade", extra_roots=[external])
    item = next(entry for entry in manifest["files"] if entry["source_path"])
    assert item["relative_path"].startswith("_external/")
    restored_root = tmp_path / "restored"
    restored = guard.restore_user_data(manifest, restored_root)
    assert restored == [item["relative_path"]]
    assert (restored_root / item["relative_path"]).read_text(encoding="utf-8") == "外部书稿"


def test_relative_external_root_in_env_resolves_against_install_dir(tmp_path):
    install = tmp_path / "install"
    install.mkdir()
    external = install / "elsewhere_books"
    external.mkdir()
    (external / "book.md").write_text("相对路径书稿", encoding="utf-8")
    (install / ".env").write_text("XIAOXI_NOVEL_PROJECTS_DIR=elsewhere_books\n", encoding="utf-8")
    roots = guard.external_project_roots(install)
    assert roots == [external.resolve()]
    manifest = backup_user_data(install, reason="upgrade", extra_roots=roots)
    assert any(item["source_root"] == str(external.resolve()) for item in manifest["files"])


def test_failed_backup_aborts_uninstall_before_system_changes(tmp_path, monkeypatch):
    install = tmp_path / "install"
    install.mkdir()
    _user_files(install)
    app = object.__new__(uninstaller.UninstallerApp)
    app.dir = install
    app.keep_data = type("Var", (), {"get": lambda self: True})()
    app.progress = type("Progress", (), {"__setitem__": lambda self, key, value: None})()
    app.root = type("Root", (), {"destroy": lambda self: None})()
    actions = []
    monkeypatch.setattr(uninstaller.messagebox, "askyesno", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(uninstaller.messagebox, "showerror", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(uninstaller, "remove_shortcuts", lambda: actions.append("shortcuts"))
    monkeypatch.setattr(uninstaller, "unregister", lambda: actions.append("registry"))
    monkeypatch.setattr(uninstaller, "schedule_self_delete", lambda path: actions.append("delete"))

    def fail_backup(*_args, **_kwargs):
        message = "disk full"
        raise UserDataProtectionError(message)

    monkeypatch.setattr(uninstaller, "backup_user_data", fail_backup)
    app.uninstall()
    assert actions == []
    assert install.is_dir()
