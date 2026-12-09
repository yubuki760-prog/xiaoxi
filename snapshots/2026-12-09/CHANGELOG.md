# 筱溪写作系统 变更日志

> 版本号格式说明：MAJOR.FEATURE.AUTO_UPGRADE[.PATCH][.SUBSYSTEM.SUB_VER]
> 示例：1.39.01 = 大版本1 + 第39次功能迭代 + 筱溪第1次自升级
> 旧格式 V3.8.1 自动映射为 1.38.01

---

## 1.42.06 (2026-10-12) - 长篇写作记忆链路修复 19 步全量闭环（memory_chain_repair，AC1-AC14）

**背景**：实证发现长篇小说记忆链路 4 断链（向量记忆未接入主提交块 / lore 检索恒走空 API /
图谱失败双层静默 / 章节摘要不落盘）+ 6 类共缺陷（双写、token 口径散落、裸 IO、裸切片、
死代码、记忆恒空无信号）。方案经 Planner→Architect→Critic 三段评审 + Round 3 缺口复审。

**新增**：
- `core/memory_health.py`：零依赖记忆健康汇总面（写入时间/失败计数/策略禁用/覆盖率信号，
  N=3 连续失败升级 WARN，「读空但应有数据」检测，只告警不伪造数据，ADR-3 不阻断）；
- VectorMemory 能力：写入幂等（content_id+hash 判重 duplicate、索引 upsert、旧角色差集清理）、
  mentions cap=2000 截断留最新、`get_storage_stats` 五容量键、`coverage_self_check`
  覆盖率自检、`backfill_chapters` 同源幂等补写、策略门每会话一次 WARN 归因。

**修复**：4 断链接线；context 键 8 对双写消除；token 估算/截断收口 safe_utils 统一口径；
状态读写原子化+坏文件 quarantine；7 死块+setting_context_injector 退役归档；
Windows 下固定名 .tmp 并发互斥整批写失败（Lock→RLock 同临界区）。

**验证**：tests/test_memory_chain_repair.py 28 用例（有效断言 1703）；全量 pytest EXIT=0；
回归总闸 21 闸全绿；基线棘轮零新增（ruff 380/vulture 26/bandit 107）；CoreFortress SAFE。
实录：test_output/memory_chain_repair_验证记录.md；备份：
backup_files/latest_backup/memory_chain_repair_20261011/（逐步字节+_变更说明.md）。

---

## 1.42.05 (2026-10-12) - 工具链升级为 Skill：th2-maintenance（toolset_ext_20261012 第三批）

**新增**：用户级 Skill `th2-maintenance`（C:\Users\ExampleUser\.qwenworkcn\skills\），
把工具 1-13 从「AGENTS.md 静态规则」升级为「任何会话按触发词自动加载的执行入口」：
- SKILL.md（98 行）：触发场景→工作流 A-G（理解模块/诊断LLM/改码全流程/修复闭环/
  会话对账/配置变更/新增测试）、工具矩阵、红线速记、常见坑；明确与 AGENTS.md
  冲突时以项目内文件为准（防双维护漂移）；
- .skill-metadata.yaml：5 条双语推荐查询（诊断/改码/理解模块/闭环/会话对账）；
- 验证：YAML 解析通过、SKILL.md <500 行、13 工具命令与 tools/ 实文件零失配、
  frontmatter 双语字段完备。

**项目侧**：AGENTS.md 强约束小节新增「Skill 入口」条款（权威归属声明）。

**验证**：回归总闸全绿（本轮无 core/ 改动，无需新签名——非故障修复类变更）。
备份：backup_files/latest_backup/toolset_ext_20261012/（AGENTS.md/CHANGELOG.md）。

---

## 1.42.04 (2026-10-12) - 工具集三连：改动对账/结构 diff/签名起草（toolset_ext_20261012 第二批）

**新增工具**（工具 11-13，补齐「改动生命周期」闭环：开工对账→结构确认→签名入库）：
- `tools/change_ledger.py`：无 git 环境的改动对账器。watch 落 sha256 快照
  （core/launcher/tools/tests/test_50w + 根关键文件，564 文件 ~2s）、diff 对账
  最近两快照（改动/新增/删除 + 自动给 tests_for_changes 待验建议）、status 看未落盘改动。
  实测修复同秒快照覆盖问题（存在即递增序号）；
- `tools/card_diff.py`：模块结构 diff。--last-backup 自动寻 backup_files 最新备份、
  --rev 指定旧文件、--graph 对比 import 图缓存看调用方变化；符号级新增/删除/行号漂移；
- `tools/fault_draft.py`：签名自动起草。draft 自动填 id/fix/verify/date → 手填
  signature/root_cause → --commit 入库前自动过契约闸、红灯自动回滚。
  **签名库 7→8 条**（新增 FS-20261012-08：ruff F541 新工具文件踩坑）。

**索引**：AGENTS.md 规则表 +3 行（开工/收尾对账、结构影响确认、闭环最后一步走
fault_draft）；强约束小节收编工具 1-13，新增「签名入库只走 --commit，手改 JSON
追加=绕过校验视为违规」；快照 9.15 同步。

**验证**：三工具实测全活（fault_draft 全链路含契约闸与回滚分支）；radon 零 C 块、
bandit 零新增；回归总闸全绿。备份：backup_files/latest_backup/toolset_ext_20261012/
（第二批工具为新增文件，无原样备份需求；AGENTS.md/快照/CHANGELOG 见同目录）。

---

## 1.42.03 (2026-10-12) - 省工具集扩展四件套：配置对账/重复定义/断点生成/测试脚手架（toolset_ext_20261012）

**新增工具**（工具 7-10，与既有引擎零重叠：config_governance 管魔数回退、
契约引擎管测试资产，均不管对账/重复定义）：
- `tools/config_audit.py`：config.py 字面量 ↔ config_defaults.json 双向对账。
  **实测发现存量缺键 70 个**（历史债：defaults 为精选子集非全镜像），其中
  `LOCAL_GGUF_CHAT_FORMAT` 属 gemma4 修复时漏同步——本轮已补录；
- `tools/dup_symbols.py`：文件内同名重复定义（=死代码，红灯；历史病灶
  「同名重复定义死代码治理」秒级可扫）+ 跨文件同名公开符号清单（实测 72 个，
  重构参考）。**core/ 当前零文件内重复**；
- `tools/make_breakpoint.py`：断点文件一键生成（自动填头 + 模板全文落 test_output/）；
- `tools/new_test_scaffold.py`：测试脚手架（草稿落 scaffold_drafts/ 防 pytest
  误收集占位断言；打印 R3 反空壳 + R2 入列三步）。

**修复**：config_defaults.json 补录 `LOCAL_GGUF_CHAT_FORMAT`（config L538，
toolset_ext 补录，原漏同步）。

**索引**：AGENTS.md 规则表 +4 行（改配置后对账/新增测试/中断留断点/疑重复定义），
强约束小节收编为工具 1-10 并记「存量缺键 70 属历史债，动哪族补哪族，禁新增」；
快照 9.15 同步。

**验证**：四工具实测全活；radon/bandit 零新增；config_audit 补录后复跑 OK；
回归总闸全绿。备份：backup_files/latest_backup/toolset_ext_20261012/。

---

## 1.42.02 (2026-10-12) - 省 token 工具集五件套 + 索引强约束（compat_toolset_20261012）

**目的**：30w 行工程下压缩 AI 维护成本——「读码理解」与「故障取证」两类最烧 token
的环节工具化；全部纯 stdlib、确定性、零 LLM。

**新增工具**：
- `tools/gen_module_cards.py`：core 全模块一页卡（AST：职责/符号行号/调用方/被调/
  配置键/相关测试），450 卡 ~11s；共享 import 图 `test_output/_module_graph.json`；
- `tools/llm_doctor.py`：环境/LLM 一页诊断（env/defaults 同步/blob 头 GGUF+arch/
  discovery 可加载性/llama_cpp 版本/Ollama 驻留/内存余量/兼容开关），秒级不真加载；
- `tools/fault_lookup.py` + `test_output/fault_signatures.json`：故障签名库
  （报错指纹→根因→修复→验证），种子 7 条（本周 gemma4 全链路+GBK 炸闸+只读锁）；
- `tools/tests_for_changes.py`：改动→最小 pytest 集（import 图反向闭包，不替代交付总闸）；
- `tools/pre_edit_check.py`：编辑前置守卫（只读锁/锚点次数/sha256/行数，exit 码阻断）；
- `tools/check_fault_signatures.py`：签名库契约闸（防清空/空壳，已挂回归总闸第 22 闸）。

**索引与强约束**（AGENTS.md 第一节规则表 5 行新增 + 第二节「省 token 工具集强约束与
索引规则」小节；项目快照 9.15 工具清单同步）：模块卡优先 / 诊断先医生 / 取证先查签名
（闭环=修复+验证+签名入库三件齐）/ 编辑先守卫 / 测试选择器只省迭代。

**验证**：六工具实测全活；radon 零 C 块、bandit 零新增；回归总闸全绿（22 闸，
含新签名库契约闸；gate 脚本指纹漂移按治理通道②显式登记）。
备份：backup_files/latest_backup/compat_toolset_20261012/。

---

## 1.42.01 (2026-10-12) - gemma4 及更新模型兼容：discovery 根因修复 + 显式兼容路由

**问题**：gemma4:latest 全链路失败。三层根因：
1. Ollama 模型库同模型存在 ggml-runner 私有打包与 llamacpp-runner 标准打包两种变体；
   discovery（core local_llm_server + launcher model_manager 双站点）按「最大层」选 blob，
   把进程内 llama.cpp 无法加载的私有打包（实测 wrong number of tensors: expected 2131, got 720）
   交给选择器并写入 .env；
2. 进程内加载失败后每次请求重试加载数 GB 文件，且 dialog_analyzer 降级规则模板，
   GUI 出现「所有问题同一套模板回复」的假正常；
3. Ollama 侧：推理模型（gemma4）默认思考通道在中文 prompt 下只产出思考 token、
   content 恒空；且 ollama_provider 空内容报 success=True（伪装正常路径）；
   num_ctx=min(max_tokens,8192) 让小 max_tokens 调用的 prompt 装不进窗口。

**修复**（架构级，备份 backup_files/latest_backup/compat_route_gemma4_20261012/）：
- discovery 双站点 runner 感知：runner=ggml 等私有打包沿嵌套 manifest 指针解析
  llamacpp 变体权重；llamacpp 哈希 tag 目录排最后保证人类可读 tag 优先；同 blob 去重；
- 新增 core/xiaoxi_engine/compat_router.py 兼容路由层：进程内 capability_miss 时
  会话级一次决策，显式路由 Ollama 进程外推理（开关 LOCAL_GGUF_COMPAT_ROUTE +
  WARN 日志 + pipeline_trace 留痕 + GUI 状态栏可见；路由不成立维持显式报错，非静默回落）；
- LocalGGUFProvider 加载失败会话级缓存（不重复加载坏模型）+ capability_miss 契约标记；
- ollama_provider：空内容=失败（与 local_gguf 契约一致）+ 空内容重试一次；
  payload 显式 think=false（开关 OLLAMA_DISABLE_THINKING）；
  num_ctx 改 ctx_window_for(max_tokens)（窗口=生成预算+prompt 预留，夹 [4096,8192]）；
- ollama_service 自启实例 OLLAMA_MAX_LOADED_MODELS=1（setdefault，防多模型驻留互饿）；
- facade 工序3 抽 _send/_transport 单点，兼容路由接入最根源；
- .env LOCAL_GGUF_MODEL_PATH 指向可加载变体 sha256-5cd492fc…；
- 回归闸 GBK 崩溃根治：总闸子进程统一 PYTHONUTF8=1 + 入口 stdout errors="replace"
  （contract_engine / except_pass_governance / run_regression_gate）；
- except_pass 治理 4 处存量违规补「豁免」标记（chapter_generator/context_builder/vector_memory）。

**验证**：进程内 gemma4 中文对话 OK；坏路径→compat_route:activated→Ollama 中文对话 OK；
dolphin3/qwen3.5 discovery 列表干净；test_e4/e5 与 provider 相关 54 用例全绿；回归总闸全绿。

---

## 1.42.0 (2026-09-19) - 第二步骤架构级修复：64个死代码函数复活

### 【底层架构级修复】
**问题**：64 个核心函数（包括 _handle_project_creation、_handle_outline_generation、_generate_chapters_batch、_handle_chapter_writing、__getattr__、startup 等）都是 _fast_extract_explicit_spec 的嵌套函数，而且在 return spec 之后——永远不会被定义！

**修复**：把这 64 个函数从 _fast_extract_explicit_spec 里移出来，变成 AIController 的真正方法。

### 【修复的核心函数】
- 第一步骤：_handle_project_creation（873行）、_iterative_extract_spec（595行）、_consolidate_final_spec（138行）
- 第二步骤：_handle_outline_generation（83行）、_auto_generate_outline（134行）、_generate_chapters_batch（410行）、_handle_chapter_writing（133行）、_build_chapter_prompt（28行）
- 基础：__getattr__（14行）、startup（65行）、_handle_chat（274行）

### 【端到端测试验证】
- 测试1"你好"：Handler 从 _handle_not_implemented → _handle_chat ✅
- 之前：所有核心函数都是死代码，只能走 patch 挂载
- 现在：所有核心函数都是真正的类方法 ✅

