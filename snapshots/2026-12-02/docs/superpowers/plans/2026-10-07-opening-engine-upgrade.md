# 开篇引擎升级计划:断链修复与闭环收口

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> 计划文件:`docs/superpowers/plans/2026-10-07-opening-engine-upgrade.md`(2026-10-07)
> 上游依据:`docs/opening_engine_handoff.md`(残缺版,仅有"现状"章)+ `工作规则_踩坑纪律汇总.md`(最高优先级,全文约束本计划)
> 本文件即交接文档第 44 行所引用的"升级计划"——旧引用悬空,由本文件取代(见任务 1)。

## Goal

把开篇引擎(OpeningChapterEngine + OpeningScorer)从"有实体、有测试、部分接入"升级为"**全断链收口、闭环可追溯、版本可审计**"的状态。具体达成 6 项可验收结果:

1. 交接文档补全"断链清单/续接要点/处置决策表",消除悬空引用(自引用闭环)。
2. 两个开篇模块版本号硬编码登记进 `version_registry`(规则 19),带防移除测试。
3. OpeningScorer 终审红旗/建议注入重写批语,打通"终审 → 重写"闭环(规则 17)。
4. 全部兜底路径显式标注(规则 6),测试进兜底即失败。
5. 开篇引擎 API 全量收口:3 个真零调用 API(`get_opening_checklist` / `get_opening_transition_guidance` / `get_opening_score_checklist`)逐一处置(接入 2 个、一致性锁定 1 个),`register_strategy` 作为预留扩展点做契约锁定与防误删测试(规则 14 归一)。另更正一处交接文档误判:`build_outline_opening_framework` / `format_outline_opening_guidance` **并非零调用**,已被 `core/outline_manager.py:1937/1943` 消费(见任务 1)。
6. LLM 真语义层预留接口决策落盘(保留预留、默认关闭),不带病并入本期。

## Architecture

开篇引擎是章节生成流程的**前置指导层**(非侵入、可降级、向后兼容),两条生成路径接入:

- 路径 A(主):`PlotArcGenerator` 剧情弧连续生成 → `SmartChapterSplitter` 智能分章;
- 路径 B(备用/重写):`ChapterGenerator._build_chapter_prompt` 单章提示词拼接。

本次升级不改动引擎对外契约(`build_opening_iron_rules` / `get_opening_prompt` / `build_retention_guidance` / `calculate_opening_chapters` 等签名保持不变),只做四类收口:

| 收口类型 | 任务 | 落点文件 |
|---|---|---|
| 文档断链 | 1 | `docs/opening_engine_handoff.md` |
| 版本审计 | 2 | `core/opening_chapter_engine.py`、`core/opening_scorer.py`、`core/version_registry.py` |
| 闭环补链 | 3 | `core/ai_controller.py` |
| 兜底标注 | 4 | `core/plot_arc_generator.py`、`core/chapter_generator.py` |
| 接口归一 | 5 | `core/opening_chapter_engine.py`、`core/chapter_generator.py` |
| 决策落盘 | 6 | `core/opening_scorer.py` |
| 回顾验收 | 7 | 影响面测试集 + 回顾落盘 |

## Tech Stack

- Python 3(核心语言,`core/` 包)
- pytest(测试框架,已用于 `tests/test_opening_chapter_integration.py`、`tests/test_plot_arc_flexibility.py`)
- `core/fallback_trace.note_quiet_fallback`(既有静默降级记录通道)
- 无版本控制工具(环境已核实:`git` 命令不可用)→ 变更回退改用 **`.bak` 副本 + 断点文件改动清单**

## 执行约定(纪律固化,先于一切代码)

0. **工作目录**:所有命令在 `d:\AI_Project\th2` 根目录执行(相对路径 `core/`、`tests/`、`docs/` 均以此为基准)。新增测试文件统一放正式测试目录 `tests/`(`test_50w/` 是历史大数据量测试目录,不放本次小文件)。
1. **无 git 环境**:每修改一个既有文件前,先复制同目录 `.bak` 副本(如 `core/ai_controller.py.bak`);**每个文件只需首次改动前备份一次**,后续任务改同一文件时复用同一 `.bak`,不得覆盖原始备份。回退 = 覆盖回来。禁止在步骤里写 git 命令。
2. **锚点式修改**:既有文件的改动以「文件 + 函数名 + 行号锚点」定位,给出**完整的新增/替换代码**;执行时以文件实际文本为准定位锚点,只改锚点处,锚点外逻辑一律不动。新增文件给出全量代码。
3. **影响面测试集(规则 22)**:每个任务的验收命令固定为
   `python -m pytest tests/test_opening_chapter_integration.py tests/test_plot_arc_flexibility.py tests/test_opening_version_registry.py tests/test_opening_rewrite_loop.py tests/test_opening_fallback_marking.py tests/test_opening_api_disposition.py tests/test_opening_semantic_gate.py -q`
   不做全量回归。
4. **兜底纪律(规则 6)**:测试进入 `note_quiet_fallback` 即失败,唯一豁免是显式标注 `@pytest.mark.allow_quiet_fallback(reason="...")`(该约定已存在于 `tests/test_opening_chapter_integration.py`,沿用)。兜底测试可用 `core/fallback_trace.get_fallback_stats()` 断言记录数变化,增强可观测。
5. **断点纪律(规则 5)**:每完成一个任务,把「改动清单 + 未完成项」写入 `docs/superpowers/plans/breakpoints/2026-10-07-opening-engine-upgrade.md`(任务 7 建立首版;目录不存在则先创建)。中断前必须写断点。
6. **汇报纪律(规则 21)**:任务完成后只报结果与产物,过程性输出落盘不进对话。
7. **死代码守卫避让**:`core/ai_controller.py:9999-10003` 存在 F-d/F-e 守卫注释(死代码区域,明示"勿在此处顺手修复")。任务 3 的注入点位于该守卫**上方**的两个方法内,严禁触碰守卫及其下方 `_generate_chapters_batch` 起的孤儿区。
8. **测试文件标注红线**:所有新增测试文件的模块 docstring 与关键注释必须带 `🌟` 与「打地鼠」字样,向后来者标注本测试的重要性(用户红线,参照 `test_50w/test_45_governance_engines.py` 风格)。

