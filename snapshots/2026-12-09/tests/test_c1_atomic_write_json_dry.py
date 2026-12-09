"""C1 批2a：_atomic_write_json 族 DRY 提取共享 API 行为契约（TDD RED→GREEN）。

被测模块：core/atomic_write.py（提取自 6 处重复的 _atomic_write_json）。
契约来源：6 个现场的精确行为（两种错误消息形态、模块级 raise / 方法级 log 两种语义）。
"""
import ast
import json
import os
from pathlib import Path

import pytest

from core import atomic_write as aw


class _LogRecorder:
    def __init__(self):
        self.calls = []

    def __call__(self, msg, level="INFO"):
        self.calls.append((msg, level))


def test_write_json_atomic_success_writes_file(tmp_path):
    target = tmp_path / "sub" / "data.json"
    ok, err = aw.write_json_atomic(str(target), {"k": "值"})
    assert ok is True
    assert err is None
    with open(target, encoding="utf-8") as f:
        assert json.load(f) == {"k": "值"}


def test_write_json_atomic_fallback_success(tmp_path, monkeypatch):
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", False)
    target = tmp_path / "fb.json"
    ok, err = aw.write_json_atomic(str(target), [1, 2])
    assert (ok, err) == (True, None)
    with open(target, encoding="utf-8") as f:
        assert json.load(f) == [1, 2]


def test_write_json_atomic_safe_utils_failure_returns_false_none(tmp_path, monkeypatch):
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", True)
    monkeypatch.setattr(aw, "_safe_atomic_write_json", lambda *a, **k: False)
    assert aw.write_json_atomic(str(tmp_path / "x.json"), {}) == (False, None)


def test_write_json_atomic_fallback_failure_returns_err(tmp_path, monkeypatch):
    sentinel = RuntimeError("boom")
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", False)
    monkeypatch.setattr(aw, "_write_fallback", lambda *a, **k: sentinel)
    ok, err = aw.write_json_atomic(str(tmp_path / "x.json"), {})
    assert ok is False
    assert err is sentinel


def test_or_raise_success_writes_file(tmp_path):
    target = tmp_path / "d.json"
    aw.write_json_atomic_or_raise(str(target), {"a": 1})
    with open(target, encoding="utf-8") as f:
        assert json.load(f) == {"a": 1}


def test_or_raise_safe_utils_failure_raises_oserror(tmp_path, monkeypatch):
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", True)
    monkeypatch.setattr(aw, "_safe_atomic_write_json", lambda *a, **k: False)
    target = str(tmp_path / "x.json")
    with pytest.raises(OSError) as exc_info:
        aw.write_json_atomic_or_raise(target, {})
    assert str(exc_info.value) == f"原子写入失败: {target}"


def test_or_raise_fallback_error_reraises_original(tmp_path, monkeypatch):
    sentinel = RuntimeError("boom")
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", False)
    monkeypatch.setattr(aw, "_write_fallback", lambda *a, **k: sentinel)
    with pytest.raises(RuntimeError) as exc_info:
        aw.write_json_atomic_or_raise(str(tmp_path / "x.json"), {})
    assert exc_info.value is sentinel


def test_logged_safe_utils_failure_message_has_no_suffix(tmp_path, monkeypatch):
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", True)
    monkeypatch.setattr(aw, "_safe_atomic_write_json", lambda *a, **k: False)
    target = str(tmp_path / "x.json")
    rec = _LogRecorder()
    aw.write_json_atomic_logged(target, {}, rec)
    assert rec.calls == [(f"❌ 原子写入失败 ({target})", "ERROR")]


def test_logged_fallback_failure_message_has_err_suffix(tmp_path, monkeypatch):
    sentinel = RuntimeError("boom")
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", False)
    monkeypatch.setattr(aw, "_write_fallback", lambda *a, **k: sentinel)
    target = str(tmp_path / "x.json")
    rec = _LogRecorder()
    aw.write_json_atomic_logged(target, {}, rec)
    assert rec.calls == [(f"❌ 原子写入失败 ({target}): {sentinel}", "ERROR")]


def test_fallback_failure_cleans_tmp_file(tmp_path, monkeypatch):
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", False)

    def _boom(*a, **k):
        raise RuntimeError("replace-boom")

    monkeypatch.setattr(aw.os, "replace", _boom)
    target = str(tmp_path / "t.json")
    ok, err = aw.write_json_atomic(target, {"x": 1})
    assert ok is False
    assert isinstance(err, RuntimeError)
    assert not os.path.exists(target + ".tmp")


