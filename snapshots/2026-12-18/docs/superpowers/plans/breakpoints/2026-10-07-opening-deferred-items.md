# 断点：开篇引擎暂缓项落地（2026-10-07）

> 任务来源：`2026-10-07-opening-semantic-llm-layer.md` 续接要点 1/2（用户指令「好的，执行吧」）。
> 新起本文件，不在旧断点打补丁。

## 完成记录

### 1. register_strategy 接入（✅ 2026-10-07）

- **接入设计**：`select_opening_strategy` 新增可选参数 `custom_strategy`（风格适配策略数据，含 `strategy_id` + 非空 `beats` 列表），内部经 `register_strategy` 完成注册后优先于题材匹配被选中（置信度 ≥0.9）；非法数据静默回退题材匹配，不炸链路。为契约扩展点补上**真实调用方**（此前零调用）。
- **改动**：`core/opening_chapter_engine.py::select_opening_strategy`（签名 + 注册块 + 优先选中块，3 处小改）。
- **测试**：`tests/test_opening_strategy_registration.py` 5 条（真实调用方源码锁定 / 注册→选中链路 / 不传零变化 / 非法回退 / 契约锁定同口径）。
- **契约保障**：`tests/test_opening_api_disposition.py` 5d `test_register_strategy_contract_preserved` 保持绿；`register_strategy` 本体未动。

### 2. 开篇成绩并入报告输出（✅ 2026-10-07）

- **接入设计**：`ai_controller._handle_chapter_evaluation` 评估反馈消费第四层终审 `special_*` 六键——`special_score` 非 None 时输出「🌟 开篇专项：X/100（评级）」+ 红旗 top2；无 special 键或 score 为 None 时输出**零变化**（兼容性红线）。
- **改动**：`core/ai_controller.py::_handle_chapter_evaluation`（`_eval_feedback` 拼装后 1 处增量块）。**死区红线未触碰**（`_build_chapter_prompt`、`_fast_extract_explicit_spec` 未动）。
- **测试**：`tests/test_opening_score_report.py` 4 条（并入输出 / 无 special 零变化 / None 不输出空行 / 消费点源码锁定），红相先行确认后转绿。

## 回归记录

- 底线回归（opening 全面）：`tests/test_opening_strategy_registration.py + test_opening_score_report.py + test_opening_api_disposition.py + test_opening_semantic_gate.py + test_opening_version_registry.py + test_opening_semantic_llm.py` = **44/44 绿**。
- 影响面回归（quality/controller/evaluation）：**16/16 绿**。
- 规则 21 只读流程：`core/opening_chapter_engine.py`、`core/ai_controller.py` 解锁→改→**已恢复只读 IsReadOnly=True**。

## 遗留（不在本次范围）

1. （已完成 2026-10-07）`core/__init__.py` 汇点⑥ 4 处 `version=SYSTEM_VERSION` → 硬编码 `"1.39.12"`（规则19），`_xiaoxi_info` update_date 同步 `2026-10-05`；护栏补进 `tests/test_opening_version_registry.py`（锁构造入参+三方同源）；`verify_consistency` 归零，test_45 全绿，已恢复只读。
2. （观察，继承）LLM 真语义层线上实效观察：prompt 口径偏差只迭代 `build_semantic_prompt`。
3. （已完成 2026-10-07）`WritingQualityTracker.record_chapter` 活代码无调用方（质量追踪聚合链路断点）：根因是 `quality_inspector.py` 质检收尾以 `hasattr(wqt, 'record_chapter_quality')` 守卫调用**不存在的方法**，守卫恒 False 静默跳过，导致 record_chapter 零调用方、`get_quality_report()` 恒 idle（`ai_controller` 质量追踪摘要永不显示）。修复：`writing_quality_tracker.py` 新增 `record_chapter_quality(chapter_num, quality_result, task_id)` 结构化入口（提取 overall_score/issues 委托 `record_chapter` 唯一写入口）；`quality_inspector.py` 去掉静默守卫直接调用（方法缺失即抛异常留痕）。红相→绿相护栏 `tests/test_writing_quality_tracker_wiring.py` 3 测试（聚合报告入账/委托 record_chapter/接入点禁静默守卫），tests/ 全量绿，`quality_inspector.py` 已恢复只读。
4. （可选，需用户确认）`doubao/`、`reasoning_logs/`、HTML 报告清理。
5. （已处理 2026-10-07）`tests/test_reconciliation_outline_confirmation.py::test_06_confirm_missing_outline` 红：`assert 5 == 2`。定性为接入点③/④ 收敛权威路径引擎后的测试-日志条数漂移（失败路径契约未变，现按调用点显式 WARN 共 5 条：resolve_project_dir×2 + resolve_outline_paths + 接入点④ 空串声明 + 大纲缺失）。修法：断言从条数计数升级为语义锁定（全 WARN、显式解析失败、"不再写入 invalid_outlines" 契约在场、零静默、账本零写入），未动生产代码。tests/ 全量绿。