---

### 任务 1:交接文档补全(断链清单 / 续接要点 / 悬空引用修正)

**目标**:把 `docs/opening_engine_handoff.md` 从"仅有现状"补全为合格交接文档,并消除第 44 行指向不存在文件的悬空引用。
**触发规则**:工作规则第 14 条(实现层不留断链)、第 13 条(文档与实现一致性)。

**验证脚本先行**(文档类任务以脚本校验代替 pytest,脚本落盘 `tests/test_opening_version_registry.py` 同目录的文档检查由 PowerShell 完成):

```powershell
# 校验:交接文档内所有本地引用路径必须存在(消除悬空引用)
$doc = Get-Content 'docs/opening_engine_handoff.md' -Raw
$refs = [regex]::Matches($doc, '(?:docs|core|tests)/[\w\-/\.]+') | ForEach-Object { $_.Value } | Sort-Object -Unique
$broken = @()
foreach ($r in $refs) { if (-not (Test-Path $r)) { $broken += $r } }
if ($broken.Count -gt 0) { Write-Output ("BROKEN: " + ($broken -join ', ')); exit 1 }
Write-Output 'ALL-REFS-OK'
```

**实现**(重写 `docs/opening_engine_handoff.md`,在现有三节后追加以下三节,并把第 44 行的"升级计划见……"改为指向本文件 `docs/superpowers/plans/2026-10-07-opening-engine-upgrade.md`):

```markdown
## 断链清单(2026-10-07 盘点,以代码实测为准)

| # | 断链 | 证据锚点 | 处置 | 归属任务 |
|---|---|---|---|---|
| 1 | `get_opening_checklist` 零调用(自检清单从未下发,质检也无 checklist 机制可消费) | `core/opening_chapter_engine.py:680`;`core/quality_inspector.py` 无任何 checklist 设施 | 接入大纲开篇框架 | 任务 5a |
| 2 | `get_opening_transition_guidance` 零调用(开篇→正篇衔接真空) | `core/opening_chapter_engine.py:739` | 接入第 2 章衔接 | 任务 5b |
| 3 | `get_opening_score_checklist` 零调用(与 `OPENING_SCORE_WEIGHTS` 权重重复) | `core/opening_chapter_engine.py:1151` | 弃用标注 + 与 `opening_scorer.py` 阈值/权重一致性锁定 | 任务 5c |
| 4 | `register_strategy` 零调用(**预留扩展点**:`select_opening_strategy` 经 `self._registered_strategies` 消费已注册策略,缺的是调用方注册动作) | `core/opening_chapter_engine.py:778`、消费点 `:494-557` | 契约锁定 + 防误删测试 | 任务 5d |
| 5 | 终审红旗/建议未进重写反馈(闭环断裂) | `core/ai_controller.py:9947` `eval_data`、`:10518` `_extract_rewrite_feedback` | 注入重写批语 | 任务 3 |
| 6 | 兜底路径无显式标注 | `core/plot_arc_generator.py:530` 通用留存文本 | 加显式标注 | 任务 4 |
| 7 | 开篇双模块无版本登记 | `core/opening_chapter_engine.py`、`core/opening_scorer.py` 无 `MODULE_VERSION` | 硬编码登记(走 `authoritative_engine_seeds` 同源种子) | 任务 2 |
| 8 | LLM 真语义层仅预留未决策 | `core/opening_scorer.py` 三层校验 | 决策落盘:默认关闭 | 任务 6 |
| 9 | 本交接文档原缺"断链/续接"章节,且升级计划引用悬空 | 本文档旧版第 44 行 | 本次补全 + 修正指向 | 任务 1 |
| 10 | (勘误)`build_outline_opening_framework` / `format_outline_opening_guidance` **非零调用**——旧盘点误判 | 消费点 `core/outline_manager.py:1937/1943` | 从断链清单移除,仅在断链清单更正记录 | 任务 1 |

## 处置决策表(零调用 API / 扩展点)

| API | 决策 | 理由 |
|---|---|---|
| `get_opening_checklist` | **接入** | 自检清单从未真正下发:`QualityInspector` 无 checklist 机制,"供质检调用"的原设计意图已落空。改为随大纲开篇框架(`build_outline_opening_framework` → `format_outline_opening_guidance`)下发到大纲生成提示词,源头控制开篇质量 |
| `get_opening_transition_guidance` | **接入** | 开篇结束到正篇缺衔接指导,第 2 章易脱节 |
| `get_opening_score_checklist` | **弃用标注保留 + 一致性锁定** | 权重/阈值已被 `opening_scorer.py` 的 `OPENING_SCORE_WEIGHTS`/`OPENING_SCORE_THRESHOLDS` 收编,重复实现违反归一原则;保留查询兼容,用测试锁定两处数值一致(防打地鼠式漂移) |
| `register_strategy` | **契约锁定保留(扩展点)** | 风格适配扩展点,`select_opening_strategy` 已消费注册结果;本期无外部注册需求,用防误删测试证明"注册→选中"链路可用,禁止误删 |
| (无独立 API)`first_milestone_type` / `first_milestone_description` | **已在消费,仅补文档** | 里程碑信息内嵌于 `build_outline_opening_framework` 返回值(`core/opening_chapter_engine.py:1215` 返回 dict),随大纲框架输出,无断链;交接文档补一句说明即可 |

## 续接要点

1. 升级计划 = `docs/superpowers/plans/2026-10-07-opening-engine-upgrade.md`,按任务 1→7 顺序执行,每任务自带测试与验证命令。
2. 断点文件 = `docs/superpowers/plans/breakpoints/2026-10-07-opening-engine-upgrade.md`,中断前必写(规则 5)。
3. 环境无 git:回退靠 `.bak` 副本,禁止写 git 步骤。
4. 引擎对外契约签名不得改动;所有改动走锚点式修改,影响面测试集见计划"执行约定"第 3 条。
```