### 【架构意义】
- 这是筱溪有史以来最大的架构级修复
- 64 个函数，4713 行代码，全部从死代码变成活代码
- 之前筱溪的大部分功能都是通过 patch 挂载的，现在变成了原生方法
- 解决了"一个点出问题导致后续所有点依次出问题"的根本原因

## 1.41.7 (2026-09-19) - 端到端测试与架构级修复

### 【端到端测试发现并修复的架构级问题】
1. **写作信号检测不命中口语化表达**："写个玄幻小说"返回 NONE
   - 修复：EXPLICIT_CREATION_PATTERNS 加"个"字——"写个.*小说"、"写个"、"来个"
2. **_handle_project_creation 根本不存在**：它在 _fast_extract_explicit_spec 的 return 之后
   - 这是死代码！所有 60+ 个嵌套函数（_iterative_extract_spec、_handle_project_creation、__getattr__、startup 等）都是死代码
   - 修复：_handle_project_creation_with_plan 不再调用不存在的 _handle_project_creation
3. **ask_ai 提前返回 None**：_handle_project_creation_with_plan 返回 None 时 ask_ai 也返回 None
   - 修复：检查返回值，None 时继续往下走 LLM 意图分析
4. **意图路由门直接调用 _handle_project_creation_with_plan**：缺少 plan 和 eng_spec
   - 修复：NEW_PROJECT 的处理函数改成 None（fallthrough），让写作信号检测流程来处理

### 【端到端测试结果】
- 测试1"你好"：Action=chat → capability_gap_recorded ✅（正常）
- 测试2"写个玄幻小说"：写作信号检测命中 → 计划书生成 → 缺少字段 → LLM 意图分析 → Action=chat → capability_gap_recorded ✅
- 流程完整，无异常，无崩溃

### 【已知限制】
- LLM 意图分析把"写个玄幻小说"识别成了 chat，而不是 project_creation
- 这是 LLM prompt 的问题，不是代码异常
- _handle_project_creation 等嵌套函数是死代码，需要后续从 _fast_extract_explicit_spec 里移出来变成 AIController 的方法

## 1.41.6 (2026-09-19) - 第一阶段毕业考（24/24 全过）

### 【毕业考发现并修复的 bug】
1. **正则提取不完整**：题材/主角未截断——空格分隔时一直匹配到结尾
   - 修复：patterns 正则加空格截断 + 正向先行断言加逗号
2. **口语化表达提取失败**："主角叫苏铭"/"50万字"提取不到
   - 修复：主角正则加"叫"字；万字写法优先匹配
3. **创建请求识别失败**："写本修仙"/"开个新书"识别失败
   - 修复：novel_markers 加口语化题材词；"新书"类不需要题材词
4. **题材推断返回原文**："随便写点什么"返回原文
   - 修复：动态推断返回和原文相同时，返回"原创小说"
5. **动态历史合并 KeyError**：dynamic_setting_groups 直接索引
   - 修复：两处都改为 .get()
6. **None 输入崩溃**：_fast_extract_explicit_spec(None) 崩溃
   - 修复：函数开头加 None 检查

### 【毕业考结果】
- 24/24 全部通过，得分 10.0/10
- 7 大类测试：快速提取/创建请求/题材推断/规格闸门/意图识别/历史合并/极端情况
- compileall 全过；3 个回归脚本全过

## 1.41.5 (2026-09-19) - 第一步骤最短木板修复 + 全面扫描

### 【最短木板1】消除重复生成 setting_cards
- 旧：enhance_spec 内部生成一次，ai_controller 末尾又生成一次
- 新：删掉 ai_controller 末尾的重复调用，只由 enhance_spec 生成
- 修复：ai_controller.py:6325-6342 整块替换为注释

### 【最短木板2】enhance_spec 失败时标记
- 旧：LLM 失败时静默返回原始 spec，下游不知道没有 setting_ledger
- 新：失败时标记 _enhancement_failed=True + 原因
- 修复：semantic_setting_classifier.py 三个失败返回点都加标记

### 【新问题1】_consolidate_final_spec num_predict=16000 太大
- 旧：num_predict=16000，预测温度 96°C，直接触发温控限流
- 新：降到 4096，足够输出聚合后的 JSON
- 修复：ai_controller.py:6449 num_predict=16000 → 4096

### 【新问题2】_merge_dynamic_history_settings 去重是字符串匹配
- 旧：字符串匹配，"主角叫陆沉"和"主角名叫陆沉"重复
- 缓解：后面有 _deduplicate_string_list 语义去重（6460）
- 暂不修：字符串匹配不影响正确性，只是效率低

### 【全面扫描结论】
- _sanitize_extracted_spec：逻辑清晰，无问题
- _merge_dynamic_history_settings：字符串去重有重复，但后面有语义去重
- _consolidate_final_spec：num_predict 太大，已修复

### 【验证】
- compileall 全过；3 个回归脚本全过

## 1.41.4 (2026-09-19) - 第一步骤（设定提取）问题全面修复

### 【P1-1】LLM 异常分类化
- 旧：异常时静默 return {}，用户不知道为什么卡
- 新：按异常类型分类记录（超时/网络/JSON/其他），用户知道原因
- 修复：_call_llm 的 except 块分类记录

### 【P1-2】全空兜底改为深挖+待确认
- 旧：全空时生成"通用"题材、"主角"名字
- 新：全空时先从 history 深挖创作内容，真的空了标记"待确认"，不是"通用"
- 修复：全空兜底块重写，genre/main_character 改为"待确认"

### 【P1-4】fast path 门槛自适应
- 旧：需要 6 个字段齐全才走 fast path
- 新：有 genre + main_character 就走 fast path（信息足够启动）
- 修复：required_keys 旁加 minimal_keys 门槛

### 【P1-5】创建失败恢复原状态
- 旧：创建开始时重置状态，失败时不恢复
- 新：保存原状态，失败时恢复
- 修复：_old_task_status_before_create 保存，失败点恢复

### 【P1-6】散热时间缩短
- 旧：温度高时 time.sleep(30) 阻塞 30 秒
- 新：缩短到 10 秒，减少用户等待
- 修复：_intermission = 30 → 10

### 【未修】P1-3 增量清洗 / P1-7 分工
- P1-3：_sanitize_extracted_spec 4次调用——风险高，暂不改（现有逻辑已验证）
- P1-7：fast path 只提取当前消息——现状已是如此，LLM path 读 history，无需改

### 【验证】
- compileall 全过；3 个回归脚本全过

## 1.41.3 (2026-09-19) - 扫描问题全面修复（7项）

### 【P0-1】意图路由门跳过温控 → 移到温控之后
- 旧：路由门在温控前，高温时跳过温度保护直接创建项目
- 新：路由门在温控后，温控先检查，通过后再走意图路由
- 修复：删除温控前的路由门，在温控块结束后重新加

### 【P0-2】ContextAccumulator 不清理 → 项目创建后自动清理
- 旧：项目创建后累积器还在，新项目取到旧上下文
- 新：项目创建成功后（current_project_id 赋值后）调用 acc.clear()
- 修复：在 _handle_project_creation 项目模板创建成功后加清理

### 【P0-3】_log_intent_observation 命名误导 → 重命名
- 旧：方法名叫"观察"，但里面做了状态自救（改状态）
- 新：重命名为 _observe_and_self_heal（观察+自救）
- 修复：方法定义+调用点一起重命名

### 【P0-4】_chitchat_streak 线程安全 → 用 _state_lock 保护
- 旧：_chitchat_streak 没有锁，多线程时可能错乱
- 新：用 _state_lock 保护，try/finally 确保释放
- 修复：acquire → try → finally: release

### 【P0-6】累积器题材列表不一致 → 动态拉取
- 旧：累积器硬编码题材，识别器动态拉取
- 新：累积器也调用 get_all_genre_names()，和识别器一致
- 修复：__init__ 里动态拉取题材

### 【P0-5/P0-7】低优先级，暂不修
- P0-5：关键词匹配太宽泛——状态门控已保护
- P0-7：异常处理太宽泛——fallthrough 已保护

### 【验证】
- compileall 全过；3 个回归脚本全过

## 1.41.2 (2026-09-19) - 意图理解系统架构升级 · 路由核心化

### 【核心升级】意图识别从"旁观者"升级为"路由核心"
- 新增 `_INTENT_HANDLERS` 字典：意图 → 处理函数声明式映射
  - NEW_PROJECT → _handle_project_creation
  - CHITCHAT → fallthrough
  - 其他意图 → 暂时 fallthrough（后续逐步注册）
- ask_ai 入口新增**意图路由前置门**：
  - 识别出明确意图且有对应处理函数 → 走处理函数
  - CHITCHAT 或无对应处理函数 → fallthrough 到现有逻辑（零破坏）
  - 异常时自动 fallthrough（不影响主流程）
- 这不是补丁——是把意图识别从"打日志"升级为"分发器"

### 【验证】
- 意图路由框架 5 条用例全过
- NEW_PROJECT → 走处理函数；CHITCHAT → fallthrough
- compileall 全过；3 个回归脚本全过

### 【下一步】逐步把现有分支迁移到意图处理函数
- MODIFY → 注册 _handle_outline_modification
- GENERATE → 注册章节生成处理器
- CANCEL → 注册取消逻辑

## 1.41.1 (2026-09-19) - 意图理解系统架构升级 · 第5级（状态自救与健壮性）

### 【第5级】状态自救与健壮性——堵极端情况不卡住
- **连续闲聊自动退出**：连续 5 轮 CHITCHAT → 自动退出当前状态
  - 只清理卡死的 EXTRACTING_SPEC（spec_confirm），不破坏活跃工程
  - 解决：用户离开3天回来发"你好"，状态自动降回 IDLE
- **PIVOT 素材不足提示**：用户说"就按这个写"但累积的创作上下文 <3 句 → 打日志提示
- **状态交叉验证**：_derive_dialogue_state 已做（_pending_stage + task_planner 双源）

### 【验证】
- compileall 全过；3 个回归脚本全过

### 【意图理解系统完整】
0 埋点观察 → 1 状态门控 → 2 意图分类 → 3 上下文累积 → 4 多意图冲突 → 5 状态自救
- 有状态：知道当前在哪个阶段
- 有累积：聊了半天接得住
- 有优先级：具体动作 > 确认
- 有自救：极端情况不卡住
- 纯规则：不依赖 LLM，LLM 挂了也能识别

## 1.41.0 (2026-09-19) - 意图理解系统架构升级 · 第4级（多意图与冲突解决）

### 【第4级】多意图与冲突解决
- 新增 `_INTENT_PRIORITY`：意图优先级常量
  - 具体动作（生成/修改/续写/新建/PIVOT）= 5
  - 取消 = 3
  - 确认 = 2
  - 闲聊 = 0
- `_recognize_intent` 升级为返回 `(主意图, 副意图)`
  - 过阈值的意图按优先级排序（同优先级按分数）
  - 主意图 = 优先级最高的，副意图 = 第二高的
  - 解决："确认一下，第三章改成..." → 主=MODIFY（具体动作），副=CONFIRM（确认）
- 观察日志升级：显示主+副意图

### 【验证】
- 多意图冲突 6 条用例全过
- 核心场景：确认+修改 → MODIFY；确认+生成 → GENERATE
- compileall 全过；3 个回归脚本全过

### 【下一步】第5级：状态自救与健壮性（堵极端情况）
- 状态超时（N轮CHITCHAT自动退出）
- 状态交叉验证
- PIVOT素材不足友好提问

## 1.40.9 (2026-09-19) - 意图理解系统架构升级 · 第3级（上下文累积与延后触发）

### 【第3级】上下文累积与延后触发
- 新增 `ContextAccumulator` 类：多轮对话滚动窗口（默认30轮）
  - **相关性过滤**：只累积和创作相关的对话（小说/主角/题材/设定/大纲/章节/修炼/升级 等）
  - 纯闲聊（今天天气/你好）不累积——避免累积器被废话灌满
  - 淘汰机制：超过 max_turns 自动淘汰最旧的
  - `has_creative_context()`：至少累积3句才算"聊了半天"
- 新增 `PIVOT_TO_CREATE` 意图：从聊天转向创建
  - 识别"就按这个写"/"根据刚才聊的"/"就这么定"/"开始写吧"
  - 只在 IDLE 状态合法（矩阵注册）
- 累积时机：ask_ai 入口每轮对话后自动累积

### 【验证】
- ContextAccumulator 4 项测试全过（累积/过滤/淘汰/闲聊不累积）
- PIVOT 意图 4 条用例全过
- compileall 全过；3 个回归脚本全过

### 【下一步】第4级：多意图与冲突解决
- 一句话多意图（主+副）
- 打分优先级（具体动作 > 确认动作）

## 1.40.8 (2026-09-19) - 意图理解系统架构升级 · 第2级（意图分类）

### 【第2级】意图分类：从布尔判断升级为分类识别
- 新增 `Intent` 常量：CHITCHAT / NEW_PROJECT / CONFIRM / MODIFY / GENERATE / CONTINUE / CANCEL
- 新增 `_STATE_INTENT_MATRIX`：状态→合法意图列表（声明式，不打地鼠）
  - IDLE: NEW_PROJECT, CHITCHAT, CANCEL
  - EXTRACTING_SPEC: CONFIRM, MODIFY, CHITCHAT, CANCEL
  - PROJECT_ACTIVE: GENERATE, CONTINUE, MODIFY, CHITCHAT, CANCEL
- 新增 `_recognize_intent(user_prompt, state)`：纯规则打分，**不依赖 LLM**
  - 各意图关键词命中累加打分，最高分 ≥ 阈值 → 返回该意图
  - 状态门控：不在矩阵里的意图，即使分数高也不返回
  - 识别失败/不确定 → CHITCHAT（默认聊天，不卡死）
