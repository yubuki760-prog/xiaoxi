# -*- coding: utf-8 -*-
"""套件D 插件自动修复架构（总闸 GateCheck「插件自动修复架构」锚定文件）。

🌟 重要性：本文件名与总闸 tools/run_regression_gate.py GateCheck 一致
（test_plugin_autofix_architecture.py），命名漂移已按总闸侧消解，R1/R2 双向钉死。
全部断言基于 probe_d_out.json 实况（先探针后断言），两处实况差异已 ⚠️ 标注。

合同要点（台账套件D）：
1. Plugin 基类：get_capabilities→[]、execute→NotImplementedError、_validate_capability
2. PluginManager(enable_auto_plugins=False)；execute_action 未知→success False
3. PluginAutoFixEngine(registry).fix_plugin 9 步不抛，返回统一结构体
4. _fix_add_missing_plugin_class：旧函数模块→可加载/可声明/可分发插件适配器
5. _fix_install_missing_dependencies：注释提示；XIAOXI_AUTO_PIP 显式开启才 pip
6. PluginRegistry(registry_path) tmp 注入
7. 引擎无生产调用点 → 测试直接构造
"""
import copy
import json
import os
from pathlib import Path

import pytest

from core import config as config_mod
from core.plugin_auto_fix_engine import PluginAutoFixEngine
from core.plugin_manager import Plugin, PluginManager
from core.plugin_registry import PluginRegistry


# ======================================================================
# 锚点常量（来自 probe_d_out.json 实况）
# ======================================================================
PLUGIN_EXECUTE_ERR = "插件必须实现 execute 方法"
MANIFEST_KEYS = ["author", "description", "min_core_version", "name",
                 "plugin_api_version", "version"]
BASE_MANIFEST = {
    "name": "未命名插件",
    "description": "无描述",
    "version": "1.0.0",
    "author": "未知",
    "plugin_api_version": "2.0",
    "min_core_version": "2026.06",
}
MANAGER_VERSION = "2026.06-semantic-plugin-api-v2"
FIX_STEPS = [
    "add_missing_imports",
    "fix_indentation",
    "fix_syntax_errors",
    "add_missing_colon",
    "close_brackets",
    "add_dummy_definitions",
    "add_missing_plugin_class",
    "add_missing_execute_method",
    "install_missing_dependencies",
]
DEP_COMMENT = "# 缺失依赖，请手动执行: pip install qqq"
ROLLBACK_MSG = "自动修复失败，已回滚"

DEMO_OK = (
    "from core.plugin_manager import Plugin\n"
    "class DemoOk(Plugin):\n"
    "    name = 'demo_ok'\n"
    "    def get_capabilities(self):\n"
    "        return [{'action': 'demo.hello', 'description': 'hi'}]\n"
    "    def execute(self, action, params):\n"
    "        return {'success': True, 'action': action, 'params': params}\n"
)
DEMO_BAD = (
    "from core.plugin_manager import Plugin\n"
    "class DemoBad(Plugin):\n"
    "    name = 'demo_bad'\n"
    "    def get_capabilities(self):\n"
    "        return [{'description': 'no action here'}]\n"
    "    def execute(self, action, params):\n"
    "        return {'success': True}\n"
)


# ======================================================================
# 1. Plugin 基类
# ======================================================================
class TestPluginBase:
    def test_default_capabilities_empty(self):
        assert Plugin().get_capabilities() == []

    def test_execute_raises_not_implemented(self):
        with pytest.raises(NotImplementedError, match=PLUGIN_EXECUTE_ERR):
            Plugin().execute("any.action", {})

    def test_default_metadata(self):
        p = Plugin()
        assert p.name == "未命名插件"
        assert p.version == "1.0.0"
        assert p.plugin_api_version == "2.0"
        assert p.min_core_version == "2026.06"

    def test_manifest_contract(self):
        m = Plugin().get_manifest()
        assert sorted(m.keys()) == MANIFEST_KEYS
        assert m == BASE_MANIFEST