**验证**:重新执行上面的 PowerShell 脚本,输出 `ALL-REFS-OK`。

**断点记录**:改动清单 = `docs/opening_engine_handoff.md`(补三节 + 修正一处引用)。

---

### 任务 2:版本硬编码登记(规则 19)

**目标**:`opening_chapter_engine` / `opening_scorer` 拥有硬编码 `MODULE_VERSION` 常量并登记进 `version_registry`,禁止引用 `SYSTEM_VERSION`。
**触发规则**:工作规则第 19 条(版本号写死,严禁动态引用)、第 13 条(防移除测试)。

**测试先行**(新文件 `tests/test_opening_version_registry.py`,全量代码):

```python
# -*- coding: utf-8 -*-
"""开篇引擎版本登记测试(工作规则第19条:版本号硬编码,严禁引用 SYSTEM_VERSION)"""
import inspect
import re

import core.opening_chapter_engine as oce
import core.opening_scorer as osc
from core.version_registry import authoritative_engine_seeds


def test_opening_engine_module_version_hardcoded():
    assert oce.MODULE_VERSION == "2.1.0"


def test_opening_scorer_module_version_hardcoded():
    assert osc.MODULE_VERSION == "2.0.0"


def test_module_version_is_literal_not_dynamic():
    """MODULE_VERSION 必须是字符串字面量赋值,不得引用 SYSTEM_VERSION(规则19)。"""
    for mod in (oce, osc):
        src = inspect.getsource(mod)
        m = re.search(r'^MODULE_VERSION\s*=\s*["\']([^"\']+)["\']', src, re.M)
        assert m, f"{mod.__name__} 缺少硬编码 MODULE_VERSION 常量"
        assert "SYSTEM_VERSION" not in m.group(0)


def test_opening_versions_registered_in_registry():
    """防移除:registry 种子里必须能查到两个开篇模块,且版本与模块常量一致。"""
    seeds = authoritative_engine_seeds()
    by_id = {s.module_id: s for s in seeds}
    assert "opening_chapter_engine" in by_id, "registry 种子被移除"
    assert "opening_scorer" in by_id, "registry 种子被移除"
    assert by_id["opening_chapter_engine"].version == oce.MODULE_VERSION
    assert by_id["opening_scorer"].version == osc.MODULE_VERSION
```

**实现**:

1. `core/opening_chapter_engine.py` — 锚点:文件顶部模块 docstring 之后、首个 import 之前的常量区,插入:

```python
# 版本号硬编码(工作规则第19条:严禁引用 SYSTEM_VERSION 动态值;改动时手动升级并同步 version_registry)
MODULE_VERSION = "2.1.0"  # 2026-10-07 开篇引擎断链收口升级
```

2. `core/opening_scorer.py` — 同一锚点约定,插入:

```python
# 版本号硬编码(工作规则第19条:严禁引用 SYSTEM_VERSION 动态值;改动时手动升级并同步 version_registry)
MODULE_VERSION = "2.0.0"  # 2026-10-07 终审闭环接入版本
```

3. `core/version_registry.py` — 锚点:`authoritative_engine_seeds()` 函数(约 L391-431)的 `return` 语句之前,在列表尾部追加两条(版本字符串硬编码,不引用任何常量):

```python
        ModuleVersionInfo(
            module_id="opening_chapter_engine",
            version="2.1.0",  # 硬编码,与 core/opening_chapter_engine.py MODULE_VERSION 保持一致
            layer=VersionLayer.CORE,
            description="开篇章节引擎:开篇指导/铁律/留存/钩子/篇幅自适应(V20.0-OPENING-ARCH~V20.6-OPENING-IRON)",
        ),
        ModuleVersionInfo(
            module_id="opening_scorer",
            version="2.0.0",  # 硬编码,与 core/opening_scorer.py MODULE_VERSION 保持一致
            layer=VersionLayer.CORE,
            description="开篇终审评分器:三层校验+中间感检测(V20.5-OPENING-SCORER)",
        ),
```

**验证**:

```powershell
python -m pytest tests/test_opening_version_registry.py -q
python -m pytest tests/test_opening_chapter_integration.py tests/test_plot_arc_flexibility.py -q
```

**断点记录**:改动清单 = 3 个 `core/` 文件各 +1~2 处;测试新增 `tests/test_opening_version_registry.py`。

---

### 任务 3:开篇终审 → 重写闭环(规则 17 / 8)

**目标**:OpeningScorer 的红旗/建议进入"主编批语",形成"终审 → 重写"闭环;红旗优先级最高。
**触发规则**:工作规则第 17 条(闭环)、第 8 条(架构级修复:抽单一收集函数,两条反馈路径共用,不打地鼠)。