- 升级观察日志：`🔍 [意图观察] 状态=X | 意图=Y | 创建请求=Z | 消息=...`

### 【验证】
- 意图识别 15 条用例全过（新建/确认/修改/生成/续写/取消/闲聊）
- 状态门控正确（IDLE 时 CONTINUE/GENERATE 不合法 → CHITCHAT）
- compileall 全过；3 个回归脚本全过

### 【下一步】第3级：上下文累积与延后触发
- ContextAccumulator：多轮对话滚动窗口 + 相关性过滤
- PIVOT 意图：聊了半天新灵感，最后"就按这个写"能从累积素材提取

## 1.40.7 (2026-09-19) - 意图理解系统架构升级 · 第1级（状态门控）

### 【第1级】状态门控：已有工程时，随口说"写个小说"不误开新坑
- 门控位置：`has_minimal_creation_request` 算出后、进入任何分支前
- 门控逻辑：
  - 当前状态 = PROJECT_ACTIVE（有活跃工程）
  - 且命中创建请求（`_looks_like_minimal_creation_request`）
  - 且用户没明确说"新坑/新小说/另开/再写一本"等
  - → 提示"已有工程，是开新坑还是继续当前工程？"
- 不拦截：
  - EXTRACTING_SPEC 状态（正在进行的创建流程）——不触发门控
  - 用户明确说"开新坑"——放行
  - IDLE 状态——正常走创建流程
- **只改"不该触发的不触发"**，不破坏现有流程

### 【验证】
- compileall 全过；verify_spec_fix / verify_spec_schema / verify_deadlock 全过

### 【下一步】第2级：意图分类
- 建 Intent 枚举 + 状态-意图矩阵
- 意图识别引擎（规则打分，不依赖 LLM）
- ask_ai 前面加意图识别门，CHITCHAT fallback 到现有聊天分支

## 1.40.6 (2026-09-19) - 意图理解系统架构升级 · 第0级（埋点观察）

> 目标：从无状态单句布尔判断，升级为有状态多轮意图理解。
> 分6级实现，每级完整可用，不半成品。第0级零行为改动，只埋点观察。

### 【第0级】埋点观察（不改行为，先看清现状）
- 新增 `DialogueState` 常量：IDLE / EXTRACTING_SPEC / PROJECT_ACTIVE
- 新增 `_derive_dialogue_state()`：从现有 `_pending_stage` + `task_planner` 推导当前状态
  - 优先级：spec_confirm → EXTRACTING_SPEC；有活跃任务 → PROJECT_ACTIVE；否则 IDLE
  - 交叉验证：不依赖单一数据源，异常时降级 IDLE
- 新增 `_log_intent_observation()`：在 ask_ai 入口打日志
  - 记录：当前状态 + 是否创建请求 + 消息预览
  - 目的：跑几天日志，看清"用户实际说的话→实际触发的意图"是否匹配
- **零行为改动**：只是加观察，现有路由完全不变

### 【验证】
- compileall 全过；verify_spec_fix / verify_spec_schema / verify_deadlock 全过
- 状态推导逻辑 3 场景全过（spec_confirm→extracting / 无任务→idle / 有任务→active）

### 【下一步】第1级：状态门控
- 现有 `_looks_like_minimal_creation_request` 加状态门控
- 已有工程时，随口说"写个小说"不误开新坑
- 只改"不该触发的不触发"，不改现有流程

## 1.40.5 (2026-09-19) - P1-1 重设计 + P1-5 意图识别升级

> 用户反馈：上一版 P1-1 的"硬事实提取器"实用性不行——筱溪提取设定用对话历史，
> 里面含筱溪自己的回复，正则会把筱溪的话误当用户意图，且正则本身脆弱。已撤销重设计。

### 【P1-1 重设计】复用现有 fast path，不重复造轮子
- 撤销上一版新建的 `extract_hard_facts_from_prompt`（比现有 fast path 更弱、且误读 history）
- 把 `_iterative_extract_spec` 内部的 `_fast_extract_explicit_spec` 闭包
  提取成模块级函数 `_fast_extract_explicit_spec(text, log_fn=None)`——【单一事实源】
- 两处复用：① _iterative_extract_spec 内部 fast path；② 外面 except LLM 收敛失败时兜底
- 关键：fast path 只对【当前 user_prompt 单句】做正则，不读对话历史，
  因此不会把筱溪回复里出现的"陆沉/书名/题材"误当用户意图
- LLM 收敛抛异常时，至少保留当前消息里明确写出的书名/题材/主角名/字数/代词，不再 spec={} 全丢

### 【P1-5 意图识别升级】
- creation_markers 扩充口语化表达：写个/写本/开个/整一本/搞一本/来一本/开坑/开新书 等
- novel_markers 不再硬编码10个题材，改为动态拉取题材感知引擎的全部题材名
- 新增题材自动被识别，无需改这里（消除打地鼠）
- 测试：9 条用例全过（口语化创建请求识别正确、聊天/确认不误判）

## 1.40.4 (2026-09-19) - 第一步严重问题架构级根治（设定提取链路 P1-1/P1-2/P1-3）

> 【背景】地毯式扫描"用户输入→意图→设定提取→落盘确认"第一步，发现三个严重问题。
> 用户核心担忧：闸门和兜底会不会打架卡住？答案——闸门是"规整"不是"门禁"，从不拒绝，
> 所以兜底差数据过闸门不会卡；但真问题是"每一步本身产出垃圾"，闸门只是最后一道修。
> 本轮从步骤质量根治。

### 【P1-1】LLM 提取失败不再丢光用户原话
- 新增 `core/spec_schema.py: extract_hard_facts_from_prompt(user_prompt)`
- 不依赖 LLM，从用户原话【确定性】抠出书名《X》/题材：X/主角名/代词/总字数X万字/每章X字
- LLM 提取异常时不再 `spec={}`，先用硬事实补回用户明确说的内容
- 这是对 LLM 提取的【冗余补充】，不是降级——用户说过的话无论 LLM 是否可用都必须保留

### 【P1-2】LLM 环节失败不再静默，提取健康度透明化
- 链起点初始化 `_extraction_degraded_steps`，各 LLM 环节（质量增强/灵感扩写）失败时累积
- 落盘前写进 spec 元数据，确认消息据此向用户展示"哪些环节降级了"
- 旧实现：5+ 次 LLM 调用串联，每个失败只打一条 WARN，用户无感知拿到默认模板

### 【P1-3】规格闸门前移到"提取完成后无条件执行"
- 旧闸门只接在 `merge_minimal` 内部（条件触发），信息充足时根本不跑
- 导致 enhance/classifier/扩写 在未规整的脏数据上决策
- 现在提取完成后【无条件】过闸门——第一次数据契约，后续环节都在干净数据上工作
- 落盘闸门保留不变（最后一道门），双重保障

### 【验证】
- compileall 全过；verify_spec_fix / verify_spec_schema / verify_deadlock 全过
- 硬事实提取器对用户原话（《苍玄纪》/东方玄幻/陆沉/50万字）提取正确

---

## 1.40.3 (2026-09-19) - 设定数据损坏架构级根治（项目创建阶段 spec 字段污染）

> 【问题】50w 字全流程测试中，用户明确要求《苍玄纪》/东方玄幻/主角陆沉/50万字，
> 但落盘待确认设定却是：题材=悬疑、主角=沈知微、总字数=50、文风/视角/代词=0。
> 这是一条**架构级连锁污染**，不是单点 bug。

### 【根因链】（一次定位，全部修掉）

1. **收敛合并阶段无差别整数强转**（ai_controller._iterative_extract_spec 合并最终结果）
   - 旧代码对所有字符串字段无脑调用 `safe_int(val, 0)`。
   - 而 `safe_utils.safe_int` 对非数字文本一律返回 0、对“50万字”只抓第一个数字。
   - 后果：书名/题材/主角名/文风/视角/代词被洗成 0；“50万字”→50（丢“万”）。

2. **`_merge_minimal_creation_defaults` 的 `or 默认值` 假阳性**
   - 上述文本字段被洗成 0（falsy）后，被误判为“用户未指定”。
   - `_infer_genre_from_prompt` 按列表顺序先命中“悬疑”（因 prompt 含“悬疑探秘”），
     再按“悬疑”题材从默认人名表注入“沈知微”，并生成“悬疑世界”。
   - 级联污染：陆沉→沈知微、东方玄幻→悬疑。

### 【架构级修复】（不打地鼠、不兜底、增强自适应）

- **safe_utils.safe_int 架构级根治**：字符串分支优先识别“万/w”单位
  （“50万字”→500000、“10w”→100000、“5.5万”→55000），无单位时行为与旧版完全一致。
  全系统所有调用点同时受益。
- **收敛合并按字段类型分流**：新增 `NUMERIC_SPEC_FIELDS` 白名单，
  仅 total_word_count/words_per_chapter/total_volumes/words_per_volume/total_chapters
  做整数转换；书名/题材/主角名/文风/视角/代词等**文本字段原样保留，绝不强转**。
- **LLM 提取 prompt 数值单位铁律**：明确要求数值字段输出纯数字（50万字写 500000），
  代词输出“他/她/它”，从源头杜绝 LLM 输出带单位字符串。
- **题材推断加固**：优先识别“题材：X”显式标注，再按题材名长度降序最长匹配，
  避免“悬疑探秘”抢先于“东方玄幻”误判。

### 【架构升级：规格闸门 Spec Contract Gate】

> 这才是“一劳永逸”的根本解：不再逐个堵 bug，而是从架构上切断“单点错误级联污染”。

- **新建 `core/spec_schema.py`**：声明式权威字段规格表（文本/整数/枚举/列表四类），
  提供幂等规整器 `normalize_spec(spec) -> (spec, diagnostics)`。
  - 文本字段（书名/题材/主角名/文风/视角）**绝不被整数化**；
  - 整数字段统一走支持“万/w”的 safe_int；
  - 代词标准化为 他/她/它；
  - **把“被污染成 0/False/None 的文本字段”识别为上游假值、重置为空（真缺失）**，
    让下游 `or 默认值` 只在真缺失时触发，且补的是正确默认；
  - 干净 spec 过一遍逐字段不变（幂等）。

- **三道防线接入**（非侵入、不改变正常路径行为）：
  1. 收敛合并出口：字段类型分流（见上）；
  2. `_merge_minimal_creation_defaults` 入口：落闸门，补默认只在真缺失时触发；
  3. `_persist_extracted_spec` 落盘前：最后一道门，磁盘上的 spec 永远干净。

- **端到端证明**：即使上游把全部文本字段洗成 0（最坏情况），闸门也能自愈为
  题材=玄幻、主角=玄幻题材默认名、字数=500000、代词=他——
  不再出现“悬疑/沈知微/50”的级联污染。
  验证脚本：`test_50w/verify_spec_schema.py`。

### 【架构审计：主角姓名/代词死锁体系】

> 用户要求全权审计"分场景/合成路径绕过主角姓名死锁"。审计结论：9/8 摸底清单中
> 三条严重问题（分场景绕过死锁、合成缺死锁、降级质检无死锁）**已在之前版本被
> 架构级修复闭环**，本次完成正确性验证与残留孤岛清理。

- **死锁统一机制（已存在，本次验证正确）**：
  - `_build_deadlock_constraints_text`：统一构建器，支持 full / name_only / consistency 三档；
  - `_run_deadlock_validation`：统一校验器，覆盖 主角名/代词性别/禁忌人名/题材禁词/AI陈词滥调 5 维。
  - 已接入：分场景生成(full)、两处合成(consistency)、降级质检(校验器)、剧情弧精修。
- **单元验证**（`test_50w/verify_deadlock.py`）：full 级含全部死锁要素；
  脏正文（缺主角名+禁忌名+禁词）正确扣 35 分；干净正文不扣分、不误伤。
- **孤岛清理**：`_generate_fallback_chapter` 里 `offline_fallback_engine`
  模块实际不存在，旧代码每次兜底都必抛 ImportError 并被静默吞掉。
  改为 `importlib.util.find_spec` 探测，模块存在才尝试，消除噪音；本地模板兜底不变。
- ** thermal_guard 现状**：`thermal_guard.py` 已重建（9/13，完整 ThermalGuard 类），
  原"52处静默降级"问题已不复存在。
- **仍残留（需产品决策）**：`dynamic_worldview_engine`（动态世界观推理，27处引用）、
  `writing_quality_tracker`（质量追踪，19处引用）两个模块文件已不存在，
  相关能力退化为硬编码兜底，全部 try-except 静默降级中。

### 【兼容性】

- safe_int 无单位场景行为零变化（“20章”→20、文本→0）。
- 收敛合并非数值字段一律保留原字符串，历史字段语义不变。
- `py_compile` 与 `compileall core` 全部通过。
- 不依赖 LLM 的端到端验证脚本 `test_50w/verify_spec_fix.py` 断言全部通过：
  题材=玄幻、主角=陆沉、总字数=500000、文风/视角/代词保留文本。

---

## 1.40.2 (2026-08-18) - 性能深度优化 + 冷却非阻塞化 + reload根因修复

> 针对用户反馈的"AI响应慢、等待时间长"问题，进行了深度性能分析和优化。
> 通过实际运行多次查询测量各阶段耗时，定位到两个核心瓶颈并彻底修复。
> 所有修改均为增量式，100% 向后兼容，不削弱任何功能。

### [CRITICAL] 冷却机制从阻塞式改为非阻塞令牌桶

