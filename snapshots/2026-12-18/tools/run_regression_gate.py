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
# 2026-12-12：使用仓库内扫描器并显式传项目根，禁止依赖外部会话目录或扫描其他盘。
CARPET_SCANNER = PROJECT_ROOT / "tools" / "carpet_code_scan.py"
# 统一代码质量扫描器（ruff/vulture/radon/bandit），本闸以「基线棘轮」方式接入。
QUALITY_SCANNER = PROJECT_ROOT / "tools" / "code_quality_scan.py"


@dataclass(frozen=True)
class GateCheck:
    name: str
    command: list[str]
    purpose: str
    timeout_seconds: int = 600
    group_id: str = ""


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


def _manifest_checks(python: str) -> list[GateCheck]:
    from regression_manifest_store import command_for, load_manifests

    directory = PROJECT_ROOT / "tests" / "regression_manifests"
    return [
        GateCheck(
            name=group["name"], command=command_for(group, python),
            purpose=group["purpose"], timeout_seconds=group["timeout_seconds"],
        )
        for group in load_manifests(directory)
        if not group.get("after_core_checks", False)
    ]


def _wiring_violations(expected: set[str], executed: list[str]) -> list[str]:
    counts = {group: executed.count(group) for group in expected}
    missing = sorted(group for group in expected if counts[group] == 0)
    duplicate = sorted(group for group in expected if counts[group] > 1)
    unknown = sorted(set(executed) - expected)
    if not (missing or duplicate or unknown):
        return []
    return [f"总闸 manifest 接线失效: 漏接={missing} 重复执行={duplicate} 未知={unknown}"]


def validate_manifest_wiring(checks: list[GateCheck], directory: Path | None = None) -> list[str]:
    """每个 manifest group 必须且只能由总闸执行一次，防止新增分组静默漏跑。"""
    from regression_manifest_store import load_manifests

    manifest_dir = directory or PROJECT_ROOT / "tests" / "regression_manifests"
    expected = {group["group"] for group in load_manifests(manifest_dir)}
    executed = [check.group_id for check in checks if check.group_id]
    problems = _wiring_violations(expected, executed)
    if problems:
        raise RuntimeError(problems[0])
    return []