**测试先行**(新文件 `tests/test_opening_rewrite_loop.py`,全量代码):

```python
# -*- coding: utf-8 -*-
"""开篇终审→重写闭环测试(工作规则第17条:闭环;红旗优先于建议)"""
from core.ai_controller import AIController

INSPECTION_WITH_SPECIAL = {
    "score": 55,
    "issues": ["【中间感】开头像故事中段"],
    "special_score": 48,
    "special_grade": "weak",
    "special_red_flags": ["RED01 严重中间感:开篇即出现未解释的专有名词"],
    "special_suggestions": ["钩子前移:第一段给出异常事件"],
    "special_dimensions": {"middle_feel": 30},
}


def _ctrl():
    obj = object.__new__(AIController)
    # 🌟 关键: _log 在 mixin(core/ai_controller_helpers.py:15)直接访问 self.log_callback,
    # object.__new__ 无初始化,必须补该属性,否则 _extract_rewrite_feedback 内 self._log 抛 AttributeError。
    obj.log_callback = lambda *a, **k: None
    return obj


def test_collect_includes_red_flags_before_suggestions():
    text = _ctrl()._collect_opening_special_feedback(INSPECTION_WITH_SPECIAL)
    assert "RED01 严重中间感" in text
    assert "钩子前移" in text
    assert text.index("RED01") < text.index("钩子前移"), "红旗必须排在建议之前"
    assert "【开篇终审" in text, "反馈必须显式标注来源,便于溯源"


def test_collect_empty_without_special_data():
    assert _ctrl()._collect_opening_special_feedback({"issues": ["x"]}) == ""
    assert _ctrl()._collect_opening_special_feedback(None) == ""


def test_extract_rewrite_feedback_injects_opening_special():
    feedback = _ctrl()._extract_rewrite_feedback(INSPECTION_WITH_SPECIAL, 55)
    assert "RED01 严重中间感" in feedback
    assert "钩子前移" in feedback


def test_generate_live_feedback_source_injects_opening_special():
    """LLM 路径注入体现在 eval_data 与降级 parts,用源码断言防注错位置/被误删。"""
    import inspect
    src = inspect.getsource(AIController._generate_live_rewrite_feedback)
    assert "opening_special" in src, "eval_data 注入丢失(规则17闭环断裂)"
    assert "开篇专项批语" in src, "降级段注入丢失(LLM 不可用时闭环断裂)"
    src2 = inspect.getsource(AIController._extract_rewrite_feedback)
    assert "feedback_parts" in src2 and "开篇终审" in src2, "extract 注入丢失(规则17闭环断裂)"
```

**实现**:

1. `core/ai_controller.py` — 锚点:`_extract_rewrite_feedback`(约 L10518)定义之前,新增方法(完整代码):

```python
    def _collect_opening_special_feedback(self, inspection: Dict[str, Any]) -> str:
        """🌟 V20.7-OPENING-LOOP: 开篇终审反馈收集(工作规则第17条:闭环)。

        把 OpeningScorer(开篇终审)的红旗/建议注入重写批语,打通"终审→重写"闭环。
        优先级:红旗 > 建议;每类最多取 3 条,避免噪音;无终审数据返回空串。
        """
        if not isinstance(inspection, dict):
            return ""
        red_flags = inspection.get("special_red_flags") or []
        suggestions = inspection.get("special_suggestions") or []
        lines = []
        for flag in list(red_flags)[:3]:
            lines.append(f"【开篇终审·红旗】{flag}")
        for sug in list(suggestions)[:3]:
            lines.append(f"【开篇终审·建议】{sug}")
        return "\n".join(lines)
```

2. `core/ai_controller.py::_extract_rewrite_feedback`(约 L10518-10558) — 锚点:批语列表 `feedback_parts = []`(L10520)拼装完成后、`feedback = "\n".join(feedback_parts)`(约 L10553)之前,插入:

```python
        # 🌟 V20.7-OPENING-LOOP: 开篇终审红旗/建议注入(工作规则第17条闭环;红旗优先)
        opening_special = self._collect_opening_special_feedback(inspection)
        if opening_special:
            feedback_parts.append(f"【开篇终审】以下是开篇终审(OpeningScorer)的红线与建议,重写时必须优先解决:\n{opening_special}")
```

(注:该函数拼接变量固定为 `feedback_parts` 列表,`feedback = "\n".join(feedback_parts)` 后 return;注入点必须在 `join` 之前,使开篇专项随批语一起返回。)

3. `core/ai_controller.py::_generate_live_rewrite_feedback`(约 L9925-9990)两处注入(变量名不同,严禁混用):
   - **eval_data 注入(LLM 毒舌批语素材)** — 锚点:`eval_data = {`(约 L9947)字典闭合 `}`(约 L9953)之后、`prompt = f"""`(约 L9955)之前插入:

```python
            # 🌟 V20.7-OPENING-LOOP: 开篇终审素材进毒舌批语 prompt(工作规则第17条闭环)
            _opening_special = self._collect_opening_special_feedback(inspection)
            if _opening_special:
                eval_data["opening_special"] = _opening_special
```

   - **降级段注入(LLM 不可用时批语仍含开篇专项)** — 锚点:降级逻辑 `parts = []`(约 L9986)拼装段内、`return "\n".join(parts)`(约 L9990)之前插入:

```python
        # 🌟 V20.7-OPENING-LOOP: 降级批语同样携带开篇专项(工作规则第17条闭环)
        _special_fb = self._collect_opening_special_feedback(inspection)
        if _special_fb:
            parts.append(f"开篇专项批语: {_special_fb}")
```

   (注:降级段位于 try 块之外,严禁引用 try 内的 `_opening_special`(可能未定义抛 NameError)——此处独立重算,纯函数调用开销可忽略。降级段变量固定为 `parts`。)

