"""P350：插件自动修复入口对坏参数/坏返回/注册表故障必须安全失败并回滚。"""


from core.plugin_auto_fix_engine import PluginAutoFixEngine


class _Registry:
    def __init__(self, fail=False):
        self.fail = fail
        self.backups = []
        self.statuses = []

    def add_backup(self, **kwargs):
        if self.fail:
            raise RuntimeError("registry unavailable")
        self.backups.append(kwargs)

    def set_status(self, **kwargs):
        if self.fail:
            raise RuntimeError("registry unavailable")
        self.statuses.append(kwargs)


def _engine(tmp_path, registry=None):
    engine = PluginAutoFixEngine(registry or _Registry(), log_callback=lambda *a, **k: None)
    return engine


def test_non_string_error_and_invalid_path_return_failure_not_raise(tmp_path):
    engine = _engine(tmp_path)
    result = engine.fix_plugin(None, None)
    assert result["success"] is False
    assert result["fixed"] is False
    assert result["method"] is None
    assert "无效插件路径" in result["error"]

    missing = engine.fix_plugin(str(tmp_path / "missing.py"), "SyntaxError")
    assert missing["success"] is False
    assert "不存在" in missing["error"]


def test_backup_registry_failure_aborts_before_edit(tmp_path):
    target = tmp_path / "p.py"
    target.write_text("print('x')\n", encoding="utf-8")
    engine = _engine(tmp_path, _Registry(fail=True))
    result = engine.fix_plugin(str(target), "SyntaxError")
    assert result["success"] is False
    assert "备份登记失败" in result["error"]
    assert target.read_text(encoding="utf-8") == "print('x')\n"


def test_bad_fix_return_type_is_skipped_and_original_restored(tmp_path):
    target = tmp_path / "p.py"
    original = "def broken(:\n    pass\n"
    target.write_text(original, encoding="utf-8")
    registry = _Registry()
    engine = _engine(tmp_path, registry)
    for step in engine.fix_steps:
        setattr(engine, f"_fix_{step}", lambda code, error=None: None)
    result = engine.fix_plugin(str(target), "SyntaxError: invalid syntax")
    assert result["success"] is False
    assert target.read_text(encoding="utf-8") == original
    assert registry.statuses[-1]["status"] == "pending"


def test_successful_compile_but_registry_failure_does_not_report_success(tmp_path):
    target = tmp_path / "p.py"
    target.write_text("x = 1\n", encoding="utf-8")
    registry = _Registry(fail=False)
    registry.set_status = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("status unavailable"))
    engine = _engine(tmp_path, registry)
    engine._should_apply_step = lambda error_type, step: step == "fix_syntax_errors"
    engine._fix_fix_syntax_errors = lambda code, error: code
    result = engine.fix_plugin(str(target), "SyntaxError")
    assert result["success"] is False
    assert result["fixed"] is False
    assert "注册表状态更新失败" in result["error"]
    assert target.exists()


def test_dependency_fix_non_string_error_is_safe(tmp_path):
    engine = _engine(tmp_path)
    code = "import os\n"
    assert engine._fix_install_missing_dependencies(code, None) == code
    assert engine._detect_error_type(None) == "other"
    assert engine._extract_plugin_name(None) == "auto_plugin"
