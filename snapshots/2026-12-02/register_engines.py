
# -*- coding: utf-8 -*-
"""
修复：注册所有已接入的引擎到 EngineIntegrationManager
=========================================================
修复内容：
1. 把已经接入的引擎！都注册到 EngineIntegrationManager 里！
2. 并且！标记为已接入！
3. 在程序启动时！自动打印接入报告！
"""

# 导入引擎接入管理器
from core.engine_integration_manager import get_engine_integration_manager

# 获取管理器
manager = get_engine_integration_manager()

# 注册所有已接入的引擎！
engines = [
    {
        "name": "UserConstraintLedger",
        "integration_point": "config.py 第 1556 行 + ask_ai 函数第 3876 行",
        "description": "用户硬约束总账本：从用户消息中累积'要什么/不要什么'，供所有生成环节统一读取。",
    },
    {
        "name": "UnifiedErrorHandler",
        "integration_point": "config.py 文件最后",
        "description": "统一错误处理引擎：统一管理所有模块的错误处理、错误上报、错误恢复策略。",
    },
    {
        "name": "ResourceReuseEngine",
        "integration_point": "ask_ai 函数第 3901 行",
        "description": "通用资源复用引擎：统一管理所有资源的复用/去重/幂等性。",
    },
    {
        "name": "ShutdownManager",
        "integration_point": "gui.py 第 4986 行",
        "description": "统一关闭管理引擎：统一管理所有模块的关闭流程。",
    },
    {
        "name": "config_governance_engine",
        "integration_point": "config.py __getattr__ + core/__init__.py bootstrap_governance()",
        "description": "配置治理引擎：治理 config 未定义常量的静默魔数回退（R1-调用方意图学习/R2-语义类别/R3-并行观察）。",
    },
    {
        "name": "module_integrity_governance_engine",
        "integration_point": "core/__init__.py bootstrap_governance() + null_objects.get_null_factory() + ai_controller",
        "description": "模块完整性治理引擎：治理组件退化为 Dummy/Stub（G1-工厂登记完整性/G2-规范单例/G3-现场替换/G4-覆盖汇点治理）。",
    },
    {
        "name": "regression_asset_contract_engine",
        "integration_point": "tools/run_regression_gate.py 第一道闸 + core/__init__.py bootstrap_governance() + core_fortress.CRITICAL_CORE_FILES",
        "description": "回归资产契约引擎：治理测试资产被删/空壳化/脱锚（R1-总闸锚定/R2-覆盖完备/R3-反空壳/R4-conftest防误删/R5-指纹基线），治理专项⑦。",
    },
    {
        "name": "xiaoxi_engine",
        "integration_point": "core.config.call_ollama_safe（全系统 LLM 调用唯一出口） + core.xiaoxi_engine.pipeline.facade + core/__init__.py bootstrap_governance() + core_fortress.CRITICAL_CORE_FILES + version_registry.authoritative_engine_seeds()",
        "description": "筱溪自有LLM引擎：商业化售卖核心资产，双 Provider 传输（Ollama/HTTP OpenAI 兼容）+ 五工序管道收口 + 通用重试退避 + 极端自适应 9 行矩阵 + 密钥脱敏，E 段。",
    },
    {
        "name": "PlotFlowDensityEngine",
        "integration_point": "core/ai_controller_helpers._generate_chapters_by_arc（PLOT_FLOW_ENGINE_ENABLED 灰度开关） + core/plot_flow_session.PlotFlowSession + core/density_auditor.DensityAuditor + core/plot_progression_engine.enrich_arcs_to_beats（组件D·from_outline_manager 唯一出口） + core/plot_arc_generator._generate_by_beats（组件A） + core/smart_chapter_splitter（priority_breaks 节拍断点 + FP5 锁定断点） + core_fortress.CRITICAL_CORE_FILES",
        "description": "剧情流密度引擎：跨弧单缓冲连续写作会话（组件B，修复跨弧拼接伤连贯）+ 事件驱动写透即停（组件A，根治灌水）+ 双密度闸门（组件C，空队列/事件/密度/上限四闸）+ 弧源头 Beat 加密（组件D），并修复中期记忆断档与开篇逐章注入。",
    },
]

# 注册所有引擎！
for engine in engines:
    manager.register_engine(engine["name"], engine["integration_point"], engine["description"])
    manager.mark_integrated(engine["name"])

# 打印接入报告！
print("=" * 70)
print("📊 引擎接入报告（启动时自动打印）")
print("=" * 70)
report = manager.check_integrations()
print(f"总引擎数: {report['total_engines']}")
print(f"已接入引擎: {report['integrated_engines']}")
print(f"未接入引擎: {len(report['not_integrated_engines'])}")
if report["not_integrated_engines"]:
    print("⚠️ 未接入引擎列表:")
    for engine in report["not_integrated_engines"]:
        print(f"  - {engine['name']}: {engine['description']}")
print("=" * 70)
print()

# 保存到文件！
with open("engine_integration_report.txt", "w", encoding="utf-8") as f:
    f.write("=" * 70 + "\n")
    f.write("📊 引擎接入报告（启动时自动打印）\n")
    f.write("=" * 70 + "\n")
    f.write(f"总引擎数: {report['total_engines']}\n")
    f.write(f"已接入引擎: {report['integrated_engines']}\n")
    f.write(f"未接入引擎: {len(report['not_integrated_engines'])}\n")
    if report["not_integrated_engines"]:
        f.write("⚠️ 未接入引擎列表:\n")
        for engine in report["not_integrated_engines"]:
            f.write(f"  - {engine['name']}: {engine['description']}\n")
    f.write("=" * 70 + "\n")

print("✅ 接入报告已保存到 engine_integration_report.txt")