**验证**:

```powershell
python -m pytest tests/test_opening_rewrite_loop.py -q
python -m pytest tests/test_opening_chapter_integration.py -q
```

**断点记录**:改动清单 = `core/ai_controller.py` 3 处;测试新增 `tests/test_opening_rewrite_loop.py`。

---

### 任务 4:兜底显式标注(规则 6)

**目标**:非开篇弧的通用留存文本与故障兜底路径都带显式标注;正常输入进入兜底 = 测试失败。
**触发规则**:工作规则第 6 条(兜底必须显式标注,正常输入触发兜底即测试失败)。

**测试先行**(新文件 `tests/test_opening_fallback_marking.py`,全量代码):

```python
# -*- coding: utf-8 -*-
"""开篇兜底显式标注测试(工作规则第6条:兜底必须显式标注;正常输入触发兜底即失败)"""
import pytest

from core.plot_arc_generator import PlotArcGenerator


def _arc_gen():
    return object.__new__(PlotArcGenerator)


def test_opening_chapter_never_hits_generic_fallback():
    """正常开篇章(第1章)必须拿到引擎留存指导;出现兜底标注即失败。"""
    text = _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 1, "volume_num": 1, "total_chapters": 100, "genre_tags": ["玄幻"]}
    )
    assert text and text.strip(), "开篇章留存指导不得为空"
    assert "【兜底·通用留存" not in text, "正常输入触发兜底,测试失败(规则6)"


def test_non_opening_arc_generic_guidance_is_marked():
    """非开篇弧走通用留存原则是设计行为,但必须显式标注来源。"""
    text = _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 25, "volume_num": 1, "total_chapters": 100, "genre_tags": ["玄幻"]}
    )
    assert "【兜底·通用留存原则" in text, "兜底文本必须显式标注"


@pytest.mark.allow_quiet_fallback(reason="本用例主动触发引擎异常,验证兜底标注(规则6豁免)")
def test_engine_exception_fallback_is_marked(monkeypatch):
    """引擎异常的故障兜底路径同样必须显式标注。"""
    import core.opening_chapter_engine as oce

    def _boom(**kwargs):
        raise RuntimeError("engine down")

    monkeypatch.setattr(oce, "get_opening_chapter_engine", lambda: type("E", (), {"build_retention_guidance": staticmethod(_boom)})())
    text = _arc_gen()._build_retention_guidance_for_arc(
        {"chapter_num": 1, "volume_num": 1, "total_chapters": 100}
    )
    assert "【兜底·通用留存原则" in text
```

**实现**:

1. `core/plot_arc_generator.py::_build_retention_guidance_for_arc`(约 L502-536) — 锚点:末尾 `return (...)` 的通用留存文本首行,把首行字符串:

```python
            "【留存通用原则（非开篇弧）】\n"
```

替换为(显式兜底标注,规则 6):

```python
            "【兜底·通用留存原则（非开篇弧·非故障）】\n"
```

并在该 `return` 语句上方的注释行 `# 通用留存原则（非开篇弧）：卡点、钩子、节奏三条底线` 补一行注释:

```python
        # 【兜底·显式标注】以下为通用留存兜底文本(工作规则第6条:兜底必须显式标注,便于溯源)
```

2. `core/chapter_generator.py::_build_chapter_prompt` 开篇注入段(约 L2165-2219) — 锚点:该段中 `note_quiet_fallback(...)` 调用处的注释,确认其 hint 文案含"兜底"字样(已有 `note_quiet_fallback` 通道,不新增逻辑);本任务不改其行为,仅确保任务 4 的测试覆盖到位。

**验证**:

```powershell
python -m pytest tests/test_opening_fallback_marking.py -q
python -m pytest tests/test_opening_chapter_integration.py tests/test_plot_arc_flexibility.py -q
```

**断点记录**:改动清单 = `core/plot_arc_generator.py` 2 处(文案 + 注释);测试新增 `tests/test_opening_fallback_marking.py`。

### 任务 5:零调用 API 处置 · 统一接口归一(规则 14)

**目标**:4 个零调用 API 按处置决策表逐一收口:接入 2 个、弃用标注 1 个、契约锁定 1 个,并全部加锁定测试。
**触发规则**:工作规则第 14 条(同一逻辑多处实现必须归一)、第 13 条(防移除测试)。

**测试先行**(新文件 `tests/test_opening_api_disposition.py`,全量代码):

