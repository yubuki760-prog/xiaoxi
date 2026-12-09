"""C1 批2b-ii：守卫块族剩余 7 站点收敛契约。

从 test_c1_atomic_write_json_dry.py 无损拆出；断言与站点特例行为保持不变。
"""
import ast
import json

import pytest

from tests.test_c1_atomic_write_json_dry import _func_calls, _func_source, _site_source


# ================= C1 批2b-ii：守卫块族剩余 7 站点收敛契约（RED 先行） =================
# silent×5（ppm/scp/sre/scm/wkm）+ 重试×1（outline_manager）+ 备份前置×1（setting_unified_repository）
# + core/atomic_write.py 的 _write_fallback Path 兼容（os.fspath）。

_B2BII_FN = {
    "project_persistence_manager.py": "_atomic_write",
    "setting_card_processor.py": "_atomic_write_json",
    "setting_relationship_engine.py": "_atomic_write_json",
    "setting_card_manager.py": "_atomic_write_json",
    "world_knowledge_manager.py": "_atomic_write_json",
    "outline_project_paths_mixin.py": "_atomic_write_json",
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
        ("outline_project_paths_mixin.py", ("⚠️ 原子写入失败，回退到直接写入", "time.sleep", "range(3)")),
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

    import core.outline_project_paths_mixin as opm

    sentinel = RuntimeError("boom")
    fake = _patch_wa(monkeypatch, opm, [(False, sentinel)] * 3)
    monkeypatch.setattr(_time, "sleep", lambda s: None)
    self_obj = _LogSelf()
    target = str(tmp_path / "o.json")
    opm.OutlineProjectPathsMixin._atomic_write_json(self_obj, target, {"a": 1})
    assert len(fake.calls) == 3, "重试内核 3 次必须保真"
    assert self_obj.logs == [(f"⚠️ 原子写入失败，回退到直接写入: {target}", "WARN")]
    with open(target, encoding="utf-8") as f:
        assert json.load(f) == {"a": 1}, "3 次失败后直接 json.dump 兜底写入"


def test_b2bii_outline_manager_success_first_try_no_log(monkeypatch, tmp_path):
    import core.outline_project_paths_mixin as opm

    fake = _patch_wa(monkeypatch, opm, [(True, None)])
    self_obj = _LogSelf()
    opm.OutlineProjectPathsMixin._atomic_write_json(self_obj, str(tmp_path / "o2.json"), {"a": 1})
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