# ======================================================================
# 2. _validate_capability（未绑定调用，免构造重对象）
# ======================================================================
class TestValidateCapability:
    @staticmethod
    def _mgr():
        m = object.__new__(PluginManager)
        m.log_callback = None
        return m

    def test_nondict_rejected(self):
        assert PluginManager._validate_capability(self._mgr(), ["list"], "PN") is False

    def test_missing_action_rejected(self):
        cap = {"description": "d"}
        assert PluginManager._validate_capability(self._mgr(), cap, "PN") is False
        # 拒绝路径不注入任何默认字段
        assert cap == {"description": "d"}

    @pytest.mark.parametrize("bad", [{"action": ""}, {"action": 123}])
    def test_empty_or_nonstring_action_rejected(self, bad):
        cap = dict(bad)
        assert PluginManager._validate_capability(self._mgr(), cap, "PN") is False
        assert set(cap.keys()) == {"action"}

    def test_valid_cap_gets_defaults_injected(self):
        cap = {"action": "a.b"}
        assert PluginManager._validate_capability(self._mgr(), cap, "PN") is True
        assert cap["description"] == "无描述"
        assert cap["params_schema"] == {}
        assert cap["semantic_context"] == {
            "supports_setting_ledger": False,
            "supports_task_plan": False,
            "risk_level": "normal",
        }


# ======================================================================
# 3. PluginManager(enable_auto_plugins=False)
# ======================================================================
class TestPluginManager:
    @pytest.fixture()
    def mgr(self, tmp_path, monkeypatch):
        plug_dir = tmp_path / "plugins"
        plug_dir.mkdir()
        (plug_dir / "demo_ok.py").write_text(DEMO_OK, encoding="utf-8")
        (plug_dir / "demo_bad.py").write_text(DEMO_BAD, encoding="utf-8")
        # 源码在 __init__ 内 from .config import PLUGINS_DIR → patch 模块属性
        monkeypatch.setattr(config_mod, "PLUGINS_DIR", plug_dir, raising=False)
        logs = []
        manager = PluginManager(log_callback=lambda msg: logs.append(str(msg)),
                                enable_auto_plugins=False)
        return manager, logs

    def test_auto_plugins_disabled_and_dir_injected(self, mgr):
        manager, _ = mgr
        assert manager._auto_plugins_enabled is False
        # enable_auto_plugins=False → 不初始化自动插件系统（四件套保持 None）
        assert manager._auto_registry_file is None
        assert manager._auto_errors_file is None
        assert manager._auto_backups_dir is None
        assert manager.manager_version == MANAGER_VERSION
        assert manager.failed_plugins == []
        assert "auto" in manager.auto_plugins_dir

    def test_action_registry_and_capabilities(self, mgr):
        manager, logs = mgr
        # 无 action 的 capability 不进路由表
        assert manager.action_registry == {"demo.hello": "demo_ok"}
        caps = manager.get_all_capabilities()
        # ⚠️ 实况与理想差异：get_all_capabilities 中无效 cap 仅被跳过注入，
        # 但仍随 extend 进入返回列表（源码先 continue 后 extend 原始列表）。
        assert len(caps) == 2
        bad = [c for c in caps if "action" not in c]
        assert bad == [{"description": "no action here"}]
        good = [c for c in caps if "action" in c][0]
        assert good["action"] == "demo.hello"
        assert good["plugin"] == "demo_ok"
        assert good["version"] == "1.0.0"
        assert good["manifest"]["key"] == "demo_ok"
        assert good["manifest"]["manager_version"] == MANAGER_VERSION
        # 校验日志可见（无效 cap 被告警）
        assert any("缺少 action" in msg for msg in logs)

    def test_execute_action_unknown_returns_failure(self, mgr):
        manager, logs = mgr
        result = manager.execute_action("no_such_action_xxx", {"a": 1})
        assert result == {"success": False, "message": "未知动作：no_such_action_xxx"}
        # 未知动作会触发一次重扫（实况日志）
        assert any("重新扫描插件目录" in msg for msg in logs)

    def test_execute_action_known_injects_plugin_context(self, mgr):
        manager, _ = mgr
        result = manager.execute_action("demo.hello", {"k": "v"})
        assert result["success"] is True
        assert result["action"] == "demo.hello"
        assert result["params"]["k"] == "v"
        ctx = result["params"]["_plugin_context"]
        assert ctx == {
            "manager_version": MANAGER_VERSION,
            "supports_setting_ledger": False,
            "supports_task_plan": False,
        }

    def test_plugin_instances_cached(self, mgr):
        manager, _ = mgr
        first = manager._load_plugin("demo_ok")
        second = manager._load_plugin("demo_ok")
        assert first is second
        assert "demo_ok" in manager.plugin_instances
        assert manager.plugin_instances == manager.plugins  # 兼容旧代码别名


