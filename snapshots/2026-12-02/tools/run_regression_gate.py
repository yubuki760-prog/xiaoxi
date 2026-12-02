"""筱溪回归防线总闸。

用途：
- `--list-json`：只输出总闸检查计划，不执行命令，供测试和人工审查使用。
- 默认执行：按顺序运行历史互斥矩阵、关键压力测试、全量 pytest、ruff、代码质量基线棘轮（ruff/vulture/radon/bandit）、except/pass 治理审计、compileall、carpet 扫描。

设计原则：
- 总闸脚本不隐藏失败；任意检查失败即返回非 0。
- 每个检查项都有明确 purpose，避免“跑了但不知道守住什么”。
- carpet 扫描脚本若不存在，明确失败，而不是静默跳过。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
# 兜底解释器链：.venv → 项目自带运行时（含 pytest 9.1.1）→ 当前解释器。
# 不解析到可用解释器会导致所有闸项空转失败，属于环境级一劳永逸修复。
RUNTIME_PYTHON = PROJECT_ROOT / ".runtime" / "python311_full" / "python.exe"
RUFF = PROJECT_ROOT / ".venv" / "Scripts" / "ruff.exe"
# 兜底 ruff 链：.venv → 项目自带运行时 → PATH。与 _python_cmd 同款环境级一劳永逸修复。
# 2026-10-04 实况溯源：.venv 不存在、PATH 无 ruff，ruff 闸在 subprocess 直接
# FileNotFoundError 裸崩（M12 第13项 exit=1）。ruff 0.15.10 已内置到运行时 Scripts。
RUNTIME_RUFF = PROJECT_ROOT / ".runtime" / "python311_full" / "Scripts" / "ruff.exe"
# 2026-11-30 换电脑修复：原硬编码 c:\Users\Administrator\... 在新用户下失效。
# 改用 Path.home() 动态取用户目录，工作区 hash 随项目走（新电脑同名目录仍在），换用户不再断。
CARPET_SCANNER = Path.home() / ".trae-cn" / "work" / "6a27c15c3321cf8fe1d3c863" / "scan_codebase.py"
# 统一代码质量扫描器（ruff/vulture/radon/bandit），本闸以「基线棘轮」方式接入。
QUALITY_SCANNER = PROJECT_ROOT / "tools" / "code_quality_scan.py"


@dataclass(frozen=True)
class GateCheck:
    name: str
    command: list[str]
    purpose: str
    timeout_seconds: int = 600


def _python_cmd() -> str:
    for candidate in (PYTHON, RUNTIME_PYTHON):
        if candidate.exists():
            return str(candidate)
    return str(Path(sys.executable))


def _ruff_cmd() -> str:
    for candidate in (RUFF, RUNTIME_RUFF):
        if candidate.exists():
            return str(candidate)
    return shutil.which("ruff") or "ruff"


def build_checks() -> list[GateCheck]:
    python = _python_cmd()
    return [
        # 溯源接入说明（重要，勿删）：回归资产契约引擎是「测试资产防线的防线」（治理专项⑦）。
        # 病根：本文件 build_checks() 写好了 9 项测试资产契约，但 tests/ 目录曾于 2026-10-03
        # 被清理工具连同 conftest.py 一起误删（44 个回归测试蒸发），且当时没有任何红灯——
        # 删测试资产没有契约级代价，红灯失去信号价值。本引擎以 AST 双向契约 + 防误删指纹
        # 基线钉死「总闸声明的测试资产必须真实、非空壳、被锚定、未被静默篡改」：
        #   R1 正向契约（总闸 build_checks 声明的测试文件必须真实存在）
        #   R2 反向契约（tests/ 下每个测试文件必须进总闸——写了不进总闸等于没写）
        #   R3 反空壳（assert True 充数 / 整文件 skip / 空壳测试函数 → 红灯）
        #   R4 conftest 防误删（历史事故直接病灶）
        #   R5 指纹基线（资产蒸发/指纹漂移/未登记 → 红灯，--update-baseline 显式确认）
        # 本闸必须放在第一道：资产契约不满足时，后续测试闸的红灯没有意义。
        GateCheck(
            name="回归资产契约",
            command=[python, "-m", "core.regression_asset_contract_engine"],
            purpose="治理专项⑦：测试资产双向契约+反空壳+conftest防误删+指纹基线，防止回归防线资产被删/空壳化/脱锚",
            timeout_seconds=300,
        ),
        GateCheck(
            name="测试运行时护栏自测",
            command=[python, "-m", "pytest", "tests/test_runtime_guard_selftest.py", "--tb=short"],
            purpose="实证 tests/conftest.py 三大护栏真实生效：测试进兜底=失败、外网拦截、存储隔离（护栏失守=全体绿灯失去信号价值）",
            timeout_seconds=180,
        ),
        GateCheck(
            name="项目指导包（题材软化P0）",
            command=[python, "-m", "pytest", "tests/test_project_guidance_pack.py", "--tb=short"],
            purpose="题材软化改革 P0：项目指导包生成/兜底显式标注(N3)/空包零行为变化(N6)/用户话语留痕(N1)/落盘往返契约",
            timeout_seconds=180,
        ),
        GateCheck(
            name="开篇去题材硬分支（题材软化P1a）",
            command=[python, "-m", "pytest", "tests/test_genre_soften_p1.py", "--tb=short"],
            purpose="题材软化改革 P1a：开篇引擎题材渲染块改读项目指导包/通用规则，源码级禁词锁死题材应对手段回流(N4)",
            timeout_seconds=180,
        ),
        GateCheck(
            name="默认值中性化（题材软化P2）",
            command=[python, "-m", "pytest", "tests/test_genre_soften_p2.py", "--tb=short"],
            purpose="题材软化改革 P2：题材默认值/兜底接口中性化降级（恒返通用常量+兜底标注 N3），消费点改记录软标签，题材资料保留可检索(R4)",
            timeout_seconds=180,
        ),
        GateCheck(
            name="C组genre软化（题材软化P3）",
            command=[python, "-m", "pytest", "tests/test_genre_soften_p3.py", "--tb=short"],
            purpose="题材软化改革 P3：质检改指导包约束检查（无包走 is_exception 不否决 D16），设定/分类器题材硬分支降级资料库+软标注(N3/R4)，genre 仅作资料检索软标签",
            timeout_seconds=180,
        ),
        GateCheck(
            name="知识库下线资料库（题材软化P4）",
            command=[python, "-m", "pytest", "tests/test_genre_soften_p4.py", "--tb=short"],
            purpose="题材软化改革 P4：题材知识库（叙事范式/动态适配/范式内置）下线为资料库不再进生成链，源码锁防题材应对手段回流(N4)，书名/策略/建议通用化(N1)",
            timeout_seconds=180,
        ),
        GateCheck(
            name="历史互斥回归矩阵",
            command=[python, "-m", "pytest", "tests/test_historical_regression_mutex_matrix.py", "--tb=short"],
            purpose="验证历轮修复同时存在时不互相破坏：设定卡、时间线、状态持久化、上下文抽取、世界真相读取、补丁链路。",
            # 2026-10-05 实测：基线 475s，并行会话负载下 629s 触顶默认 600s 假红（23 passed 本身全绿）。
            # 放宽到 900s——超时阈值只拦真挂死，不拦机器负载。
            timeout_seconds=900,
        ),
        GateCheck(
            name="插件自动修复架构",
            command=[python, "-m", "pytest", "tests/test_plugin_autofix_architecture.py", "--tb=short"],
            purpose="防止插件自动修复退化为占位插件；验证旧函数模块能被适配为可加载、可声明能力、可分发执行的插件。",
        ),
        GateCheck(
            name="大纲确认对账账本",
            command=[python, "-m", "pytest", "tests/test_reconciliation_outline_confirmation.py", "--tb=short"],
            purpose="防止大纲确认退回只打印日志的占位实现；验证确认事件能形成可审计账本和最新快照。",
        ),
        GateCheck(
            name="高级动作能力路由",
            command=[python, "-m", "pytest", "tests/test_ai_controller_capability_routing.py", "--tb=short"],
            purpose="防止未注册高级动作退回尚未实现死路；验证其能路由插件能力或记录能力缺口补丁。",
        ),
        GateCheck(
            name="在线学习闭环",
            command=[python, "-m", "pytest", "tests/test_online_learning_router.py", "--tb=short"],
            purpose="验证能力外问题可先查本地知识、再联网学习、沉淀审计并生成可追溯回答。",
        ),
        GateCheck(
            name="小说平台发布插件",
            command=[python, "-m", "pytest", "tests/test_novel_platform_publish_plugin.py", "--tb=short"],
            purpose="验证番茄小说半自动发布包、后台打开、安全边界和发布状态账本，不支持绕过登录/验证码的直接上传。",
        ),
        GateCheck(
            name="全功能实现矩阵",
            command=[python, "-m", "pytest", "tests/test_full_feature_implementation_matrix.py", "--tb=short"],
            purpose="防止关键入口退化为空壳/占位实现。",
        ),
        GateCheck(
            name="极限边界压力测试",
            command=[python, "-m", "pytest", "tests/test_extreme_boundary_stress.py", "--tb=short"],
            purpose="守住 None、空设定、超大卡池、增量写盘、零设定提示渲染等边界。",
        ),
        GateCheck(
            name="跨步骤兼容矩阵",
            command=[python, "-m", "pytest", "tests/test_cross_step_compatibility_matrix.py", "--tb=short"],
            purpose="验证设定资产能被大纲、章节上下文、质检、补丁、时间线同时消费。",
        ),
        # 溯源接入说明（2026-10-18，C1 批2c-i）：SingletonMixin 是单例样板族 DRY 收敛的共享基建，
        # 8 条行为契约 = 35 个 core 站点迁移的零行为变化验收标准（同对象/跨类隔离/per-class 锁/
        # _initialized 预置/并发恰一/reset+旧名别名/继承链 MRO/子类独立槽）。指纹由
        # --update-baseline 显式登记（R5 通道，测量口径扩容非掩盖问题）。
        GateCheck(
            name="SingletonMixin 行为契约",
            command=[python, "-m", "pytest", "tests/test_singleton_mixin.py", "--tb=short"],
            purpose="守住单例混入零行为变化契约：35 站点迁移前后单例语义严格等价，防止迁移引入共享锁/实例串槽/守卫失效。",
            timeout_seconds=180,
        ),
        # 溯源接入说明（2026-10-18，C1 批2c-ii/iii）：核心中枢 5 站点（CapabilityRegistry/EventBus/
        # CrossNovelLearningSystem/CrossDomainLearningBridge/UnifiedErrorHandler）+ 语言/设定 5 站点
        # （ChineseSemanticTokenizer/SettingVersionTracker/SettingEvolutionEngine/SettingProtectionGuard/
        # UserConstraintLedger）+ 质量/自愈 5 站点（UnifiedQualityPipeline/CapabilityDegradationTracker/
        # EnhancedSelfHealing/SelfHealingEngine/UnifiedLogger）+ 叙事/规划 3 站点（EnhancedNarrativeEngine/
        # KnowledgeGapResearcher/ReaderExpectationEngine；ChapterWritingPlanner 与 PlotProgressionEngine 为
        # 多工程键控 registry 变体不迁）+ 股票 6 站点（StockBacktestEngine/StockAnomalyDetector/
        # StockAlertSystem/StockCapitalFlowAnalyzer/StockDataQualityMonitor/StockMultiTimeframeAnalyzer）
        # + 基建杂项 6 站点（ResourceReuseEngine/ShutdownManager/EngineIntegrationManager/
        # ProjectReuseManager/ProjectFileClassifier/ConfigurableParameters）
        # + 余量 4 类（CharacterVoiceFingerprint / ResearchKnowledgeStore / ResearchKnowledgeBridge /
        # SuperGuardian）
        # 迁入 SingletonMixin，2 条迁移契约
        # （继承收敛 + reset+旧名别名）+ 5 条行为等价（同对象/守卫恰一/per-class 锁隔离/类级属性解析/
        # 并发恰一）+ 实例数据锁 shadow 无害 + initialize() 双检幂等 / getattr 守卫 / uqp 守卫延后
        # initialize() 等语义专项 = 迁移零行为变化验收标准。指纹由 --update-baseline 显式登记（R5 通道）。
        GateCheck(
            name="c1 批2c-ii~viii 迁移行为等价契约",
            command=[python, "-m", "pytest", "tests/test_c1_b2c_migration_sites.py", "--tb=short"],
            purpose="守住核心中枢 5 + 语言/设定 5 + 质量/自愈 5 + 叙事/规划 3 + 股票 6 + 基建杂项 6 + 余量 4 类站点迁入 SingletonMixin 后的零行为变化：单例语义/初始化守卫/锁隔离/实例数据锁 shadow 与迁移前严格等价，防止迁移引入实例串槽或守卫失效。",
            timeout_seconds=180,
        ),
        # 溯源接入说明（2026-10-19，B9.5 附加项②）：意图层「非祈使语气下压闸门」契约——
        # 强假设/否定/引用/停止口吻 + 执行意图 → 确定性降级 chat（防"提及即操作"）；
        # 祈使催促不受影响；标记拆分后 is_imperative_command 行为逐字等价。
        # 指纹由 --update-baseline 显式登记（R5 通道，测量口径扩容非掩盖问题）。
        GateCheck(
            name="意图非祈使下压闸门契约",
            command=[python, "-m", "pytest", "tests/test_intent_nonimperative_guard.py", "--tb=short"],
            purpose="守住假设/否定/引用口吻下的执行意图不得落地：非祈使下压确定性降级 chat，且祈使催促与语气闸门行为不受影响。",
            timeout_seconds=180,
        ),
        # 溯源接入说明（2026-10-19，B9.5 附加项④）：无工程内联文本评估契约——
        # chapter_evaluation 放开 no_project/planned 且解除大纲强依赖；只读意图移出非祈使下压闸门集合；
        # handler 无 target_chapters 时对够长粘贴正文返回 chapter_evaluated，短文本维持原提示。
        GateCheck(
            name="无工程内联文本评估契约",
            command=[python, "-m", "pytest", "tests/test_intent_evaluation_no_project.py", "--tb=short"],
            purpose="守住无工程时粘贴正文求评估必须走 chapter_evaluation 并产出报告：schema/matrix/边界/下压闸门/handler 五面一致。",
            timeout_seconds=180,
        ),
        # 溯源接入说明（2026-10-19，大纲修订增量重构）：原实现把整份大纲+task_plan 灌进
        # 单次 prompt 并要求一次输出 166 章 JSON → 本地 8k/16k 窗口必然溢出 → 修订永远失败，
        # 且失败后仍清空旧大纲（数据破坏）。契约锁定：目标定位 / 只改目标节点 / 非目标章节逐字保留 /
        # 主干修订不动章节 / 失败保留原大纲 / 按批拆分。指纹由 --update-baseline 显式登记（R5 通道）。
        GateCheck(
            name="大纲增量修订契约",
            command=[python, "-m", "pytest", "tests/test_outline_incremental_revision.py", "--tb=short"],
            purpose="守住大纲修订的增量语义：只改目标章节/主干，非目标章节逐字保留，失败绝不覆盖原大纲。",
            timeout_seconds=180,
        ),
        # 溯源接入说明（2026-10-05）：E4/E9/E10 三份测试由 E 线对话落盘于 2026-10-04 23:53 ~ 10-05 00:16，
        # 当时未接入本闸 → 契约引擎 R2（反向契约：tests/ 下每个测试文件必须进总闸）+ R5（指纹未登记）
        # 双红。此处补锚定，指纹由 --update-baseline 显式登记（用户红线：新增资产必须溯源接入最根源汇点）。
        GateCheck(
            name="E4 提供方别名映射",
            command=[python, "-m", "pytest", "tests/test_e4_provider_alias.py", "--tb=short"],
            purpose="防止 UI 五选一 provider 值与 registry 注册名断链、LLM 超时键名分裂（launcher 写入 → core 消费贯通）。",
            timeout_seconds=180,
        ),
        GateCheck(
            name="E9 配置写入器",
            command=[python, "-m", "pytest", "tests/test_e9_config_writer.py", "--tb=short"],
            purpose="防止 write_config_values 把数值 45 误写成 True / 枚举键无法写入（写坏 config.py 的病灶契约）。",
            timeout_seconds=180,
        ),
        GateCheck(
            name="E10 usage 字段透传",
            command=[python, "-m", "pytest", "tests/test_e10_usage.py", "--tb=short"],
            purpose="防止 Provider 层 token 用量 usage 字段在门面 parse_result 断链（商业化核算成本依据）。",
            timeout_seconds=180,
        ),
        # 溯源接入说明（2026-10-09，勿删）：R2 反向契约要求 tests/ 下每个测试文件必须以
        # 字面量进总闸 build_checks()，而原「完整 pytest 回归」只写目录 "tests"（无字面量
        # 可提取 → 契约引擎无法溯源，41 个测试文件漏接），且 core/tests 全程不在任何闸项内
        # （写了不进总闸等于没写，用户红线）。此处拆为两道显式文件清单闸：每个测试资产都以
        # 字面量成为可溯源锚点；今后新增测试文件若不补锚，R2 必红。
        GateCheck(
            name="核心流程测试回归",
            command=[
                python, "-m", "pytest",
                "core/tests/test_chapter_persistence.py",
                "core/tests/test_defect_regressions.py",
                "core/tests/test_full_project_e2e.py",
                "core/tests/test_multi_project_isolation.py",
                "core/tests/test_p1_shared_foundation.py",
                "core/tests/test_p2_back_stage.py",
                "core/tests/test_p2_front_stage.py",
                "core/tests/test_p2_middle_stage.py",
                "core/tests/test_ppm_atomic_text.py",
                "core/tests/test_ppm_commit_chapter.py",
                "core/tests/test_ppm_path_authority.py",
                "core/tests/test_ppm_rollback_atomic.py",
                "core/tests/test_ppm_task_plan.py",
                "core/tests/test_project_isolation.py",
                "core/tests/test_project_layout.py",
                "core/tests/test_round5_regressions.py",
                "core/tests/test_two_layer_separation.py",
                "core/tests/test_wiring.py",
                "--tb=short",
            ],
            purpose="前中后段流程回归全量执行（PPM 写盘原子性/工程隔离/两层分离/P1-P2 缺陷回归/端到端），防止流程修复互相破坏。",
            timeout_seconds=900,
        ),
        GateCheck(
            name="完整 pytest 回归",
            command=[
                python, "-m", "pytest",
                "tests/test_adapt_from_learning_wiring.py",
                "tests/test_ai_cliche_terms_single_source.py",
                "tests/test_ai_controller_arc_routing.py",
                "tests/test_ai_controller_capability_routing.py",
                "tests/test_ai_self_upgrade_phantom_getters.py",
                "tests/test_ai_self_upgrade_unbound_paths.py",
                "tests/test_arc_range_guard.py",
                "tests/test_bugfix_3contracts.py",
                "tests/test_c1_atomic_write_json_dry.py",
                "tests/test_c2_quality_no_fallback.py",
                "tests/test_call_model_options_bridge.py",
                "tests/test_card_processor_wiring.py",
                "tests/test_chapter_persistence_live_path.py",
                "tests/test_coherence_audit_fingerprint_wiring.py",
                "tests/test_coherence_audit_quality_wiring.py",
                "tests/test_colloquial_number_extraction.py",
                "tests/test_core_fortress_snapshot.py",
                "tests/test_cross_step_compatibility_matrix.py",
                "tests/test_doubao_audit_log_phantom.py",
                "tests/test_doubao_engine_initializer_phantom.py",
                "tests/test_doubao_git_snapshot_log_callback.py",
                "tests/test_doubao_healing_snapshot_checks_phantom.py",
                "tests/test_doubao_personality_deep_copy_phantom.py",
                "tests/test_doubao_reader_opt_log_phantom.py",
                "tests/test_doubao_stock_anomaly_history_phantom.py",
                "tests/test_doubao_stock_conf_phantom.py",
                "tests/test_doubao_stock_timeframe_cache_phantom.py",
                "tests/test_doubao_sys_health_log_phantom.py",
                "tests/test_doubao_validate_outline_phantom.py",
                "tests/test_dynamic_core_protection_category_rules.py",
                "tests/test_e10_usage.py",
                "tests/test_e4_provider_alias.py",
                "tests/test_e9_config_writer.py",
                "tests/test_event_bus_unification.py",
                "tests/test_extreme_boundary_stress.py",
                "tests/test_full_feature_implementation_matrix.py",
                "tests/test_generate_chapter_result_contract.py",
                "tests/test_genre_awareness_wiring.py",
                "tests/test_genre_fallback_volume_plan.py",
                "tests/test_get_task_by_project_wiring.py",
                "tests/test_health_check_fix_plan_wiring.py",
                "tests/test_historical_regression_mutex_matrix.py",
                "tests/test_import_cycles.py",
                "tests/test_json_schema_response_format.py",
                "tests/test_llm_cascade.py",
                "tests/test_llm_default_model_by_provider.py",
                "tests/test_local_gguf_thinking_channel.py",
                "tests/test_memory_chain_repair.py",
                "tests/test_model_connection_dialog.py",
                "tests/test_no_duplicate_definitions.py",
                "tests/test_novel_platform_publish_plugin.py",
                "tests/test_on_demand_layout_contract.py",
                "tests/test_online_learning_router.py",
                "tests/test_opening_api_disposition.py",
                "tests/test_opening_chapter_integration.py",
                "tests/test_opening_fallback_marking.py",
                "tests/test_opening_gate_weight.py",
                "tests/test_opening_rewrite_loop.py",
                "tests/test_opening_score_report.py",
                "tests/test_opening_semantic_gate.py",
                "tests/test_opening_semantic_llm.py",
                "tests/test_opening_strategy_registration.py",
                "tests/test_opening_version_registry.py",
                "tests/test_outline_circular_guard.py",
                "tests/test_outline_empty_zombie_guard.py",
                "tests/test_param_mapper_repeat_penalty.py",
                "tests/test_personality_lock_reentrancy.py",
                "tests/test_plot_arc_flexibility.py",
                "tests/test_plugin_autofix_architecture.py",
                "tests/test_project_initial_files_dirs.py",
                "tests/test_project_integrity_contract.py",
                "tests/test_project_plan_title_writeback.py",
                "tests/test_prompt_template_render_contract.py",
                "tests/test_protagonist_name_cascade.py",
                "tests/test_quality_inspection_exception_semantics.py",
                "tests/test_quality_prompt_cliche_wiring.py",
                "tests/test_r3_callable_fallback_fixes.py",
                "tests/test_r3_conditional_unbound_fixes.py",
                "tests/test_r3_param_arg_fixes.py",
                "tests/test_r4_char_stock_multi_source.py",
                "tests/test_reasoning_health_fix_plan.py",
                "tests/test_reasoning_logs_path_source.py",
                "tests/test_record_successful_prompt_wiring.py",
                "tests/test_reconciliation_outline_confirmation.py",
                "tests/test_risk_and_executor_integration_wiring.py",
                "tests/test_runtime_guard_selftest.py",
                "tests/test_runtime_patch_policy.py",
                "tests/test_self_patch_gate.py",
                "tests/test_self_patch_gate_e2e.py",
                "tests/test_self_patch_gate_wiring.py",
                "tests/test_semantic_llm_envelope_contract.py",
                "tests/test_semantic_prompt_hardening.py",
                "tests/test_sixpiece_project_dir.py",
                "tests/test_smart_chapter_splitter_words.py",
                "tests/test_stock_data_bus_factory_contract.py",
                "tests/test_stock_news_llm_learning_unbound.py",
                "tests/test_temporary_rule_lifecycle.py",
                "tests/test_thinking_log_signature.py",
                "tests/test_title_genre_desc_wiring.py",
                "tests/test_universal_bottom_lines.py",
                "tests/test_volume_summary_fallback.py",
                "tests/test_writing_quality_tracker_wiring.py",
                "--tb=short",
            ],
            purpose="确认所有自动化测试仍通过，防止局部修复引入全局回退（显式文件清单=逐文件字面量锚点，目录跑法无锚点已被 R2 禁用）。",
            timeout_seconds=1200,
        ),
        # 溯源接入说明（2026-10-17，勿删）：P0~P1c 债务治理专项沉淀的「幻影防线/契约/守卫」测试资产。
        # 病根：这些文件由历次债务治理批次落盘，但从未接入本闸 → 契约引擎 R2（写了不进总闸等于没写）
        # + R5（指纹未登记）双红。此处按治理通道①补锚定，指纹由 --update-baseline 通道②显式登记。
        # 每个测试资产都以字面量成为可溯源锚点；今后新增同类测试文件若不补锚，R2 必红。
        GateCheck(
            name="债务治理与幻影防线回归",
            command=[
                python, "-m", "pytest",
                "tests/test_a8_e0601_guards.py",
                "tests/test_a8_e0202_e0203_guards.py",
                "tests/test_a8_e0203_init_defaults.py",
                "tests/test_core_public_api.py",
                "tests/test_p01b_none_guard.py",
                "tests/test_p03_exec_guard.py",
                "tests/test_p1_ghost_imports.py",
                "tests/test_p1b_ab_string_refs.py",
                "tests/test_p1c_capability_bus_phantom_providers.py",
                "tests/test_p1c_engine_specs_no_phantom.py",
                "tests/test_p1c_health_monitor_phantom_map.py",
                "tests/test_p1c_tail_phantom_filenames.py",
                "--tb=short",
            ],
            purpose="守护 P0~P1c 债务治理成果 + A8 真缺陷簇：None 守卫/eval-exec 沙箱/幻影导入/幻影字符串引用/幻影 provider/幻影 EngineSpec/幻影健康映射/幻影文件名清单/E0601 崩溃守卫/current_project_id 初始化/audit 参数契约——防止清理成果回流。",
            timeout_seconds=600,
        ),
        GateCheck(
            name="ruff 语法静态闸",
            command=[_ruff_cmd(), "check", "--select", "E9,F63,F7,F82", "core", "plugins", "tests", "tools", "main.py"],
            purpose="阻断语法错误、未定义名、关键控制流错误。",
        ),
        # 溯源接入说明（2026-10-10，勿删）：代码质量基线棘轮闸。
        # 病根：本项目长期由 AI 改写代码，缺少「改完自动体检」的统一入口，退化只能靠人工发现。
        # 本闸调用 tools/code_quality_scan.py --baseline-check（gate_tools 统一扫描：ruff/vulture/radon/bandit/ty/pyrefly），
        # 以基线棘轮只拦「新增问题」：修复存量不被拦，新增退化必红——硬阈值会让总闸永久变红、红灯失去信号价值。
        # 退出码：0=无新增；1=发现新增问题（红）；2=环境失败（工具缺失，红）。
        GateCheck(
            name="代码质量基线棘轮",
            command=[python, str(QUALITY_SCANNER), "--baseline-check"],
            purpose="统一静态体检（ruff 静态/vulture 死代码/radon 复杂度/bandit 安全）：只拦相对基线的新增问题，防止改代码引入新的死代码、复杂度膨胀与安全隐患；工具缺失即红。",
            timeout_seconds=900,
        ),
        # 溯源接入说明（重要，勿删）：except_pass_governance 是 AST 级静默吞错治理引擎。
        # 其唯一判定口径：handler body 裸 pass = 违规；合规三通道=①修复根因不写 pass
        # ②pass 行尾「豁免」语义注释 ③note_quiet_fallback() 留痕（core/fallback_trace.py）。
        # 本闸调用其 CLI（违规时 exit 1），任何新增 except: pass 若未走三通道，此闸必红。
        GateCheck(
            name="except/pass 静默吞错治理闸",
            command=[python, "-m", "core.except_pass_governance"],
            purpose="禁止 handler 裸 pass 静默吞错：每处必须修复根因、或标注语义豁免、或经 note_quiet_fallback 留痕。违规即失败。",
        ),
        GateCheck(
            name="compileall 编译闸",
            command=[python, "-m", "compileall", "-q", "core", "plugins", "tests", "tools", "main.py"],
            purpose="确认 Python 文件可编译，避免运行期才暴露语法/编码问题。",
        ),
        GateCheck(
            name="carpet 代码扫描",
            command=[python, str(CARPET_SCANNER)],
            purpose="执行外部地毯扫描，检查空实现、异常吞掉、风险模式与报告生成。",
        ),
        GateCheck(
            name="故障签名库契约",
            command=[python, str(PROJECT_ROOT / "tools" / "check_fault_signatures.py")],
            purpose="compat_toolset_20261012：故障签名库防清空/空壳化（报错指纹→根因→修复→验证 知识资产契约）。",
        ),
    ]


def list_json() -> None:
    print(json.dumps({"checks": [asdict(check) for check in build_checks()]}, ensure_ascii=False, indent=2))


def run_checks() -> int:
    checks = build_checks()
    results = []
    for check in checks:
        if check.name == "carpet 代码扫描" and not CARPET_SCANNER.exists():
            results.append({"name": check.name, "success": False, "returncode": 127, "duration_seconds": 0, "tail": "carpet 扫描脚本不存在"})
            break

        print(f"\n=== {check.name} ===")
        print(f"目的：{check.purpose}")
        print("命令：" + " ".join(check.command))
        start = time.perf_counter()
        try:
            # compat_20261012 根源防崩：子脚本统一 UTF-8 模式运行，Windows GBK
            # 控制台不再因 ✓/✗ 等符号 UnicodeEncodeError 炸闸（逐个脚本补是打地鼠）。
            child_env = os.environ.copy()
            child_env["PYTHONUTF8"] = "1"
            proc = subprocess.run(  # nosec B603 —— 总闸执行固定检查命令列表，无 shell
                check.command,
                cwd=str(PROJECT_ROOT),
                text=True,
                capture_output=True,
                timeout=check.timeout_seconds,
                # 子进程 UTF-8 字节在 GBK 父进程解码：errors="replace" 只降级显示不崩溃。
                errors="replace",
                env=child_env,
            )
        except FileNotFoundError as exc:
            # 环境级失败（可执行缺失）必须是清晰红灯 + 非0退出，而不是裸 traceback 崩溃。
            # 不隐藏失败原则不变：success=False，遇红即停，报告照常落盘。
            tail = f"命令不存在：{check.command[0]}（{exc}）"
            print(tail)
            results.append({
                "name": check.name,
                "success": False,
                "returncode": 127,
                "duration_seconds": round(time.perf_counter() - start, 2),
                "tail": tail,
            })
            break
        except subprocess.TimeoutExpired:
            tail = f"超时（{check.timeout_seconds}s）：" + " ".join(check.command)
            print(tail)
            results.append({
                "name": check.name,
                "success": False,
                "returncode": 124,
                "duration_seconds": round(time.perf_counter() - start, 2),
                "tail": tail,
            })
            break
        duration = round(time.perf_counter() - start, 2)
        output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        tail = "\n".join(output.splitlines()[-40:])
        print(tail)
        result = {
            "name": check.name,
            "success": proc.returncode == 0,
            "returncode": proc.returncode,
            "duration_seconds": duration,
            "tail": tail,
        }
        results.append(result)
        if proc.returncode != 0:
            break

    report_dir = PROJECT_ROOT / "code_fix_report"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "regression_gate_last_run.json"
    report_path.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=2), encoding="utf-8")

    failed = [item for item in results if not item["success"]]
    if failed:
        print(f"\n总闸失败：{failed[0]['name']}，报告：{report_path}")
        return 1
    print(f"\n总闸通过，报告：{report_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="筱溪回归防线总闸")
    parser.add_argument("--list-json", action="store_true", help="只输出检查计划 JSON，不执行")
    args = parser.parse_args()
    if args.list_json:
        list_json()
        return 0
    return run_checks()


if __name__ == "__main__":
    # compat_20261012：GBK 控制台 Unicode 符号防崩（对等 regression_asset_contract_engine）
    import contextlib
    import sys as _sys
    for _stream in (_sys.stdout, _sys.stderr):
        with contextlib.suppress(Exception):
            _stream.reconfigure(errors="replace")
    raise SystemExit(main())
