# -*- coding: utf-8 -*-
"""开篇引擎版本登记测试(工作规则第19条:版本号硬编码,严禁引用 SYSTEM_VERSION)

🌟 打地鼠标注:本文件锁定"模块常量 ↔ registry 种子"双源同源。
若只改其中一边(打地鼠式修改),test_opening_versions_registered_in_registry
会因版本号不一致而红——两边必须同步修改,单边修补在此必被识破。
覆盖三个开篇模块:opening_chapter_engine / opening_scorer / opening_semantic_llm。
"""
import inspect
import re

import core.opening_chapter_engine as oce
import core.opening_scorer as osc
import core.opening_semantic_llm as oslm
from core.version_registry import authoritative_engine_seeds

_OPENING_MODULES = {
    "opening_chapter_engine": oce,
    "opening_scorer": osc,
    "opening_semantic_llm": oslm,
}


def test_opening_engine_module_version_hardcoded():
    """🌟 开篇引擎 MODULE_VERSION 必须硬编码为 2.1.0(打地鼠:改成动态引用即红)。"""
    assert oce.MODULE_VERSION == "2.1.0"


def test_opening_scorer_module_version_hardcoded():
    """🌟 开篇终审 MODULE_VERSION 必须硬编码为 2.1.0(打地鼠:改成动态引用即红)。

    2.1.0 = LLM 真语义层接入版(2026-10-07 二期)。
    """
    assert osc.MODULE_VERSION == "2.1.0"


def test_opening_semantic_llm_module_version_hardcoded():
    """🌟 真语义层 MODULE_VERSION 必须硬编码为 1.1.02(打地鼠:改成动态引用即红)。"""
    assert oslm.MODULE_VERSION == "1.1.02"


def test_module_version_is_literal_not_dynamic():
    """🌟 MODULE_VERSION 必须是字符串字面量赋值,不得引用 SYSTEM_VERSION(规则19)。

    打地鼠标注:改为 SYSTEM_VERSION / __version__ / 任何动态值,正则直接失配即红。
    """
    for mod in _OPENING_MODULES.values():
        src = inspect.getsource(mod)
        m = re.search(r'^MODULE_VERSION\s*=\s*["\']([^"\']+)["\']', src, re.M)
        assert m, f"{mod.__name__} 缺少硬编码 MODULE_VERSION 常量"
        assert "SYSTEM_VERSION" not in m.group(0)


def test_opening_versions_registered_in_registry():
    """🌟 防移除:registry 种子里必须能查到三个开篇模块,且版本与模块常量一致(规则13)。

    打地鼠标注:删种子条目 → KeyError 断言红;只升模块常量不升种子(或反向)→ 一致性断言红。
    """
    seeds = authoritative_engine_seeds()
    by_id = {s.module_id: s for s in seeds}
    for module_id, mod in _OPENING_MODULES.items():
        assert module_id in by_id, f"registry 种子被移除: {module_id}"
        assert by_id[module_id].version == mod.MODULE_VERSION, (
            f"{module_id} 双源不一致: 种子 {by_id[module_id].version} vs 模块 {mod.MODULE_VERSION}"
        )


# ---------------------------------------------------------------------------
# 汇点⑥(core/__init__.py 顶层 ModuleVersionInfo 构造)规则19护栏
# 背景:2026-10-07 修复 4 处 version=SYSTEM_VERSION 动态引用(违反规则19),
# 导致源文件头 1.39.12 vs 汇点⑥ 1.39.04 不一致,启动报「4 个版本不一致」。
# 既有 test_module_version_is_literal_not_dynamic 只锁模块常量赋值,
# 不覆盖汇点⑥的 ModuleVersionInfo(version=...) 构造入参——此处补齐该缺口。
# ---------------------------------------------------------------------------
_CONVERGE_IDS = (
    "config_governance_engine",
    "module_integrity_governance_engine",
    "regression_asset_contract_engine",
    "xiaoxi_engine",
)