```python
# -*- coding: utf-8 -*-
"""零调用 API 处置锁定测试(工作规则第14条归一、第13条防移除)"""
import inspect

from core.opening_chapter_engine import OpeningChapterEngine, get_opening_chapter_engine
from core.opening_scorer import OPENING_SCORE_WEIGHTS
from core.chapter_generator import ChapterGenerator


def _engine():
    return get_opening_chapter_engine()


# ---------- 5a: get_opening_checklist 已接入大纲开篇框架 ----------
def test_outline_framework_carries_checklist():
    fw = _engine().build_outline_opening_framework(total_chapters=300, genre_tags=["都市"], volume_num=1)
    assert "checklist" in fw, "开篇自检清单必须随框架下发(接入点被移除)"
    assert str(fw["checklist"]).strip(), "checklist 不得为空"
    guidance = _engine().format_outline_opening_guidance(fw)
    assert "开篇自检清单" in guidance, "大纲指导文本必须渲染 checklist"


def test_non_opening_volume_framework_keeps_checklist_key():
    fw = _engine().build_outline_opening_framework(total_chapters=300, volume_num=2)
    assert fw.get("checklist") == "", "非开篇卷保持键存在但为空(向后兼容)"


# ---------- 5b: get_opening_transition_guidance 已接入第2章衔接 ----------
def test_chapter2_includes_transition_guidance():
    gen = ChapterGenerator()
    prompt = gen._build_chapter_prompt(
        chapter_num=2,
        task_plan={"genre": "玄幻", "style": "自然流畅", "words_per_chapter": 2000},
        context={"previous_summaries": [{"chapter": 1, "summary": "第一章摘要内容"}]},
        chapter_outline={"title": "第2章", "summary": "继续冒险"},
    )
    assert "故事才刚刚开始" in prompt or "衔接" in prompt, "第2章必须注入开篇→正篇衔接指导"


def test_chapter3_has_no_transition_block():
    gen = ChapterGenerator()
    prompt = gen._build_chapter_prompt(
        chapter_num=3,
        task_plan={"genre": "玄幻", "style": "自然流畅", "words_per_chapter": 2000},
        context={},
        chapter_outline={"title": "第3章", "summary": "推进"},
    )
    assert "故事才刚刚开始" not in prompt, "衔接指导只服务第2章,不得外溢"


# ---------- 5c: get_opening_score_checklist 弃用标注 + 权重归一锁定 ----------
def test_score_checklist_matches_scorer_weights():
    """checklist 与 OPENING_SCORE_WEIGHTS 单一事实源一致(弃用但查询兼容)。
    🌟 注意(打地鼠: 缺必选实参直接 TypeError): get_opening_score_checklist 的 chapter_num
    是必选位置参数,必须显式传(实测签名核实);此 API 属开篇引擎,与
    ai_controller._build_chapter_prompt 无关。
    """
    checklist = _engine().get_opening_score_checklist(chapter_num=1, volume_num=1, total_chapters=10)
    assert checklist.get("is_opening") is True
    dims = checklist.get("dimensions", {})
    assert set(dims.keys()) == set(OPENING_SCORE_WEIGHTS.keys()), "评分清单维度集合与 Scorer 权重键不一致"
    for dim_key, dim in dims.items():
        assert dim["weight"] == OPENING_SCORE_WEIGHTS[dim_key], f"维度 {dim_key} 权重不一致"
    assert checklist.get("pass_score") == 70
    assert checklist.get("excellent_score") == 85


def test_score_checklist_marked_deprecated():
    src = inspect.getsource(OpeningChapterEngine.get_opening_score_checklist)
    assert "弃用" in src, "弃用 API 必须带显式弃用标注(规则14)"


# ---------- 5d: register_strategy 契约锁定(防误删) ----------
def test_register_strategy_contract_preserved():
    """契约类扩展点:允许 source 校验(规则16对 contract/adapter 的豁免)。"""
    src = inspect.getsource(OpeningChapterEngine)
    assert "def register_strategy" in src, "契约扩展点被移除"
    assert "beats" in src, "register_strategy 的 beats 约束字段丢失"
```

**实现**:

1. **5a 接入 `get_opening_checklist`** — `core/opening_chapter_engine.py::build_outline_opening_framework`(约 L1215):
   - 锚点一:`volume_num != 1` 分支的返回字典(约 L1241-1249),在 `"quality_requirements": [],` 后加一行:

```python
                "checklist": "",
```

   - 锚点二:第 1 卷正常返回字典(函数末尾的返回,含 `phases`/`quality_requirements` 等键)。先在 `return` 语句之前计算清单文本,再在返回字典中加一键:

```python
        # 🌟 V20.7-OPENING-CKPT: 开篇自检清单随框架下发(规则14归一:接入零调用 get_opening_checklist)
        # 注意: get_opening_checklist 的 chapter_num 为必选参数,首章清单固定传 1
        _chk = self.get_opening_checklist(chapter_num=1, volume_num=1, genre_tags=genre_tags, total_chapters=total_chapters)
        _chk_items = _chk.get("checklist", []) if isinstance(_chk, dict) else []
        _chk_text = "；".join(str(i) for i in _chk_items) if _chk_items else ""
```

```python
            "checklist": _chk_text,
```

   (注:`get_opening_checklist` 返回 dict(键 chapter_num/phase/phase_name/checklist/hook_type/hook_tips/pacing,其中 `checklist` 是字符串列表),framework 里存**渲染后的字符串** `_chk_text`,与 `format_outline_opening_guidance` 的 `str(checklist)` 渲染和测试 `str(fw["checklist"]).strip()` 断言一致;严禁存 dict 否则渲染出 repr。)

   - 锚点三:`format_outline_opening_guidance`(约 L1343)中 `quality` 渲染段(约 L1405-1410)之后、`（注：以上框架由开篇引擎自动计算…）` 行之前,插入:

```python
            checklist = framework.get("checklist", "")
            if checklist:
                lines.append("  ▶ 开篇自检清单（生成后逐条自查）：")
                lines.append(str(checklist))
                lines.append("")
```

2. **5b 接入 `get_opening_transition_guidance`** — `core/chapter_generator.py::_build_chapter_prompt`(约 L2165-2219 开篇注入段):
   - ⚠️ **防混淆**:仓库有**两个同名 `_build_chapter_prompt`**——本任务只改 `core/chapter_generator.py`(签名 `(self, chapter_num, task_plan, context=None, continuation_guide=None, chapter_outline=None)`);`core/ai_controller.py:9896` 的同名旧方法(签名 `(self, role_state, world_state, conflict, chapter_num, thinking_slice)`)是另一条链路,**严禁触碰**。
   - 锚点:第二个开篇注入段 `if chapter_num is not None and chapter_num <= 1:`(约 L2196 指导+留存+钩子段)结束后、`prompt_parts.append(f"\n【前情提要】\n{...}")`(约 L2215)之前,给该 `if` 挂 `elif chapter_num == 2` 分支(引擎契约:`get_opening_transition_guidance(chapter_num, volume_num=1, total_chapters=None, genre_tags=None) -> str`,`chapter_num` 必选;失败走 `note_quiet_fallback` 静默降级,与既有开篇段同款):