def _manifest_group(python: str, group_id: str) -> list[GateCheck]:
    from regression_manifest_store import command_for, load_manifests

    directory = PROJECT_ROOT / "tests" / "regression_manifests"
    group = next(item for item in load_manifests(directory) if item["group"] == group_id)
    return [GateCheck(
        name=group["name"], command=command_for(group, python),
        purpose=group["purpose"], timeout_seconds=group["timeout_seconds"],
        group_id=group["group"],
    )]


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
        *_manifest_group(python, "53-concurrency-governance"),
        *_manifest_group(python, "01-group-1"),
        *_manifest_group(python, "02-gui-7-a-b"),
        *_manifest_group(python, "03-p0"),
        *_manifest_group(python, "04-p1a"),
        *_manifest_group(python, "05-p2"),
        *_manifest_group(python, "06-c-genre-p3"),
        *_manifest_group(python, "07-p4"),
        *_manifest_group(python, "08-group-8"),
        *_manifest_group(python, "09-group-9"),
        *_manifest_group(python, "10-group-10"),
        *_manifest_group(python, "11-group-11"),
        *_manifest_group(python, "12-group-12"),
        *_manifest_group(python, "13-group-13"),
        *_manifest_group(python, "14-4-1"),
        *_manifest_group(python, "15-d"),
        *_manifest_group(python, "16-4-2"),
        *_manifest_group(python, "17-a"),
        *_manifest_group(python, "18-b"),
        *_manifest_group(python, "19-c"),
        *_manifest_group(python, "20-e"),
        *_manifest_group(python, "21-group-21"),
        *_manifest_group(python, "22-group-22"),
        *_manifest_group(python, "23-group-23"),
        *_manifest_group(python, "24-group-24"),
        *_manifest_group(python, "25-group-25"),
        *_manifest_group(python, "26-group-26"),
        *_manifest_group(python, "27-group-27"),
        *_manifest_group(python, "28-group-28"),
        # 溯源接入说明（2026-10-18，C1 批2c-i）：SingletonMixin 是单例样板族 DRY 收敛的共享基建，
        # 8 条行为契约 = 35 个 core 站点迁移的零行为变化验收标准（同对象/跨类隔离/per-class 锁/
        # _initialized 预置/并发恰一/reset+旧名别名/继承链 MRO/子类独立槽）。指纹由
        # --update-baseline 显式登记（R5 通道，测量口径扩容非掩盖问题）。
        *_manifest_group(python, "29-singletonmixin"),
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
        *_manifest_group(python, "30-c1-2c-ii-viii"),
        # 溯源接入说明（2026-10-19，B9.5 附加项②）：意图层「非祈使语气下压闸门」契约——
        # 强假设/否定/引用/停止口吻 + 执行意图 → 确定性降级 chat（防"提及即操作"）；
        # 祈使催促不受影响；标记拆分后 is_imperative_command 行为逐字等价。
        # 指纹由 --update-baseline 显式登记（R5 通道，测量口径扩容非掩盖问题）。
        *_manifest_group(python, "31-group-31"),
        # 溯源接入说明（2026-10-19，B9.5 附加项④）：无工程内联文本评估契约——
        # chapter_evaluation 放开 no_project/planned 且解除大纲强依赖；只读意图移出非祈使下压闸门集合；
        # handler 无 target_chapters 时对够长粘贴正文返回 chapter_evaluated，短文本维持原提示。
        *_manifest_group(python, "32-group-32"),
        # 溯源接入说明（2026-10-19，大纲修订增量重构）：原实现把整份大纲+task_plan 灌进
        # 单次 prompt 并要求一次输出 166 章 JSON → 本地 8k/16k 窗口必然溢出 → 修订永远失败，
        # 且失败后仍清空旧大纲（数据破坏）。契约锁定：目标定位 / 只改目标节点 / 非目标章节逐字保留 /
        # 主干修订不动章节 / 失败保留原大纲 / 按批拆分。指纹由 --update-baseline 显式登记（R5 通道）。
        *_manifest_group(python, "33-group-33"),
        # 溯源接入说明（2026-12-03，质量增强线批0）：网文技法知识库 45 条导入 writing_common_sense 表
        # + 写作常识注入通道整段文案契约（原 content[:100]/[:80] 截断废除）+ genre_relations 形态崩溃修复
        # （dict 契约 {题材A_题材B: 分数} 按 list 遍历致 AttributeError 被外层吞掉=注入假正常）。
        # 软约束语义红线（禁硬命令/题材豁免/文案逐字）一并锁定。指纹由 --update-baseline 显式登记（R5 通道）。
        *_manifest_group(python, "34-group-34"),
        # 溯源接入说明（2026-10-05）：E4/E9/E10 三份测试由 E 线对话落盘于 2026-10-04 23:53 ~ 10-05 00:16，
        # 当时未接入本闸 → 契约引擎 R2（反向契约：tests/ 下每个测试文件必须进总闸）+ R5（指纹未登记）
        # 双红。此处补锚定，指纹由 --update-baseline 显式登记（用户红线：新增资产必须溯源接入最根源汇点）。
        *_manifest_group(python, "35-e4"),
        *_manifest_group(python, "36-e9"),
        *_manifest_group(python, "37-e10-usage"),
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
        *_manifest_group(python, "39-pytest"),
        *_manifest_group(python, "39b-pytest"),
        *_manifest_group(python, "39c-pytest"),
        *_manifest_group(python, "39d-pytest"),
        *_manifest_group(python, "54-group-54"),
        # 溯源接入说明（2026-10-17，勿删）：P0~P1c 债务治理专项沉淀的「幻影防线/契约/守卫」测试资产。
        # 病根：这些文件由历次债务治理批次落盘，但从未接入本闸 → 契约引擎 R2（写了不进总闸等于没写）
        # + R5（指纹未登记）双红。此处按治理通道①补锚定，指纹由 --update-baseline 通道②显式登记。
        # 每个测试资产都以字面量成为可溯源锚点；今后新增同类测试文件若不补锚，R2 必红。
        *_manifest_group(python, "40-group-40"),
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
        GateCheck(
            name="文件体积防膨胀守卫",
            command=[python, str(PROJECT_ROOT / "tools" / "file_size_guard.py")],
            purpose="新文件>1200行拦截；基线中>1800行的存量文件禁止增长；普通文件净增>100行需拆职责；特殊文件必须有含原因/负责人/到期日的豁免。",
            timeout_seconds=120,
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
            command=[python, str(CARPET_SCANNER), "--root", str(PROJECT_ROOT)],
            purpose="扫描本项目源码，检查空实现、异常吞掉、风险模式与报告生成。",
        ),
        GateCheck(
            name="故障签名库契约",
            command=[python, str(PROJECT_ROOT / "tools" / "check_fault_signatures.py")],
            purpose="compat_toolset_20261012：故障签名库防清空/空壳化（报错指纹→根因→修复→验证 知识资产契约）。",
        ),
        GateCheck(
            name="配置默认值双向对账",
            command=[python, str(PROJECT_ROOT / "tools" / "config_audit.py")],
            purpose="防止 config.py 新增键未进入启动器默认配置，以及 defaults 残留失效键。",
            timeout_seconds=120,
        ),
        GateCheck(
            name="接口统一防复发检查",
            command=[python, str(PROJECT_ROOT / "tools" / "check_interface_unification.py")],
            purpose="阻断裸 LLM 端点、自制通用 JSON 提取器、已归档桥接与重复模型发现等接口退化。",
            timeout_seconds=120,
        ),
        GateCheck(
            name="写作入口静态契约",
            command=[python, str(PROJECT_ROOT / "tools" / "check_writing_entry_contract.py")],
            purpose="核对写作命令、CLI、GUI 与打包模块是否存在；不替代真实 Tk/EXE 冒烟。",
            timeout_seconds=120,
        ),
        GateCheck(
            name="工具登记与规则漂移审计",
            command=[python, str(PROJECT_ROOT / "tools" / "tool_registry_audit.py")],
            purpose="防止实际工具未登记、文档路径失效和硬编码工具数量漂移；分类信息不代表全部自动运行。",
            timeout_seconds=120,
        ),
        *_manifest_group(python, "52-group-52"),
    ]