def test_safe_io_rename_failure_preserves_existing_target(tmp_path, monkeypatch):
    from core import safe_io

    target = tmp_path / "state.json"
    target.write_text("旧正式内容", encoding="utf-8")

    real_replace = safe_io.os.replace

    def fail_replace(src, dst):
        if Path(dst).resolve() == target.resolve():
            raise PermissionError("occupied by antivirus")
        return real_replace(src, dst)

    monkeypatch.setattr(safe_io.os, "replace", fail_replace)
    with pytest.raises(PermissionError):
        safe_io._atomic_rename(tmp_path / "candidate.tmp", target)
    assert target.read_text(encoding="utf-8") == "旧正式内容"


def test_safe_io_rename_retries_windows_lock_then_succeeds(tmp_path, monkeypatch):
    from core import safe_io

    target = tmp_path / "state.json"
    target.write_text("old", encoding="utf-8")
    source = tmp_path / "candidate.tmp"
    source.write_text("new", encoding="utf-8")
    real_replace = safe_io.os.replace
    calls = []

    def flaky_replace(src, dst):
        calls.append((src, dst))
        if len(calls) < 3:
            raise PermissionError("temporary lock")
        return real_replace(src, dst)

    monkeypatch.setattr(safe_io.os, "replace", flaky_replace)
    monkeypatch.setattr(safe_io.time, "sleep", lambda _seconds: None)
    safe_io._atomic_rename(source, target, attempts=3, delay=0.01)
    assert len(calls) == 3
    assert target.read_text(encoding="utf-8") == "new"


def test_safe_utils_failure_does_not_delete_foreign_shared_tmp(tmp_path, monkeypatch):
    from core import safe_utils

    target = tmp_path / "state.json"
    foreign_tmp = tmp_path / "state.json.tmp"

    real_replace = safe_utils.os.replace

    def fail_replace(src, dst):
        if Path(dst).resolve() == target.resolve():
            foreign_tmp.write_text("other writer", encoding="utf-8")
            raise PermissionError("occupied by indexer")
        return real_replace(src, dst)

    monkeypatch.setattr(safe_utils.os, "replace", fail_replace)
    assert safe_utils.atomic_write_json(target, {"new": True}) is False
    assert foreign_tmp.read_text(encoding="utf-8") == "other writer"


def test_safe_utils_concurrent_writers_leave_complete_json(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from core.safe_utils import atomic_write_json

    target = tmp_path / "shared.json"

    def write(index):
        return atomic_write_json(target, {"writer": index, "items": list(range(50))})

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(write, range(18)))
    assert all(results)
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["items"] == list(range(50))
    assert list(tmp_path.glob("shared.json.*.tmp")) == []


def test_windows_stale_lock_uses_process_exit_signal(monkeypatch, tmp_path):
    import ctypes

    from core.safe_io import FileLock

    lock = tmp_path / "state.lock"
    lock.write_text("4242", encoding="utf-8")
    file_lock = FileLock(lock, timeout=0.01)

    class FakeKernel:
        def OpenProcess(self, access, inherit, pid):
            assert access == 0x00100000  # SYNCHRONIZE
            return 123

        def WaitForSingleObject(self, handle, timeout):
            return 0  # WAIT_OBJECT_0：进程已退出

        def CloseHandle(self, handle):
            return 1

        def GetLastError(self):
            return 0

    monkeypatch.setattr(ctypes, "windll", type("Windll", (), {"kernel32": FakeKernel()})())
    assert file_lock._is_stale_lock() is True


# ================= C1 批2b-i：V19.5-ARCH 守卫块族收敛契约（RED 先行） =================
# 目标：12 站点守卫块族中的批2b-i 六站点（or_raise×3 + bool×3）委托 core.atomic_write，
# 消灭函数体内 _HAS_SAFE_UTILS 写守卫；vector_memory 读守卫（_read_json_or_quarantine）保留。

_CORE_DIR = Path(__file__).resolve().parent.parent / "core"
_OR_RAISE_SITES = ("outline_stub.py", "reasoning_engine.py", "thought_engine.py")
_BOOL_SITES = ("unified_outline_pipeline.py", "hierarchical_outline_engine.py", "vector_memory.py")
_ALL_SITES = _OR_RAISE_SITES + _BOOL_SITES


def _site_source(name):
    return (_CORE_DIR / name).read_text(encoding="utf-8")