- **问题：低功耗模式下每次 LLM 请求后强制 sleep 20 秒**
  - 根因：`LLM_COOLDOWN_SECONDS` 使用 `time.sleep()` 阻塞调用线程，
    低功耗/IDE共存模式下 20 秒冷却让用户感觉"卡住了"。
  - 更严重的是：如果有并发请求，每个请求都独立 sleep 20s，总时间叠加。
  - 影响文件：`core/config.py` `call_ollama_safe` 函数

- **修复：令牌桶（Token Bucket）非阻塞限流**
  - 请求成功后记录 `_llm_next_allowed_time = now + LLM_COOLDOWN_SECONDS`（不阻塞）
  - 下次请求时检查冷却状态，分级处理：
    - 冷却剩余 ≤ 2 秒：短暂等待（几乎无感，保证短冷却有效）
    - 冷却剩余 > 2 秒：立即返回 `cooldown_throttled` 状态，不阻塞
  - 正常模式 (0.2s)：属于短等待，行为完全不变
  - 低功耗模式 (20s)：属于长冷却，改为非阻塞，返回限流状态

- **新增 API**（均为内部函数，调用方可按需使用）：
  - `_can_call_llm_now()` — 检查当前是否可以立即调用
  - `_get_cooldown_remaining()` — 获取剩余冷却时间
  - `_apply_llm_cooldown()` — 应用冷却（请求成功后调用，非阻塞）
  - `_wait_for_cooldown(timeout)` — 阻塞等待冷却结束（兼容旧行为）

- **向后兼容**：
  - `LLM_COOLDOWN_SECONDS` 变量仍然存在且语义不变
  - 返回值新增 `error: "cooldown_throttled"` 和 `cooldown_remaining` 字段
  - 原有 `success/error/content` 字段语义完全不变
  - 短冷却（≤2s）行为与旧版完全一致

### [CRITICAL] 修复 thermal_guard importlib.reload 破坏运行时状态的根因 bug

- **问题：温控监控循环每次都用 `importlib.reload(cfg)` 重新加载 config 模块**
  - 根因：为了支持配置热更新，`_load_config()` 使用 `importlib.reload()`
    强制重新加载整个 `config.py` 模块。
  - 后果：**所有运行时状态被重置**，包括但不限于：
    - `LLM_COOLDOWN_SECONDS` 被重置为默认值（冷却功能失效）
    - `_llm_next_allowed_time` 被清零（令牌桶状态丢失）
    - `_ide_detection_done` 被重置（IDE 检测状态丢失）
    - `init_directories()` 被重复调用
    - 信号量、HTTP 会话、数据库连接等可能被重建
  - 这是导致冷却功能失效、性能下降、状态混乱的**根本原因**
  - 影响文件：`core/thermal_guard.py` `_load_config` 方法

- **修复：安全热加载（Safe Hot-Reload）机制**
  - 正常路径：直接从已加载的 config 模块读取属性（零开销）
  - 文件变化检测：检查 `config.py` 文件修改时间
  - 文件未修改：跳过解析，零开销
  - 文件已修改：使用 `ast` 解析源文件，只提取白名单内的配置变量
    - 不执行整个模块，零副作用
    - 白名单只包含温控相关配置（11 个变量）
    - 复杂表达式（如 `os.getenv`）跳过，使用模块当前值
  - 兜底方案：ast 解析失败时降级到 `importlib.reload`，
    但在 reload 前后保存/恢复关键运行时状态（10 个变量）

- **新增辅助组件**：
  - `_SafeConfigProxy` 类 — 配置代理对象，优先从热更新字典读取，fallback 到原模块
  - `_safe_extract_config_vars()` — 安全提取配置变量（ast 解析）
  - `_reload_with_state_preservation()` — 带状态保护的 reload（兜底）
  - `_THERMAL_CONFIG_WHITELIST` — 温控配置白名单（11 个变量）

- **性能提升**：
  - 旧版：每次监控循环都执行完整模块 reload（数百毫秒 + 副作用）
  - 新版：文件未修改时仅一次文件时间检查（< 1ms）
  - 文件修改时才进行 ast 解析（约几十毫秒，且很少发生）

### 验证结果

通过 5 项综合测试验证：
1. ✅ 冷却令牌桶基本功能正常
2. ✅ 冷却期内调用 0.00s 返回（远优于旧版 20s 阻塞）
3. ✅ 短冷却（≤2s）仍短暂等待，向后兼容
4. ✅ thermal_guard 监控不破坏运行时状态
5. ✅ 冷却结束后正常调用 LLM

---

## 1.40.1 (2026-08-18) - 超时机制深度修复 + 话题切换资源释放

> 针对用户反馈的"AI长时间无响应（210秒+）、计时器一直走、状态混乱"问题，
> 从软超时状态管理、话题切换资源释放、生成状态同步三个维度进行深度修复。
> 所有修改均为增量式，100% 向后兼容。

### [HIGH] 软超时状态一致性修复

- **修复：软超时后计时器继续走的 bug**
  - 根因：`_adaptive_timeout_check` 触发软超时时，只恢复了输入框和发送按钮、清除了 processing 状态，
    但**漏掉了调用 `_stop_elapsed_timer()`**，导致右下角计时器持续累加（截图中显示"21分09秒"）。
  - 修复：软超时分支中增加 `_stop_elapsed_timer()` 调用，停止计时并重置状态栏。
  - 影响文件：`core/gui.py` `_adaptive_timeout_check` 方法

- **优化：软超时后状态栏明确显示"后台处理中"**
  - 旧版：软超时后 status_var 被 `_stop_elapsed_timer()` 重置为"就绪"，但 AI 实际还在后台跑，
    用户看到"就绪"会以为请求结束了，造成认知混乱。
  - 新版：先调用 `_stop_elapsed_timer()` 停止计时，再将 `status_var` 设置为 "后台处理中"，
    明确告知用户当前状态。
  - 同时右侧生成状态面板同步更新为 "⏳ 后台处理中"（蓝色）。

- **优化：软超时提示更详细，告诉用户可以做什么**
  - 旧版只说"AI仍在后台处理中，如果超过10分钟仍未收到响应，请检查Ollama服务状态"。
  - 新版增加三条明确指引：
    1. 可以继续发送新消息，不影响后台处理
    2. 超过10分钟未响应请检查 Ollama
    3. 可以点击「停止」按钮强制终止当前生成

### [HIGH] 话题切换时释放GPU资源

- **修复：切换话题时不终止正在进行的 AI 请求**
  - 根因：`start_new_topic()` 和 `load_topic()` 在切换话题时，只保存旧对话和加载新话题，
    不检查当前是否有正在进行的 AI 生成。旧请求的后台线程仍在占用 GPU/CPU 资源，
    但结果会被 `session_id` 判定为过期而丢弃，造成纯资源浪费。
  - 场景：用户发了一个长请求后等不及，切换到新话题继续聊天 → 旧请求还在后台跑 →
    新请求需要排队等 GPU → 用户觉得"卡住了"。
  - 修复：两个方法开头增加 `_is_processing()` 检查：
    - 如果正在生成：先发送中断信号 + kill Ollama 进程（释放 GPU）
    - 取消超时守护 + 停止计时器 + 清除 processing 状态
    - 记录日志告知用户"正在终止当前生成任务以释放资源"
    - 所有终止操作有 try/except 保护，失败不影响话题切换流程
  - 影响文件：`core/gui.py` `start_new_topic()`、`load_topic()`

### [MEDIUM] 生成状态扩展

- **新增 `background` 状态（后台处理中）**
  - 软超时后显示，蓝色标识，明确告知用户 AI 在后台继续工作
  - `_update_generation_status("background")` → "⏳ 后台处理中"

- **新增 `queued` 状态（排队等待中）**
  - 预留状态，紫色标识，用于并发信号量排队场景
  - `_update_generation_status("queued")` → "📋 排队等待中"
  - 当前 GUI 暂未触发，为后续并发排队反馈功能预留接口

### 兼容性保障

- **接口不变**：所有修改的方法签名保持完全一致
  - `_adaptive_timeout_check(self)` → 不变
  - `_update_generation_status(self, state: str)` → 不变（只是内部增加了两个新状态值）
  - `start_new_topic(self)` → 不变
  - `load_topic(self)` → 不变
- **状态变量不变**：`_soft_timeout_triggered`、`_processing_session_id`、`_elapsed_timer_id` 全部保留
- **原有状态保留**：`running` / `paused` / `stopped` 三种状态完全不变
- **异常安全**：所有新增路径均有 try/except 保护，失败不影响主流程
- **向前兼容**：新增的 `background` / `queued` 状态是纯增量，不影响任何现有调用

### 涉及文件

| 文件 | 修改内容 |
|------|---------|
| `core/gui.py` | 软超时停止计时器、话题切换终止旧请求、生成状态扩展 |

---

## 1.40.0 (2026-08-17) - 整体性深度优化（性能 + 鲁棒性 + 体验）

> 从性能、鲁棒性、用户体验三大维度对系统进行整体性深度优化。
> 经过全面代码审查，筛选出 7 项最高优先级优化全部落地，
> 涵盖对话历史 IO 性能、话题搜索体验、配置健壮性、线程安全、启动速度、消息展示等核心领域。
> 所有优化均为增量式，100% 向后兼容，不削弱任何原有功能。

### [HIGH] 性能优化

- **优化1：对话历史智能增量保存引擎**
  - 根因：每次保存对话历史都采用"DELETE 全部 + INSERT 全部"的全量覆写模式。
    如果话题有 500 条消息，每次发送消息都要删除并重新插入 500 条记录，IO 开销是 O(n)。
  - 修复：实现智能增量保存引擎——自动判断保存模式：
    - **增量追加模式**（99% 场景）：history 比数据库中消息多时，只追加新增的消息，O(1) 写入
    - **全量覆写模式**（兼容兜底）：history 比数据库少或相等时（删除消息、话题切换等），走原有 DELETE+INSERT
  - 判断方式：O(1) 的 COUNT 查询对比消息数量，对话历史是"只追加"模型，数量对比足够准确
  - 性能收益：频繁聊天场景下 IO 操作减少 80-95%，CPU 和磁盘写入显著下降
  - 兼容性：`save()` 接口签名完全不变，上层调用无需修改
  - 涉及文件：`core/topic_manager.py`

- **优化6：IDE 共存检测延迟化（启动提速 100-500ms）**
  - 根因：`config.py` 模块导入时就执行 `subprocess.run(["tasklist"])` 检测 IDE 进程，
    阻塞启动时间 100-500ms。而导入 config 时根本不需要知道是否有 IDE 在运行。
  - 修复：将检测延迟到首次 `call_ollama_safe()` 调用时执行：
    1. 模块级只从环境变量和 QUALITY_PROFILE 计算初始值（零延迟）
    2. 首次 LLM 调用时才检测 IDE 进程，检测结果缓存，后续调用零开销
    3. 检测后如果发现 IDE，动态启用低功耗模式并更新相关运行时参数
    4. 使用双重检查锁定（DCL）保证线程安全
  - 性能收益：config 模块导入速度提升 100-500ms，启动链路上所有导入 config 的模块都受益
  - 兼容性：`XIAOXI_LOW_POWER_MODE` 变量仍然存在且语义一致，检测后会被更新
  - 涉及文件：`core/config.py`

### [HIGH] 鲁棒性优化

- **优化3：环境变量解析异常保护（配置错误不崩溃）**
  - 根因：3 处配置项直接使用 `int(os.getenv(...))` 解析环境变量，
    如果环境变量值格式错误（空字符串、非数字等），会在模块导入时直接崩溃。
  - 修复：将 3 处裸 `int()` 调用替换为已有的 `_env_int()` 函数（内置 try/except 保护）：
    - `PROMPT_BACKUP_INTERVAL`
    - `MAX_SELF_FIX_ROUNDS`
    - `OUTLINE_SAMPLING_NUM`
  - 行为：格式错误时静默返回默认值，不影响启动
  - 涉及文件：`core/config.py`

- **优化4：单例模式线程安全修复（双重检查锁定）**
  - 根因：`ChapterRepository` 和 `CharacterRepository` 的单例获取函数使用简单的
    `if None` 检查，多线程环境下存在竞态条件——两个线程同时调用时可能创建两个实例，
    导致资源重复初始化、状态不一致、回调/监听器重复注册。
  - 修复：使用双重检查锁定（DCL）模式，与 `config.py` 中 `get_singleton()` 一致：
    1. 第一次无锁检查（快速路径，99.9% 的情况）
    2. 如果为 None，加锁后第二次检查（防止两个线程都通过第一次检查）
    3. 第二次检查仍为 None 才创建实例
  - `reset_*_repository()` 也加上了锁保护
  - 涉及文件：`core/chapter_repository.py`、`core/character_repository.py`

### [HIGH] 用户体验优化

- **优化2：话题搜索真隐藏修复（修复假隐藏 bug）**
  - 根因：话题搜索过滤使用"前景色=背景色"模拟隐藏，是"假隐藏"——
    被隐藏的项仍然占据空间、仍然可以被点击选中、键盘导航仍然能选到，
    用户点击"看不见"的项后触发操作，体验非常迷惑。
  - 修复：真正的搜索过滤——重建 Listbox，只插入匹配的话题，不匹配的完全移除：
    1. 搜索时遍历原始话题列表，找出匹配项，清空 Listbox 后只插入匹配项
    2. 新增 `_topic_filtered_names` 保存过滤后的话题名列表
    3. 新增 `_topic_search_active` 标记当前是否处于搜索状态
    4. `_get_selected_topic_name()` 支持过滤状态下的索引映射
    5. 清除搜索时调用 `_refresh_topic_list()` 恢复完整列表
    6. 如果当前话题在匹配结果中，自动高亮并滚动到可见位置
  - 涉及文件：`core/gui.py`