def list_json() -> None:
    checks = build_checks()
    validate_manifest_wiring(checks)
    print(json.dumps({"checks": [asdict(check) for check in checks]}, ensure_ascii=False, indent=2))


def _execute_subprocess(check: GateCheck, start: float) -> dict:
    """执行单个闸项的子进程，统一处理 FileNotFoundError / TimeoutExpired。"""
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
            # GI-20261214-051825：Windows 下抑制子进程控制台窗口闪烁（项目统一惯例）。
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except FileNotFoundError as exc:
        # 环境级失败（可执行缺失）必须是清晰红灯 + 非0退出，而不是裸 traceback 崩溃。
        # 不隐藏失败原则不变：success=False，遇红即停，报告照常落盘。
        tail = f"命令不存在：{check.command[0]}（{exc}）"
        print(tail)
        return {
            "name": check.name, "success": False, "returncode": 127,
            "duration_seconds": round(time.perf_counter() - start, 2), "tail": tail,
        }
    except subprocess.TimeoutExpired:
        tail = f"超时（{check.timeout_seconds}s）：" + " ".join(check.command)
        print(tail)
        return {
            "name": check.name, "success": False, "returncode": 124,
            "duration_seconds": round(time.perf_counter() - start, 2), "tail": tail,
        }
    duration = round(time.perf_counter() - start, 2)
    output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    tail = "\n".join(output.splitlines()[-40:])
    print(tail)
    return {
        "name": check.name, "success": proc.returncode == 0,
        "returncode": proc.returncode, "duration_seconds": duration,
        "tail": tail,
    }


def run_checks() -> int:
    checks = build_checks()
    validate_manifest_wiring(checks)
    results = []
    for check in checks:
        if check.name == "carpet 代码扫描" and not CARPET_SCANNER.exists():
            results.append({"name": check.name, "success": False, "returncode": 127,
                            "duration_seconds": 0, "tail": "carpet 扫描脚本不存在"})
            break

        print(f"\n=== {check.name} ===")
        print(f"目的：{check.purpose}")
        print("命令：" + " ".join(check.command))
        result = _execute_subprocess(check, time.perf_counter())
        results.append(result)
        if not result["success"]:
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
            reconfigure = getattr(_stream, "reconfigure", None)
            if callable(reconfigure):
                reconfigure(errors="replace")
    raise SystemExit(main())