# ======================================================================
# 4. PluginRegistry（registry_path tmp 注入）
# ======================================================================
class TestPluginRegistry:
    @pytest.fixture()
    def reg(self, tmp_path):
        self.path = tmp_path / "registry.json"
        return PluginRegistry(str(self.path))

    def test_init_creates_file_and_empty_structure(self, reg):
        assert self.path.is_file()
        # ⚠️ 实况：无 active=False 记录时默认 list() 即空
        assert reg.list() == []
        assert reg.list(active_only=False) == []
        assert json.loads(self.path.read_text(encoding="utf-8")) == {"plugins": []}

    def test_get_missing_returns_none(self, reg):
        assert reg.get("nope") is None

    def test_set_status_creates_minimal_entry(self, reg):
        reg.set_status(name="px", status="loaded", error=None)
        got = copy.deepcopy(reg.get("px"))
        assert got["name"] == "px"
        assert got["load_status"] == "loaded"
        assert got["active"] is True
        assert got["backup_history"] == []
        assert got["version"] == "0.0.0"
        # 落盘核对（set_status 每次写盘）
        disk = json.loads(self.path.read_text(encoding="utf-8"))
        assert disk["plugins"][0]["load_status"] == "loaded"

    def test_set_status_updates_existing(self, reg):
        reg.set_status(name="px", status="loaded", error=None)
        reg.set_status(name="px", status="pending", error="some err")
        got = copy.deepcopy(reg.get("px"))
        assert got["load_status"] == "pending"
        assert got["error"] == "some err"
        # ⚠️ 实况：error=None 时不清空旧值（源码仅 error is not None 才写）
        reg.set_status(name="px", status="failed", error=None)
        assert reg.get("px")["error"] == "some err"

    def test_add_backup_appends_history(self, reg, tmp_path):
        reg.set_status(name="px", status="loaded", error=None)
        reg.add_backup(name="px", backup_path=str(tmp_path / "b.bak"))
        got = copy.deepcopy(reg.get("px"))
        assert len(got["backup_history"]) == 1
        entry = got["backup_history"][0]
        assert entry["path"].endswith("b.bak")
        # ISO 时间戳可解析
        from datetime import datetime
        datetime.fromisoformat(entry["timestamp"])

    def test_update_creates_entry_without_status_fields(self, reg):
        reg.update(name="newone", fields={"version": "9.9.9"})
        got = copy.deepcopy(reg.get("newone"))
        assert got == {"name": "newone", "version": "9.9.9"}
        # ⚠️ 实况：update 新建的条目没有 active 键 → list(active_only) 视为 active
        assert [p["name"] for p in reg.list(active_only=False)] == ["newone"]
        assert [p["name"] for p in reg.list()] == ["newone"]

    def test_list_sorted_by_name(self, reg):
        reg.set_status(name="zeta", status="loaded")
        reg.set_status(name="alpha", status="loaded")
        assert [p["name"] for p in reg.list(active_only=False)] == ["alpha", "zeta"]

    def test_get_returns_live_reference(self, reg):
        # ⚠️ 实况如实断言：get 返回内部 dict 引用（非拷贝），改动直接影响内部状态
        reg.set_status(name="live", status="loaded")
        got = reg.get("live")
        got["load_status"] = "tampered"
        assert reg._data["plugins"][0]["load_status"] == "tampered"