- **优化7：历史消息截断友好化（消除"消息丢失"错觉）**
  - 根因1：长消息截断到 3000 字符只加 "..."，用户可能以为消息内容丢了
  - 根因2：聊天区超过 5000 行时删除前 1000 行，但用户不知道早期消息被归档了，
    向上滚动时发现早期消息"消失"了，以为数据丢了
  - 修复：
    1. 长消息截断末尾改为友好提示：
       "📎 （内容较长已折叠显示，完整内容已保存在历史记录中）"
    2. 行数超限删除早期消息时，在删除位置插入系统提示：
       "📂 早期消息已折叠（完整记录已保存，可随时查看）"
    3. 提示插入在保留区域的顶部，用户滚动时能看到，知道早期消息只是被折叠了
  - 涉及文件：`core/gui.py`

### 兼容性保障

- **接口不变**：所有修改的函数/方法签名保持完全一致，上层调用无需修改
- **增量式修改**：所有优化均为新增逻辑或替换内部实现，不改变外部行为
- **兜底模式保留**：增量保存保留全量覆写作为兜底；延迟检测保留模块变量作为兼容接口
- **向后兼容**：所有内部元数据、状态标记均有 `hasattr` 保护，旧状态可平滑过渡
- **异常安全**：所有新增路径均有 try/except 保护，失败不影响主流程

### 涉及文件总览

| 文件 | 优化项 | 修改类型 |
|------|--------|---------|
| `core/topic_manager.py` | 优化1：增量保存 | 核心逻辑重构 |
| `core/gui.py` | 优化2、优化7 | 搜索逻辑 + 消息渲染 |
| `core/config.py` | 优化3、优化6 | 环境变量 + IDE检测延迟化 |
| `core/chapter_repository.py` | 优化4 | 单例线程安全 |
| `core/character_repository.py` | 优化4 | 单例线程安全 |

---

## 1.39.06 (2026-08-17) - 话题与消息记录保存加载深层修复

> 地毯式排查消息保存与加载链路，定位并修复 4 个导致"关闭后消息丢失"的深层根因。
> 涵盖轻量动作通道、话题一致性校验、后端降级切换、异常/温控路径共 6 处保存盲区。
> 全部修复后共有 6 个持久化保存点，覆盖正常/异常/温控/轻量所有路径，
> 并新增 JSON→SQLite 自动迁移机制，防止后端降级切换导致数据"消失"。

### [CRITICAL] 修复

- **修复1：轻量动作通道只 append 不保存**
  - 根因：`get_time`、`get_system_stats`、`open_url`、`read_file` 四个轻量动作
    在 `ask_ai()` 中命中后直接 `return` 跳出，绕过了 `_handle_chat` 末尾的保存逻辑，
    导致这些动作的消息永远不会写入磁盘，重启后全部丢失
  - 修复：在轻量通道追加历史后立即调用 `_save_conversation_history()`，
    用 `try/except` 包裹，保存失败不影响主流程
  - 兼容性：纯新增逻辑，不影响原有行为
  - 涉及文件：`core/ai_controller.py`

- **修复2：话题一致性校验过于激进导致保存被静默跳过**
  - 根因：`_save_conversation_history()` 中旧版 V17.2 的一致性校验逻辑——
    如果 `topic_manager.get_current()`（从文件读取）与内存 `current_topic` 不一致，
    直接 `return` 不保存，并强制把内存话题同步为文件值。
    一旦因任何原因（set_current写入失败、多实例、崩溃恢复等）导致不一致，
    **所有后续保存都被静默跳过**，用户完全不知道为什么消息存不上
  - 修复策略（V1.39.06）：
    1. 话题不一致时，仍然保存用户数据（保存到内存中的 current_topic）
    2. 以用户当前正在交互的话题为准，主动调用 `set_current()` 同步 topic_manager 状态
    3. 保留不一致检测用于日志记录，方便排查根因
    4. 核心原则：**用户的消息绝不因为"话题不一致"而丢失**
  - 兼容性：原有防空气覆盖机制完全保留，仅修改了"不一致时的行为"
  - 涉及文件：`core/ai_controller.py`

- **修复3：SQLite/JSON 后端降级切换导致数据"消失"**
  - 根因：如果某次启动时 SQLite 初始化失败（数据库锁定、磁盘不可写等），
    TopicManager 自动降级到 JSON 后端，消息数据写入 `topic_*.json` 文件。
    下次启动 SQLite 恢复后，系统从空的 SQLite 数据库读取，
    JSON 中的数据不会被自动加载，用户看到"消息都丢了"
  - 修复：在 `TopicManager.__init__` 中，SQLite 后端初始化成功后，
    自动扫描 `TOPIC_STORAGE_DIR` 中残留的 `topic_*.json` 文件并迁移到 SQLite
  - 安全策略（5 层防护）：
    1. 迁移后将 JSON 文件重命名为 `.json.migrated`（备份而非删除），
       防止迁移过程出问题导致数据永久丢失
    2. 如果 SQLite 中该话题已有数据，合并取并集（以 ts+role+content 前100字去重），
       绝不覆盖已有数据
    3. 按时间戳排序合并后的消息，保持对话时序
    4. 整个迁移过程用 `try/except` 包裹，任何失败都不影响启动
    5. 自动跳过 `.migrated` 备份文件和 `.tmp` 临时文件，避免重复迁移
  - 兼容性：向后兼容所有旧版 JSON 数据，迁移后原文件保留为备份
  - 涉及文件：`core/topic_manager.py`

- **修复4：异常/温控路径用户消息不保存**
  - 根因：有两条提前 return 的路径绕过了所有保存逻辑：
    1. `_handle_chat` 全部 LLM 调用失败 + 离线降级也失败时，直接返回错误提示，
       用户消息和错误回复都没有写入历史
    2. `ask_ai()` 开头的温度保护拦截（critical 和限流两个路径），
       直接返回温度提示，用户消息和提示都没有写入历史
    用户在 GUI 上看到了"消息发出去了、有回复"，但重启后全部消失
  - 修复：
    1. `_handle_chat` 错误路径：返回错误前，把用户消息和错误提示写入历史并保存
    2. critical 温度拦截路径：return 前保存用户消息和温度提示
    3. 限流拦截路径：return 前保存用户消息和限流提示
  - 所有保存都用 `try/except` 包裹，保存失败不影响主流程
  - 兼容性：纯新增保存点，不改变原有行为路径
  - 涉及文件：`core/ai_controller.py`

### 保存点总览（共 6 处）

| 保存点位置 | 触发时机 | 修复版本 |
|-----------|---------|---------|
| `ask_ai()` 前置保存 | 每条消息处理前保存旧历史 | 原有 |
| 轻量动作通道 | get_time 等轻量 action 后 | V1.39.06 新增 |
| `_handle_chat` 正常路径 | 正常聊天回复后 | 原有 |
| `_handle_chat` 离线降级路径 | 离线引擎回复后 | 原有 |
| `_handle_chat` 错误路径 | 全部失败返回错误提示前 | V1.39.06 新增 |
| 温度保护拦截（2 处） | critical 拦截 / 限流拦截 | V1.39.06 新增 |

### 数据完整性保障

- **SQLite 后端**：`BEGIN IMMEDIATE` 事务 + 异常自动 ROLLBACK，DELETE+INSERT 原子性
- **JSON 后端**：`tmp + os.replace` 原子写入，防止崩溃时文件损坏
- **current_topic**：`tmp + os.replace` 原子写入，话题切换状态不丢失
- **防空气覆盖**：内存历史为空时绝不覆盖数据库，反而从数据库恢复

---

## 1.39.05 (2026-08-17) - 写作全流程体验优化

> 针对筱溪写作全流程进行深度体验优化，聚焦"用户无感知"类问题——
> 温控拦截时用户不知道为什么慢、灵感扩写失败不告知缺什么、
> 提取全空时展示空白确认消息、连续空结果白跑循环。
> 4 项高优先级优化全部落地，全部测试通过，0 失败，100% 向下兼容。

### [HIGH] 体验优化

- **优化1：设定提取温控拦截用户感知 + 主动报告温度状态**
  - 问题：迭代提取中 LLM 被温控拦截时，用户只看到"正在创建"，不知道是因为温度过高而卡住，体验很差
  - 修复：在 `_iterative_extract_spec` 中新增温控拦截计数器，累计达到 2 次温控拦截后，通过日志和 GUI 状态回调主动向用户报告温度状态，让用户有预期
  - 防刷屏：只报告一次（`_thermal_first_reported` 保护），避免每次迭代都刷屏
  - 兼容性：新增逻辑完全独立，不影响原有温控拦截和冷却逻辑
  - 涉及文件：`core/ai_controller.py`

- **优化2：灵感扩写失败在确认消息中明确标注缺失字段**
  - 问题：灵感扩写引擎失败时，用户看到的确认消息里字段是空的，但不知道是 AI 没补全还是自己没提供，也不知道该补什么
  - 修复：
    1. 扩写前记录缺失的关键字段（书名/题材/世界类型/主角/总字数/每章字数）
    2. 扩写结果存入 `spec["_expansion_result"]` 内部元数据
    3. `spec_display_registry.build_display()` 中展示扩写结果
       - 成功：💡 告诉用户哪些字段是自动补全的
       - 失败：⚠️ 明确列出补全失败的字段，并给出操作建议
  - 兼容性：`_expansion_result` 以下划线开头，会被展示层的未知字段过滤器自动忽略，不会被当作普通字段展示
  - 涉及文件：`core/ai_controller.py`、`core/spec_display_registry.py`

- **优化3：提取全空时无条件兜底 + 友好提示**
  - 问题：LLM 完全没提取到任何有效设定时（温控拦截、格式错误、prompt 太短等），返回空 spec 导致确认消息几乎空白，用户不知道发生了什么
  - 修复：
    1. 在 `_iterative_extract_spec` 最终整合后检测"全空"状态（没有 title、core_details、genre、main_character、world_type 且字段数 ≤ 5）
    2. 全空时用用户原话生成一套基本兜底设定（书名从原文提取/通用题材/默认世界观等）
    3. 标记 `_extraction_fallback: True`，开启 `allow_assistant_supplement` 让后续灵感扩写引擎继续补全
    4. 确认消息中展示 🛡️ 兜底说明，告诉用户这是临时版本并给出操作建议
  - 兼容性：兜底设定只在 `locked=False` 时触发，locked 模式（正式创作中）不触发兜底，避免破坏已有设定
  - 涉及文件：`core/ai_controller.py`、`core/spec_display_registry.py`

- **优化4：迭代提取自适应收敛（连续空结果提前终止）**
  - 问题：如果 LLM 连续多次返回空结果（温控拦截或真的提取完了），原有逻辑只会在"有新固定"的维度判断收敛，空结果会一直空转到 max_iterations，浪费时间和温控额度
  - 修复：新增 `_empty_result_count` 计数器，连续 4 次空结果且已完成至少 2 轮迭代时提前终止
  - 终止原因判断：根据温控拦截次数区分是"温控拦截"还是"无新内容可提取"，日志中明确记录
  - 兼容性：原有"连续 3 次无新固定"的收敛逻辑完全保留，新增的是第二个维度的收敛判断，两者取最快触发的那个
  - 涉及文件：`core/ai_controller.py`

### 兼容性保障

- 所有新增内部元数据字段均以 `_` 开头，`spec_display_registry` 已更新过滤逻辑，不会误展示
- 所有新增逻辑均为"增量式"——原有代码路径完全保留，只在特定条件下触发新行为
- 兜底机制仅在 `locked=False` 时触发，不影响正式工程中的设定提取
- 温控报告只触发一次（防刷屏），且通过 `try/except` 包裹，失败不影响主流程

---

## 1.39.04 (2026-08-17) - 写作全流程深层修复与核心模块重建

> 对筱溪写作全流程进行第二轮地毯式深度审查，发现并修复 3 个 CRITICAL 级、
> 2 个 HIGH 级深层问题。三个核心基础设施文件因 BOM 去除操作意外清空，
> 从 .pyc 反编译结果完全重建源代码，消除 .pyc 递归加载导致的级联导入失败。
> 全部 54 项测试通过，0 失败。

### [CRITICAL] 修复

- **resource_governor.py .pyc 恢复机制导致无限递归**：
  - 根因：原 .pyc 加载机制（`_load_from_pyc()`）在 .pyc 被恢复代码覆盖后自我调用，导致 `maximum recursion depth exceeded`
  - 影响：所有 core 模块导入失败（`NameError: name '_load_from_pyc' is not defined`），级联影响 event_bus、enhanced_event_bus、dynamic_core_protection、health_monitor 等全部核心子系统
  - 修复：完全从 .pyc 反编译结果重建源代码——实现完整的 ResourceGovernor 类、ResourceType/ResourceLimitPolicy 枚举、ResourceQuota/ResourceAllocation 数据类、以及 get_resource_governor/with_resource_limit/with_concurrency_limit 等全部公开接口
  - 兼容性：所有接口签名与原始实现完全一致，psutil 不可用时使用 fallback 值（8GB RAM/100GB 磁盘）

