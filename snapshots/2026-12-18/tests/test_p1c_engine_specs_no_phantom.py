"""P1c 主批（D3）守卫：20 幻影 EngineSpec / fallback 初始化块清退 + keep-None 契约。

范围（子批 1·注册层 + 子批 2·消费死分支）：
① create_default_engine_specs() 的每条 spec.module 可 import、factory 可 getattr（运行时）；
② engine_initializer.py 源码零幻影模块名（引号无关裸串匹配）；
③ ai_self_upgrade_engine.py 的 _fmi_init_* / _fallback_manual_initialization 函数体零幻影模块名；
④ __init__ 保留 20 个幻影宿主属性的 keep-None 赋值（「宿主属性必须被赋值」契约，
   否则删除 specs 后消费死分支读属性 → AttributeError）；
⑤ 20 个幻影宿主属性在宿主源码中仅余 keep-None 一处引用（消费死分支清退后）。

⑥ data 副本（自引擎源码快照，catalog 以 shutil.copy2 从 core 生成）与 core 主本幻影清退基线一致。

幻影模块名与属性名为本守卫自带副本（先例：test_dynamic_core_protection_category_rules.PHANTOM_FILES）。
"""
import ast
import importlib
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
INIT_PATH = ROOT / "core" / "engine_initializer.py"
HOST_PATH = ROOT / "core" / "ai_self_upgrade_engine.py"

_REASON = "D3 守卫：主动触发引擎初始化/导入路径，验证幻影清退后的确定性行为（规则6豁免）"

PHANTOM_MODULES = {
    "self_repair_engine",
    "causal_analysis_engine",
    "predictive_evolution_engine",
    "version_compatibility",
    "cross_platform_evolution_executor",
    "cross_platform_effect_validator",
    "self_description_system",
    "cross_language_evolution_strategies",
    "cross_platform_dependency_manager",
    "deep_code_repair_engine",
    "evolution_aggression_metrics",
    "enhanced_dependency_tracker",
    "evolution_history_analyzer",
    "capability_fusion_engine",
    "global_operation_risk_manager",
    "universal_self_healing_manager",
    "evolution_capability_propagator",
    "ab_testing_framework",
    "decision_backtrace_analyzer",
    "evolution_pipeline_manager",
    "evolution_permission_manager",
}

PHANTOM_ATTRS = {
    "_self_repair",
    "_causal_engine",
    "_predictive_engine",
    "_compat_manager",
    "_cross_platform_executor",
    "_cross_platform_validator",
    "_self_description",
    "_cross_language_strategies",
    "_dependency_manager",
    "_deep_repair",
    "_aggression_metrics",
    "_enhanced_tracker",
    "_history_analyzer",
    "_fusion_engine",
    "_global_risk_manager",
    "_universal_healing",
    "_capability_propagator",
    "_backtrace_analyzer",
    "_pipeline_manager",
    "_permission_manager",
}

_FMI_FUNCS = (
    "_fmi_init_core_v78_v79",
    "_fmi_init_v710",
    "_fmi_init_v711",
    "_fmi_init_v712",
    "_fmi_init_v713",
    "_fmi_init_v714_plus",
    "_fallback_manual_initialization",
)


def _func_source(path: pathlib.Path, *names: str) -> str:
    """ast 提取指定函数段源码（同名拼接，防死区双胞胎；先例：test_ai_self_upgrade_phantom_getters）。"""
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    chunks = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            seg = ast.get_source_segment(src, node) or ""
            chunks.append(seg)
    return "\n".join(chunks)


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_engine_specs_modules_and_factories_are_real() -> None:
    """① 注册表每条 spec 的模块可 import、工厂可 getattr——幻影条目必须已清退。"""
    from core.engine_initializer import create_default_engine_specs

    failures = []
    for spec in create_default_engine_specs():
        if spec.module.rsplit(".", 1)[-1] in PHANTOM_MODULES:
            failures.append(f"幻影条目仍在注册表: {spec.key} -> {spec.module}")
            continue
        try:
            mod = importlib.import_module(spec.module)
        except Exception as exc:
            failures.append(f"{spec.key}: import {spec.module} 失败 {exc}")
            continue
        if not hasattr(mod, spec.factory):
            failures.append(f"{spec.key}: {spec.module} 缺少工厂 {spec.factory}")
    assert not failures, "幻影/不可用 EngineSpec 残留:\n" + "\n".join(failures)


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_engine_initializer_source_has_no_phantom_module() -> None:
    """② engine_initializer.py 源码（含注释）零幻影模块名。"""
    src = INIT_PATH.read_text(encoding="utf-8")
    hit = sorted(n for n in PHANTOM_MODULES if n in src)
    assert not hit, f"engine_initializer.py 残留幻影模块名: {hit}"


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_fallback_init_blocks_have_no_phantom_module() -> None:
    """③ _fmi_init_* / _fallback_manual_initialization 函数体零幻影模块名（幻影 try/except 块已删）。"""
    src = _func_source(HOST_PATH, *_FMI_FUNCS)
    assert src, "未能提取 fallback 初始化函数源码"
    hit = sorted(n for n in PHANTOM_MODULES if n in src)
    assert not hit, f"fallback 初始化块残留幻影模块名: {hit}"


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_init_keeps_phantom_attrs_none() -> None:
    """④ __init__ 对 20 个幻影宿主属性有 keep-None 赋值（宿主属性必须被赋值契约）。"""
    src = _func_source(HOST_PATH, "__init__")
    missing = sorted(a for a in PHANTOM_ATTRS if f"self.{a} = None" not in src)
    assert not missing, f"__init__ 缺少 keep-None 赋值的幻影宿主属性: {missing}"


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_phantom_attrs_referenced_only_by_keep_none() -> None:
    """⑤ 幻影宿主属性全文件引用仅余 keep-None 一处（消费死分支已清退，恒 None 短路无意义）。"""
    src = HOST_PATH.read_text(encoding="utf-8")
    offenders = {}
    for attr in sorted(PHANTOM_ATTRS):
        count = src.count(f"self.{attr}")
        if count != 1:
            offenders[attr] = count
    assert not offenders, f"幻影宿主属性引用数≠1（消费死分支残留）: {offenders}"


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_data_copy_in_sync_with_core_phantom_cleanup() -> None:
    """⑥ data 副本快照与 core 主本同步：零幻影模块名 + 宿主属性仅 keep-None 一处（子批 3）。"""
    copy_path = ROOT / "data" / "self_engine_center" / "engine_files" / "ai_self_upgrade_engine.py"
    src = copy_path.read_text(encoding="utf-8")
    hit = sorted(n for n in PHANTOM_MODULES if n in src)
    offenders = {}
    for attr in sorted(PHANTOM_ATTRS):
        count = src.count(f"self.{attr}")
        if count != 1:
            offenders[attr] = count
    assert not hit, f"data 副本残留幻影模块名: {hit}"
    assert not offenders, f"data 副本幻影宿主属性引用数≠1: {offenders}"