# ======================================================================
# 5. PluginAutoFixEngine.fix_plugin（9 步不抛，三场景）
# ======================================================================
class TestFixPlugin:
    @pytest.fixture()
    def eng(self, tmp_path):
        self.dir = tmp_path
        registry = PluginRegistry(str(tmp_path / "reg.json"))
        logs = []
        engine = PluginAutoFixEngine(registry, log_callback=lambda m: logs.append(str(m)))
        return engine, registry, logs

    def test_nine_steps_all_callable(self, eng):
        engine, _, _ = eng
        assert engine.fix_steps == FIX_STEPS
        assert len(engine.fix_steps) == 9
        for step in engine.fix_steps:
            assert callable(getattr(engine, f"_fix_{step}", None)), step

    def test_scene_syntax_error_fixed(self, eng):
        engine, registry, logs = eng
        target = self.dir / "plug_a.py"
        target.write_text(
            "from core.plugin_manager import Plugin\n"
            "class PlugA(Plugin):\n"
            "    def execute(self, action, params)\n"
            "        return {'success': True}\n",
            encoding="utf-8",
        )
        result = engine.fix_plugin(str(target), "SyntaxError: invalid syntax")
        assert result == {"success": True, "fixed": True,
                          "method": "fix_syntax_errors", "error": None}
        code = target.read_text(encoding="utf-8")
        compile(code, str(target), "exec")  # 修复后必须可编译
        assert "def execute(self, action, params):" in code
        # registry 状态 = loaded、error 清空；备份已登记
        got = copy.deepcopy(registry.get("plug_a"))
        assert got["load_status"] == "loaded"
        assert got["error"] is None
        assert len(got["backup_history"]) == 1
        assert got["backup_history"][0]["path"].endswith(".bak")
        # 备份文件真实存在
        assert Path(got["backup_history"][0]["path"]).is_file()
        assert any("修复步骤 `fix_syntax_errors` 成功" in m for m in logs)

    def test_scene_unfixable_rolls_back(self, eng):
        engine, registry, logs = eng
        target = self.dir / "plug_b.py"
        original = "def f(:\n  ???\n"
        target.write_text(original, encoding="utf-8")
        result = engine.fix_plugin(str(target), "SyntaxError: invalid syntax @@@")
        assert result["success"] is False
        assert result["fixed"] is False
        assert result["method"] is None
        assert result["error"]  # 非空错误信息
        # 回滚：文件内容与修复前完全一致
        assert target.read_text(encoding="utf-8") == original
        got = copy.deepcopy(registry.get("plug_b"))
        assert got["load_status"] == "pending"
        assert got["error"] == ROLLBACK_MSG
        assert any("已回滚" in m for m in logs)

    def test_scene_missing_dependency_adds_comment(self, eng, monkeypatch):
        monkeypatch.delenv("XIAOXI_AUTO_PIP", raising=False)
        engine, _, _ = eng
        target = self.dir / "plug_c.py"
        target.write_text("import os\ndef go():\n    return 1\n", encoding="utf-8")
        result = engine.fix_plugin(
            str(target), "ModuleNotFoundError: No module named 'zzz_missing_mod'")
        assert result == {"success": True, "fixed": True,
                          "method": "install_missing_dependencies", "error": None}
        lines = target.read_text(encoding="utf-8").splitlines()
        assert lines[1] == "# 缺失依赖，请手动执行: pip install zzz_missing_mod"
        # env 未开启 → 绝不出现自动安装标记
        assert not any("已自动安装依赖" in ln for ln in lines)
        compile("\n".join(lines), str(target), "exec")

    def test_backup_created_before_any_fix(self, eng):
        engine, registry, _ = eng
        target = self.dir / "plug_d.py"
        target.write_text("x = 1\n", encoding="utf-8")
        backup_dir = self.dir / "backups"
        assert not backup_dir.exists()
        engine.fix_plugin(str(target), "NameError: name 'x' is not defined")
        assert backup_dir.is_dir()
        assert len(list(backup_dir.glob("plug_d.py.*.bak"))) == 1