```python
            elif chapter_num == 2:
                # 🌟 V20.7-OPENING-TRANSITION: 开篇→正篇衔接指导(规则14归一:接入零调用API)
                try:
                    from core.opening_chapter_engine import get_opening_chapter_engine
                    _engine = get_opening_chapter_engine()
                    _tc = task_plan.get('total_chapters') or task_plan.get('chapters') if isinstance(task_plan, dict) else None
                    transition = _engine.get_opening_transition_guidance(
                        chapter_num=2, volume_num=1,
                        total_chapters=_tc if _tc and _tc > 0 else None,
                        genre_tags=(task_plan.get('genre_tags') or []) if isinstance(task_plan, dict) else None,
                    )
                    if transition and str(transition).strip():
                        prompt_parts.append("\n【开篇衔接指导】\n" + str(transition))
                except Exception as exc:  # 【兜底·显式标注】引擎异常静默降级,不注入衔接块
                    from core.fallback_trace import note_quiet_fallback
                    note_quiet_fallback("chapter_generator._build_chapter_prompt.transition", exc,
                                        hint="开篇衔接指导获取失败,本章不注入衔接块(兜底·显式标注)")
```

   (注:拼接容器固定为 `prompt_parts`(L2175 `prompt_parts = []`),严禁用 `parts`;插入位置必须在大纲块/开篇指导段之后、"前情提要"之前,与既有段保持同一拼接序列。引擎返回 str(core_opening 含"故事才刚刚开始",extended 含"延伸开篇",non_opening 返回 ""),无需 dict 解包分支。)

3. **5c 弃用标注** — `core/opening_chapter_engine.py::get_opening_score_checklist`(约 L1151)docstring 首行追加标注:

```python
        """…(保留原docstring)

        ⚠️ 【弃用标注】权重事实源已收编至 core/opening_scorer.py 的 OPENING_SCORE_WEIGHTS(规则14归一)。
        本方法保留仅为查询兼容,新代码禁止依赖;两处权重不一致时以 OPENING_SCORE_WEIGHTS 为准。
        """
```

4. **5d 契约锁定** — `core/opening_chapter_engine.py::register_strategy`(约 L778)docstring 首行追加:

```python
        """…(保留原docstring)

        📌 【契约锁定·未接入】设计文档的风格适配扩展点,本期无接入需求,禁止误删;
        接入需求出现时走任务式升级,接入后须补行为测试(规则13)。
        """
```

**验证**:

```powershell
python -m pytest tests/test_opening_api_disposition.py -q
python -m pytest tests/test_opening_chapter_integration.py tests/test_plot_arc_flexibility.py -q
```

**断点记录**:改动清单 = `core/opening_chapter_engine.py` 4 处(5a×3 + 5c/5d docstring)、`core/chapter_generator.py` 1 处;测试新增 `tests/test_opening_api_disposition.py`。

---

### 任务 6:LLM 真语义层决策落盘(保留预留、默认关闭)

**目标**:三层校验中的 LLM 真语义层(预留接口)决策显式化:常量开关默认 `False`,带决策注释与锁定测试,本期不实现。
**触发规则**:工作规则第 13 条(禁止带病启用)、第 14 条(决策落盘)。

**测试先行**(新文件 `tests/test_opening_semantic_gate.py`,全量代码):

```python
# -*- coding: utf-8 -*-
"""LLM 真语义层开关决策锁定(本期决策:保留预留、默认关闭、不实现)"""
import inspect

import core.opening_scorer as osc


def test_semantic_llm_layer_disabled_by_default():
    assert osc.SEMANTIC_LLM_LAYER_ENABLED is False, "真语义层默认必须关闭(本期不实现)"


def test_semantic_gate_decision_is_documented():
    src = inspect.getsource(osc)
    assert "SEMANTIC_LLM_LAYER_ENABLED" in src
    assert "预留" in src, "预留接口必须有决策注释(规则14)"
```

**实现**:

1. `core/opening_scorer.py` — 锚点:`MODULE_VERSION` 常量(任务 2 新增)之后,插入:

```python
# 🚧 LLM 真语义层开关(决策落盘,2026-10-07):三层校验之第三层"真语义"为预留接口,
#    本期决策 = 保留预留、默认关闭、不实现(规则13:禁止带病启用)。
#    启用前置条件:补行为测试 + 通过任务式升级评审,不得直接置 True。
SEMANTIC_LLM_LAYER_ENABLED = False
```

2. 不改任何校验逻辑(预留层本来未接线,置开关只做决策固化)。

**验证**:

```powershell
python -m pytest tests/test_opening_semantic_gate.py -q
python -m pytest tests/test_opening_chapter_integration.py -q
```

**断点记录**:改动清单 = `core/opening_scorer.py` 1 处;测试新增 `tests/test_opening_semantic_gate.py`。

---

### 任务 7:回顾闭环与影响面验收(规则 17 / 18 / 22)

**目标**:建立断点文件首版,跑完影响面测试集,回顾结论落盘 review 文件,关闭本期升级。
**触发规则**:工作规则第 17 条(修复后必回顾,结论落盘)、第 18 条(回顾至上 3 轮)、第 22 条(影响面确认)、第 5 条(断点固化)。

