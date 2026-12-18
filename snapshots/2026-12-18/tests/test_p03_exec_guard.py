"""P0-3 安全债务回归测试：eval 字面量解析 + exec 沙箱 AST 守卫 + gui 无 shell 注入面。

RED 先行：forbid_unsafe_code 与 gui AST 扫描在修复前必须失败（红灯）。
"""
import ast
import os
from pathlib import Path

import pytest

CORE_DIR = Path(__file__).resolve().parent.parent / "core"


# ---------- ① config_governance_engine：eval → ast.literal_eval ----------

def test_parse_default_literals():
    from core.config_governance_engine import _parse_default

    assert _parse_default("42") == 42
    assert _parse_default("'hello'") == "hello"
    assert _parse_default("True") is True
    assert _parse_default("None") is None
    assert _parse_default("[1, 2]") == [1, 2]
    assert _parse_default("{'a': 1}") == {"a": 1}


def test_parse_default_never_executes_payload():
    from core.config_governance_engine import _parse_default

    payload = "__import__('os').getcwd()"
    assert _parse_default(payload) == payload  # 危险表达式不得执行，保持源文本回退

    payload2 = "open('_p03_pwn.txt', 'w').write('pwn')"
    assert _parse_default(payload2) == payload2
    assert not Path("_p03_pwn.txt").exists()


# ---------- ② safe_utils.forbid_unsafe_code：exec 前置 AST 拒绝清单 ----------

def test_guard_allows_normal_code():
    from core.safe_utils import forbid_unsafe_code

    # 契约：只封沙箱逃逸面，不伤正常生成代码——安全代码必须放行（返回 None，不抛异常）。
    # 真实断言（非空壳）：放行时返回值确定为 None，区别于命中逃逸面时抛 ValueError。
    ret = forbid_unsafe_code("x = sum([1, 2, 3])\nprint(x)\nresult = [i * 2 for i in range(x)]")
    assert ret is None


@pytest.mark.parametrize("code", [
    "import os",
    "from os import system",
    "__import__('os')",
    "x = ().__class__",
    "y = ().__class__.__bases__[0].__subclasses__()",
    "def f(): pass\nf.__globals__",
    "obj.__getattribute__('x')",
    "z = __builtins__",
    "exec('print(1)')",
])
def test_guard_rejects_dangerous_code(code):
    from core.safe_utils import forbid_unsafe_code

    with pytest.raises(ValueError, match="安全守卫拒绝"):
        forbid_unsafe_code(code)


# ---------- ③ gui.py：os.system 注入面清零 ----------

def test_gui_has_no_os_system_call():
    tree = ast.parse((CORE_DIR / "gui.py").read_text(encoding="utf-8"))
    offenders = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "os"
        and node.func.attr == "system"
    ]
    assert offenders == []


# ---------- ④ 两个执行器必须接入守卫 ----------

@pytest.mark.parametrize("fname", ["action_executor.py", "code_executor.py"])
def test_executors_wired_to_guard(fname):
    src = (CORE_DIR / fname).read_text(encoding="utf-8")
    assert "forbid_unsafe_code(" in src, f"{fname} 未接入 forbid_unsafe_code 守卫"


def test_safe_open_rejects_sibling_with_shared_path_prefix(tmp_path):
    from core.code_executor import build_safe_open

    workspace = tmp_path / "workspace"
    sibling = tmp_path / "workspace_secret"
    workspace.mkdir()
    sibling.mkdir()
    allowed = workspace / "result.txt"
    forbidden = sibling / "secret.txt"
    safe_open = build_safe_open([workspace])

    with pytest.raises(PermissionError, match="sandbox_path_denied") as denied:
        safe_open(forbidden, "w")
    assert str(forbidden) in str(denied.value)
    with safe_open(allowed, "w", encoding="utf-8") as handle:
        handle.write("ok")
    assert allowed.read_text(encoding="utf-8") == "ok"


def test_exec_env_does_not_expose_raw_pathlib_or_unchecked_os_io(tmp_path):
    from core.code_execution_sandbox import build_exec_env

    workspace = tmp_path / "workspace"
    sibling = tmp_path / "workspace_secret"
    workspace.mkdir()
    sibling.mkdir()
    env = build_exec_env([workspace])

    assert env["pathlib"] is None
    with pytest.raises(PermissionError, match="sandbox_path_denied"):
        env["os"].listdir(str(sibling))
    with pytest.raises(PermissionError, match="sandbox_path_denied"):
        env["os"].makedirs(str(sibling / "new"))


def test_evolution_sandbox_rejects_paths_outside_temporary_copy(tmp_path):
    from core.evolution_sandbox import EvolutionSandbox

    project = tmp_path / "project"
    core = project / "core"
    core.mkdir(parents=True)
    (core / "safe.py").write_text("VALUE = 1\n", encoding="utf-8")
    outside = tmp_path / "outside.py"
    outside.write_text("ORIGINAL = True\n", encoding="utf-8")
    original_bytes = outside.read_bytes()
    sandbox = EvolutionSandbox(project)
    sandbox.create()
    try:
        result = sandbox.validate_patch({
            "file": "../outside.py",
            "operation": "replace",
            "old": "ORIGINAL = True",
            "new": "ORIGINAL = False",
        })
        assert result.approved is False
        assert "越出沙箱" in result.reason or "不存在" in result.reason
        assert outside.read_bytes() == original_bytes

        absolute_path = str(outside) if os.name == "nt" else "/tmp/evolution_outside.py"
        absolute = sandbox.validate_patch({
            "file": absolute_path,
            "operation": "replace",
            "old": "ORIGINAL = True",
            "new": "ORIGINAL = False",
        })
        assert absolute.approved is False
        assert outside.read_bytes() == original_bytes

        inside = sandbox.validate_patch({
            "file": "core/safe.py",
            "operation": "replace",
            "old": "VALUE = 1",
            "new": "VALUE = 2",
        })
        assert inside.approved is True, inside.reason
    finally:
        sandbox.destroy()

