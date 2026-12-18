
# 架构级引擎接入规则遵循文档
# ====================================
# 🌟 重要说明（给后来者看）：
# 这个文档是架构级引擎接入的规则遵循文档！
# 后来者在新增引擎或者修改引擎时！必须遵循这个文档！
# 不能打地鼠方式解决！必须在最根源的地方接入！
# 不能创建了引擎但是不接入！
# 不能精简省略粗略实现！全局最高原则见 AGENTS.md【最高要求】与《工作规则》第十四节第 51–57 条：原方案受阻须先找保质量平替，缩减小说质量或已确认验收必须经用户明确批准。
# 必须仔细完整的解决！

## 📋 已接入的架构级引擎总结

| 引擎名称 | 接入位置 | 接入方式 | 状态 | 重要性 |
|---------|---------|---------|------|--------|
| **UserConstraintLedger** | `config.py` 第 1556 行 + `ask_ai` 函数第 3876 行 | 自动注入到 system message + 吸收用户约束 | ✅ 已接入 | ⭐⭐⭐⭐⭐ |
| **UnifiedErrorHandler** | `config.py` 文件最后 | 包装器模式 | ✅ 已接入 | ⭐⭐⭐⭐ |
| **ResourceReuseEngine** | `ask_ai` 函数第 3901 行 | 并行判断复用 | ✅ 已接入 | ⭐⭐⭐⭐ |
| **ShutdownManager** | `gui.py` 第 4986 行 | 并行执行关闭流程 | ✅ 已接入 | ⭐⭐⭐ |
| **回归资产契约引擎**<br>`core/regression_asset_contract_engine.py` | `tools/run_regression_gate.py` 第一道闸 + `core_fortress.CRITICAL_CORE_FILES` + `version_registry.authoritative_governance_seeds()` + `register_engines.py` + `core/__init__.py` bootstrap 汇点⑤⑥ | AST 双向契约（总闸声明↔tests/ 完备）+ 反空壳 + conftest 防误删 + 防篡改指纹基线；违规 exit 1 卡死总闸 | ✅ 已接入 | ⭐⭐⭐⭐⭐ |
| **筱溪自有LLM引擎**<br>`core/xiaoxi_engine/` | `core.config.call_ollama_safe`（全系统 LLM 调用唯一出口）+ `core/xiaoxi_engine/pipeline/facade.py` + `core_fortress.CRITICAL_CORE_FILES` + `version_registry.authoritative_engine_seeds()` + `register_engines.py` + `core/__init__.py` bootstrap 汇点⑤⑥ | 双 Provider 传输（Ollama/HTTP OpenAI 兼容直连自建/云端推理）+ 五工序管道收口 + 通用重试退避 + 极端自适应 9 行矩阵 + 密钥脱敏；商业化售卖核心资产（E 段），版本登记走权威引擎种子幂等重放防蒸发 | ✅ 已接入 | ⭐⭐⭐⭐⭐ |
| **章节质量/状态提交与全书审计**<br>`chapter_quality_gateway.py` / `quality_dimension_registry.py` / `chapter_generation_commit.py` / `chapter_state_store.py` / `book_final_audit.py` | `task_executor` + `ai_controller_helpers`（短批次/弧/收尾）+ `book_run_adapter`（BookRun）+ `chapter_persistence_subscriber` + `ai_controller`（终审/导出命令）；接口见 `docs/索引_接口清单.md` 第 8 节 | 统一质量 disposition/L0 白名单；accepted 候选→CAS→正文投影→事件；本地修改防覆盖、损坏隔离/恢复；全书真实章节五类审计与报告。确定性审计覆盖不足标 `partial`，不冒充完整语义终审；跨文件副作用为至少一次 + dirty 补偿 | ✅ 已接入（边界已标注） | ⭐⭐⭐⭐⭐ |

🌟 2026-10-03 追加：回归资产契约引擎（治理专项⑦）。病根=tests/ 44 个回归测试曾被清理工具
连根删除（conftest.py 一并蒸发）而**无任何红灯**，回归总闸 9 项契约空转。该引擎是「测试
资产防线的防线」：测试资产被删/空壳化/脱锚/静默篡改时卡死总闸第一道。新增测试资产后必须
`python -m core.regression_asset_contract_engine --update-baseline` 显式登记指纹；禁止删除
该引擎或将其移出总闸（用户红线：不能打地鼠、新增引擎必须接入最根源汇点、测试进兜底=失败）。

## 🎯 接入规则（必须遵循！）

### 规则1：在最根源的地方接入！
- ❌ 不要在中间环节接入！
- ✅ 要在最根源的地方接入！这样！所有调用都自动接入了！不会有漏网之鱼！
- ✅ 最根源的地方是什么？
  - LLM 调用：`call_ollama_safe` 函数（`config.py`）
  - 用户消息：`AIController.ask_ai`（主入口仍在 `ai_controller.py`；需求路由辅助在 `ai_controller_demand_helpers.py`，ask_ai 前置/温控/意图/评估簇在 `ai_controller_routing_helpers.py`，创建用例在 `project_creation_service.py`，启动/关闭在 `ai_controller_startup_lifecycle.py`，立项/历史设定/规格/大纲辅助分别在 `ai_controller_creation/history/spec/outline_helpers.py`。组件初始化、PSM/历史状态、意图校准、规格反思、聊天设定、大纲恢复、需求/文件动作、章节动作、运行辅助、事件治理与系统接口已分别进入 `ai_controller_*_mixin.py`，无状态辅助在对应 `*_support.py`；旧顶层符号由 `ai_controller.py` 再导出。跨模块接入仍以 `AIController.ask_ai` 为根，禁止在各 helper 另立平行入口）
  - 窗口关闭：`on_closing` 函数（`gui.py`）

### 规则2：不影响原有功能！
- ❌ 不要一下子把原来的逻辑都替换了！那样太冒险了！而且容易出问题！
- ✅ 要做并行！原来的逻辑继续工作！同时！新的引擎也在执行！
- ✅ 比较两个结果！如果不一致！就打日志！方便后续优化！
- ✅ 慢慢替换！不影响原有功能！

### 规则3：不能创建了引擎但是不接入！
- ❌ 不要只是创建引擎文件！然后就不管了！
- ✅ 必须真正接入到系统里！并且！真正参与决策！
- ✅ 不参与决策的引擎！等于没接入！

### 规则4：不能打地鼠方式解决！
- ❌ 不要哪里出问题就单独补哪里！
- ✅ 要从横切层架构角度设计通用引擎！
- ✅ 一个引擎解决一类问题！

### 规则5：兼容性保证！
- ❌ 不要因为修改导致了和前面的功能产生任何兼容性问题！
- ✅ 不影响原有功能！只是增加了一层判断/处理！

## 📝 给后来者的建议

1. **新增引擎时！必须在最根源的地方接入！**
2. **新增引擎时！必须真正参与决策！不能只是打日志！**
3. **新增引擎时！必须做并行！慢慢替换！不影响原有功能！**
4. **新增引擎时！必须遵循这个文档的所有规则！**

🌟 **最后提醒：**
- 这些规则是同时要求你和筱溪的！
- 不能打地鼠方式解决！
- 不能模板化！
- 不能精简省略粗略实现！
- 必须仔细完整的解决！
- 必须处理好兼容性问题！