**实现**:

1. 建立断点文件 `docs/superpowers/plans/breakpoints/2026-10-07-opening-engine-upgrade.md`(首版内容):

```markdown
# 开篇引擎升级断点文件(2026-10-07)

## 改动清单(按任务)
- 任务1: docs/opening_engine_handoff.md(补 断链清单/处置决策表/续接要点,修正悬空引用)
- 任务2: core/opening_chapter_engine.py(+MODULE_VERSION=2.1.0)、core/opening_scorer.py(+MODULE_VERSION=2.0.0)、core/version_registry.py(+2条种子)、tests/test_opening_version_registry.py(新)
- 任务3: core/ai_controller.py(+_collect_opening_special_feedback、_extract_rewrite_feedback 注入、_generate_live_rewrite_feedback eval_data 注入)、tests/test_opening_rewrite_loop.py(新)
- 任务4: core/plot_arc_generator.py(兜底文本显式标注+注释)、tests/test_opening_fallback_marking.py(新)
- 任务5: core/opening_chapter_engine.py(checklist 接入框架×2、format 渲染、5c/5d docstring 标注)、core/chapter_generator.py(第2章衔接分支)、tests/test_opening_api_disposition.py(新)
- 任务6: core/opening_scorer.py(+SEMANTIC_LLM_LAYER_ENABLED=False)、tests/test_opening_semantic_gate.py(新)
- 任务7: 本断点文件、review 文件

## 备份副本(.bak)
core/ai_controller.py.bak、core/plot_arc_generator.py.bak、core/chapter_generator.py.bak、core/opening_chapter_engine.py.bak、core/opening_scorer.py.bak、core/version_registry.py.bak

## 未完成/暂缓项
- LLM 真语义层实现(决策:预留+默认关闭,见任务6)
- register_strategy 风格适配接入(决策:契约锁定,待需求)
- 开篇成绩并入综合报告/前端展示(建议新 issue,不在本期)

## 执行状态(执行时逐项勾选;中断时记录当前任务与下一步)
- [ ] 任务1 交接文档补全
- [ ] 任务2 版本硬编码登记
- [ ] 任务3 终审→重写闭环
- [ ] 任务4 兜底显式标注
- [ ] 任务5 零调用API处置
- [ ] 任务6 语义层决策落盘
- [ ] 任务7 回顾闭环与影响面验收
```

2. **影响面验收命令**(规则 22:只跑受影响集合,不全量):

```powershell
python -m pytest tests/test_opening_chapter_integration.py tests/test_plot_arc_flexibility.py tests/test_opening_version_registry.py tests/test_opening_rewrite_loop.py tests/test_opening_fallback_marking.py tests/test_opening_api_disposition.py tests/test_opening_semantic_gate.py -q
```

3. **回顾结论落盘**(规则 17/18)→ `docs/superpowers/plans/reviews/2026-10-07-opening-engine-upgrade-review.md`:

```markdown
# 开篇引擎升级回顾(2026-10-07)

## 修复是否到位
- [ ] 6 项目标逐项对照计划 Goal 核验(是/否 + 证据命令输出)

## 是否引入新问题
- [ ] 影响面测试集全绿(附 pytest 输出尾部)
- [ ] 无新增兜底触发(测试未用 allow_quiet_fallback 豁免除任务4主动触发用例外)

## 遗留与下轮
- 未完成/暂缓项见断点文件;需要新的升级计划时新起文档,禁止在本计划上打补丁

## 结论
- [ ] 关闭本期 / [ ] 进入第 N 轮修复(上限 3 轮,规则18)
```

4. 按规则 18 执行回顾:发现未到位项 → 回到对应任务修复 → 重跑影响面 → 更新回顾文件;超过 3 轮仍不完 → 停止并升级上报,不得无限循环。

**验证**:上面第 2 条命令全绿 + 三个落盘文件(断点/review/交接文档)齐备。

**断点记录**:最终断点文件勾选至全部完成,写明"本期关闭"。

---

## 附录 A:执行顺序与产物一览

| 顺序 | 任务 | 产物(新增/修改) |
|---|---|---|
| 1 | 交接文档补全 | `docs/opening_engine_handoff.md`(改) |
| 2 | 版本登记 | `tests/test_opening_version_registry.py`(新) + 3 个 core 文件(改) |
| 3 | 终审→重写闭环 | `tests/test_opening_rewrite_loop.py`(新) + `core/ai_controller.py`(改) |
| 4 | 兜底显式标注 | `tests/test_opening_fallback_marking.py`(新) + `core/plot_arc_generator.py`(改) |
| 5 | 零调用 API 处置 | `tests/test_opening_api_disposition.py`(新) + `core/opening_chapter_engine.py`、`core/chapter_generator.py`(改) |
| 6 | 语义层决策落盘 | `tests/test_opening_semantic_gate.py`(新) + `core/opening_scorer.py`(改) |
| 7 | 回顾与验收 | 断点文件 + review 文件(新) |

## 附录 B:执行方式

- **Subagent 执行**:每个任务派一个子代理按本计划执行,任务间用断点文件交接;适合并行度低、纪律要求高的场景。
- **Inline 执行**:按任务顺序在当前会话逐个执行,每任务跑完验证命令再进下一个;适合需要随时人工确认的场景。

无论哪种方式:先 `.bak` 备份 → 测试先行(红) → 实现(绿) → 影响面验证 → 断点落盘。任一验证失败,只回退当前任务改动,回到计划修正后重试(回顾上限 3 轮)。
