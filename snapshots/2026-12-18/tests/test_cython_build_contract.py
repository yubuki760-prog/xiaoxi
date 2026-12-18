"""Cython 构建必须如实反映进程与模块失败。"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "build_cython_core.py"
SPEC = importlib.util.spec_from_file_location("build_cython_core_under_test", MODULE_PATH)
builder = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(builder)


def _completed(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(["build"], returncode, stdout, stderr)


def test_nonzero_compiler_exit_fails_even_with_some_pyd(tmp_path, monkeypatch):
    (tmp_path / "ok.pyd").write_bytes(b"binary")
    monkeypatch.setattr(builder, "BUILD_DIR", tmp_path)
    monkeypatch.setattr(builder, "find_vcvarsall", lambda: "vcvarsall.bat")
    monkeypatch.setattr(builder.subprocess, "run", lambda *a, **k: _completed(1))

    assert builder.run_compilation(tmp_path / "setup_all.py") is False


def test_failed_cythonize_modules_fail_even_if_process_returns_zero(tmp_path, monkeypatch):
    (tmp_path / "ok.pyd").write_bytes(b"binary")
    (tmp_path / "_cython_failed.txt").write_text(
        "core.bad\tcore/bad.py\tSyntaxError: bad\n", encoding="utf-8"
    )
    monkeypatch.setattr(builder, "BUILD_DIR", tmp_path)
    monkeypatch.setattr(builder, "find_vcvarsall", lambda: "vcvarsall.bat")
    monkeypatch.setattr(builder.subprocess, "run", lambda *a, **k: _completed(0))

    assert builder.run_compilation(tmp_path / "setup_all.py") is False


def test_zero_exit_with_all_cythonize_success_and_pyd_passes(tmp_path, monkeypatch):
    (tmp_path / "ok.pyd").write_bytes(b"binary")
    (tmp_path / "_cython_failed.txt").write_text("", encoding="utf-8")
    monkeypatch.setattr(builder, "BUILD_DIR", tmp_path)
    monkeypatch.setattr(builder, "find_vcvarsall", lambda: "vcvarsall.bat")
    monkeypatch.setattr(builder.subprocess, "run", lambda *a, **k: _completed(0))

    assert builder.run_compilation(tmp_path / "setup_all.py") is True
