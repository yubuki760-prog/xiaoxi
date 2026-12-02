# 开篇引擎交接文档

交接日期：2026-10-07。本文档面向接手的下一个对话，完整总结开篇引擎（OpeningChapterEngine 及其评分、接入、测试）的现状、断链与续接要点。所有行号基于 2026-10-07 的代码快照，行号会漂移，请以代码锚文本定位。

## 引擎定位与立项背景

开篇引擎解决两个用户问题：筱溪写第一章"给人感觉前面还有内容"（中间感），以及"第一章不知道怎么开始写"。旧实现的病根在 `core/opening_chapter_engine.py` 文件头 L9-16 有完整记录：缺少"建立常态"阶段、只关注首段钩子、LLM 默认假设读者有背景认知、世界观倾倒、缺信息清单检查。

引擎的架构位置是章节生成流程的"前置指导层"——在 ChapterGenerator 写作之前注入系统化开篇指导，与 `ChapterGenerator._build_hook_tension_guidance`、`VolumeKeyNodeEngine.setup_exposition`、`LoreRevelationManager`、`QualityInspector` 协同。设计原则五条：非侵入式、自适应、可扩展（策略注册接口）、向后兼容、极端情况降级为"钩子强化"模式（最后一条目前无显式对应分支）。

版本演进链：V20.0-OPENING-ARCH（引擎本体，结构模板+信息清单+题材策略）→ V20.5-OPENING-BOOST（留存指导+钩子强化）→ V20.5.1（大纲层开篇框架）→ V20.6-OPENING-IRON（开篇五大铁律，立项原因：3500 字详细指导的 LLM 遵循度仅 17%，信息过载等于全部忽略）→ V20.6-OPENING-ARCH 恢复（单章路径接入）→ 剧情弧路径接入（plot_arc_generator 适配层）→ V20.5-OPENING-SCORER（评分终审）。

## 文件地图

| 文件 | 行数 | 职责 |
|---|---|---|
| `core/opening_chapter_engine.py` | 1433 | 引擎本体：结构模板、题材策略、指导文本生成、开篇判定、大纲框架 |
| `core/opening_scorer.py` | 1522 | 开篇质量终审评分：7 维度、三层校验、红旗机制 |
| `tests/test_opening_chapter_integration.py` | 11 测试 | 路径B（单章生成）提示词拼接契约 |
| `tests/test_plot_arc_flexibility.py` | 10 测试（4 个开篇相关） | 路径A（剧情弧）开篇注入契约 |
| `docs/superpowers/plans/2026-10-07-opening-engine-upgrade.md` | — | 升级计划（7 任务，2026-10-07 执行中），断链修复与闭环收口，续接工作按此执行 |

模块级资产：`OPENING_STRUCTURE_TEMPLATES`（3 种开篇结构模板，各 5 beat：`classic_five_act` 经典五段式、`in_media_res` 从中间开始式、`atmospheric_immersion` 氛围沉浸型，L50-189）；`GENRE_OPENING_STRATEGY`（10 题材 → 结构/节奏/信息密度/重点映射，L195-266）；`OPENING_REQUIRED_INFO`（开篇必建信息清单 4 类：人物≥3、世界≥2、基调≥1、钩子≥1，L272-308）；单例工厂 `get_opening_chapter_engine()`（L1428）。

## 能力矩阵（API 全景）

`class OpeningChapterEngine`（L311）公共方法 15 个，分三类：

**判定与规划类**
- `calculate_opening_chapters(total_chapters, genre_tags)` static，L341：篇幅自适应开篇章数，对数曲线 `2.0*ln(total)-1`，题材修正 ±1，钳制 [1,10] 且不超总章数 50%。典型值：5 章短篇→2、20 章→4、100 章→8、500 章→10。
- `is_opening_chapter(chapter_num, volume_num=1, total_chapters=None, genre_tags=None)`，L421：非第 1 卷一律 False。
- `get_opening_phase(...)`，L451：返回 `core_opening`（前 1/3）/ `extended_opening`（后 2/3）/ `non_opening`。
- `select_opening_strategy(genre_tags, chapter_outline=None, volume_summary="")`，L494：题材→策略匹配（精确 0.9 / 包含 0.7 / 默认都市 0.5 置信度）。