def _find_write_func(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_atomic_write_json":
            return node
    raise AssertionError("未找到 _atomic_write_json 定义")


def _func_source(site, fn):
    lines = _site_source(site).splitlines()
    return "\n".join(lines[fn.lineno - 1: fn.end_lineno])


def _func_calls(fn):
    return {
        n.func.id
        for n in ast.walk(fn)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }


@pytest.mark.parametrize("site", _ALL_SITES)
def test_b2b_write_func_no_local_write_guard(site):
    """6 站点 _atomic_write_json 函数体不再自带 _HAS_SAFE_UTILS 写守卫/直接调 safe 写函数。"""
    fn = _find_write_func(ast.parse(_site_source(site)))
    body = ast.dump(fn)
    assert "_HAS_SAFE_UTILS" not in body
    assert "_safe_atomic_write_json" not in body


@pytest.mark.parametrize("site", _ALL_SITES)
def test_b2b_sites_import_core_atomic_write(site):
    assert "from core.atomic_write import" in _site_source(site)


@pytest.mark.parametrize("site", _OR_RAISE_SITES)
def test_b2b_or_raise_sites_delegate(site):
    fn = _find_write_func(ast.parse(_site_source(site)))
    assert "write_json_atomic_or_raise" in _func_calls(fn)


@pytest.mark.parametrize(
    "site,log_text",
    (
        ("unified_outline_pipeline.py", "⚠️ 写入失败"),
        ("hierarchical_outline_engine.py", "[原子写入失败]"),
        ("vector_memory.py", "❌ 原子写入失败"),
    ),
)
def test_b2b_bool_sites_delegate_and_keep_log_text(site, log_text):
    fn = _find_write_func(ast.parse(_site_source(site)))
    calls = _func_calls(fn)
    assert "write_json_atomic" in calls
    assert "write_json_atomic_or_raise" not in calls
    assert log_text in _func_source(site, fn), "站点失败 log 文案必须保真"


@pytest.mark.parametrize(
    "site", _OR_RAISE_SITES + ("unified_outline_pipeline.py", "hierarchical_outline_engine.py")
)
def test_b2b_sites_write_guard_removed_from_module(site):
    src = _site_source(site)
    assert "_HAS_SAFE_UTILS" not in src
    assert "from core.safe_utils import atomic_write_json" not in src


def test_b2b_vector_memory_keeps_read_guard():
    """vector_memory 特例：读守卫（quarantine 隔离）保留，safe_utils 只导读函数。"""
    src = _site_source("vector_memory.py")
    assert "_HAS_SAFE_UTILS" in src
    assert "_read_json_or_quarantine" in src
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.ImportFrom) and node.module == "core.safe_utils":
            names = [a.name for a in node.names]
            assert "atomic_write_json" not in names, "safe_utils 不应再导入写函数"


def test_b2b_hierarchical_delegates_and_logs(monkeypatch, tmp_path):
    from core import hierarchical_outline_engine as hoe

    sentinel = RuntimeError("boom")
    monkeypatch.setattr(hoe, "write_json_atomic", lambda *a, **k: (False, sentinel))

    class _Log:
        def __init__(self):
            self.calls = []

        def error(self, *args):
            self.calls.append(args)

    rec = _Log()
    monkeypatch.setattr(hoe, "LOGGER", rec)
    target = str(tmp_path / "h.json")
    ok = hoe._atomic_write_json(target, {"a": 1})
    assert ok is False
    assert rec.calls == [("[原子写入失败] %s: %s", target, sentinel)]


def test_b2b_vector_memory_method_delegates_and_logs(monkeypatch, tmp_path):
    import core.vector_memory as vm

    sentinel = RuntimeError("boom")
    monkeypatch.setattr(vm, "write_json_atomic", lambda *a, **k: (False, sentinel))

    class _Fake:
        def __init__(self):
            self.logs = []

        def _log(self, msg, level="INFO"):
            self.logs.append((msg, level))

    fake = _Fake()
    target = str(tmp_path / "v.json")
    ok = vm.VectorMemory._atomic_write_json(fake, target, {"a": 1})
    assert ok is False
    assert fake.logs == [(f"❌ 原子写入失败 ({target}): {sentinel}", "ERROR")]


def test_b2b_vector_memory_method_success_passthrough(monkeypatch, tmp_path):
    import core.vector_memory as vm

    monkeypatch.setattr(vm, "write_json_atomic", lambda *a, **k: (True, None))

    class _Fake:
        def __init__(self):
            self.logs = []

        def _log(self, msg, level="INFO"):
            self.logs.append((msg, level))

    fake = _Fake()
    assert vm.VectorMemory._atomic_write_json(fake, str(tmp_path / "ok.json"), {}) is True
    assert fake.logs == [], "safe 分支失败返回 (False, None) 不 log；成功路径更不应 log"


def test_write_json_atomic_accepts_pathlib_path(tmp_path, monkeypatch):
    """Path 兼容架构级修复：_write_fallback 首行 os.fspath 归一，Path 参数不得 TypeError 外抛。"""
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", False)
    target = tmp_path / "p.json"
    ok, err = aw.write_json_atomic(target, {"a": 1})
    assert (ok, err) == (True, None)
    with open(target, encoding="utf-8") as f:
        assert json.load(f) == {"a": 1}