def _converge_infos():
    """从汇点⑥唯一数据源取 {module_id: ModuleVersionInfo}（种子重放后的注册表实测值）。"""
    import core
    from core.version_registry import get_version_registry

    core.bootstrap_governance()
    registry = get_version_registry()
    out = {}
    for mid in _CONVERGE_IDS:
        info = registry.get_module_version(mid)
        assert info is not None, f"汇点⑥未登记 {mid}（注册表缺条目）"
        out[mid] = info
    return out


def test_converge_version_args_hardcoded_not_system_version():
    """🌟 汇点⑥版本入参必须是硬编码字面量,严禁 SYSTEM_VERSION(规则19)。

    打地鼠标注:改回 version=SYSTEM_VERSION(或任何动态表达式)→ 红。
    2026-10-19 批2d:汇点⑥改为按 module_id 取权威种子注册(消除 R0801 字面量重复),
    护栏同步锁「不得回退为内联 ModuleVersionInfo 字面量」与「种子版本才是字面量源」。
    """
    import core
    import core.version_registry as vr

    src = inspect.getsource(core)
    seeds_src = inspect.getsource(vr)
    # 规则19直接违规模式:构造入参 version=SYSTEM_VERSION（按代码行判定，跳过注释历史说明）
    for line in seeds_src.splitlines():
        code = line.split("#", 1)[0]
        assert not re.search(r'\bversion\s*=\s*SYSTEM_VERSION\b', code), (
            "版本单一数据源(version_registry 种子)存在 version=SYSTEM_VERSION 动态引用(规则19违规)"
        )
    assert not re.search(r'=\s*ModuleVersionInfo\(', src), (
        "core/__init__.py 汇点⑥回退为内联 ModuleVersionInfo 字面量(重新引入 R0801 双源重复)"
    )
    assert "_register_authoritative_version_seeds" in src, "汇点⑥未走权威种子单一数据源注册"
    for mid, info in _converge_infos().items():
        assert re.fullmatch(r'[0-9]+(?:\.[0-9]+)+', info.version), (
            f"汇点⑥ {mid} 的登记版本不是硬编码语义版本: {info.version}"
        )


def test_converge_version_args_match_module_and_seed():
    """🌟 汇点⑥登记值须与模块文件头 __version__ 及权威种子同源一致。

    打地鼠标注:只改汇点⑥一边(打地鼠)→ 与模块 __version__ 或种子不一致即红;
    只升模块 __version__ 不同步种子 → 同样红。三方必须同源同步。
    """
    import core.config_governance_engine as cfg
    import core.module_integrity_governance_engine as mig
    import core.regression_asset_contract_engine as rac
    import core.xiaoxi_engine as xe
    from core.version_registry import authoritative_engine_seeds, authoritative_governance_seeds

    infos = _converge_infos()
    module_versions = {
        "config_governance_engine": cfg.__version__,
        "module_integrity_governance_engine": mig.__version__,
        "regression_asset_contract_engine": rac.__version__,
        "xiaoxi_engine": xe.__version__,
    }
    seeds = {}
    for s in list(authoritative_governance_seeds()) + list(authoritative_engine_seeds()):
        seeds[s.module_id] = s
    for mid in _CONVERGE_IDS:
        info = infos[mid]
        assert mid in seeds, f"权威种子被移除: {mid}"
        assert info.version == module_versions[mid], (
            f"{mid} 汇点⑥ {info.version} ≠ 模块文件头 {module_versions[mid]}"
        )
        assert info.version == seeds[mid].version, (
            f"{mid} 汇点⑥ {info.version} ≠ 权威种子 {seeds[mid].version}"
        )
        # update_date 属持久层历史数据（version_data.json 既有条目按 register_module 语义保留），
        # 不是版本一致性键；此处只校验格式合法，避免把历史数据差异误判为版本漂移。
        assert re.fullmatch(r'\d{4}-\d{2}-\d{2}', info.update_date or ""), (
            f"{mid} 汇点⑥ update_date 非法: {info.update_date}"
        )