**指导文本生成类（返回可直接拼 prompt 的 str，非开篇章返回空串）**
- `build_opening_guidance(chapter_num, volume_num=1, genre_tags=None, chapter_outline=None, volume_outline=None, total_chapters=10)`，L563：核心输出，结构节拍+信息清单+题材重点+五大禁忌；core 阶段注入"读者零认知假设"，extended 阶段注入延伸开篇注意事项。
- `build_retention_guidance(...)`，L802：留存导向——黄金前三段定律（仅第 1 章：第 1 段强钩子、第 2 段认识主角、第 3 段抛小悬念）、段末微型钩子（每 3-5 段）、信息释放节奏（好奇心=未答/已答>1）、章末超级钩子 4 型。仅开篇章返回内容，非首章为空——这一限制被 plot_arc_generator L505 注释明示并以通用留存文本兜底。
- `build_hook_enhancement_guidance(chapter_num, genre_tags=None)`，L897：六大钩子类型+范例、题材适配推荐、六大禁忌、黄金法则（第一句让读者产生"为什么？/然后呢？"）。仅第 1 章返回内容。
- `build_opening_iron_rules(chapter_num, volume_num=1, genre_tags=None, total_chapters=None)`，L988：开篇五大铁律约 800 字强语气版——首段必有钩子（4 类错误变体+6 正确方向）、前三段零设定、绝对不能有中间感（禁"自从…以来/之前就已经…/从那以后…"开头，正确方向"就从'当下'这一刻开始写，读者和主角同时知道发生了什么"）、设定靠做不靠说、章末必留硬悬念。
- `build_outline_opening_framework(total_chapters, genre_tags=None, volume_num=1)`，L1215 + `format_outline_opening_guidance(framework, format_type="outline_prompt")`，L1343：大纲层开篇驱动（阶段划分、首个里程碑类型、5 条设定揭露原则、5 条质量底线）。

**扩展与对齐类**
- `register_strategy(strategy_id, strategy_data)`，L778：策略注册扩展点，需含 `beats` 字段。活代码无调用，属预留扩展 API。
- `get_opening_checklist(...)`，L680 / `get_opening_transition_guidance(...)`，L739 / `get_opening_score_checklist(...)`，L1151：三者活代码零调用（详见断链清单）。其中 `get_opening_transition_guidance` 的 core 版含"故事才刚刚开始"衔接原则（第一章结尾留悬念引子，而非"一个小故事结束了"），历史版本曾被 chapter_generator 消费（旧 L11200），重构后断链。

评分侧 `core/opening_scorer.py` 自称"开篇质量的终审法院"：及格线 70（非 60）、优秀 85，7 维度权重与 `get_opening_score_checklist` 完全一致（钩子强度 20 / 读者认知 20 / 结构完整性 15 / 设定倾倒控制 15 / 中间感排除 15 / 章末悬念 10 / 题材契合 5）。三层校验：规则级（confidence 0.7）、结构级（0.6，识别 anomaly_first / daily_first / conflict_first / mixed 四种开篇结构分别评估）、语义级近似（0.4，只补 issues 不给分，LLM 真语义层是预留接口）。开篇判定复用引擎 `calculate_opening_chapters`（L1360-1362），import 失败保守按前 3 章。内容不足 300 字固定 40 分 fail。

"中间感"专项（15 分，`_score_no_middle_feeling` L669-757）是本引擎的招牌维度，四层检测：回忆/往事模式密度（每千字 >3 扣 7 分）、设定倾倒型中间感（前 20% 出现"这个世界/所谓/制度/境界"≥5 次）、人物关系假设（"还是老样子/和往常一样/他又…"≥2 次，暗示读者已认识这些人）、正面"起点"标志加分（"第一次/从那天起/一切的开始"）。命中强中间感出红旗"读起来像是从故事中间截取的一段"。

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
| 8 | LLM 真语义层仅预留未决策 | `core/opening_scorer.py` 三层校验 | **已闭环(2026-10-07 二期)**:`core/opening_semantic_llm.py` 真语义层实现,`SEMANTIC_LLM_LAYER_ENABLED=True` 默认启用,LLM 全权接管 7 维评分(`check_method="full_ai"`),失败/关闸降级规则近似并显式留痕;详见 `docs/superpowers/specs/2026-10-07-opening-semantic-llm-layer-design.md` | 二期专项 |
| 9 | 本交接文档原缺"断链/续接"章节,且升级计划引用悬空 | 本文档旧版文件地图行 | 本次补全 + 修正指向 | 任务 1 |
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
