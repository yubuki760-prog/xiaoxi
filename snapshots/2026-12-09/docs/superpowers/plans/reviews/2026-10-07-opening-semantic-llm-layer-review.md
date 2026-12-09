# 开篇 LLM 真语义层实现回顾（2026-10-07 二期）

## 问题本身回顾

原缺口：三层校验的第三层「语义层」是**规则近似**（关键词启发式），`check_method` 硬编码 "rule_based"，语义理解能力缺位——被上期列为暂缓项。本质问题不是"缺一个 LLM 调用"，而是**评分质量上限被启发式规则封顶**：语义性缺陷（钩子虚假、认知错位、中段感）只能靠词汇表近似判断。

## 修复是否到位（逐项对照规格核验）

- **真语义层落地**：`core/opening_semantic_llm.py` 三职责（prompt 构造/契约校验/调用收口）独立成模块，方案 B 职责单一 ✅。`opening_scorer.py` 只加调用点+融合分支，未继续膨胀 ✅。
- **LLM 全权接管口径**：7 维分由 LLM 给出、总分按既有权重重算、grade 按阈值表——"分数完全来自 LLM 评分"且评分体系自洽 ✅（集成测试锁定换算公式与总分 76/good）。
- **降级完备性**：调用异常/超时、非 JSON、契约非法三类失败全覆盖，均回退规则近似+显式留痕（issues 标注+`note_quiet_fallback`）✅；留痕单点原则已用源码结构保证（semantic_llm 模块零 fallback 调用）✅。
- **闸门语义**：默认 True + 布尔可切 + 决策注释三锁定（`test_opening_semantic_gate.py` 重写后 3 绿）✅。
- **溯源字段**：`semantic_layer` 覆盖全部出口（full_ai/降级/关闸/短文守卫/`_non_opening_result`）✅。
- **版本登记**：`opening_scorer` 2.1.0 双源同源、`opening_semantic_llm` 1.0.0 新种子、双源一致性测试锁定（单边修改必红）✅；只读文件已恢复 ✅。

## 更深回顾（防打地鼠/兼容性/质量红线）

- **非打地鼠核查**：未在 quality_inspector 旁路另接 LLM（方案 C 已否决），三层校验保持单点收口（规则 14）✅；新增权威条目走 `authoritative_engine_seeds` 同一通道，未另开注册口 ✅。
- **生成质量红线**：评分链路为只读评估，不改写生成内容；prompt 正文截 6000 字不影响生成侧 ✅。
- **兼容性**：`score_opening` 对外签名未动；`quality_inspector` 消费的六键契约（total_score/dimensions/issues/suggestions/red_flags/grade）全部保留，仅**新增** `semantic_layer`/`check_method` 扩展值 ✅；关闸路径与旧行为零差异（锁定测试+集成测试双向验证）✅。
- **测试红线**：降级用例带 `allow_quiet_fallback` 豁免，其余用例兜底监工零触发；影响面 7 文件 54 点全绿 ✅。
- **潜在残留风险**（已知、可接受）：LLM 输出质量依赖 prompt 口径，线上首跑若偏差只迭代 `build_semantic_prompt`（方案 B 预留的低风险迭代面）；60s timeout 在 LLM 服务拥塞时可能拖慢质量检查，但失败快降级不阻塞。

## 结论

第 1 轮即通过（3 轮上限未触及）。原暂缓项「真语义层实现」**闭环**；剩余暂缓项（`register_strategy` 接入、开篇成绩并入报告）见断点文件，需新起计划。