# ======================================================================
# 6. _fix_add_missing_plugin_class（函数模块→插件适配器）
# ======================================================================
class TestAddMissingPluginClass:
    FUNC_MODULE = (
        "def upload_file(params):\n"
        "    return {'success': True, 'n': params.get('n', 0)}\n"
        "\n"
        "def _private_helper():\n"
        "    return 1\n"
    )

    @pytest.fixture()
    def eng(self, tmp_path):
        registry = PluginRegistry(str(tmp_path / "reg.json"))
        return PluginAutoFixEngine(registry, log_callback=lambda m: None)

    @staticmethod
    def _load(code: str):
        ns = {}
        exec(compile(code, "gen", "exec"), ns)
        cls = [v for v in ns.values()
               if isinstance(v, type) and v.__name__.endswith("Plugin")
               and v.__name__ != "Plugin"]
        assert len(cls) == 1
        return cls[0]

    def test_generates_loadable_adapter(self, eng):
        out = eng._fix_add_missing_plugin_class(self.FUNC_MODULE, "plug_x.py")
        cls = self._load(out)
        assert cls.__name__ == "PlugXPlugin"  # plug_x → PlugX + Plugin
        inst = cls()
        assert isinstance(inst, Plugin)  # 可加载：继承自基类
        caps = inst.get_capabilities()
        assert len(caps) == 1
        cap = caps[0]
        assert cap["action"] == "plug_x.upload_file"
        assert cap["description"] == "自动适配函数 upload_file"
        assert cap["handler"] == "upload_file"
        assert cap["semantic_context"] == {
            "supports_setting_ledger": True,
            "supports_task_plan": True,
            "risk_level": "normal",
        }

    def test_private_function_not_registered(self, eng):
        out = eng._fix_add_missing_plugin_class(self.FUNC_MODULE, "plug_x.py")
        cls = self._load(out)
        actions = [c["action"] for c in cls().get_capabilities()]
        assert all("private" not in a for a in actions)

    def test_execute_dispatches_to_function(self, eng):
        out = eng._fix_add_missing_plugin_class(self.FUNC_MODULE, "plug_x.py")
        cls = self._load(out)
        result = cls().execute("plug_x.upload_file", {"n": 7})
        assert result == {"success": True, "n": 7}

    def test_execute_unknown_action_lists_available(self, eng):
        out = eng._fix_add_missing_plugin_class(self.FUNC_MODULE, "plug_x.py")
        cls = self._load(out)
        result = cls().execute("no.action", {})
        assert result["success"] is False
        assert result["message"] == "未知动作：no.action"
        assert result["available_actions"] == ["plug_x.upload_file"]

    def test_existing_plugin_subclass_untouched(self, eng):
        code = "from core.plugin_manager import Plugin\nclass K(Plugin):\n    pass\n"
        assert eng._fix_add_missing_plugin_class(code, "x.py") == code

    def test_unparseable_code_returned_as_is(self, eng):
        broken = "def f(:\n"
        assert eng._fix_add_missing_plugin_class(broken, "x.py") == broken


# ======================================================================
# 7. _fix_install_missing_dependencies
# ======================================================================
class TestInstallMissingDependencies:
    @pytest.fixture()
    def eng(self, tmp_path):
        registry = PluginRegistry(str(tmp_path / "reg.json"))
        return PluginAutoFixEngine(registry, log_callback=lambda m: None)

    def test_comment_inserted_after_imports(self, eng):
        code = "import os\ndef go():\n    return 1\n"
        out = eng._fix_install_missing_dependencies(
            code, "ModuleNotFoundError: No module named 'qqq'")
        lines = out.splitlines()
        assert lines[0] == "import os"
        assert lines[1] == DEP_COMMENT
        assert lines[2] == "def go():"
        compile(out, "gen", "exec")

    def test_no_module_match_returns_unchanged(self, eng):
        code = "import os\ndef go():\n    return 1\n"
        assert eng._fix_install_missing_dependencies(code, "ValueError: boom") == code

    def test_multiple_modules_all_commented(self, eng):
        code = "def go():\n    return 1\n"  # 无 import → 插到文件头
        out = eng._fix_install_missing_dependencies(
            code, "ModuleNotFoundError: No module named 'aaa'\n"
                  "ModuleNotFoundError: No module named 'bbb'")
        lines = out.splitlines()
        assert lines[0] == "# 缺失依赖，请手动执行: pip install aaa"
        assert lines[1] == "# 缺失依赖，请手动执行: pip install bbb"
        assert lines[2] == "def go():"

    def test_auto_pip_requires_env_flag(self, eng, monkeypatch):
        # env 关闭（默认）→ 不注入自动安装标记；逻辑闸门为显式 == "1"
        monkeypatch.delenv("XIAOXI_AUTO_PIP", raising=False)
        code = "import os\n"
        out = eng._fix_install_missing_dependencies(
            code, "ModuleNotFoundError: No module named 'zzz'")
        assert "已自动安装依赖" not in out
        assert os.getenv("XIAOXI_AUTO_PIP", "0") == "0"
