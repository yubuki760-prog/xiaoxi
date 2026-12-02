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


# ================= C1 批2b-ii：守卫块族剩余 7 站点收敛契约（RED 先行） =================
# silent×5（ppm/scp/sre/scm/wkm）+ 重试×1（outline_manager）+ 备份前置×1（setting_unified_repository）
# + core/atomic_write.py 的 _write_fallback Path 兼容（os.fspath）。

_B2BII_FN = {
    "project_persistence_manager.py": "_atomic_write",
    "setting_card_processor.py": "_atomic_write_json",
    "setting_relationship_engine.py": "_atomic_write_json",
    "setting_card_manager.py": "_atomic_write_json",
    "world_knowledge_manager.py": "_atomic_write_json",
    "outline_manager.py": "_atomic_write_json",
    "setting_unified_repository.py": "_atomic_write_json",
}
_B2BII_SITES = tuple(_B2BII_FN)


def _find_fn(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"未找到函数定义: {name}")


class _LogSelf:
    """最小 self 替身：承接 self._log(msg, level=...)。"""

    def __init__(self):
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((msg, level))


class _WaFake:
    """write_json_atomic 替身：按队列返回 (ok, err)，记录调用。"""

    def __init__(self, results=()):
        self.results = list(results)
        self.calls = []

    def __call__(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.results.pop(0) if self.results else (True, None)


def _patch_wa(monkeypatch, mod, results=()):
    fake = _WaFake(results)
    monkeypatch.setattr(mod, "write_json_atomic", fake, raising=False)
    return fake


@pytest.mark.parametrize("site", _B2BII_SITES)
def test_b2bii_write_func_has_no_guard(site):
    fn = _find_fn(ast.parse(_site_source(site)), _B2BII_FN[site])
    body = ast.dump(fn)
    assert "_HAS_SAFE_UTILS" not in body
    assert "_safe_atomic_write_json" not in body


@pytest.mark.parametrize("site", _B2BII_SITES)
def test_b2bii_site_source_free_of_legacy_guard_symbols(site):
    src = _site_source(site)
    assert "from core.atomic_write import" in src
    assert "_HAS_SAFE_UTILS" not in src, "守卫标志应随导入块一并移除"
    assert "_safe_atomic_write_json" not in src, "safe 写内联调用应全部收敛"


@pytest.mark.parametrize("site", _B2BII_SITES)
def test_b2bii_delegates_to_bool_api(site):
    fn = _find_fn(ast.parse(_site_source(site)), _B2BII_FN[site])
    calls = _func_calls(fn)
    assert "write_json_atomic" in calls
    assert "write_json_atomic_or_raise" not in calls


@pytest.mark.parametrize(
    "site,fragments",
    (
        ("project_persistence_manager.py", ("⚠️ [持久化] 原子写入失败", "return False")),
        ("setting_card_processor.py", ("log_suppressed_exception", "原子写入失败: ")),
        ("setting_relationship_engine.py", ("log_suppressed_exception",)),
        ("setting_card_manager.py", ("_make_serializable", "circular-ref")),
        ("world_knowledge_manager.py", ('log_suppressed_exception("world_knowledge_manager._atomic_write_json")',)),
        ("outline_manager.py", ("⚠️ 原子写入失败，回退到直接写入", "time.sleep", "range(3)")),
        ("setting_unified_repository.py", ("❌ 写入失败", "shutil.copy2", "contextlib.suppress")),
    ),
)
def test_b2bii_site_fidelity_fragments(site, fragments):
    """站点特例文案/结构保真：log 文案、重试内核、备份前置、循环引用序列化均不得漂移。"""
    fn = _find_fn(ast.parse(_site_source(site)), _B2BII_FN[site])
    src = _func_source(site, fn)
    for frag in fragments:
        assert frag in src, f"{site} 缺失保真片段: {frag}"


def test_b2bii_ppm_safe_fail_stays_true_without_log(monkeypatch, tmp_path):
    """既有契约保真：safe 失败返回 (False, None) 时 _atomic_write 仍返回 True 且不 log（调用方 8 处依赖返回值）。"""
    import core.project_persistence_manager as ppm

    fake = _patch_wa(monkeypatch, ppm, [(False, None)])
    self_obj = _LogSelf()
    path = tmp_path / "x.json"
    assert ppm.ProjectPersistenceManager._atomic_write(self_obj, path, {"a": 1}) is True
    assert len(fake.calls) == 1
    assert self_obj.logs == []


def test_b2bii_ppm_fallback_err_returns_false_and_logs(monkeypatch, tmp_path):
    import core.project_persistence_manager as ppm

    sentinel = RuntimeError("boom")
    _patch_wa(monkeypatch, ppm, [(False, sentinel)])
    self_obj = _LogSelf()
    path = tmp_path / "y.json"
    assert ppm.ProjectPersistenceManager._atomic_write(self_obj, path, {"a": 1}) is False
    assert self_obj.logs == [(f"⚠️ [持久化] 原子写入失败 {path}: {sentinel}", "WARN")]


@pytest.mark.parametrize(
    "mod_name,fn_qual,log_target",
    (
        ("core.setting_card_processor", "_atomic_write_json", "core.setting_card_processor"),
        ("core.world_knowledge_manager", "_atomic_write_json", "world_knowledge_manager._atomic_write_json"),
    ),
)
def test_b2bii_silent_sites_log_only_on_fallback_err(monkeypatch, tmp_path, mod_name, fn_qual, log_target):
    """silent 族保真：safe 失败 (False, None) 静默；兜底 err 才走 log_suppressed_exception（文案逐字保真）。"""
    import importlib

    mod = importlib.import_module(mod_name)
    path = tmp_path / "s.json"

    logs1 = []
    _patch_wa(monkeypatch, mod, [(False, None)])
    monkeypatch.setattr(mod, "log_suppressed_exception", lambda *a, **k: logs1.append(a), raising=False)
    getattr(mod, fn_qual)(path, {"a": 1})
    assert logs1 == [], "(False, None) 静默=原 live 路径"

    sentinel = RuntimeError("boom")
    logs2 = []
    _patch_wa(monkeypatch, mod, [(False, sentinel)])
    monkeypatch.setattr(mod, "log_suppressed_exception", lambda *a, **k: logs2.append(a), raising=False)
    getattr(mod, fn_qual)(path, {"a": 1})
    if log_target == "core.setting_card_processor":
        assert logs2 == [("core.setting_card_processor", f"原子写入失败: {path}")]
    else:
        assert logs2 == [("world_knowledge_manager._atomic_write_json",)]


def test_b2bii_sre_fallback_err_calls_log_with_module_name(monkeypatch, tmp_path):
    import core.setting_relationship_engine as sre

    sentinel = RuntimeError("boom")
    _patch_wa(monkeypatch, sre, [(False, sentinel)])
    logs = []
    monkeypatch.setattr(sre, "log_suppressed_exception", lambda *a, **k: logs.append(a), raising=False)
    path = tmp_path / "r.json"
    sre.SettingRelationshipEngine._atomic_write_json(_LogSelf(), path, {"a": 1})
    assert logs == [("core.setting_relationship_engine",)]


def test_b2bii_scm_serializes_circular_ref_before_delegate(monkeypatch, tmp_path):
    import core.setting_card_manager as scm

    fake = _patch_wa(monkeypatch, scm, [(True, None)])
    data = {"a": 1}
    data["self"] = data
    scm._atomic_write_json(tmp_path / "c.json", data)
    assert len(fake.calls) == 1
    assert fake.calls[0][0][1] == {"a": 1, "self": "<circular-ref-dict>"}, "_make_serializable 前置必须保真"


def test_b2bii_scm_fallback_err_reraises(monkeypatch, tmp_path):
    """scm 特例：原 fallback 无 try、异常外抛 = 保真；err 必须 re-raise 而非吞掉。"""
    import core.setting_card_manager as scm

    sentinel = RuntimeError("boom")
    _patch_wa(monkeypatch, scm, [(False, sentinel)])
    with pytest.raises(RuntimeError) as exc_info:
        scm._atomic_write_json(tmp_path / "c2.json", {"a": 1})
    assert exc_info.value is sentinel


def test_b2bii_outline_manager_retries_three_then_falls_back(monkeypatch, tmp_path):
    import time as _time

    import core.outline_manager as om

    sentinel = RuntimeError("boom")
    fake = _patch_wa(monkeypatch, om, [(False, sentinel)] * 3)
    monkeypatch.setattr(_time, "sleep", lambda s: None)
    self_obj = _LogSelf()
    target = str(tmp_path / "o.json")
    om.OutlineManager._atomic_write_json(self_obj, target, {"a": 1})
    assert len(fake.calls) == 3, "重试内核 3 次必须保真"
    assert self_obj.logs == [(f"⚠️ 原子写入失败，回退到直接写入: {target}", "WARN")]
    with open(target, encoding="utf-8") as f:
        assert json.load(f) == {"a": 1}, "3 次失败后直接 json.dump 兜底写入"


def test_b2bii_outline_manager_success_first_try_no_log(monkeypatch, tmp_path):
    import core.outline_manager as om

    fake = _patch_wa(monkeypatch, om, [(True, None)])
    self_obj = _LogSelf()
    om.OutlineManager._atomic_write_json(self_obj, str(tmp_path / "o2.json"), {"a": 1})
    assert len(fake.calls) == 1
    assert self_obj.logs == []


def test_b2bii_sur_backs_up_before_delegate(monkeypatch, tmp_path):
    import core.setting_unified_repository as sur

    target = tmp_path / "cards" / "x.json"
    target.parent.mkdir(parents=True)
    old = {"old": 1}
    target.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
    fake = _patch_wa(monkeypatch, sur, [(True, None)])
    self_obj = _LogSelf()
    self_obj._data_dir = str(tmp_path)
    ok = sur.SettingUnifiedRepository._atomic_write_json(self_obj, str(target), {"new": 2})
    assert ok is True
    assert len(fake.calls) == 1, "备份前置后必须委托共享 API"
    backup = tmp_path / "backup" / "cards" / "x.json"
    with open(backup, encoding="utf-8") as f:
        assert json.load(f) == old, "备份必须保留写前旧内容"


def test_b2bii_sur_fallback_err_logs_and_returns_false(monkeypatch, tmp_path):
    import core.setting_unified_repository as sur

    sentinel = RuntimeError("boom")
    _patch_wa(monkeypatch, sur, [(False, sentinel)])
    self_obj = _LogSelf()
    self_obj._data_dir = str(tmp_path)
    filepath = str(tmp_path / "cards" / "z.json")
    ok = sur.SettingUnifiedRepository._atomic_write_json(self_obj, filepath, {"a": 1})
    assert ok is False
    assert self_obj.logs == [(f"❌ 写入失败 {filepath}: {sentinel}", "ERROR")]


def test_write_json_atomic_accepts_pathlib_path(tmp_path, monkeypatch):
    """Path 兼容架构级修复：_write_fallback 首行 os.fspath 归一，Path 参数不得 TypeError 外抛。"""
    monkeypatch.setattr(aw, "_HAS_SAFE_UTILS", False)
    target = tmp_path / "p.json"
    ok, err = aw.write_json_atomic(target, {"a": 1})
    assert (ok, err) == (True, None)
    with open(target, encoding="utf-8") as f:
        assert json.load(f) == {"a": 1}