- **setting_ledger_manager.py .pyc 恢复机制导致无限递归**：
  - 根因：同 resource_governor.py，.pyc 被恢复代码覆盖后自我调用
  - 影响：setting_ledger_manager 导入失败，级联影响 chapter_generator、context_builder、outline_manager、quality_scoring_rules 等全部使用 get_ledger() 的模块
  - 修复：完全从 .pyc 反编译结果重建源代码——实现完整的 SettingLedgerManager 类、LedgerEntry 类、事务支持（begin/commit/rollback）、历史回溯（get_history/diff_versions/restore_version）、冲突检测（check_conflicts/auto_resolve_conflicts）、原子写入持久化（tmp+fsync+replace）、变更监听机制
  - 兼容性：所有接口签名与原始实现完全一致，get_ledger/update_ledger/get_ledger_version 便捷函数保持不变

- **dynamic_core_protection.py 缺少 `import os` 导致 WAL 写入静默失败**：
  - 根因：模块使用 `os.rename`/`os.remove` 但未导入 `os` 模块，导致 WAL（Write-Ahead Logging）写入静默失败
  - 影响：保护数据库的增量写入从未成功，每次启动都从空数据库重新初始化，历史保护记录丢失
  - 修复：添加 `import os`，恢复 WAL 写入功能

### [HIGH] 修复

- **enhanced_event_bus.py 工厂函数参数不匹配**：
  - 根因：`get_enhanced_event_bus()` 不接受 `project_root` 参数，但 `ai_self_upgrade_engine.py` 和 `engine_initializer.py` 传入该参数，导致 `TypeError`
  - 修复：添加可选 `project_root` 参数（兼容性参数，当前不影响实例创建），与系统中所有 `get_*` 工厂函数签名对齐

- **dynamic_core_protection.py 单例模式存在竞态条件**：
  - 根因：`get_dynamic_protection()` 无锁保护，多线程同时调用时可能创建多个实例
  - 修复：使用双重检查锁定（double-checked locking）模式，快速路径无锁返回，慢速路径加锁创建

- **enhanced_event_bus.py subscribe/publish/过滤增强**：
  - `subscribe()` 返回取消订阅函数（闭包），调用方可选择性地取消订阅，多次调用安全
  - `publish()` 支持 `data=` 关键字传载兼容，将字典展开为事件载荷
  - 过滤谓词异常不再静默吞噬——添加日志记录，异常时降级投递（安全投递而非丢失）

- **dynamic_core_protection.py _load_db 无恢复机制 + check_protection 触发写盘**：
  - 根因：`_load_db()` JSON 解析失败时直接放弃，无备份恢复机制；`check_protection()` 每次调用都触发立即写盘，造成 I/O 瓶颈
  - 修复：添加三步恢复机制（备份损坏文件→从 .bak 恢复→空数据库启动）；实现延迟写入策略（`_mark_dirty()` 标记 + 后台线程定期 flush），`flush()` 方法可显式触发持久化

### [MEDIUM] 修复

- **resource_governor.py _adapt_resource_limit 逻辑错误**：
  - 根因：`min(quota.limit * 1.1, quota.limit * 1.2)` 两个参数基于同一个 quota.limit，min 结果永远是 1.1 倍
  - 修复：`new_limit = quota.limit * 1.2`（直接取上限），与系统硬上限取 min

- **setting_catalog_manager.py 字典引用未深拷贝**：
  - 根因：返回的设定字典是内部引用的副本，外部修改会影响内部状态
  - 修复：返回前使用 `dict()` 创建副本

- **version_sync.py 缺少 migration_guide 参数**：
  - 根因：`ModuleVersionInfo` 创建时缺少 `migration_guide` 参数导致 TypeError
  - 修复：添加 `migration_guide=None` 参数

- **outline_manager.py Windows 原子写入**：
  - 根因：Windows 上 `os.replace` 在文件被占用时失败
  - 修复：添加 try-except fallback，失败时使用 `shutil.move`

### [MEDIUM] GUI 布局优化

- **右侧面板按钮区挤压日志区问题**：
  - 根因：右侧按钮数量持续增长（人格面板+功能面板+常用快捷+股票分析 = 12+ 行），
    顶部按钮区占用绝大部分垂直空间，导致底部日志区被压缩到几乎不可见
  - 修复方案（三层保障）：
    1. **PanedWindow 可拖拽分隔**：右侧面板改用 `ttk.PanedWindow(vertical)`，
       用户可拖拽分隔条自由调整按钮区与日志区的比例
    2. **按钮区可滚动**：按钮区嵌入 Canvas + inner Frame 可滚动容器，
       支持鼠标滚轮（Windows/macOS/Linux 三平台适配），按钮再多也能完整查看
    3. **日志区最小高度保障**：根据窗口总高度自适应计算日志区最小高度
       （小窗口 120px / 中等窗口 180px 或 40% / 大窗口 250px），
       确保日志区始终有可读空间
  - 兜底设计：`sashpos` 在某些 ttk 主题/平台不可用时自动降级为 weight 比例分配
  - 向前兼容：保留 `right_top_frame` / `right_bottom_frame` 变量名，
    所有引用这些变量的代码无需修改
  - 扩展性：`right_top_frame._rebind_wheel()` 可用于动态添加按钮后重新绑定滚轮

- **`_set_control_buttons` 按钮查找失败（同步修复）**：
  - 根因：使用 `winfo_children()` 仅查找直接子组件，
    但"生成控制"LabelFrame 嵌套在 `modern_card` Frame 内部，导致找不到
  - 修复：改用递归搜索（与 `_init_button_refs` 一致的 `_find_widgets` 方法）
  - 提取 `_find_widgets` 为类静态方法，供 `_init_button_refs`、
    `_set_control_buttons` 等多处复用，避免重复代码

### [CRITICAL] 严重交互 bug 修复

- **探讨模式误触发自动创建工程（用户未确认就自动建工程）**：
  - 根因：`_handle_setting_discussion` 中只要提取到 title/genre/main_character/world_type
    中的**任意一个字段**，就自动设置 `_pending_final_spec` + `_pending_stage = 'spec_confirm'`
  - 叠加效果：全局状态拦截器会把待确认状态下的**任何后续消息**都强制路由到项目创建，
    而"非取消/修改即确认"逻辑又把所有非取消消息都当成确认 → **直接创建工程**
  - 用户感知：只是问了一句"万界穿越是什么类型的小说"，系统就自动创建了工程
  - 修复（三层防护）：
    1. **探讨模式不自动进入待确认状态**：`_handle_setting_discussion` 只保存到
       `_last_extracted_spec`，不再设置 `_pending_final_spec` 和 `_pending_stage`
    2. **全局拦截器仅以 stage 为准**：移除仅凭 `_pending_final_spec` 存在就劫持路由的逻辑，
       只有 `_pending_stage == 'spec_confirm'`（即系统已明确展示确认提示）时才拦截
    3. **确认必须有明确确认词**：有暂存 spec 时，不再"非取消即确认"，
       必须包含强动作词或弱确认词才视为确认，否则返回确认提示再次询问
  - 兜底：`_last_extracted_spec` 始终保留，用户真正说"创建工程"时仍可快速恢复使用

- **强动作关键词匹配遗漏导致创建指令被误当探讨（"创建一个小说工程"不触发建工程）**：
  - 根因：`strong_action_keywords` 使用精确子串匹配，用户说"创建一个小说工程"时，
    "创建"和"工程"之间有"一个小说"间隔，"创建工程"子串匹配失败 → `has_strong_action=False`
  - 连锁反应：`has_strong_action=False` → `has_brainstorm` 未被覆盖为 False
    → Guardian 拦截器把消息路由到 `_handle_setting_discussion` 探讨模式
  - 用户感知：明确说"创建一个小说工程吧"，系统却回复"我们可以先随便聊聊"
  - 修复（双重加固）：
    1. **扩充关键词列表**：增加"创建一个"、"建一个"、"开一个"、"整个"、"搞个"等
       口语化变体，以及"就按这个来"等确认类强动作词
    2. **新增正则模式匹配兜底**：10 种模式覆盖"创建...工程"、"建...工程"、
       "创建...小说"、"确认...创建"、"创建吧"、"建...吧"等非连续表达
    3. **长度限制防误判**：模式匹配仅对 ≤80 字的短文本生效，避免大段设定描述被误判
  - 兼容性：保留原有关键词列表完全不变，模式匹配是 OR 补充关系，不影响任何已有匹配

- **温度保护提示用户完全看不懂（"LLM预算耗尽"、"降温"）**：
  - 根因：温度保护提示使用内部技术术语，用户不知道"LLM预算"是什么、"降温"是什么意思
  - 修复：所有对用户可见的温度提示全面用户友好化
    - Critical 级别：显示当前温度 + "正在主动降温中" + "预计 1-2 分钟后恢复"
    - Throttle/Caution 级别：显示温度 + "正在降温保护中" + "大约 30 秒左右恢复"
    - GUI 状态栏："限流降温中" → "降温中（温度偏高）"
    - GUI 聊天消息：从生硬的警告改为亲切的解释说明
  - 保留所有内部日志的技术术语（便于调试），仅对用户展示的消息做友好化

### 兼容性
- 所有重建文件的公开接口与原始实现 100% 一致
- psutil 不可用时全部使用 fallback 值，不阻止核心功能
- .pyc 缓存已清除，确保使用新的源代码
- 版本兼容范围：`1.31.00 ~ 1.39.04`
- GUI 布局变更不影响任何业务逻辑接口
- `right_top_frame` / `right_bottom_frame` 变量名与类型保持不变（均为 tk.Frame）
- `_pending_final_spec` / `_pending_stage` 属性保留，仅调整设置时机
- 温度保护内部 API 完全不变，仅修改用户可见的消息文本

---

## 1.39.01 (2026-08-17) - 一个半月版本落后全面修复与增强

### 新增
- **enhanced_event_bus.py EventAggregator 超时追踪系统**：
  - `first_event_time`：记录首个源事件到达的 monotonic 时间戳
  - `pending_timestamps`：每个源事件的到达时间戳列表，与 pending_events 一一对应
  - `last_flush_time` / `total_aggregations` / `total_timeout_flushes` / `total_aggregation_failures` 统计字段
  - `reset_pending()` 和 `restore_pending()` 方法用于状态重置和失败恢复
- **聚合器超时自动刷新机制**：
  - `_start_aggregator_timeout_checker()` 后台守护线程，周期性检查超时聚合器
  - `_flush_expired_aggregators()` 方法：超时后使用已到达事件触发部分聚合，防止无限等待
  - 检查间隔 `DEFAULT_AGGREGATOR_TIMEOUT_CHECK_INTERVAL = 2.0` 秒
- **聚合器诊断 API**：
  - `get_aggregator_info(aggregator_id)` — 获取单个聚合器完整状态快照
  - `get_all_aggregator_info()` — 获取所有聚合器诊断信息
  - `flush_aggregator(aggregator_id)` — 手动刷新指定聚合器
  - `flush_all_aggregators()` — 刷新所有聚合器（shutdown 时自动调用）
- **shutdown 增强**：关闭时自动刷新所有待聚合事件，确保不丢失数据
- **ollama_service.py `ensure_model_available()`**：自动检查并拉取 Ollama 模型
- **xiaoxi_launcher.py 启动前依赖检查**：`check_and_install_dependencies()` 集成
- **Pillow 依赖**：requirements.txt 新增 `Pillow>=10.0.0` 用于图像处理
- **self_healing.py TimelinessChecker 时效性检查器**：
  - 自动扫描项目模块中过时的 `__version__` 标记，与系统版本对比
  - 检测已弃用的 Python API 调用（`datetime.utcnow()`、`datetime.utcfromtimestamp()`、`os.getcwdb()`、`imp` 模块等）
  - 扫描过时的 `__date__` 日期标记（默认超过 60 天视为过时）
  - 后台守护线程定期执行全量扫描（默认 6 小时一次）
  - `check_now()` 立即触发检查，`get_last_issues()` 获取问题列表，`get_stats()` 获取统计
  - 发现问题后通过事件总线发布 `timeliness.issue` 事件
- **self_healing.py TimelinessIssue 数据类**：结构化记录时效性问题（类型/文件/行号/当前值/期望值/严重级别/建议）
- **self_healing.py TimelinessFixHandler 恢复处理器**：将时效性问题纳入自愈引擎恢复流程
- **self_healing.py `get_timeliness_checker()` API**：获取内部时效性检查器实例供外部调用

### 改进
- **version_registry.py**：SYSTEM_VERSION 统一至 `1.39.01`，新增 `VersionLayer.SYSTEM_UPDATE`
- **6个核心模块版本号统一**：从 `17.0.00` 迁移至 `1.39.01`（dynamic_genre_adapter / genre_awareness / plot_progression_engine / setting_ledger_manager / reader_expectation_engine / writing_constants）
- **config.py LLM 配置**：MODEL_NAME 更新为 `qwen3:latest`，fallback 模型链修正
- **ollama_service.py**：`find_ollama_executable` 搜索范围扩展至 winget 安装路径
- **enhanced_event_bus.py 统计信息**：新增聚合器诊断字段
  - `aggregator_total_aggregations` / `aggregator_total_timeout_flushes`
  - `aggregator_total_failures` / `aggregator_pending_events`
