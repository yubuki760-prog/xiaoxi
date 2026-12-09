"""E9：write_config_values 布尔→数值/枚举写入扩展（TDD）。

设计约束（设计方案 L139）：「数值会被误判，写坏 config.py 风险不可接受」。
原实现两处病灶：
1. normalize 一律 bool() 化 + "True"/"False" 硬编码 —— 数值 45 会把 `X = 45` 写成 `X = True`；
2. 只处理注册表键（"开关：" 扫描产物），数值/枚举键根本无法写入。

新契约（零调用方，契约自由度内严格化）：
- 注册键（布尔开关）：仅接受 bool；传数值/字符串显式抛 ValueError（拒绝静默写坏）；
- 非注册键（数值/枚举/字符串普通配置）：bool→True/False，int/float→字面量，str→repr 带引号
  （防 `X = abc` 裸标识符写坏）；None/容器显式抛 ValueError；
- 原子性：先全部序列化校验通过，再改文本（绝不写一半坏文件）；
- 行尾注释保留、键不存在报告 missing、只改传入的键；
- 正则键名锚定契约不变（^key\\s*= 不得改成裸 find）。
"""
import pytest

from core.runtime_control_switches import RuntimeControlSwitchRegistry


SAMPLE = '''"""样本 config。"""
ENABLE_OUTLINE_GENERATION = True  # 开关：是否启用详细大纲
MAX_RETRY_TIMES = 3  # 单章最大重试次数
COOLDOWN_SECONDS = 2.5  # 冷却秒数
LLM_PROVIDER = "ollama"  # 引擎选择
NOT_TOUCHED = 1  # 未传入的键
'''


@pytest.fixture
def registry(tmp_path):
    core_dir = tmp_path / "core"
    core_dir.mkdir()
    (core_dir / "config.py").write_text(SAMPLE, encoding="utf-8")
    return RuntimeControlSwitchRegistry(tmp_path)


def _text(registry) -> str:
    return registry.config_path.read_text(encoding="utf-8")


# ---------- 1. 既有布尔契约不破 ----------

def test_registered_bool_true_writes_literal(registry):
    result = registry.write_config_values({"ENABLE_OUTLINE_GENERATION": True})
    assert result["success"] is True
    assert "ENABLE_OUTLINE_GENERATION = True  # 开关：是否启用详细大纲" in _text(registry)


def test_registered_bool_false_writes_literal(registry):
    registry.write_config_values({"ENABLE_OUTLINE_GENERATION": False})
    assert "ENABLE_OUTLINE_GENERATION = False  # 开关" in _text(registry)


# ---------- 2. 设计约束 L139：数值绝不写坏注册开关 ----------

def test_registered_key_numeric_value_raises(registry):
    """注册开关传数值 45 必须显式失败——绝不 bool() 化写成 True。"""
    with pytest.raises(ValueError):
        registry.write_config_values({"ENABLE_OUTLINE_GENERATION": 45})
    assert "ENABLE_OUTLINE_GENERATION = True  # 开关" in _text(registry)  # 文本零改动


def test_registered_key_string_value_raises(registry):
    with pytest.raises(ValueError):
        registry.write_config_values({"ENABLE_OUTLINE_GENERATION": "True"})


# ---------- 3. 数值/枚举写入（E9 主体） ----------

def test_numeric_key_int_writes(registry):
    result = registry.write_config_values({"MAX_RETRY_TIMES": 45})
    assert result["success"] is True
    assert "MAX_RETRY_TIMES = 45  # 单章最大重试次数" in _text(registry)


def test_numeric_key_float_writes(registry):
    registry.write_config_values({"COOLDOWN_SECONDS": 1.5})
    assert "COOLDOWN_SECONDS = 1.5  # 冷却秒数" in _text(registry)


def test_enum_key_string_writes_quoted(registry):
    """字符串值必须带引号序列化（repr）——防裸标识符写坏 config.py。"""
    registry.write_config_values({"LLM_PROVIDER": "openai_compat"})
    assert "LLM_PROVIDER = 'openai_compat'  # 引擎选择" in _text(registry)


def test_enum_key_string_escapes_quotes():
    """值内含引号必须转义，不产生语法破坏。"""
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "core").mkdir()
        (root / "core" / "config.py").write_text('X_KEY = "a"  # t\n', encoding="utf-8")
        r = RuntimeControlSwitchRegistry(root)
        r.write_config_values({"X_KEY": 'he said "hi"'})
        assert "X_KEY = 'he said \"hi\"'  # t" in r.config_path.read_text(encoding="utf-8")


# ---------- 4. 显式失败（禁止静默写坏） ----------

def test_none_value_raises(registry):
    with pytest.raises(ValueError):
        registry.write_config_values({"MAX_RETRY_TIMES": None})


def test_container_value_raises(registry):
    with pytest.raises(ValueError):
        registry.write_config_values({"MAX_RETRY_TIMES": [1, 2]})


def test_atomicity_no_partial_write_on_error(registry):
    """序列化校验失败时文本零改动（先校验后写入）。"""
    before = _text(registry)
    with pytest.raises(ValueError):
        registry.write_config_values({"MAX_RETRY_TIMES": 45, "COOLDOWN_SECONDS": None})
    assert _text(registry) == before


def test_non_finite_float_raises(registry):
    """nan/inf 写进 config.py 会变成裸名 NameError，必须拒绝而非写坏文件。"""
    import math

    before = _text(registry)
    for bad in (math.nan, math.inf, -math.inf):
        with pytest.raises(ValueError):
            registry.write_config_values({"COOLDOWN_SECONDS": bad})
    assert _text(registry) == before


# ---------- 5. 行为边界 ----------

def test_missing_key_reported_not_written(registry):
    result = registry.write_config_values({"NO_SUCH_KEY": 1})
    assert result["success"] is True
    assert result["missing"] == ["NO_SUCH_KEY"]
    assert "NO_SUCH_KEY" not in _text(registry)


def test_untouched_lines_preserved(registry):
    registry.write_config_values({"MAX_RETRY_TIMES": 9})
    assert "NOT_TOUCHED = 1  # 未传入的键" in _text(registry)
    assert "LLM_PROVIDER = \"ollama\"  # 引擎选择" in _text(registry)


def test_no_false_substring_collision(registry):
    """键名锚定：改 MAX_RETRY_TIMES 不得碰到 MAX_RETRY_TIMES2（正则行首契约）。"""
    from pathlib import Path
    text = _text(registry) + "MAX_RETRY_TIMES2 = 7  # 另一键\n"
    registry.config_path.write_text(text, encoding="utf-8")
    registry.write_config_values({"MAX_RETRY_TIMES": 8})
    assert "MAX_RETRY_TIMES2 = 7  # 另一键" in _text(registry)