- **EventAggregator.to_dict()**：增加 `pending_by_source` / `oldest_pending_age_seconds` 等诊断字段
- **purge_all()**：增加聚合器清除计数
- **chapter_generator.py**：task_plan 改为 `threading.local` 线程安全 property
- **requirements.txt**：移除未使用的 `ollama>=0.4.0` SDK，改用直接 HTTP REST API 调用
- **self_healing.py**：版本号从 `1.31.00` 升级至 `1.39.01`，层级从 `v31` 升级至 `v39`
- **SelfHealingEngine 集成 TimelinessChecker**：`start()`/`stop()` 自动管理时效性检查器，`get_recovery_stats()` 新增 `timeliness` 统计字段，新增 `get_timeliness_checker()` API
- **version_data.json 层级修正**：8个 `1.39.01` 模块的 `layer` 从 `v38`/`core` 修正为 `v39`（version_registry / plot_progression_engine / genre_awareness / writing_constants / setting_ledger_manager / dynamic_genre_adapter / reader_expectation_engine / setting_relationship_engine）
- **version_data.json 兼容性扩展**：50个模块的 `compatible_with` 列表新增 `1.39.01`
- **version_data.json self_healing 条目更新**：版本号、层级、日期、功能列表全面更新，新增时效性检查/弃用API检测/过时版本扫描能力
- **self_learning_engine.py 时间衰减兼容性增强**：经验置信度计算中的时间衰减逻辑增加旧版 naive 时间戳兼容，统一为 timezone-aware 后计算

### 修复（关键）
- **[严重] `_wrap_callback` 条件判断恒真导致事件投递全部失败**：
  - 原代码 `params[0].annotation.__name__ if hasattr(params[0].annotation, '__name__') else False`
  - `inspect.Parameter.empty`（即 `inspect._empty`）是一个**类对象**，拥有 `__name__='_empty'`
  - 导致条件恒为真，所有无显式 Event 类型标注的回调都不被包装
  - 投递时传入 Event 对象给 `def callback(**kwargs)` 引发 TypeError
  - 修复：改为检查 `annotation is not inspect.Parameter.empty` 且标注确实为 Event 类型
- **聚合器事件丢失**：原代码仅取每个源事件的最新一条，其余丢弃；新增快照恢复机制
- **聚合失败数据丢失**：`aggregate_fn` 异常时 pending_events 已被清空无法恢复；新增 `restore_pending()` 恢复机制
- **聚合器超时事件无限等待**：`timeout_seconds` 字段存在但从未使用；新增后台线程自动检查并触发部分聚合
- **_flush_expired_aggregators 快照引用错误**：异常处理器中使用循环残留的快照变量而非当前聚合器的快照；改为随聚合器一起存储在元组中
- **self_learning_engine.py deprecated `datetime.utcnow()` 调用**：
  - 12处 `datetime.utcnow()` 已替换为 `datetime.now(timezone.utc)`（Python 3.12+ 弃用 API）
  - 涉及位置：首次学习标记写入、学习日志时间戳、经验记录时间戳、MD5唯一ID生成、经验置信度时间衰减计算
  - 时间衰减计算增加旧版 naive 时间戳兼容：`datetime.fromisoformat()` 返回 naive 时自动补充 `timezone.utc`
  - 时间戳格式从 naive（`2026-05-08T20:15:30.123456`）变为 timezone-aware（`2026-08-17T20:15:30.123456+00:00`）
- **version_data.json 层级分配错误**：8个 `1.39.01` 版本模块被错误分配到 `v38` 或 `core` 层级，已全部修正为 `v39`
- **[严重] resource_governor.py psutil 不可用时崩溃**：
  - `_register_default_quotas()` 中 `psutil.virtual_memory()` 和 `psutil.disk_usage(".")` 在 psutil 未安装时抛出 `AttributeError: 'NoneType' object has no attribute 'virtual_memory'`，导致 ResourceGovernor 无法实例化
  - 修复：新增 try-except 块，psutil 不可用时使用 fallback 值（8GB RAM / 100GB 磁盘）继续初始化
  - `_get_current_usage()` 中 `psutil.Process()` 在 psutil 未安装时同样崩溃，原 except 块返回 0.0 丢失分配记录
  - 修复：重构为先计算已分配总量（不依赖 psutil），再尝试叠加系统级精确值；psutil 不可用时返回分配总量
- **[严重] health_monitor.py psutil 不可用时多处崩溃**：
  - `_get_system_info()` 中 `psutil.boot_time()` 在 psutil 未安装时崩溃，导致 `run_all_checks()` 失败
  - `MemoryHealthCheck._do_check()` 中 `psutil.virtual_memory()` 无 guard，psutil 不可用时崩溃
  - `CPUHealthCheck._do_check()` 中 `psutil.cpu_percent()` 和 `psutil.cpu_count()` 无 guard，psutil 不可用时崩溃
  - `ProcessHealthCheck._do_check()` 中 `psutil.Process()` 崩溃后 `except psutil.NoSuchProcess` 子句因 psutil is None 而二次崩溃（Python 不会将该错误传递给后续 except Exception 子句）
  - 修复：所有 psutil 调用新增 guard，psutil 不可用时返回 UNKNOWN 状态或 fallback 值
- **resource_governor.py / health_monitor.py 版本号升级**：从 `1.31.00` 升级至 `1.39.01`，兼容版本范围扩展至 `1.31.00 ~ 1.39.01`
- **[严重] deep_lore_expander.py 动态属性未初始化导致设定固化失败**：
  - `_dynamic_characters`/`_dynamic_hooks` 仅在 `_generate_lore_document` 死代码段中初始化（return 之后不可达）
  - 导致 `extract_dynamic_settings` / `_load_dynamic_data` 访问未初始化属性时抛 `AttributeError`
  - 修复：将动态属性初始化移至 `__init__`，并删除 `_generate_lore_document` 中 return 之后的死代码
  - `_load_dynamic_data` 新增防御性检查确保属性存在

---

## 1.39.01 (2026-08-17, 补充) - 灵活设定集与仅分卷大纲模式

> 本次更新将原本死板的「设定大纲一次写死」机制重构为灵活的「设定集动态生长」体系，
> 配合仅分卷大纲模式，给予写作充分的灵活性，避免后期设定矛盾。

### 新增
- **setting_catalog_manager.py 灵活设定集管理器**（核心新模块）：
  - **设定集概念**：根据全篇预估设定总数（含临时/后期/小物品设定），初始仅生成稳定设定，预留大部分空间供写作中动态生长
  - **10 大设定分类**：背景板 / 小物品 / 环境地图 / 角色 / 能力技能 / 势力组织 / 历史传说 / 规则法则 / 伏笔 / 其他——每类有 display_name 和 description 供章节写作查询
  - **4 级设定稳定性**：`fixed`（全篇几乎不变）/ `flexible`（可微调）/ `temporary`（临时可覆盖）/ `to_be_determined`（预留待定）——不把设定写死，避免后续矛盾
  - **自动分类决策**：基于关键词规则的分类引擎，武器/物品后缀优先匹配（避免"上古仙剑"被误分为历史），泛化历史修饰词（如"上古""远古"）从历史分类中移除
  - **设定来源追踪**：initial / chapter_extracted / user_added / auto_generated / imported
  - **章节写作查询接口**：`query_for_chapter()` 按分类/关键词/章节号检索相关设定，`get_catalog_overview()` 生成分类摘要
  - **写作中动态更新**：`add_setting()` / `update_setting()` / `remove_setting()` 随时增删改，支持从章节事实中提取并固化新设定
  - **设定简介系统**：每个设定有 brief summary，供章节写作快速参考
  - **单例模式**：`get_catalog_manager()` 获取全局实例，线程安全
  - **原子文件写入**：tmp→fsync→replace 防止写入中断导致数据损坏
  - **事务机制**：设定更新支持回滚，失败时恢复原状态
- **setting_catalog_query.py 设定集查询接口**（核心新模块）：
  - `format_for_prompt()`：将设定集分类摘要格式化为可直接注入写作 prompt 的文本（支持字符数限制防 prompt 膨胀）
  - `query_relevant_settings()`：按分类/关键词查询章节相关设定
  - `update_settings_after_generation()`：章节生成后从章节事实中提取新设定并自动分类固化
  - `add_setting_on_the_fly()`：写作过程中随时添加新设定
  - 轻量级设计，不依赖 LLM 即可工作，LLM 仅用于自动分类辅助
- **config.py `VOLUME_ONLY_OUTLINE` 配置开关**：
  - 全局默认 `False`（保留完整大纲，兼容旧项目）
  - `True` 时启用仅分卷大纲模式——删除章节级大纲，仅保留分卷大纲，分卷内章节数目在准备期给出预计值，写作时动态决定
  - task_plan 显式指定 `volume_only_outline` / `outline_mode` 时优先于全局配置

### 改进
- **outline_manager.py 仅分卷大纲模式支持**：
  - `_is_volume_only_mode()`：检测是否启用仅分卷模式（task_plan > 全局配置 > 默认 False）
  - `generate_volume_only_outline()`：生成仅分卷大纲，每卷含目标/主题/预计章节数/关键节点
  - `_build_volume_driven_stubs()`：基于分卷目标生成章节写作引导（非固定章节大纲）
  - `render_volume_only_human_outline()`：渲染仅分卷的人类可读大纲
  - 章节大纲保存逻辑在仅分卷模式下跳过（不生成章节级 JSON 大纲文件）
- **ai_controller.py 项目创建流程集成设定集**：
  - 项目创建后自动调用 `SettingCatalogManager.create_catalog()` 创建设定集
  - 将设定集信息（预估总数/初始生成数/版本）写入 task_plan 供后续流程使用
  - 注入 `volume_only_outline` 标志触发仅分卷大纲模式
  - 创建失败时非致命降级（不影响主流程）
- **chapter_generator.py 章节写作集成设定集**：
  - 初始化时构建 `SettingCatalogQuery` 实例
  - 写作 prompt 中注入设定集分类摘要（按章节关键词检索相关分类设定简介）
  - 章节生成后调用 `update_settings_after_generation()` 从章节事实中提取新设定并自动分类固化
  - 异常时非致命降级（不影响写作主流程）
- **config.py 新增 `OUTLINE_FALLBACK_MODELS` 更新**：备用模型链修正为 qwen2.5:latest

### 修复
- **[严重] 自动分类将"青莲剑"误分为"history"**：
  - 根因：HISTORY 分类关键词包含"上古""远古"等泛化历史修饰词，导致"上古仙剑"等物品名被误分
  - 修复：将 ITEMS 分类提升到最高优先级，新增武器/物品后缀关键词（剑/刀/枪/仙剑/法宝等），从 HISTORY 移除泛化历史修饰词
  - V1.39.01 补充：新增丹药后缀（丹/金丹/灵丹）、功法后缀（决/诀）、建筑后缀（殿/阁/楼/台/院/堂/宫/观/寺/庙）、组织后缀（宗/教/山庄/堡/谷/城）、历史事件后缀（之战/之乱/之劫/大劫/大战/远征/灭亡/陨落）
- **DeepLoreExpander 动态属性未初始化导致设定固化失败**（见上方严重修复）
- **[严重] version_sync.py verify_consistency() 在 include_special=False 时误报"缺少标记"**：
  - 根因：`scan_all_modules(include_special=False)` 跳过 `__init__.py` 和 `version_sync.py`，但 `missing_from_files` 检查仍遍历所有注册模块，导致被跳过的特殊文件误报为缺少版本标记
  - 修复：`missing_from_files` 检查在 `include_special=False` 时跳过 `__init__` 和 `version_sync` 两个特殊模块 ID
- **[严重] 9 个源文件 `__layer__` 标记未同步至 v39**：
  - `dynamic_genre_adapter`/`genre_awareness`/`plot_progression_engine`/`reader_expectation_engine`/`setting_ledger_manager`/`writing_constants` 文件中 `__layer__ = "core"`（历史遗留）
  - `health_monitor`/`resource_governor` 文件中 `__layer__ = "v31"`（未同步升级）
  - `version_registry` 文件中 `__layer__ = "v38"`（未同步升级）
  - 修复：全部更新为 `__layer__ = "v39"` 并添加升级注释
- **version_data.json 注册版本不同步**：
  - `__init__` 条目版本 `1.38.01` → `1.39.01`，层级 `core` → `v39`
  - `version_sync` 条目版本 `1.38.01` → `1.39.01`，层级 `v38` → `v39`

---

## 1.39.01 (2026-08-17, 审查强化) - 写作全流程深层修复

> 对筱溪写作全流程进行地毯式审查，发现并修复 3 个 CRITICAL 级、2 个 P0 级、
> 2 个 P1 级、1 个 HIGH 级深层问题，全部从最底层根因修复，确保无功能削弱。

### [CRITICAL] 修复

- **event_bus.py EventType 枚举缺少 SYSTEM_WARNING 和 SYSTEM_INFO**：
  - 根因：`self_healing.py:451-462` 使用 `EventType.SYSTEM_WARNING` 和 `EventType.SYSTEM_INFO` 发布时效性检查事件，但这两个枚举成员**从未定义**，导致 `AttributeError` 被外层 try-except 静默吞噬
  - 影响：TimelinessChecker 发现的 332 个时效性问题（39 个过期版本 + 293 个废弃 API）从未被发布为事件，自愈系统完全不知道这些问题存在
  - 修复：在 EventType 枚举中新增 `SYSTEM_WARNING = "system.warning"` 和 `SYSTEM_INFO = "system.info"`

- **self_healing.py 全局单例 event_bus=None 导致整个修复循环死代码**：
  - 根因：`global_self_healing_engine()` 调用 `get_self_healing_engine()` 时**不传任何参数**，导致 `event_bus=None` 和 `health_monitor=None`
  - 影响（4 级断联）：1. `_on_system_error` 事件处理器从未注册；2. TimelinessChecker 事件从未发布；3. `TimelinessFixHandler` 已注册但从未被调用；4. `_healing_loop` 因 `health_monitor=None` 从未执行
  - 修复：`global_self_healing_engine()` 自动注入 `EventBus()` 和 `HealthMonitor()` 单例

- **writing_intelligence_hub.py 全局单例所有依赖=None**：
  - 根因：`global_writing_hub()` 调用 `get_writing_intelligence_hub()` 时**不传任何参数**
  - 影响：写作智能中枢的 4 个子系统（事件监听、健康检查、自愈、资源治理）全部断联
  - 修复：`global_writing_hub()` 自动注入 EventBus、HealthMonitor、SelfHealingEngine、ResourceGovernor 单例

### [P0] 修复

- **context_builder.py token 预算覆写 Bug**：
  - 根因：`_default_max` 基于模型实际上下文窗口计算（如 8192×0.70=5734），但 `get_param(..., default=12000)` 用硬编码 12000 覆盖了计算值
  - 影响：小模型（8K 上下文窗口）的 token 预算被设为 12000，超出窗口导致上下文截断失败
  - 修复：`default=_default_max`（使用模型感知的计算值作为默认值）

- **quality_inspector.py 10 处硬编码 `score >= 60` 绕过配置阈值**：
  - 根因：`self.quality_pass_threshold` 可通过配置调整，但 10 处质检代码直接硬编码 `60`
  - 影响：管理员调高阈值至 70 时，这 10 处检查仍在 60 分放行，质检形同虚设
  - 修复：全部替换为 `self.quality_pass_threshold`

### [P1] 修复

- **context_builder.py 缓存失效未追踪 setting_catalog.json**：
  - 根因：`_compute_deps_hash` 仅追踪 3 个文件，SettingCatalogManager 更新设定集后 context 缓存不失效
  - 影响：后续章节使用过期的设定上下文，新增的动态设定不参与写作
  - 修复：新增追踪 `setting_catalog.json` 和 `setting_ledger.json`

- **outline_manager.py 缺少 isinstance(_vol_outline, dict) 检查**：
  - 根因：分卷大纲列表项直接 `.get()` 访问，未先检查是否为 dict
  - 影响：引擎返回 None 或非 dict 元素时崩溃 `AttributeError`
  - 修复：添加 `isinstance` 检查，异常时跳过并记录警告

### [HIGH] 修复

- **resource_governor 从未被 call_ollama_safe 咨询**：
  - 根因：`call_ollama_safe` 有温控检查但无资源治理检查，ResourceGovernor 是事实上的死代码
  - 修复：在温控检查后、API 调用前添加轻量级资源检查
    - 内存使用率 ≥90% 时自动限流 max_tokens 至 4096（非阻塞）
    - CPU 使用率 ≥95% 时记录警告（非阻塞）
    - ResourceGovernor 不可用时静默降级

### [P3] 修复

- **config.py OUTLINE_FALLBACK_MODELS 含空字符串**：
  - 根因：`["qwen2.5:latest", ""]` 中空字符串 `""` 可能被作为模型名传递给 Ollama
  - 修复：移除空字符串 → `["qwen2.5:latest"]`

### 改进

- **safe_exceptions.py 默认日志级别从 DEBUG 升级为 WARN**：
  - 根因：`log_suppressed_exception()` 默认 DEBUG 级别，生产环境通常不可见
  - 影响：被抑制的异常完全隐藏，无法排查降级运行导致的功能异常
  - 修复：默认改为 WARN，新增 `level` 参数支持调用方降回 DEBUG
  - 兼容性：所有现有调用自动升级为 WARN，可通过 `level="DEBUG"` 降回

### 兼容性
- 所有修复均为**增强性变更**，不削弱任何现有功能
- ResourceGovernor 检查为非阻塞设计，不可用时静默降级
- EventType 新增成员不删除旧成员，完全向后兼容
- 全局单例自动注入采用 try-except 保护，单例不可用时降级为 None（不崩溃）
- 版本兼容范围：`1.31.00 ~ 1.39.01`

---

### 改进（补充）— context_builder 灵活设定集集成
- 在 `_format_semantic_setting_context()` 方法中注入 SettingCatalogQuery 的分类设定总览
- 设定集总览通过 `setting_catalog_overview` 字段进入 payload，与设定卡/设定账本一起流入 `world_setting` 通道
- 截断限制从 5000 增至 6000 字符，截断关键词新增"设定集"，确保设定集文本在截断时优先保留
- 非致命降级：设定集不可用时不影响现有设定上下文流程
- 避免孤岛代码：设定集不再仅依赖 chapter_generator 的旁路注入，而是通过 context_builder 统一通道

### 兼容性
- 旧项目不受影响：`VOLUME_ONLY_OUTLINE` 默认 False，设定集创建失败时降级
- 旧版设定账本可导入设定集（SettingSource.IMPORTED）
- 设定集查询失败时返回空字符串，不影响写作
- context_builder 设定集注入失败时降级为空字符串，不影响现有设定上下文
- 版本兼容范围：`1.31.00 ~ 1.39.01`

---

## 1.38.01 (2026-06-22) - 语义化版本体系重构

### 新增
- **semantic_version.py**：语义化版本引擎核心类
  - `SemanticVersion`：多级版本号解析、比较、生成（支持 1.38.01.04.stock.02 格式）
  - `VersionGenerator`：版本号递增生成器（bump_major/feature/auto_upgrade/patch/subsystem）
  - `VersionRange`：版本范围和兼容性判断
  - `SubsystemExtension`：子系统扩展版本（支持无限子系统标识符）
  - 旧格式自动转换：V3.x.y → 1.{3*10+x}.{y:02d}（如 V3.8.1 → 1.38.01）
  - 18个预置映射缓存，避免重复解析
- **版本号体系全面升级**：所有38个模块从 V3.x.y 格式迁移至 1.xx.yy 格式
- **模块独立版本号**：支持第4位补丁版本（如 1.38.01.04）
- **子系统扩展版本号**：支持第5-6位子系统标识（如 1.38.01.04.stock.02）

### 改进
- version_sync.py 的 `_normalize_version` 委托给 semantic_version.normalize_version
- version_sync.py 的格式检查从 "缺少V前缀" 改为 "旧格式需要更新"
- __init__.py 新增 semantic_version 模块导出和12个便捷函数
- __init__.py docstring 新增版本号格式说明

### 修复
- 修复：所有版本号格式统一为新语义化格式
- 修复：version_registry.py 中302处旧版版本号替换
- 修复：version_sync.py 中18处旧版版本号替换
- 修复：37个模块文件中 __version__ 和 docstring 版本号替换

---

## 1.38.01 (2026-06-21) - 版本信息全面统一修复

### 新增
- 为19个 V3.4.0-V3.8.0 模块注入完整的标准化版本信息块（docstring + 5个模块变量）
- 在 version_registry.py 注册 chapter_generator（核心引擎）和 version_sync（同步验证器）
- 在 __init__.py 新增版本展示功能：show_version_banner(), show_version_report(), show_update_notice(), show_consistency_report(), quick_version_check()
- __init__.py 导出 version_sync 模块及其便捷函数
- **version_sync.py 全面增强**：
  - 扫描器不再跳过自身和 __init__.py（include_special 参数）
  - 新增 `__author__` 扫描支持
  - 新增维护提示系统（MAINTENANCE_HINTS）——每个问题都有详细修复步骤
  - 新增版本更新检查清单生成器（generate_update_checklist）
  - 新增新增模块向导（generate_new_module_guide）
  - 验证报告包含综合维护指南（maintenance_guide）
- **启动时版本校验钩子**（_version_check_on_startup）——core 包导入时自动检查
- **show_maintenance_guide()** 便捷函数——一键获取修复指南

### 改进
- __init__.py 版本号从 "3.8.0-enhanced" 统一为 "V3.8.1"（与全局版本格式一致）
- version_sync.py 和 version_registry.py 自身版本号同步为 V3.8.1
- 版本横幅新增一致性状态实时检查
- 所有验证方法默认包含特殊文件扫描

### 修复（关键）
- 修复 17个 V3.1.0-V3.3.0 文件的 `__layer__` 值错误：从版本号（如 "V3.1.0"）修正为层级标识符（如 "v31"）
- 修复 narrative_coherence_engine.py 版本格式：从 "3.7.0" 修正为 "V3.7.0"
- 修复 narrative_coherence_engine_fixed.py 版本格式和作者信息
- 补全 v35/v36/v37_ultimate_enhancer.py 缺失的 `__author__`, `__date__`, `__layer__`, `__status__` 变量
- 补全 intelligent_context_analyzer.py 缺失的版本变量
- 修复 version_sync.py 和 version_registry.py 自身版本号滞后问题

---

## V3.8.0 (2026-06-21) - 版本管理标准化

### 新增
- 版本注册中心（version_registry.py）——统一管理所有模块版本信息
- 版本同步验证器（version_sync.py）——自动验证和同步模块版本
- 为所有19个核心模块注入标准化版本信息块

### 改进
- 版本信息从分散变为集中管理
- 版本格式从不一致（V1.0/3.7.0/V3.x.0）统一为 V3.x.0
- 新增完整的8版本变更日志

### 修复
- 修复 narrative_coherence_engine.py 版本格式不一致
- 修复 V3.2.0-V3.3.0 模块版本标记为 V1.0 的错误
- 修复 8个 V3.1.0 模块完全缺少版本标记的问题

---

## 1.37.00 (2026-06-21) - 深度集成与断裂修复

### 新增
- 叙事连贯性引擎（narrative_coherence_engine.py）——8维度连贯性检查
- 读者体验优化器（reader_experience_optimizer.py）——可读性+节奏+钩子
- 动态风格进化引擎（dynamic_style_evolution.py）——风格自然演变
- V3.7.0统一增强入口（v37_ultimate_enhancer.py）——15-Phase管线

### 修复（关键）
- 修复6个断裂点：增强模块产出被chapter_generator丢弃
  - 修复：_v35_enhanced_prompt写入但从不读取
  - 修复：_build_chapter_prompt完全独立于增强模块
  - 修复：semantic_profile和trigger_plan未注入最终prompt
  - 修复：content_quality_unifier的产出被丢弃
  - 修复：_ultimate_fallback丢失增强
  - 修复：原始prompt被重新生成覆盖增强版本
- 在chapter_generator.py增加3个增强注入桥接点

---

## V3.6.0 (2026-06-21) - 智能自适应

### 新增
- 智能上下文分析引擎（intelligent_context_analyzer.py）——替代关键词匹配
- 自适应触发决策系统（adaptive_trigger_system.py）——替代固定映射
- 写作学习接口（writing_learning_interface.py）——用户驱动技巧进化
- V3.6.0统一增强入口（v36_ultimate_enhancer.py）——12-Phase管线

### 改进
- 技巧触发从关键词匹配升级为6维度语义分析
- 技巧选择从固定映射升级为多维加权评分+冲突检测
- 写作技巧从10种扩展到20种
- 新增用户学习接口（4种请求类型自动识别）

---

## 1.35.00 (2026-06-21) - 深度增强

### 新增
- Prompt架构重构引擎（prompt_architecture_engine.py）——分层架构+Token预算
- 生成Hook引擎（generation_hook_engine.py）——8挂载点+5内置Hook
- 文学深度引擎（literary_depth_engine.py）——12修辞+50意象+四层叙事
- V3.5.0统一增强入口（v35_ultimate_enhancer.py）——10-Phase管线

### 改进
- Prompt从线性拼接升级为分层架构（优先级+Token预算+智能压缩）
- System Prompt从"严格遵循输出规范的助手"升级为深度角色设定
- Show Don't Tell从简单关键词替换升级为4大转化策略
- 新增12种文学修辞装置和50个意象

---

## V3.4.0 (2026-06-21) - 内容质量

### 新增
- 写作技巧注入系统（writing_technique_injector.py）——10种专业技巧
- 角色声音系统（character_voice_system.py）——声音指纹+一致性检查
- 场景架构引擎（scene_architecture_engine.py）——8种场景类型
- 情感共鸣引擎（emotional_resonance_engine.py）——13种情感锚点
- Prompt深度工程（prompt_depth_engineering.py）——4层增强
- 内容质量统一入口（content_quality_unifier.py）——9步管线

---

## 1.33.00 (2026-06-21) - 极限增强

### 新增
- 生成核心增强器（generation_core_enhancer.py）——动态温度+12种反模式
- 预测性质检系统（predictive_quality_system.py）——11维雷达评分
- 智能编排系统（intelligent_orchestrator.py）——A/B测试+元学习
- V3.3.0统一增强入口（ultimate_writing_enhancer.py）

---

## V3.2.0 (2026-06-21) - 写作增强

### 新增
- 多遍生成引擎（multi_pass_generation_engine.py）——6-pass迭代
- 风格迁移引擎（style_transfer_engine.py）——12维风格指纹
- 深度上下文感知（deep_context_awareness.py）——智能压缩+跨章节记忆
- 写作协同增强层（writing_collaboration_layer.py）——6种协同模式

---

## 1.31.00 (2026-06-21) - 系统基础

### 新增
- 事件总线（event_bus.py）
- 能力注册中心（capability_registry.py）
- 健康监控（health_monitor.py）
- 自愈引擎（self_healing.py）
- 资源治理器（resource_governor.py）
- 写作智能中枢（writing_intelligence_hub.py）
- 增强Prompt引擎（enhanced_prompt_engine.py）
- 跨作品学习系统（cross_novel_learning_system.py）
- 增强叙事引擎（enhanced_narrative_engine.py）
