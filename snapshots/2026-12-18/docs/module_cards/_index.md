# core 模块卡索引（compat_toolset_20261012 自动生成，禁止手改）

> 生成耗时 92.1s · 模块数 948
> 强约束：理解/修改任一 core 模块前先读对应卡片；卡片 mtime 早于源文件即过期，
> 过期先重跑 `python tools/gen_module_cards.py --only <模块>` 再读。

| 模块 | 行数 | 职责 |
| --- | --- | --- |
| `__init__` | 1031 | 筱溪核心模块包 - 极限增强版 1.39.01 |
| `ability_claim_authorization` | 117 | 区分“既有能力首次展示”与真正未授权的新增能力。 |
| `accepted_artifact_recovery` | 30 | Accepted 恢复前的当前版工件完整性检查。 |
| `accepted_chapter_record_reader` | 36 | 已接受章节正文与 chapter JSON 的 hash 核对读取。 |
| `accepted_compensation` | 52 | Accepted 重放的六件套与进度补偿判定。 |
| `accepted_effect_keys` | 27 | accepted 事件 effect key 纯函数（单向叶子）。 |
| `action_executor` | 528 |  |
| `adaptive_configuration_system` | 2034 | 自适应配置系统（V7.13-3）。 |
| `adaptive_trigger_system` | 2144 | 自适应触发决策系统 - 版本 1.36.00 |
| `adjacent_chapter_review` | 251 | 相邻章结尾→开头的场景承接复核；不替代全书文学冷读。 |
| `adjacent_continuity_instructions` | 42 | 把已确认的相邻章承接断裂转成具体重写指令。 |
| `ai_controller` | 1381 |  |
| `ai_controller_capability_gap_mixin` | 139 | AIController 未实现能力发现、插件路由与在线学习 Mixin。 |
| `ai_controller_cdt` | 599 | AIController CDT 增强接入 |
| `ai_controller_chapter_actions_mixin` | 522 | AIController 章节生成/修订/评估/导出动作处理器 Mixin。 |
| `ai_controller_chapter_actions_support` | 93 | AIController 章节动作辅助函数：授权、前置闸、恢复、参数拒绝与自然语 |
| `ai_controller_chapter_support` | 522 | AIController 章节动作的无状态辅助函数。 |
| `ai_controller_chat_actions_mixin` | 105 | AIController 聊天与设定讨论动作 Mixin。 |
| `ai_controller_chat_error_support` | 97 | AIController 聊天、情绪、设定讨论与自定义设定辅助函数。 |
| `ai_controller_chat_support` | 459 | AIController 聊天、情绪、设定讨论与自定义设定辅助函数。 |
| `ai_controller_component_init_mixin` | 861 | AIController 组件初始化 Mixin（阶段三按职责迁移）。 |
| `ai_controller_creation_compat_mixin` | 293 | AIController 立项应用服务兼容委托 Mixin。 |
| `ai_controller_creation_helpers` | 404 | AIController 立项/题材/字数解析辅助（从 ai_controlle |
| `ai_controller_demand_action_results` | 108 | AIController 需求动作的结果整形辅助函数。 |
| `ai_controller_demand_actions_mixin` | 317 | AIController 灵活需求动作 Mixin。 |
| `ai_controller_demand_helpers` | 343 | AIController 需求动作编排与中途字数变更（等价迁出）。 |
| `ai_controller_demand_support` | 575 | AIController 自由写作、设定变更、题材转变和文件生成辅助函数。 |
| `ai_controller_event_governance_mixin` | 305 | AIController 启动治理、事件订阅与动作注册 Mixin。 |
| `ai_controller_helpers` | 2240 |  |
| `ai_controller_history_helpers` | 321 | AIController 历史消息设定抽取与合并辅助（等价迁出）。 |
| `ai_controller_history_state_mixin` | 393 | AIController 对话历史、话题恢复与状态文件 Mixin。 |
| `ai_controller_history_state_support` | 256 | AIController 对话历史与世界状态持久化的无状态辅助函数。 |
| `ai_controller_intent_state_mixin` | 835 | AIController 意图校准、状态上下文与前置确认 Mixin。 |
| `ai_controller_intent_support` | 329 | AIController 意图识别、状态上下文与前置条件辅助函数。 |
| `ai_controller_outline_actions_mixin` | 381 | AIController 大纲生成、确认、恢复与写作就绪 Mixin。 |
| `ai_controller_outline_helpers` | 288 | AIController 大纲需求覆盖审计与初始化兜底辅助（等价迁出）。 |
| `ai_controller_outline_support` | 543 | AIController 大纲就绪、恢复、生成与确认的无状态辅助函数。 |
| `ai_controller_patch` | 281 |  |
| `ai_controller_project_state_mixin` | 293 | AIController 项目状态管理器同步/自愈 Mixin。 |
| `ai_controller_recovery_support` | 213 | AIController 大纲就绪、恢复、生成与确认的无状态辅助函数。 |
| `ai_controller_routing_helpers` | 1503 | AIController 路由编排与规格迭代评估辅助（阶段二拆分）。 |
| `ai_controller_runtime_mixin` | 861 | AIController 检索、项目元信息、章节提示与运行状态 Mixin。 |
| `ai_controller_runtime_support` | 296 | AIController 检索、人格、任务定位与实时反馈辅助函数。 |
| `ai_controller_spec_extraction_mixin` | 674 | AIController 规格抽取与质量反思 Mixin。 |
| `ai_controller_spec_helpers` | 152 | AIController 规格迭代抽取/合并辅助（等价迁出）。 |
| `ai_controller_spec_support` | 251 | AIController 规格抽取、合并、审计与反思辅助函数。 |
| `ai_controller_startup_lifecycle` | 206 | AIController 启动报告、资源订阅与幂等关闭 Mixin。 |
| `ai_controller_system_status_mixin` | 131 | AIController 系统状态、学习与话题公共接口 Mixin。 |
| `ai_controller_writing_entry_mixin` | 533 | AIController 写作中心薄适配：项目上下文、统一命令与 BookRun |
| `ai_self_upgrade_engine` | 2681 | AI 自诊断升级引擎。 |
| `anachronism_filter` | 700 | AnachronismFilter – 时代错位干扰项过滤架构 |
| `arc_beat_normalization` | 36 | 弧生成前的 beat 规范化：合并没有独立动作/信息变化的过渡碎片。 |
| `arc_beat_repetition_guard` | 124 | Beat 入章前的高置信自我复制检查。 |
| `arc_chapter_rewrite` | 190 | 剧情弧章节复用统一重写网关的薄适配；不在此另造质量裁决。 |
| `arc_outline_context` | 199 | 弧生成的请求区间裁剪与章纲渲染；保留全局章号，不把卷内编号当全书编号。 |
| `arc_rejected_commit_support` | 46 | 弧路径拒绝稿的 CAS 提交、同源质检审计与进度记录。 |
| `arc_six_piece_persistence` | 81 | 弧流章节的六件套事务落盘；失败只标记投影待补偿，不回滚 accepted。 |
| `atomic_write` | 80 | 🌟 C1 批2a：原子写 JSON 共享实现（DRY 提取自 6 处 _atom |
| `atomic_write_support` | 50 | 原子写支撑件：底层失败原因登记、唯一 tmp 命名、严格写入异常。 |
| `audit_evidence_locator` | 185 | 终审 finding 的正文 hash、引文定位与 unlocatable_ev |
| `audit_finding_evidence` | 165 | 终审候选的统一证据包装：逐条核对 quote，不把推断升级为确定事实。 |
| `audit_finding_identity` | 50 | 终审告警的文本规范化、跨检查去重身份与来源行。 |
| `audit_freshness` | 192 | 终审报告与当前章节 hash 的新鲜度核对；不重跑终审、不改写旧报告。 |
| `audit_review_queue` | 268 | 多源终审告警的唯一复核队列：证据、新鲜度、人工裁决与覆盖缺口。 |
| `authoring_meta_filter` | 313 | 创作元指令纯净化规则；不依赖其他 core 模块，供提示与运行时复用。 |
| `authoring_meta_quarantine` | 116 | 元指令净化兼容门面；实现位于无内部依赖的 authoring_meta_filt |
| `authoring_meta_runtime` | 169 | 章节生成器运行时接点的元指令净化包装。 |
| `authoritative_path_engine` | 590 | 【引擎1：权威路径引擎（AuthoritativePathEngine）】 |
| `base_ultimate_enhancer` | 635 | 增强器公共基类 - 版本 1.38.01 |
| `batch_quality_summary` | 58 | 批次验收的纯数值语义：缺失/非法分数永不凑成 80 或 100。 |
| `beat_result_evidence` | 43 | 对账后的剩余节拍必须兑现结果，不能只写对抗/转折就弹队列。 |
| `book_audit_chapter_loader` | 108 | 终审章节补读：accepted 之外可审计 S1/失败候选，但不改变 forma |
| `book_audit_markdown` | 70 | 全书终审报告的 Markdown 渲染；只格式化既有审计结果。 |
| `book_ending_audit` | 77 | 章首/章尾确定性启发式；只提供复核线索，不代表文学质量通过。 |
| `book_export_chapter_view` | 35 | 导出章节的 manifest 快照与来源标签。 |
| `book_export_eligibility` | 76 | 导出状态矩阵：正式、标注工作包与次级正文的资格判定。 |
| `book_export_headings` | 51 | 导出章节标题规范化：避免外层章号与标题/正文首行重复。 |
| `book_export_planning` | 95 | 导出时解析计划总章数；冲突或不可读来源只报告，不猜测完整性。 |
| `book_export_project_title` | 31 | 导出书名解析：显式书名优先，其次项目计划中的权威标题字段。 |
| `book_export_service` | 525 | 合订/分章导出：状态矩阵、hash manifest、失败清单与原子写出。 |
| `book_export_verification` | 71 | 以导出结果和磁盘合订标记复核完成度，避免文件数冒充实际章节数。 |
| `book_final_audit` | 794 | 全书终审编排：五项检查显式 executed/skipped/unverifie |
| `book_final_audit_foreshadow` | 185 | book_final_audit 伏笔台账审计子模块：tracker/legac |
| `book_foreshadow_ledgers` | 68 | 终审只读汇总两类伏笔账本，避免旧管理器状态遮蔽 accepted-hash 种子 |
| `book_narrative_candidates` | 131 | 把弧光、重复与跨章文本信号汇总为可审计候选，不冒充全文事实验收。 |
| `book_run` | 1497 | BookRun：整批写作的持久化目标、唯一调度与失败收尾。 |
| `book_run_acceptance_evidence` | 135 | BookRun 正式正文的 hash、权威状态与磁盘凭证核对。 |
| `book_run_accepted_outcome` | 53 | BookRun 已接受章节恢复后的结果组装与补偿编排。 |
| `book_run_adapter` | 1219 | BookRun 与真实写作链之间的应用适配器。 |
| `book_run_errors` | 23 | BookRun 异常层级：独立模块，供 book_run 与停止栅栏共用，避免循 |
| `book_run_export` | 470 | BookRun work-package export and final-re |
| `book_run_export_support` | 83 | BookRun 导出的完整性判定与原子文本写入辅助。 |
| `book_run_formal_outcome` | 21 | BookRun 正式生成结果的失败解释。 |
| `book_run_generation_text` | 25 | 生成正文的拒答与编辑指令残留判定。 |
| `book_run_recovery_support` | 96 | BookRun accepted 恢复与质检快照的纯数据辅助。 |
| `book_run_report_render` | 98 | BookRun 最终报告的 Markdown 渲染；不负责运行状态或证据判定。 |
| `book_run_s2_render` | 39 | S2 次级章纲的 Markdown 渲染；场景方案不得呈现为正文。 |
| `book_run_settled_evidence` | 49 | BookRun 已结算章节的交付前证据复核与失效记录。 |
| `book_run_status_review` | 83 | BookRun 最终报告的复核判定与持久化载荷（供 book_run_task_ |
| `book_run_stop_fence` | 40 | BookRun 停止栅栏：纯函数形态，供 BookRunStore.update |
| `book_run_task_status` | 207 | BookRun 最终事实到任务计划状态的只读投影。 |
| `book_run_validation` | 105 | BookRun 文档结构校验：历史摘要可读，执行快照必须完整且类型安全。 |
| `book_run_word_reconciliation` | 130 | BookRun 报告正文的独立字数对账；只统计，不删改或补写正文。 |
| `callback_utils` | 24 | core.callback_utils —— 回调/可调用对象标识辅助（跨模块共 |
| `capability_association_hub` | 1325 | 能力关联中枢 - 筱溪写作系统 V3.1.0 |
| `capability_context_propagation` | 62 | 能力关联中枢的窄上下文传播契约。 |
| `capability_degradation` | 898 | 能力降级追踪器（Capability Degradation Tracker） |
| `capability_degradation_support` | 84 | Normalization helpers for capability deg |
| `capability_registry` | 930 | 能力注册中心 - 筱溪写作系统 V3.1.0 |
| `capability_registry_support` | 140 | Input normalization helpers for :mod:`co |
| `chapter_acceptance_receipt` | 127 | 运行器与导出共用的章节 accepted 回执核验；不以正文存在代替提交成功。 |
| `chapter_accepted_effects` | 205 | accepted 章节的事件载荷、至少一次发布与 Lore 副作用。 |
| `chapter_accepted_fact_effects` | 84 | accepted 后的事实快照与全局记忆同步；失败显式留回执，不阻断 accep |
| `chapter_accepted_projection_effects` | 53 | accepted 事实快照之后的伏笔、章节卡与向量派生编排。 |
| `chapter_accepted_quality_recovery` | 155 | 中断重写后，从同 accepted hash 的快照或质量事件恢复评分。 |
| `chapter_accepted_summary` | 158 | accepted 正文的独立事实摘要；正文截断永远不能冒充摘要。 |
| `chapter_annotation_report` | 61 | 章节批注 Markdown 渲染；兼容字符串和结构化批注。 |
| `chapter_application_service` | 933 | 章节应用服务：单章、批次与重写共享的唯一编排链。 |
| `chapter_artifact_recovery` | 133 | 六件套恢复完整性判定：只有属于当前 accepted 版本的工件才可跳过。 |
| `chapter_authorization_gate` | 50 | 把写作授权拒绝适配为章节服务结果；不替代大纲质量门。 |
| `chapter_card_accepted_recovery` | 167 | accepted 章节卡的语义补偿：同 hash 摘要 + facts 快照，不 |
| `chapter_card_manager` | 312 |  |
| `chapter_card_projection_support` | 33 | Chapter-card projection reads and semant |
| `chapter_card_semantic_projection` | 85 | 把 accepted 摘要与已证据校验 facts 写入章节卡；无来源字段保持未 |
| `chapter_card_vector_rebuild` | 168 | 章节卡与向量索引的真实重建、内容核对和回执。 |
| `chapter_commit_lease_support` | 57 | 章节 CAS 提交失败后的候选结案与租约释放。 |
| `chapter_commit_preparation` | 54 | 章节提交前的正文工程解析与 accepted 状态就绪检查。 |
| `chapter_completion_evidence` | 84 | 全书完成前的章节状态、进度与正文缺口核对。 |
| `chapter_completion_response` | 36 | 普通批次到达末章后的全书缺口响应。 |
| `chapter_continuity_brief` | 134 | 新章生成的上章衔接摘要：保留事实，不提供可整段复制的长正文。 |
| `chapter_continuity_candidates` | 218 | 从正文提取时间/地点/视角的待复核候选；不猜测未写出的转场或内心。 |
| `chapter_continuity_context` | 69 | 章节重写所需的 S1/S2 连续性边界读取。 |
| `chapter_continuity_prompt` | 78 | 上章衔接提示与跨章连续性候选。 |
| `chapter_dirty_recovery` | 72 | 章节 state_dirty 补偿重放：只处理带事件/文件快照的可重建操作。 |
| `chapter_effect_contract` | 54 | 章节 accepted effect 的兼容比较。 |
| `chapter_ending_progress` | 127 | 章末空泛等待/元叙述与具体推进信号检测。 |
| `chapter_fact_candidates` | 231 | 中文章节事实候选：仅用文本时序与词面信号提示人工复核，不自动改稿。 |
| `chapter_generation_cascade` | 409 | 章节生成级联适配器（Chapter Generation Cascade Ada |
| `chapter_generation_commit` | 396 | 短批次/弧路径与 BookRun 共用的章节 accepted 提交适配（Tas |
| `chapter_generation_pipeline_mixin` | 1710 | ChapterGenerator 的 GHC 约束提示、事实提交与段落修订 Mi |
| `chapter_generation_quality_mixin` | 566 |  |
| `chapter_generation_state` | 11 | 兼容入口：章节生成前的授权/状态阻断统一由 chapter_authorizat |
| `chapter_generation_validation_support` | 57 | 章节生成后的独立验证规则；不调用模型、不修改正文。 |
| `chapter_generator` | 1792 |  |
| `chapter_generator_asset_helpers` | 198 | 角色×时期×武器/技能资产种子合并（自 chapter_generator 迁出 |
| `chapter_generator_context_helpers` | 183 | 章节弧光/阶段判断与严格前情摘要辅助（自 chapter_generator 迁 |
| `chapter_generator_patch` | 135 |  |
| `chapter_generator_relationship_helpers` | 115 | 角色关系类型与方向语义判定（自 chapter_generator 迁出）。 |
| `chapter_generator_scene_helpers` | 67 | 章节提交中的场景节点构造纯函数（自 chapter_generator 迁出）。 |
| `chapter_interrupted_state_recovery` | 116 | 章节候选来源与 accepted 质量的中断恢复编排。 |
| `chapter_length_audit` | 146 | Chapter length target resolution and det |
| `chapter_length_completion_plan` | 141 | 短章篇幅缺口 → 本章可执行的场景补全计划；不猜测缺失情节。 |
| `chapter_length_rewrite_guidance` | 110 | 把篇幅审计转成可执行的真实场景扩写/压缩指令。 |
| `chapter_lifecycle` | 354 | 章节双轴生命周期：质量处置轴与来源/用户确认轴分离。 |
| `chapter_name_drift` | 63 | 同章近形姓名漂移候选；只提供待核实证据，不自动裁定改名。 |
| `chapter_persistence_event_support` | 59 | 章节持久化事件参数归一与异常补偿。 |
| `chapter_persistence_mixin` | 286 |  |
| `chapter_persistence_service` | 924 | 章节落盘订阅方（核心：单章六件套批量事务落盘 + 发布/笔记接线层）。 |
| `chapter_persistence_subscriber` | 162 | 章节落盘订阅与项目注册的兼容入口；实现已迁至 chapter_persisten |
| `chapter_projection_current_recovery` | 22 | accepted 投影已实际当前时，恢复状态投影标记的锁内复核。 |
| `chapter_projection_receipt` | 98 | 审计/导出成功后的派生投影回执；不把其他未重建项顺带标绿。 |
| `chapter_prompt_assembly_mixin` | 655 |  |
| `chapter_prompt_context_mixin` | 276 |  |
| `chapter_prompt_summary` | 132 | 章节 prompt 的前情摘要过滤与格式化；不把未来章/自身摘要喂回新章。 |
| `chapter_prose_view` | 62 | 质检使用的正文视图：排除导演备注/章节标题，不修改候选原文。 |
| `chapter_quality_decision` | 189 | 章节质量裁决：分数/阈值解析、最终处置与唯一解释口径 evaluate_chap |
| `chapter_quality_gateway` | 486 | 统一章节质量网关：生成、处置、定向反馈与最佳候选。 |
| `chapter_quality_gateway_rewrite` | 167 | 章节重写循环的证据、继续条件与停止审计判定。 |
| `chapter_quality_input_support` | 89 | Pure payload normalization helpers for c |
| `chapter_quality_json_parse` | 59 | 质检模型输出的多策略 JSON 解析；救不回分数时显式失败，不伪造结果。 |
| `chapter_quality_receipt` | 94 | 当前 accepted hash 的质量复评回执；隔离章节状态仓储的质量写入职责 |
| `chapter_quality_reopen_guard` | 44 | 质量重开后阻止旧 accepted_hash 被恢复逻辑重新当成验收。 |
| `chapter_quality_report_payload` | 27 | 章节质检报告 JSON 的稳定结构；保留评分、原始 inspection 与来源 |
| `chapter_range_policy` | 162 | 章节生成范围与显式集合校验；不依赖控制器状态。 |
| `chapter_rejected_report_evidence` | 69 | 中断恢复时校验拒绝稿报告与当前候选的同源关系。 |
| `chapter_repeated_clauses` | 120 | 章内跨段复用证据：长共享子句需修订，短意象复现只供人工复核。 |
| `chapter_required_result_feedback` | 53 | 章纲关键结果未完成时的最高优先级修订指令。 |
| `chapter_result_records` | 143 | 章节 state 与失败候选的只读结果聚合，不修改正文或 accepted 状态 |
| `chapter_retry_candidate` | 68 | 章节重写候选比较：覆盖、评估完整性与分数的优先级。 |
| `chapter_revision_action_policy` | 149 | 把反复出现的抽象质量问题转成可观察的剧情修订动作。 |
| `chapter_rewrite_convergence` | 159 | 判断重写是否实质修复：正文相似度与原问题持续性，而非只看分数。 |
| `chapter_rewrite_feedback_composer` | 38 | 控制器重写反馈的唯一组装入口：主反馈、定向证据、开篇专项、噪声过滤。 |
| `chapter_rewrite_guide_feedback` | 129 | 重写反馈的统一后置组装：篇幅、相邻承接、重复约束与原稿挂载。 |
| `chapter_save_copy` | 129 | 章节原子保存后的候选工程复制与降级处理。 |
| `chapter_scene_state_reset` | 62 | 相邻章破门/进入后无转场退回门外的确定性状态倒退检测。 |
| `chapter_state_domain_events` | 25 | 章节状态历史到 EventBus 标准事件载荷的纯转换。 |
| `chapter_state_errors` | 21 | 章节状态仓储的稳定异常身份；供状态机、回执和调用方共享。 |
| `chapter_state_input_support` | 50 | 章节状态解码、候选 hash 与恢复扫描的纯辅助。 |
| `chapter_state_lifecycle_mixin` | 479 |  |
| `chapter_state_recovery_service` | 42 | 章节恢复用例：隔离、中断恢复、投影修复与冲突返回。 |
| `chapter_state_store` | 713 | 章节状态仓库：CAS、fencing 租约、不可变候选与可恢复正文投影。 |
| `chapter_summary_artifact_recovery` | 82 | 为 accepted 章节真实重建摘要，并原子修复 chapter JSON 与 |
| `chapter_summary_evidence` | 49 | 章节摘要证据分级：正文片段不能冒充已核实的事实摘要。 |
| `chapter_summary_receipt_writer` | 58 | 六件套写入后的摘要投影回执；只更新与 accepted hash 匹配的 sum |
| `chapter_text_audit` | 230 | 章节文本确定性审计：完全重复、严重篇幅异常与可解释证据。 |
| `chapter_text_risk_signals` | 218 | 章节文本风险信号：高置信近似段落重复与章末推进复核。 |
| `chapter_title_generator` | 822 | 章节标题生成器（Chapter Title Generator） |
| `chapter_verification_policy` | 80 | Visible proactive-verification actions a |
| `chapter_within_repetition` | 42 | 章内不同段落的高置信近似复述；精确重复由 chapter_text_audit  |
| `chapter_writing_planner` | 1968 |  |
| `character_arc_tracker` | 178 | 人物弧光跨章追踪（质量增强批D）。 |
| `character_focus_contract` | 106 | 本章角色焦点：只检查实际出场或计划明确要求登场的角色。 |
| `character_mention_context` | 87 | 从大纲明确角色字段与权威计划提取本章角色；不猜正文任意中文片段。 |
| `character_mention_extraction` | 147 | 角色提及的保守提取：结构化名单优先，禁止把任意中文片段当人物。 |
| `character_name_normalization` | 28 | Conservative character-name normalizatio |
| `character_relationship_graph` | 2828 | 角色关系图谱引擎模块 (V7.15-1) |
| `character_repository` | 548 | 角色设定统一读取库 (V8.0) |
| `character_timeline_entries` | 996 | 角色动态档案数据层（P2）。 |
| `character_verify_parsing` | 76 | 角色/事实条目 LLM 二次校验响应解析；非法输出由调用方 fail-open。 |
| `character_voice_fingerprint` | 1487 |  |
| `character_voice_system` | 382 | 角色声音系统 - 版本 1.34.00 |
| `chat_app_input_support` | 108 | ChatApplicationService 的模型结果、历史与上下文行归一。 |
| `chat_application_service` | 833 | 聊天、设定讨论、自定义设定与情绪上下文的应用服务。 |
| `chinese_semantic_tokenizer` | 1017 |  |
| `chunked_generation_engine` | 135 | 分段规划工具（ChunkedGenerationEngine）——【非主链保留】 |
| `cleanup_center` | 593 | 筱溪启动器垃圾清理中心（V2 增强版） |
| `code_analyzer` | 314 | code_analyzer.py |
| `code_execution_sandbox` | 122 | 受控动态执行的模块代理、内置裁剪与路径边界。 |
| `code_executor` | 155 |  |
| `code_pattern_learner` | 228 | code_pattern_learner.py |
| `coherence_audit_scheduler` | 612 | 连贯性审计调度引擎（Coherence Audit Scheduler, CAS |
| `config` | 1613 |  |
| `config_governance_engine` | 202 | config_governance_engine — 配置治理引擎（高权限覆盖层 |
| `configurable_parameters` | 571 | 可配置参数管理器 (V8.0) |
| `conflict_arc_tracker` | 406 | 冲突弧线追踪器（Conflict Arc Tracker, CAT） |
| `constants` | 249 | 全局常量集中管理 |
| `content_quality_unifier` | 1599 | 内容质量统一入口 - 版本 1.34.00 |
| `context_builder` | 2566 |  |
| `context_builder_ccs` | 727 | ContextBuilder CCS 增强接入 |
| `context_character_lines_mixin` | 163 |  |
| `context_completeness` | 734 | 上下文完整性评分（Context Completeness Score, CCS |
| `context_external_injection_mixin` | 217 |  |
| `context_integrity_engine` | 636 | ContextIntegrityEngine (CIE) —— 上下文完整性与分 |
| `context_knowledge_injection_mixin` | 405 |  |
| `context_plan_progress_mixin` | 97 | ContextBuilder 的 project_dir 计划/进度穿透定位 m |
| `context_state_bridge` | 165 | 上下文与章节状态之间的窄桥：摘要投影和权威结尾读取。 |
| `context_text_processing_mixin` | 540 |  |
| `continuity_candidate_audit` | 177 | 把正文连续性候选挂到既有 timeline/characters 终审维度。 |
| `continuity_temporal_candidates` | 133 | 约定回收与周年时间线的确定性候选；只供作者复核。 |
| `core_fortress` | 938 | 🏰 CoreFortress - 核心文件堡垒防护系统 (V1.0) |
| `cover_generation_job` | 156 | 小说封面生成任务。 |
| `creative_adaptive_engine` | 632 | 创意自适应引擎 - 筱溪写作系统 V22.5-CREATIVE |
| `creative_adaptive_support` | 110 | 创意设定输入归一与卡片清洗纯函数。 |
| `creative_autonomy_charter` | 209 |  |
| `cross_capability_orchestrator` | 115 | 自学习、需求升级和自引擎升级的联动调度器。 |
| `cross_domain_learning_bridge` | 2265 | Cross-Domain Learning Bridge - V7.12-5 |
| `cross_module_coordinator` | 1792 | 跨模块事件协调器 - 筱溪写作系统 V3.1.0 |
| `cross_novel_learning_system` | 910 | 跨作品学习系统 - 筱溪写作系统 V3.1.0 |
| `cross_platform_evolution_bridge` | 726 | 跨平台进化桥：统一语言无关的进化接口（V7.8 自扩展版）。 |
| `daily_behavior_recorder` | 217 | 筱溪后台日常行为与爱好记录器。 |
| `deep_context_awareness` | 1063 | 深度上下文感知 - 筱溪写作系统 V3.2.0 |
| `deep_lore_expander` | 443 |  |
| `defensive_base` | 313 | 防御性编程体系 — 架构级统一输入校验与异常处理 |
| `degradation_contract` | 132 | core.degradation_contract —— 降级产物契约（统一"进 |
| `degradation_registry` | 278 | V18.0 降级注册表 —— 让静默失败可见 |
| `demand_action_store` | 290 | 组合需求动作账本：ingress 幂等、稳定 action、attempt 与效 |
| `demand_application_service` | 281 | 组合需求应用服务：顺序执行、依赖阻断、消息幂等与效果对账。 |
| `demand_route_policy` | 152 | 需求预解析后的本地动作与置信度路由策略；不负责解析和异常回退。 |
| `demand_semantic_contract` | 284 | 六类显式需求的确定性提取、证据合并与最终 prompt 渲染。 |
| `density_auditor` | 91 | 剧情密度审计器（DensityAuditor）— V1.40.00 剧情流密度引 |
| `dependency_manager` | 979 |  |
| `dialog_analyzer` | 327 | Dialog Analyzer – 对话分析器（完整增强版 V2） |
| `dialog_spec_normalization` | 153 | DialogAnalyzer 的提取结果规整；保留影响创作的额外字段。 |
| `dialogue_state` | 106 |  |
| `director_enhancement_engine` | 2244 | director_enhancement_engine - 导演推演增强引擎 |
| `disk_cache_manager` | 270 |  |
| `dynamic_core_protection` | 1173 | 动态核心文件保护系统（V7.8）。 |
| `dynamic_genre_adapter` | 531 | 动态题材适配器 - 筱溪写作系统 1.39.01 |
| `dynamic_kind_registry` | 309 | 动态分类注册表（P5-1）。 |
| `dynamic_narrative_profile` | 220 | 动态叙事画像生成器。 |
| `dynamic_prompt_library` | 363 | 动态 Prompt 库（P5-2）。 |
| `dynamic_style_evolution` | 2116 | 动态风格进化引擎 - 版本 1.37.00 |
| `dynamic_style_state_codec` | 33 | JSON-safe persistence helpers for dynami |
| `dynamic_worldview_engine` | 99 | 动态世界观推理引擎（DynamicWorldviewEngine）。 |
| `emotional_arc_engine` | 486 | 情感弧线分析引擎（Emotional Arc Engine, EAE） |
| `emotional_resonance_engine` | 286 | 情感共鸣引擎 - 版本 1.34.00 |
| `engine_initializer` | 452 | V8.0 引擎初始化管理器——AI 自升级引擎的统一初始化路径。 |
| `engine_integration_manager` | 137 | 引擎接入管理器 (EngineIntegrationManager) |
| `enhanced_event_bus` | 2424 | 增强事件总线（V1.39.01）。 |
| `enhanced_narrative_engine` | 998 | 增强叙事引擎 - 筱溪写作系统 V3.1.0 |
| `enhanced_outline_generator` | 301 |  |
| `enhanced_self_healing` | 1909 | 增强型自愈系统（V7.11-5）。 |
| `error_handler` | 294 |  |
| `event_bus` | 947 | 事件总线 - 筱溪写作系统 V3.1.0 |
| `event_bus_bridge` | 188 | 事件总线统一桥（Event Bus Unification Bridge）。 |
| `event_emit_mixin` | 640 | 公共事件发布子系统 V2 —— 消除 15+ 模块中的 _emit_event  |
| `event_tracker` | 188 |  |
| `evolution_coordinator` | 559 | 多层级进化协调系统（V7.9）。 |
| `evolution_quality_guardian` | 671 | 进化质量守护者：防退化、质量评分、进化门控（V7.8 自学习版）。 |
| `evolution_sandbox` | 491 | 进化沙箱系统（V7.9）。 |
| `evolution_strategy_database` | 668 | 进化策略数据库：策略效果评分、自适应选择、进化路径规划（V7.8 策略生成版）。 |
| `evolution_strategy_support` | 134 | 进化策略数值、历史、目标与持久化行的安全归一。 |
| `except_pass_governance` | 138 | 🌟 治理专项⑥·面 B：except:pass 静默吞错治理审计（防回归汇点，一 |
| `experience_distiller` | 2774 | Experience Distiller - V7.13-7 |
| `extreme_evolution_executor` | 388 | 极端进化执行器——批量文件操作的原子执行与回滚。 |
| `fact_candidate_contract` | 18 | 跨模块事实候选的统一信封；只描述待作者裁定的文本信号。 |
| `fact_pipeline` | 448 | 通用事实管道（P4-1）。 |
| `fallback_layer` | 558 | 统一降级接入层（Unified Degradation Access Layer |
| `fallback_trace` | 101 | 🌟 治理专项⑥·面 B：静默兜底留痕唯一入口（回退必留痕的汇点）。 |
| `feature_completion_center` | 241 | 筱溪功能丰富度补全中心。 |
| `file_backup` | 269 |  |
| `first_paragraph_hook_engine` | 931 | 首段钩子引擎（First Paragraph Hook Engine） |
| `flexible_upgrade_planner` | 167 | 筱溪本地灵活升级规划器。 |
| `forbidden_claim_review` | 84 | 把禁令引文审计结果提升为顶层待复核/停止盲重写信号。 |
| `forbidden_claim_semantics` | 119 | 禁令标签与引文主体的最小语义一致性检查。 |
| `foreshadow_accepted_sync` | 114 | 把 accepted-hash 已核验伏笔同步到写作规划实际读取的管理器台账。 |
| `foreshadowing_accepted_source` | 56 | 伏笔自动种植前的 accepted 正文与 hash 核验。 |
| `foreshadowing_analysis_mixin` | 605 |  |
| `foreshadowing_chain_mixin` | 204 |  |
| `foreshadowing_chain_model` | 54 | 多步伏笔链模型；从 foreshadowing_models 外移以控制单文件体 |
| `foreshadowing_content_planter` | 117 | 从已核验 accepted 正文提取、去重并种植伏笔种子。 |
| `foreshadowing_model_support` | 125 | 伏笔记录模型的字段归一与旧存档默认值；不依赖具体模型类。 |
| `foreshadowing_models` | 333 |  |
| `foreshadowing_network_mixin` | 212 |  |
| `foreshadowing_payoff_crud_mixin` | 291 |  |
| `foreshadowing_payoff_manager` | 912 | 伏笔呼应管理器（V7.15-1） |
| `foreshadowing_satisfaction_mixin` | 142 |  |
| `foreshadowing_seed_crud_mixin` | 292 |  |
| `foreshadowing_suggestion_mixin` | 471 |  |
| `foreshadowing_suggestion_support` | 96 | 伏笔建议输入归一：坏持久化字段按缺省值参与只读分析。 |
| `foreshadowing_utils` | 68 |  |
| `freeform_prompt_planning_mixin` | 379 |  |
| `freeform_task_analysis` | 885 |  |
| `freeform_task_estimation_mixin` | 772 |  |
| `freeform_task_models` | 543 |  |
| `freeform_task_planner` | 1489 | 自由写作任务规划器（V7.15-1）。 |
| `generated_patch_manifest` | 196 | 自动生成：筱溪核心补丁快照。 |
| `generation_core_enhancer` | 50 | 存根实现：GenerationCoreEnhancer (V3.3) |
| `generation_hook_engine` | 2413 | 生成Hook引擎 - 版本 1.35.00 |
| `genre_awareness` | 1790 | 题材感知引擎 (Genre Awareness Engine) - 筱溪写作系统 |
| `genre_knowledge_data` | 1508 |  |
| `genre_narrative_paradigm` | 499 | 题材叙事范式引擎 - 筱溪写作系统 V22.0-GENRE |
| `genre_narrative_types` | 85 | 题材叙事范式 · 核心数据结构（纯 stdlib 叶子模块） |
| `genre_paradigm_builtins` | 422 | 内置题材叙事范式 - 筱溪写作系统 V22.0-GENRE |
| `granular_revision_engine` | 293 | 细粒度修订引擎（Granular Revision Engine, GRE） |
| `gui` | 3256 |  |
| `gui_modern_theme` | 108 | 筱溪主 GUI 的现代化主题接口。 |
| `gui_plugin_panel` | 199 |  |
| `gui_prose_reading_dialog` | 127 | 写作中心的自然阅读入口：章节选择、真实 Tk 外壳与面板控制器。 |
| `gui_prose_reading_panel` | 246 | 自然阅读 Tk 面板组件：状态渲染、建议定位、修订比较与命令执行。 |
| `gui_prose_settings` | 108 | 自然阅读的轻量声音与偏好设置：少量选项、示例和显式学习开关。 |
| `gui_quick_actions` | 231 | 主 GUI 二级界面的快捷功能注册表。 |
| `gui_writing_center` | 572 | 写作中心独立 Tk 组件：五页、状态条、分页和命令注入。 |
| `gui_writing_center_actions` | 338 | 写作中心的项目与审计动作；保持 Tk 组件薄封装，业务仍走统一命令服务。 |
| `gui_writing_center_mount` | 144 | 写作中心到现有 CompleteAssistantGUI 的惰性挂载辅助。 |
| `gui_writing_center_polling` | 82 | 写作中心后台刷新控制器：工作线程读数据，Tk 主线程消费结果。 |
| `gui_writing_center_resources` | 121 | 写作中心的受限资源打开、章节分页与自然阅读入口。 |
| `gui_writing_center_tooltips` | 54 | Treeview 长路径的只读悬浮提示；不执行路径、不捕获焦点。 |
| `gui_writing_generation` | 44 | 写作范围动作与生成前预检。 |
| `gui_writing_presentation` | 102 | 写作中心用户文案与技术详情；原始 ID/路径只放入可展开区域。 |
| `gui_writing_project_migration` | 28 | 项目页旧全局计划迁移操作。 |
| `gui_writing_project_panel` | 46 | 写作中心项目页的搜索、操作按钮与路径状态区。 |
| `hardware_orchestrator` | 144 | 筱溪硬件编排器：统一管理并行度与散热间歇。 |
| `healing_outcome_policy` | 51 | 回退执行结果构造：动作成功与故障恢复分开记账。 |
| `health_check` | 1281 | 健康检查子系统 V2 —— 多维度诊断、自动修复建议与趋势追踪。 |
| `health_monitor` | 989 | 健康监控系统 - 筱溪写作系统 V3.1.0 |
| `hierarchical_outline_engine` | 2228 | 三级级联大纲引擎（Hierarchical Outline Engine） |
| `highlight_director` | 148 | 高光时刻导演 (Highlight Director) - 语义级动态触发版 |
| `hotkey_manager` | 712 |  |
| `identity_continuity_check` | 88 | 高置信身份/指代模式检测；结果只供候选复核，不是语义事实判定。 |
| `identity_fact_candidates` | 131 | 生死状态与录音证据链的高置信文本候选；只供终审复核。 |
| `idle_learning_engine` | 647 | 筱溪空闲学习/优化/升级引擎。 |
| `idle_learning_support` | 83 | 空闲学习的队列归一、目标评分与 JSONL 历史解析。 |
| `intelligent_context_analyzer` | 2518 | 智能上下文分析引擎 - 版本 1.36.00 |
| `intelligent_orchestrator` | 82 | 存根实现：IntelligentOrchestrator (V3.3) |
| `intent_analyzer` | 1114 |  |
| `intent_classifier_fewshot` | 125 |  |
| `intent_schema` | 456 |  |
| `interface_adapter` | 452 | InterfaceAdapter —— 接口自适应兼容引擎 |
| `interruption_handler` | 266 |  |
| `json_utils` | 317 | JSON 工具模块 (V8.0) |
| `knowledge_gap_researcher` | 600 | 知识缺口研究引擎 (V8.0) |
| `knowledge_manager` | 1275 |  |
| `knowledge_utilization_system` | 388 | 知识利用系统（KUVARS, Knowledge Utilization Sys |
| `learned_knowledge_store` | 177 | 筱溪已学习知识索引。 |
| `learning_application_service` | 78 | 主动学习用例：编排知识缺口、资源、方法选择与执行。 |
| `learning_context_port` | 32 | 外围学习/认知能力访问主链上下文的窄端口。 |
| `learning_loop_validator` | 409 | 筱溪学习闭环正确性校验器 V2 —— 可配置验证规则、异常分类与自动修复建议。 |
| `learning_patch_interface` | 557 | 筱溪统一学习补丁接口。 |
| `legacy_compatibility_registry` | 312 | 旧版兼容状态注册表 V2 —— 候选分类、状态管理、持久化与统计报告。 |
| `legacy_compatibility_upgrader` | 339 | 旧版兼容迁移器 V2 —— 候选扫描、分类迁移、增量升级与历史管理。 |
| `literary_depth_analysis_mixin` | 272 |  |
| `literary_depth_engine` | 1192 | 文学深度引擎 - 版本 1.35.00 |
| `literary_depth_models` | 260 |  |
| `literary_device_data` | 342 |  |
| `literary_imagery_library` | 799 |  |
| `literary_narrative_layer_mixin` | 192 |  |
| `literary_texture_analysis_mixin` | 369 |  |
| `llm_cascade` | 607 | LLM 多梯度降级（LLM Cascade Degradation, LCD） |
| `llm_client` | 120 | LLM 客户端 —— 统一推理主干（call_ollama_safe / Eng |
| `llm_code_self_repair` | 592 | llm_code_self_repair.py |
| `llm_learning_engine` | 210 | 筱溪LLM学习引擎。 |
| `llm_utils` | 282 |  |
| `location_item_reconciliation` | 107 | 跨章地点/物品状态对账：只比较显式状态快照，不猜测正文隐含事实。 |
| `log_bridge` | 271 | 统一日志桥接 V2 —— 回调与标准 logging 无缝共存、多输出路由与拦截 |
| `log_compat` | 230 | core.log_compat —— 日志回调契约适配器（统一 log_call |
| `log_mixin` | 571 | 日志子系统 V2 —— 统一 _log Mixin、高级日志管理与结构化输出。 |
| `log_mixin_support` | 34 | 日志旁路纯函数：级别、消息与结构化数据安全归一。 |
| `logger` | 343 |  |
| `long_form_publish_queue` | 181 | 长篇章节发布队列。 |
| `lore_gap_analyzer` | 354 | LoreGapAnalyzer – 知识缺口分析器（完整增强版 V2） |
| `lore_plan_context` | 184 | 项目计划中的权威设定、能力与揭露边界读取。 |
| `lore_retriever` | 369 | LoreRetriever – 知识检索器（完整增强版 V2） |
| `lore_revelation_evidence` | 359 | 设定揭露节奏的权威来源与证据裁决；不替模型猜测“第几章该揭露”。 |
| `lore_revelation_manager` | 894 |  |
| `lore_revelation_review` | 150 | 设定揭露审查的上下文与裁决实现；由 QualityAIConsistencyMi |
| `lore_text_relevance` | 52 | 中文大纲与设定文本的轻量召回/相关性评分。 |
| `lore_unverified_findings_support` | 74 | 未证实揭露发现的去重合并、审阅标记与非可操作提示。 |
| `macro_recorder` | 248 |  |
| `maximum_completion_center` | 259 | 筱溪最大完整实现中心。 |
| `memory_fact_normalization` | 71 | 记忆投影中的人物/时间线事实规范化与正文证据过滤。 |
| `memory_graph` | 342 |  |
| `memory_health` | 174 | 记忆健康信号汇总器（轻量、零重依赖）。 |
| `memory_projection_rebuild` | 380 | 从当前 accepted 正文重建章节记忆投影。 |
| `memory_projection_targets` | 13 | 记忆投影完成后需要标记为 current 的目标集合。 |
| `memory_timeline_integrity` | 75 | 时间线投影的非法旧记录隔离与重复事件 ID 保护。 |
| `message_element_extractor` | 1586 | 智能消息元素提取器 — MessageElementExtractor |
| `meta_cognition_engine` | 120 | 元认知引擎：读取真实执行反馈，提供决策质量趋势与偏差查询接口。 |
| `meta_evolution_engine` | 870 | 元进化引擎：筱溪学习如何进化自己（V7.8 自修改版）。 |
| `meta_evolution_history` | 70 | 元进化升级历史的身份识别与增量检查点。 |
| `milestone_outline_loader` | 77 | Accepted-chapter milestone outline looku |
| `milestone_source_visibility` | 67 | 里程碑进入后续章节前的章号与 accepted 来源校验。 |
| `milestone_tracker` | 346 | 里程碑追踪器 (Milestone Tracker) |
| `model_connection_dialog` | 584 | 模型连接弹窗（API / 本地模型）—— exe 启动配置入口。 |
| `module_availability_detector` | 310 | V18.1 模块可用性探测器 —— 集中式管理可选模块的导入与降级 |
| `module_integrity_governance_engine` | 393 | module_integrity_governance_engine — 模块完 |
| `multi_language_code_generator` | 2626 | 多语言代码生成器 (V7.10-2 筱溪自进化系统)。 |
| `multi_pass_generation_engine` | 321 | 分层多遍修订引擎（批A 实化 · 2026-12-03）：初稿 → 结构修 →  |
| `narrative_coherence_engine` | 2439 | 叙事连贯性引擎 - 版本 1.37.00 |
| `narrative_contract` | 715 |  |
| `narrative_pacing_analyzer` | 1894 | 叙事节奏分析器（V7.15-1）。 |
| `narrative_phase_constants` | 89 | 叙事阶段（StoryPhase）常量表 —— 单向叶模块（GI-20261210 |
| `narrative_phase_linkage` | 262 | 项目级情感事件 → 叙事阶段张力联动（GI-20261216-125109-93 |
| `narrative_pov_reader` | 47 | 计划文档中的显式叙事视角读取；不猜测人称，不依赖 LLM。 |
| `narrative_structure_engine` | 2937 | 叙事结构引擎（V7.15-1）。 |
| `native_creative_engine` | 885 | 筱溪本地创作引擎 (Native Creative Engine) |
| `native_engine` | 357 | 原生引擎 —— 上下文感知的多跳推理与检索增强路由引擎。 |
| `native_engine_experience_optimizer` | 567 | 基于用户体验日志的筱溪原生引擎优化器。 |
| `native_engine_router` | 735 | NativeEngineRouter – 筱溪原生引擎路由器（完整增强版 V2） |
| `native_engine_self_builder` | 401 | 原生引擎自进化建设器 V2 —— 能力缺口分析、建设计划生成与执行跟踪。 |
| `native_engine_upgrade_optimizer` | 248 | 筱溪原生引擎升级优化器。 |
| `network_learning_health` | 512 | 网络学习健康监控子系统 V2 —— 接口可用性检测、失败模式分类与自动降级。 |
| `news_learning_session` | 209 | 筱溪新闻学习会话。 |
| `novel_publish_metadata` | 114 | 小说发布元数据推断。 |
| `novel_revision_manager` | 547 | 小说工程修订管理器。 |
| `null_objects` | 637 | Null Object Pattern 基础设施（完整增强版 V3） |
| `offline_fallback_engine` | 143 | 离线降级引擎（OfflineFallbackRouter）。 |
| `ollama_service` | 101 | Ollama 服务控制兼容壳：永久禁止启动服务、拉取模型或发起推理 API。 |
| `online_learning_router` | 480 | 在线学习路由器。 |
| `ooc_growth_attribution` | 47 | OOC 成长判定的问题归属：不得因一名角色成长清空其他角色告警。 |
| `ooc_safe_guard` | 200 | OOC 安全防护（OOC Safe Guard, OSG） |
| `opening_chapter_engine` | 1463 | 🌟 V20.0-OPENING-ARCH: 开篇章节引擎（OpeningChap |
| `opening_fact_checks` | 81 | 首章已知事实的高精度检查；不猜测未提供的人物性别。 |
| `opening_reader_contract` | 115 | 首章读者认知契约：普通章节与剧情弧共用的短提示块。 |
| `opening_scene_checks` | 40 | 开篇场景建立的确定性检查：识别具体时空与环境锚点，而非有限场景词。 |
| `opening_scorer` | 1738 | 🌟 V20.5-OPENING-SCORER: 开篇专项评分引擎（Opening |
| `opening_semantic_llm` | 254 | 开篇评分 · LLM 真语义层（三层校验之第三层） |
| `outline_application_service` | 853 | 大纲确认、待办恢复与状态修复应用服务（Task12 第一切片）。 |
| `outline_atomic_results` | 267 | 章纲场景的原子结果审查：避免整段 key_scene 全有或全无。 |
| `outline_backup_mixin` | 185 |  |
| `outline_boundary_review` | 300 | 未来章事件边界审查：提前兑现或破坏后续核心事件必须可定位、可解释。 |
| `outline_boundary_semantics` | 22 | 未来章事件标签与引文所示行动/结果的一致性守卫。 |
| `outline_capacity_mixin` | 278 |  |
| `outline_chapter_contract` | 153 | 章节大纲来源与分批恢复契约。 |
| `outline_chapter_function_sequence` | 132 | 章节叙事功能序列。 |
| `outline_chapter_rows` | 79 | 章纲行扁平化归一（分卷嵌套展开 / 稳定排序 / 去重）。 |
| `outline_confirmation_guard` | 214 | 大纲确认与写作状态提交的独立质量门禁。 |
| `outline_confirmation_mixin` | 159 |  |
| `outline_constraint_mixin` | 454 |  |
| `outline_detail_filler` | 166 |  |
| `outline_enhancement_engine` | 2181 | 大纲增强引擎 (Outline Enhancement Engine) - 筱溪 |
| `outline_enhancement_result` | 36 | 结构增强结果的校验与章节合并，供两条大纲生成路径共用。 |
| `outline_generation_flow_support` | 181 | 大纲生成阶段的目录解析、manager 初始化、降级与成功后处理辅助。 |
| `outline_generation_orchestration_mixin` | 589 |  |
| `outline_integrity_mixin` | 403 |  |
| `outline_manager` | 955 |  |
| `outline_manager_patch` | 155 |  |
| `outline_previous_reconciliation` | 142 | 用前章可定位证据核销未来章纲中已发生的事项。 |
| `outline_project_paths_mixin` | 318 |  |
| `outline_readiness_gate` | 597 | 【给后来者，重要！】引擎2：大纲就绪门禁（Outline Readiness G |
| `outline_reconciliation_arc_sync` | 124 | 单章对账结果向剧情弧、节拍与后续提示词上下文的同步。 |
| `outline_reconciliation_render` | 104 | 渲染账本替换族（自 outline_reconciliation_arc_syn |
| `outline_reconciliation_service` | 178 | 生成前的本章章纲对账服务：只读前章，返回可审计的规划覆盖视图。 |
| `outline_recovery_project_scope` | 51 | 大纲任务恢复时的当前工程匹配与目录绑定。 |
| `outline_repository_mixin` | 569 |  |
| `outline_required_results` | 283 | 本章结果性节拍兑现审查：逐项核对章纲承诺，防止过程替代结果。 |
| `outline_single_volume_mixin` | 331 |  |
| `outline_structure_enhancer` | 2278 | 大纲结构增强器 (Outline Structure Enhancer) |
| `outline_stub` | 712 | StubOutlineManager – 存根大纲管理器（完整增强版 V2） |
| `outline_task_selection` | 21 | 待确认大纲任务的优先级选择。 |
| `outline_traditional_generator_mixin` | 701 |  |
| `outline_volume_generator_mixin` | 471 |  |
| `outline_volume_policy` | 22 | 大纲卷数保真：显式总卷数优先，其次采用未锁定作品的 master 建议。 |
| `output_versioning` | 461 | 输出版本管理子系统 V2 —— 时间戳命名、latest 链接、版本清理与元数据 |
| `patch_orchestrator` | 560 | 全流程补丁编排器。 |
| `patch_receiver` | 1901 | 筱溪补丁接收接口（V7.15-1 补丁生命周期管理增强版）。 |
| `path_utils` | 570 | 路径工具集 V2 —— 文件名安全化、路径拼接、文件读写、批量操作与元数据管理。 |
| `paths` | 694 | 路径管理子系统 V2 —— 统一根目录检测、项目路径解析、路径安全验证与磁盘监控 |
| `peripheral_boundaries` | 294 | 外围能力域清单与控制器私有访问审计（只读、确定性 AST）。 |
| `permanent_memory` | 859 |  |
| `person_name_candidate_filter` | 51 | 保守中文人名候选边界；供设定审计与终审近形姓名检测共用。 |
| `personality` | 579 |  |
| `personality_preference_trainer` | 239 | 根据用户喜好训练筱溪人格。 |
| `plan_manifest` | 284 | 计划数值 manifest：当前 revision、来源、CAS 与可重建投影。 |
| `plan_numeric_policy` | 452 | 计划数值唯一策略：来源优先级、显式集合与 ROUND_HALF_UP 派生。 |
| `plan_pollution_negative_context` | 37 | 区分“禁止某题材元素”的约束与该元素在计划中的正向使用。 |
| `plan_revision_service` | 176 | 计划 revision 应用服务：创建、中途变更与投影刷新。 |
| `platform_executor` | 132 | 平台执行边界与状态账本。 |
| `plot_arc_generator` | 1453 | 剧情弧连续生成器（Plot Arc Continuous Generator） |
| `plot_arc_outline_clustering` | 285 | Outline chapter normalization and cluste |
| `plot_flow_session` | 566 | 跨弧连续写作会话（PlotFlowSession）— V1.40.00 剧情流密 |
| `plot_phase_judge_engine` | 587 | 🌟 剧情阶段判断引擎（Plot Phase Judge Engine） |
| `plot_progression_engine` | 1781 | 剧情进展引擎 - 筱溪写作系统 1.39.01 |
| `plugin_auto_fix_engine` | 696 |  |
| `plugin_auto_loader` | 139 |  |
| `plugin_autofix_support` | 52 | 插件自动修复的纯结果与错误分类辅助。 |
| `plugin_manager` | 911 |  |
| `plugin_manager_input_support` | 70 | 插件能力与自动注册表的纯归一函数。 |
| `plugin_registry` | 258 | JSON 文件结构示例:: |
| `post_generation_publish_summary` | 165 | 小说完稿后的发布总结。 |
| `predictive_quality_system` | 742 | 预测性质检系统 - 筱溪写作系统 V3.3.0 |
| `preference_learner` | 245 |  |
| `previous_facts_priority` | 17 | 非首章生成末尾的事实优先级：前章实际正文高于未来章纲规划。 |
| `programming_knowledge_hub` | 447 | 编程知识联网接入层。 |
| `progress_accepted_identity` | 35 | accepted 成功写进度前的任务身份补全；不伪造未知计划章数。 |
| `progress_bar` | 270 |  |
| `progress_chapter_state_filter` | 27 | 进度完成号与当前章节 CAS 状态的合并判定。 |
| `progress_context_receipts` | 63 | ProgressTracker 的章节事件消费回执：幂等审计，不重复推进章节状态 |
| `progress_missing_task_recovery` | 45 | ProgressTracker 缺失任务记录的 accepted 成功恢复与完成 |
| `progress_summary_archive` | 74 | 滚动摘要归档 IO 族（自 progress_tracker 按职责拆出，行为不 |
| `progress_tracker` | 1327 |  |
| `project_creation_quality_enhancer` | 919 | 🌟 V19.2-QUALITY 项目创建质量增强模块 |
| `project_creation_service` | 1822 | 项目创建与规格确认应用服务（Task11）。 |
| `project_file_classifier` | 1369 | 项目文件分类器（V7.14-1）。 |
| `project_guidance_pack` | 408 | core/project_guidance_pack.py —— 项目指导包（题 |
| `project_layout` | 598 | 工程路径权威模块。 |
| `project_path_manager` | 128 |  |
| `project_persistence_dirty_state` | 101 | 项目 dirty 补偿日志的原子追加与逐项重放。 |
| `project_persistence_input_support` | 83 | 项目持久化输入归一与 dirty 日志纯函数（无文件副作用）。 |
| `project_persistence_manager` | 875 | 项目持久化管理器 v1.0 |
| `project_plan_builder` | 704 | Project Plan Builder – 将已经完整的项目规格（dict）转 |
| `project_reuse_manager` | 163 | 工程复用管理器 (ProjectReuseManager) |
| `project_state_manager` | 1821 | 🌟 项目状态管理器 (ProjectStateManager) — 单一真相源架 |
| `project_state_validation` | 109 | PSM 核心字段类型校验：脏状态必须显式阻断，不能带着错误类型继续迁移。 |
| `project_structure_adapter` | 534 | 统一项目结构适配器（底层架构级） |
| `project_template_generator` | 1154 |  |
| `project_template_info_utils` | 77 | ProjectTemplateGenerator 的 project_info  |
| `projection_archive_status` | 129 | 归档摘要/种子的投影状态检查；从 projection_context_stat |
| `projection_context_status` | 85 | 把章节级派生投影状态附加到进入 prompt 的卡片与伏笔条目。 |
| `projection_fact_rebuild` | 147 | 按章 facts 证据快照：只重算本章事实，不重放全局人物/伏笔副作用。 |
| `projection_foreshadow_recovery` | 160 | 按 accepted 正文显式重建伏笔快照并回执；不把空结果默认成“无伏笔”。 |
| `projection_impact` | 37 | accepted 正文变更前的派生数据影响清单（只说明后果，不执行重建）。 |
| `projection_rebuilders` | 204 | N4c 派生投影重建回执：只在真实产物写入且内容核对成功后标 current。 |
| `projection_receipts` | 110 | 审计/导出投影的批量回执入口；状态更新实现见 chapter_projectio |
| `prompt_architecture_engine` | 2105 | Prompt架构重构引擎 - 版本 1.35.00 |
| `prompt_builder` | 332 | Prompt 构建器 —— 动态模板与上下文感知版。 |
| `prompt_depth_engineering` | 211 | Prompt深度工程 - 版本 1.34.00 |
| `prompt_manager` | 132 | PromptManager – 统一加载、热刷新与安全渲染 |
| `prompt_planner` | 161 | 章节 Prompt 规划器（P5-3）。 |
| `prompt_priority_manager` | 614 | V18.0 Prompt优先级管理器 |
| `prompt_setting_budget` | 47 | 写作 prompt 的世界设定去重与预算；不改变事实，只减少重复展示。 |
| `prose_author_directives` | 283 | 作者文风指令的轻量解析与章节作用域选择。 |
| `prose_cold_reader` | 432 | N4 自然叙事冷读器（仅显式调用，不自动运行）。 |
| `prose_local_revision` | 31 | 局部修订公开兼容入口；实现位于 prose_revision_core / pr |
| `prose_preference_learning` | 205 | N8 项目级显式偏好：JSONL 追加、限长摘录、禁用/删除/清空。 |
| `prose_preference_policy` | 189 | 自然写作可选能力的保守默认值与显式覆盖。 |
| `prose_prompt_audit` | 123 | N2 章节 prompt 块影子审计。 |
| `prose_reading_app` | 310 | N6 自然阅读应用服务：把已签发命令接到真实冷读、修订与章节状态库。 |
| `prose_reading_panel` | 379 | N6 自然阅读面板的纯视图状态与命令契约。 |
| `prose_revision_commands` | 130 | 阅读面板修订命令编排：生成 diff、采纳、撤销与幂等回执重试。 |
| `prose_revision_core` | 441 | N5 局部精修：精确 span、事实保护、独立 diff 报告与候选幂等。 |
| `prose_revision_lease` | 51 | 修订运行的租约释放与失败状态恢复；不依赖修订生成或质量复评。 |
| `prose_revision_service` | 176 | N5 修订运行编排：短租约、重启后采纳、幂等重放与撤销。 |
| `prose_signal_hints` | 57 | N3 确定性信号到显式冷读的低优先级线索适配。 |
| `prose_style_policy` | 205 | AC-13/15 的轻量默认政策与旧文风来源视图。 |
| `prose_text_signals` | 715 | N3 确定性文本信号（生产薄封装，源自 N0 离线原型）。 |
| `protagonist_identity_binding` | 92 | Bind a confirmed protagonist name to a u |
| `psm_accepted_progress` | 53 | 启动恢复的 accepted 完成数对账（PSM 进度恢复专用）。 |
| `psm_recovery_identity` | 23 | PSM 启动恢复的工程身份解析：规范 project_id，并定位真实工程目录。 |
| `public_market_fetcher` | 391 | 公开行情与新闻抓取器。 |
| `quality_acceptance_row` | 38 | 章节验收行与事件 envelope 的唯一构造入口。 |
| `quality_ai_consistency_mixin` | 616 |  |
| `quality_ai_task_runner` | 70 | AI 质检任务执行：总超时必须返回未评估，不得在 with 退出时继续等待。 |
| `quality_annotations` | 37 | quality.issues/suggestions 到章节批注的无副作用转换。 |
| `quality_assurance_pipeline` | 537 | 质量保障流水线（Quality Assurance Pipeline） |
| `quality_base_dimensions` | 175 | 质量评分基础维度表（共享叶子）。 |
| `quality_check_catalog` | 282 | 四层质检机器可读目录。 |
| `quality_check_envelope` | 278 | 旧检查项分数到统一 envelope 的真实性收口。 |
| `quality_check_envelope_support` | 183 | 旧检查项评分收集；权重只覆盖已注册检查，不冒充文学十维覆盖。 |
| `quality_chunk_result_support` | 98 | 质检分块结果的完整性分区、数值评分与最低风险结果合并。 |
| `quality_claim_evidence` | 194 | 审计禁令索赔结果；保守过滤无原文证据的 wild claim。 |
| `quality_claim_semantics` | 98 | 质量指控的语义证据：代词主语、明确自我否定与巧合破案。 |
| `quality_comprehensive_coverage` | 117 | 综合 LLM 终审的全文覆盖与分块合并契约。 |
| `quality_comprehensive_merge` | 73 | 综合质检的覆盖字段、列表证据与有效主分写入。 |
| `quality_context_assembler` | 442 | 统一质检上下文、全文检查覆盖与报告来源元数据。 |
| `quality_coverage` | 138 | 评分覆盖率汇总与网关限制（从大文件拆出，单一事实源）。 |
| `quality_decision_evidence` | 103 | Quality-gate disposition for incomplete  |
| `quality_decision_required_results` | 95 | 章纲关键结果在质量决策中的重试与未核实标记。 |
| `quality_density_findings` | 85 | 章节信息密度的可解释提示；只做定位，不直接生成质量扣分。 |
| `quality_dimension_aliases` | 125 | 模型常用维度名到权威评分维度的保守别名。 |
| `quality_dimension_registry` | 126 | 质量维度级别与否决权单一注册表（Task 7）。 |
| `quality_dimension_score` | 101 | 单维度评分解析：缺失、占位、异常均不得伪装成有效分数。 |
| `quality_dimension_scoring_mixin` | 384 |  |
| `quality_enhanced_merge` | 48 | 增强维度合并：advisory 不入分，未评估不伪造成 0 分。 |
| `quality_envelope` | 99 | 质检 envelope 持久化字段收敛：报告、事件、章节 JSON 共用同一出口 |
| `quality_evidence_guard` | 155 | 质量处罚的正文证据核验：虚构引文不得扣分或触发错误重写。 |
| `quality_fallback` | 836 | 质量兜底透明化（Quality Fallback Transparency, Q |
| `quality_feedback_builder` | 137 | 章节重写反馈的证据格式化：保留位置、原文片段与可执行建议。 |
| `quality_foreshadow_view` | 106 | 质量上下文的伏笔只读视图：旧 accepted 证据不得冒充当前伏笔。 |
| `quality_genre_evidence` | 77 | 题材/指导包指控的证据分级：无定位引文不得作为已确认违规。 |
| `quality_inspection_runtime` | 254 | QualityInspector 的薄运行时辅助：上下文、字数、文风、分块与报告 |
| `quality_inspector` | 2242 |  |
| `quality_json_completeness` | 46 | 质检 JSON 完整性：截断对象不得由修复器补成残缺评分报告。 |
| `quality_legacy_evidence_review` | 51 | 旧质量快照中软待核实 L0 标记的安全降级。 |
| `quality_lore_prompt` | 108 | 设定揭露质检的提示词构造；从 quality_ai_consistency_mi |
| `quality_lore_state_changes` | 27 | 设定揭露/遗漏检查到章节状态里程碑的薄适配。 |
| `quality_mechanical_acceptance` | 120 | 质量网关的机械验收聚合：正文信号、文本审计与身份候选。 |
| `quality_opening_check_mixin` | 451 |  |
| `quality_parse_penalties` | 122 | parse_scoring_result 的红线、读者体验与设定合规惩罚。 |
| `quality_quote_context` | 34 | 非逐字引文的同源正文片段对齐；低相似内容不得借语义复核脱罪。 |
| `quality_quote_evidence` | 103 | 质量引文归一化与 exact/partial/missing 定位口径。 |
| `quality_report_dimensions` | 73 | 质量报告 envelope 维度渲染（从 quality_report_rend |
| `quality_report_provenance` | 18 | 质检报告的正文来源、过期状态和覆盖范围说明。 |
| `quality_report_rendering` | 196 | 质检 JSON/Markdown 同源分级与渲染。 |
| `quality_result_merger` | 180 | AI 质检结果合并：分块汇总、完整/异常结果落盘与开篇终审字段提升。 |
| `quality_rewrite_disposition` | 88 | 区分“评估需要修复”和“正文需要重写”的裁决策略（rewrite disposi |
| `quality_rewrite_feedback_policy` | 159 | 重写反馈筛选：证据未解/数据缺失通知不能冒充可执行的正文修改指令。 |
| `quality_scene_structure_check` | 93 | 主质检入口的确定性场景结构检查；只提供趋势分与提示，不做否决。 |
| `quality_score_finalization` | 35 | 评分基础分、红线/体验/设定/知识惩罚与最终证据冲突收口。 |
| `quality_scoring_rules` | 1492 |  |
| `quality_semantic_quote_review` | 24 | 对非逐字但高相似的正文引文执行既有确定性指控复核。 |
| `quality_setting_penalties` | 114 | parse_scoring_result 的设定合规与用户拒绝项惩罚。 |
| `quality_unevaluated_checks` | 75 | 必需专项检查未完成时的统一证据阻断；不同于真正的不适用项。 |
| `reader_engagement_constants` | 330 |  |
| `reader_engagement_estimation_mixin` | 533 |  |
| `reader_engagement_models` | 371 |  |
| `reader_engagement_simulator` | 2641 | 读者沉浸模拟器（V7.15-1）。 |
| `reader_engagement_text_helpers` | 110 |  |
| `reader_expectation_engine` | 1021 | reader_expectation_engine.py |
| `reader_expectation_support` | 89 | 读者预期模型的存档归一与逐行恢复辅助。 |
| `reader_experience_optimizer` | 2723 | 读者体验优化器 - 版本 1.37.00 |
| `reader_feedback_loop` | 379 | 批C 数据反馈闭环：读者评论 JSONL 消费 + 趋势聚合 + 大纲软建议（L |
| `reasoning_engine` | 1145 |  |
| `reconciliation_engine` | 349 |  |
| `recovered_task_status_persistence` | 102 | 恢复任务时把 BookRun 状态投影经 TaskPlanner 落盘并回读确认 |
| `recovery_control_application_service` | 219 | 任务恢复、续写范围、中断检查与健康门的统一查询/决策服务。 |
| `refusal_recovery` | 119 | 合规拒答识别、恢复指引与连续拒答预算。 |
| `regression_asset_contract_engine` | 718 | 🌟 治理专项⑦·回归资产契约引擎（Regression Asset Contra |
| `regression_asset_r5_rules` | 50 | R5 指纹比较与定向基线更新的预检规则。 |
| `regression_asset_test_truth` | 228 | R3：测试入口真实性与同文件断言证据分析。 |
| `rejected_candidate_store` | 66 | 未通过章节稿的独立候选留存；不覆盖正式正文，也不写 accepted hash。 |
| `research_knowledge_bridge` | 630 | 知识研究桥接器 (V8.0) |
| `resource_governor` | 1059 | 资源治理器 - 筱溪写作系统 V3.1.0 |
| `resource_lifecycle` | 414 |  |
| `resource_reuse_engine` | 195 | 通用资源复用引擎 (ResourceReuseEngine) |
| `revision_quality_reevaluation` | 143 | 修订后按 accepted hash 复评，并持久化独立 envelope 回执 |
| `revision_report_quality` | 25 | 把复评回执合并进修订报告；只记录证据，不宣称人工文学验收。 |
| `rewrite_budget_policy` | 54 | 开篇重写预算策略（单向叶子）。 |
| `risk_adaptive_engine` | 504 | 风险自适应引擎（Risk Adaptive Engine）。 |
| `robust_parser` | 841 | 鲁棒数据解析器（Robust Parser） |
| `routing_contract` | 343 | 显式动作路由契约：请求、签名适配、失败分类与阶段轨迹。 |
| `rule_intent_classifier` | 130 | 规则基础意图分类器（纯 stdlib 叶子模块）。 |
| `runtime_control_switches` | 226 | 启动器总控开关注册表。 |
| `runtime_patch_policy` | 177 | 运行时补丁策略层 —— 把「自我补丁门」纪律写死为可执行代码（P1-P7）。 |
| `runtime_resource_manager` | 248 | 筱溪运行资源策略管理。 |
| `safe_exceptions` | 265 | 非致命异常记录工具 (V8.0 增强版) |
| `safe_io` | 1036 | 安全 I/O 子系统 V2 —— 全面防护路径遍历、数据损坏与并发冲突。 |
| `safe_utils` | 1185 | 安全工具集 — 统一收敛系统中重复出现的通用安全工具函数 |
| `scene_architecture_engine` | 213 | 场景架构引擎 - 版本 1.34.00 |
| `scene_continuity_contract` | 15 | 新章开头对上章在场人物、未结束行动与即时危险的承接义务。 |
| `scene_expression_override` | 54 | N2 可选场景表达覆盖：只接受大纲显式字段，不引入默认审美规则。 |
| `scene_graph_manager` | 705 | SceneGraphManager – 场景图 + 因果支路管理器（完整增强版  |
| `schema_guard` | 146 | core.schema_guard —— 外部数据 schema 失防统一治理（ |
| `self_awareness_profile` | 900 | 筱溪自我认知档案（V7.10 跨平台自进化版）。 |
| `self_check_and_autofix` | 194 |  |
| `self_check_import_repair` | 150 | Confirmed, reversible import-path repair |
| `self_cognition_navigator` | 1449 | 筱溪自我认知导航器（V19.0 — 认知觉醒版）。 |
| `self_engine_artifact_catalog` | 155 | 自引擎产物分类归档中心。 |
| `self_engine_direction_radar` | 264 | 筱溪自引擎升级方向雷达。 |
| `self_engine_upgrade_session` | 173 | 自引擎升级中心的一次可证明升级会话。 |
| `self_evolution_engine` | 780 | 受控自我进化引擎。 |
| `self_healing` | 1262 | 自愈引擎 - 筱溪写作系统 1.39.01 |
| `self_learning_discovery_mixin` | 376 |  |
| `self_learning_engine` | 661 |  |
| `self_learning_execution_mixin` | 216 |  |
| `self_learning_experience_mixin` | 182 |  |
| `self_learning_failure_mixin` | 306 |  |
| `self_learning_history_support` | 133 | SelfLearningEngine 的历史/统计与首轮目标纯函数。 |
| `self_learning_initial_mixin` | 222 |  |
| `self_learning_online_mixin` | 309 |  |
| `self_learning_steps_mixin` | 234 |  |
| `self_learning_strategy_mixin` | 265 |  |
| `self_patch_gate` | 252 | 自我补丁门 —— 兜底前的一次自我修复机会（L1 参数级 / L2 预审模板）。 |
| `self_portrait_engine` | 376 | 自我画像引擎（存根实现 / Stub）。 |
| `semantic_knowledge_analyzer` | 134 | LLM 语义知识缺口分析，复用既有研究器取证与上下文注入。 |
| `semantic_setting_classifier` | 2752 | LLM 语义设定分类账本。 |
| `semantic_version` | 930 | 筱溪语义化版本引擎 - 版本 1.38.01 |
| `sensitive_word_gate` | 261 | 合规闸：敏感词库 + 分级判定（质量增强批E）。 |
| `setting_card_manager` | 2381 |  |
| `setting_card_processor` | 913 | 设定卡片智能处理器 (Setting Card Processor) — V8. |
| `setting_catalog_ledger_query` | 141 | 设定总账读取、关键词过滤、章节排序与摘要的无状态查询。 |
| `setting_catalog_manager` | 648 | 设定集管理器 (SettingCatalogManager) - 筱溪写作系统  |
| `setting_catalog_query` | 533 | 设定集查询接口 (SettingCatalogQuery) - 筱溪写作系统 V |
| `setting_change_propagator` | 172 | 设定变更传播器（SettingChangePropagator）。 |
| `setting_compliance_review` | 83 | 设定合规 AI 审查：核心需求、绝对禁令与结构化禁项的证据安全。 |
| `setting_conflict_engine` | 1159 | V17.0-UX: 结构化设定冲突检测引擎 |
| `setting_consistency_auditor` | 592 | 设定一致性审计器（Setting Consistency Auditor） |
| `setting_constraint_enforcer` | 549 | 设定约束执行器（SettingConstraintEnforcer）。 |
| `setting_evolution_engine` | 1015 | 设定演化引擎（Setting Evolution Engine） |
| `setting_identity_assets` | 208 | 设定卡片归档、索引刷新与唯一主角身份同步。 |
| `setting_integrity_manager` | 999 | 设定完整性管理器 — 解决写作管道中设定被截断/丢失/脑补的问题。 |
| `setting_ledger_manager` | 309 | core/setting_ledger_manager.py |
| `setting_mutation_planning` | 237 | 设定变更的目标定位、改名解析与卡片准备纯逻辑。 |
| `setting_mutation_planning_fields` | 181 | 设定变更的字段级修改/删除解析与 detail 条目应用。 |
| `setting_mutation_service` | 344 | 用户显式设定变更的真实账本写入与回读验证。 |
| `setting_organizer` | 1068 | 设定结构化梳理器 (SettingOrganizer) |
| `setting_plan_snapshot_sync` | 151 | 设定变更后同步 task_plan/project_plan 内嵌授权快照（GI |
| `setting_protection_guard` | 2501 | setting_protection_guard.py |
| `setting_reconciliation` | 612 | 设定对账与手动评估的可信裁决函数（Task 11）。 |
| `setting_relationship_engine` | 3085 | 设定关联引擎模块 (Setting Relationship Engine) |
| `setting_repository_card_mixin` | 680 |  |
| `setting_repository_governance_mixin` | 294 |  |
| `setting_repository_import_mixin` | 112 |  |
| `setting_repository_models` | 295 |  |
| `setting_repository_relation_mixin` | 260 |  |
| `setting_repository_self_heal_mixin` | 156 |  |
| `setting_repository_storage_mixin` | 170 |  |
| `setting_unified_repository` | 1137 | 设定统一仓库（SettingUnifiedRepository） |
| `setting_version_tracker` | 2993 |  |
| `shutdown_manager` | 291 | 统一关闭管理引擎 (ShutdownManager) |
| `single_instance` | 170 | GUI 单实例守卫 —— 防止直接运行 main.py 绕过启动器的重复启动拦截 |
| `singleton_mixin` | 54 | SingletonMixin —— 单例样板（变体甲）共享基建（C1 批2c）。 |
| `smart_chapter_splitter` | 389 | 智能分章管理器（Smart Chapter Splitter） |
| `smart_disk_cache` | 161 |  |
| `spec_display_registry` | 772 | 设定展示注册表 — 声明式字段展示系统。 |
| `spec_persistence_manager` | 610 | 设定持久化管理器 — 解决设定提取与工程创建之间的数据断裂问题。 |
| `spec_schema` | 443 | 设定规格闸门（Spec Contract Gate）— 架构级根治“一点错、处处 |
| `startup_background_manager` | 221 | 开机启动与后台代理管理。 |
| `startup_learning` | 80 | 首屏后的可选学习与资源初始化；复用 GUI 已创建的控制器。 |
| `startup_scanner` | 415 |  |
| `state_manager` | 1306 |  |
| `stock_aggregation_fetch_mixin` | 598 |  |
| `stock_aggregation_fetch_support` | 154 | 多源行情抓取的输入归一、脏行过滤与有限数值转换。 |
| `stock_aggregation_validation_mixin` | 220 |  |
| `stock_akshare_backend` | 141 |  |
| `stock_alert_system` | 2711 | 股票实时预警系统（Stock Alert System）——V7.14。 |
| `stock_all_a_rank_detail_mixin` | 204 |  |
| `stock_all_a_scan_mixin` | 682 | StockNewsLearningSession 全 A 股趋势扫描编排 Mix |
| `stock_all_a_scan_support` | 69 | 全A评分的坏行过滤、因子归一与安全排序键。 |
| `stock_analysis_gui` | 3001 |  |
| `stock_anomaly_detector` | 2210 | 股票异常检测与自修复引擎 (Stock Anomaly Detection &  |
| `stock_backtest_engine` | 2111 | 股票策略回测引擎 (Stock Backtest Engine) |
| `stock_baostock_backend` | 121 |  |
| `stock_capital_flow_analyzer` | 2278 | 股票资金流向分析器 (Stock Capital Flow Analyzer)  |
| `stock_data_bus` | 2226 | 股票数据总线（Stock Data Bus）——V7.14。 |
| `stock_data_quality_mixin` | 492 | StockNewsLearningSession 数据质量、一致性与多源补全 M |
| `stock_data_quality_monitor` | 2023 | 股票数据质量监控器。 |
| `stock_data_quality_support` | 139 | 行情质量评分与多源补全的输入归一和编排辅助。 |
| `stock_eastmoney_backend` | 209 |  |
| `stock_launcher` | 402 |  |
| `stock_learning_model_store` | 36 | 股票自学习模型 JSON 的共享存储；不依赖预测跟踪器或版本管理器。 |
| `stock_llm_weight_merge` | 38 | Pure merging of validated LLM review del |
| `stock_market_enrichment_mixin` | 356 |  |
| `stock_market_enrichment_support` | 212 | 行情增强纯函数：坏数据过滤、一致性修正、融合与完整性计算。 |
| `stock_market_fetch_support_mixin` | 793 | PublicMarketFetcher 的行情/新闻 HTTP 与解析辅助 Mi |
| `stock_model_performance_validation` | 44 | 股票模型性能记录的边界校验（无状态、零外部依赖）。 |
| `stock_model_version_manager` | 1839 | 股票模型版本管理器 (Stock Model Version Manager)。 |
| `stock_multi_source` | 336 | stock_multi_source.py - 多数据源聚合器 |
| `stock_multi_timeframe_analyzer` | 1788 | 股票多时间框架分析器。 |
| `stock_netease_backend` | 137 |  |
| `stock_news_analysis_mixin` | 765 | StockNewsLearningSession 新闻板块、LLM 分析与推荐行 |
| `stock_news_learning` | 1535 | 新闻到股票影响汇总学习执行器。 |
| `stock_news_report_output_mixin` | 757 | StockNewsLearningSession 的报告渲染与文件输出 Mixi |
| `stock_news_verification_mixin` | 330 |  |
| `stock_prediction_confidence_engine` | 1709 | 筱溪股票预测置信度引擎。 |
| `stock_prediction_detail_mixin` | 314 |  |
| `stock_prediction_learning` | 692 | 筱溪股票趋势预测学习闭环。 |
| `stock_prediction_signal_mixin` | 676 | StockNewsLearningSession 未来表现预测与综合技术信号 M |
| `stock_prediction_signal_support` | 29 | 预测信号的有限数值与因子行归一。 |
| `stock_price_volume_signals_mixin` | 293 |  |
| `stock_quality_scan_support` | 77 | 股票质量扫描的无状态汇总与降级源选择。 |
| `stock_review_operations_mixin` | 307 |  |
| `stock_scan_store` | 389 | 分批次扫描结果 SQLite 中途存储。 |
| `stock_sector_rotation_analyzer` | 2636 | A股板块轮动分析器（Stock Sector Rotation Analyzer |
| `stock_sina_backend` | 152 |  |
| `stock_source_helpers` | 116 |  |
| `stock_source_parsers` | 338 |  |
| `stock_technical_detail_mixin` | 328 |  |
| `stock_technical_factors_mixin` | 391 | StockNewsLearningSession 技术指标、行情详情与扩展评分  |
| `stock_technical_indicators` | 1567 | 筱溪股票技术指标公式库。 |
| `stock_tencent_backend` | 150 |  |
| `stock_tushare_backend` | 176 |  |
| `story_aware_fallback_generator` | 501 | 故事感知降级生成器（底层架构级增强） |
| `story_constraints` | 156 | 长篇审计的机器可读故事约束。 |
| `story_driven_outline_generator` | 717 | 故事驱动大纲生成器（底层架构级） |
| `story_structure_context` | 261 | G1：把已有大纲结构件变成正文可消费的具体场景上下文。 |
| `style_transfer_engine` | 686 | 风格迁移引擎 - 筱溪写作系统 V3.2.0 |
| `summary_projection_recovery` | 95 | 从当前 accepted 版本的既有 chapter JSON 恢复摘要投影回执 |
| `super_guardian` | 510 | super_guardian.py (V2.1 终极完全体+) |
| `system_health_monitor` | 2501 | 系统级健康监控器（V7.12-6）。 |
| `system_health_upgrader` | 309 | 筱溪地毯式系统健康升级器。 |
| `task_definition` | 211 |  |
| `task_executor` | 692 |  |
| `task_executor_support` | 189 | TaskExecutor 的纯归一化与副作用辅助；不改变任务状态语义。 |
| `task_plan_schema_guard` | 60 | 任务计划恢复前的字段类型守卫；只拒绝显式畸形值，不补写历史缺省。 |
| `task_planner` | 984 |  |
| `task_tracker` | 432 |  |
| `temporary_rule_manager` | 373 | 按题材自梳理临时铁律 · 生命周期管理（T2）。 |
| `tests.conftest` | 72 | core/tests/conftest.py —— core/tests 的「同 |
| `tests.test_chapter_persistence` | 159 | Task 3 红测：章节落盘订阅方（六件套）。 |
| `tests.test_defect_regressions` | 84 | 额外缺陷回归：事件总线 kwargs 模式 + 缓存 key 归一化 + PPM |
| `tests.test_full_project_e2e` | 346 | 端到端集成测试：完整生成一个工程的所有文件，验证完整性。 |
| `tests.test_multi_project_isolation` | 531 | 多工程隔离性 + 断点续接 综合测试。 |
| `tests.test_p1_shared_foundation` | 228 | P1 共享地基修复回归：archive_dir 移出正文目录 / CPS 双兼容 |
| `tests.test_p2_back_stage` | 378 | P2 后段修复回归：设定总账单轨化 / project_state 双轨收口+只 |
| `tests.test_p2_front_stage` | 155 | P2 前段修复回归：工程模板目录权威树 / SUR 多工程隔离 / demand |
| `tests.test_p2_middle_stage` | 338 | P2 中段（大纲→分卷→章纲→任务规划）缺陷修复回归测试。 |
| `tests.test_ppm_atomic_text` | 51 | Task 2 红测 B：_atomic_write_text 文本原子写。 |
| `tests.test_ppm_commit_chapter` | 98 | Task 2 红测 C：commit_chapter_files 批量事务 +  |
| `tests.test_ppm_path_authority` | 137 | PPM 路径权威回归测试：所有方法应走 ProjectLayout。 |
| `tests.test_ppm_rollback_atomic` | 84 | D12 回归测试：commit_chapter_files 回滚应恢复旧版内容。 |
| `tests.test_ppm_task_plan` | 75 | Task 2 红测 A：task_plan 读写 + update（单门面 PP |
| `tests.test_project_isolation` | 112 | 工程隔离性缺陷回归测试：事件载荷 + 订阅方归属校验。 |
| `tests.test_project_layout` | 45 | Task 1 红相测试：ProjectLayout 路径权威 + ensure_ |
| `tests.test_round5_regressions` | 687 | 第五轮缺陷修复回归测试。 |
| `tests.test_two_layer_separation` | 113 | 两层分离 + 只增不改 缺陷回归测试。 |
| `tests.test_wiring` | 92 | Task 4 红测：真实挂点接入（ai_controller 注册落盘订阅方）。 |
| `text_utils` | 328 | 文本处理工具集 —— NLP 增强版。 |
| `thematic_consistency_checker` | 313 | 主题一致性检查器 |
| `thermal_guard` | 293 | thermal_guard.py —— 智能温控保护模块（存根实现） |
| `thought_engine` | 1424 | ThoughtEngine – 思维引擎基类与统一导出（完整增强版 V2） |
| `time_service` | 453 | 时间服务子系统 V2 —— 多时区、定时调度、 human-readable 格 |
| `timeline_manager` | 403 |  |
| `topic_history_migration` | 71 | 旧版 knowledge_base/conversation_<topic>.j |
| `topic_json_backend` | 161 | 话题 JSON 持久化后端与路径净化。 |
| `topic_manager` | 441 |  |
| `topic_manager_sqlite` | 217 | ⚠️ 弃用警告 (Deprecated) |
| `training` | 677 | 用户偏好训练与学习引擎。 |
| `ultimate_writing_enhancer` | 546 | V3.3.0统一增强入口 - 筱溪写作系统 V3.3.0 |
| `unified_capability_bus` | 1754 | 统一能力总线（V7.12-1）。 |
| `unified_error_handler` | 232 | 统一错误处理引擎 (UnifiedErrorHandler) |
| `unified_logger` | 192 | 统一日志引擎 (UnifiedLogger) |
| `unified_message_store` | 675 |  |
| `unified_outline_chapter_mixin` | 422 |  |
| `unified_outline_compat_mixin` | 425 |  |
| `unified_outline_crud_mixin` | 418 |  |
| `unified_outline_generation_mixin` | 784 |  |
| `unified_outline_governance_mixin` | 794 |  |
| `unified_outline_models` | 411 |  |
| `unified_outline_pipeline` | 716 | 统一大纲流水线（UnifiedOutlinePipeline） |
| `unified_outline_state_machine` | 80 | 统一大纲生命周期状态机：独立于组装类与 mixin。 |
| `unified_outline_support` | 90 | P364 统一大纲输入归一与文件边界纯函数。 |
| `unified_quality_pipeline` | 1820 | 统一质量流水线（Unified Quality Pipeline, UQP） |
| `unified_state_sync` | 895 | 统一状态同步总线 (Unified State Sync Bus)。 |
| `unified_style_profile` | 1778 |  |
| `unified_world_state_service` | 320 | 统一世界状态服务（底层架构级） |
| `universal_bottom_lines` | 35 | 通用底线铁律 · 唯一事实源（T1）。 |
| `upgrade_memory` | 783 | 筱溪升级记忆。 |
| `upgrade_patch_semantics` | 38 | 自升级补丁的纯数据语义，供生产执行器与沙箱共用。 |
| `user_activity_collector` | 145 | 用户授权的本地活动摘要采集器。 |
| `user_constraint_ledger` | 365 | UserConstraintLedger - 用户硬约束总账本 |
| `user_demand_action_mixin` | 394 |  |
| `user_demand_analysis_mixin` | 539 |  |
| `user_demand_models` | 307 |  |
| `user_demand_parser` | 2207 |  |
| `user_demand_pattern_support` | 215 | P363 需求模式分析的纯归一与统计辅助，不依赖解析器实例。 |
| `user_demand_word_count` | 10 | 需求字数解析的兼容入口；实现统一位于 user_word_count_parse |
| `user_word_count_parser` | 126 | 需求文本中的字数语义提取：区分总量、每章字数与章数/章范围。 |
| `v35_ultimate_enhancer` | 1226 | V3.5.0统一增强入口 - 版本 1.35.01 |
| `v36_ultimate_enhancer` | 1080 | V3.6.0统一增强入口 - 版本 1.36.01 |
| `v37_ultimate_enhancer` | 1702 | V3.7.0统一增强入口 - 版本 1.37.01 |
| `validation` | 940 | 统一验证体系（Unified Validation System） |
| `vector_accepted_visibility` | 94 | 向量读取的 accepted 正文可见性；未接受、旧 hash、跨工程记录不进入 |
| `vector_memory` | 889 |  |
| `verified_fact_memory_projection` | 73 | 从 accepted facts 快照幂等同步人物与时间线，不重新调用抽取器。 |
| `verified_fact_snapshot_persistence` | 57 | 已校验事实快照的 accepted-hash 原子写入与 current 回执。 |
| `verified_fact_snapshot_writer` | 110 | 生成链已校验 facts 的 accepted-hash 快照写入与 curre |
| `verified_previous_block_builder` | 81 | accepted 末尾短线索/事实衔接块构建（新章前情的 accepted 侧） |
| `verified_previous_context` | 164 | 新章只把显式实际摘要当前情事实；其他摘要来源降级为 accepted 末尾短线索 |
| `version_registry` | 890 | 版本注册中心 - 版本 1.39.01 |
| `version_sync` | 1190 | 版本同步验证器 - 版本 1.39.01 |
| `video_watching_session` | 453 | 筱溪视频观看学习会话。 |
| `volume_key_node_engine` | 1226 | 卷级关键节点引擎 - 筱溪写作系统 1.39.01 |
| `wal_rotation_support` | 33 | Binary WAL line inspection with evidence |
| `web_research_report` | 698 | 网页研究报告生成模块。 |
| `wizard_numeric_validation` | 47 | 结构化立项的显式数值校验与裁决透传。 |
| `word_count_demand_consumption` | 212 | 中途字数需求的显式字段识别、内存更新与 manifest 原子提交。 |
| `word_count_reconciliation` | 193 | 需求漂移批3（问题7）：全书字数对账报告——只报告不动刀。 |
| `workpackage_export_assembly` | 47 | 非 BookRun 专用报告复制：选择当前任务历史 run 并保留其真实状态警示 |
| `world_knowledge_manager` | 2114 | 世界知识管理器 (World Knowledge Manager) — V8.1 |
| `world_revelation_review` | 30 | 世界观一致性结果中的提前揭露证据后处理。 |
| `world_state_manager` | 1419 |  |
| `world_state_manager_v2` | 286 | core/world_state_manager_v2.py |
| `worldview_contract` | 91 | 世界观融合结果的只读兼容契约。 |
| `writing_authorization` | 47 | 本次正文写作的显式授权来源；不证明大纲质量，质量门仍须独立通过。 |
| `writing_authorization_runtime` | 123 | 在写作许可检查前恢复显式授权；不替代 PSM 身份/就绪检查。 |
| `writing_capability_max_upgrader` | 163 | 筱溪写作能力最大主动升级器。 |
| `writing_chat_command_route` | 113 | 聊天高置信写作命令路由：只拦截单一明确动作，统一交给 WritingComman |
| `writing_cli` | 272 | 写作中心 CLI 适配器；不导入 main，避免触发 GUI 前学习流程。 |
| `writing_cli_commands_mixin` | 151 | WritingCLI 的常量/项目目录判定/命令分发 mixin。 |
| `writing_collaboration_layer` | 1052 | 写作协同增强层 - 筱溪写作系统 V3.2.0 |
| `writing_command_results` | 120 | 写作命令的诊断脱敏与导出/终审结果归一；不执行具体写作业务。 |
| `writing_command_service` | 593 | 按钮、聊天、CLI、托盘共用的写作命令应用服务。 |
| `writing_constants` | 2325 | 写作共享常量集中管理 - 筱溪写作系统 1.39.01 |
| `writing_context_contract` | 241 | 写作上下文纯函数：近因摘要、反馈归一、偏好渲染与风格锚点。 |
| `writing_diagnostic` | 53 | 写作入口诊断字段构建与迁移报告路径缓存。 |
| `writing_entry_feature` | 44 | 写作中心灰度开关与 Tk 薄接线；旧聊天路径不经过此模块。 |
| `writing_entry_ipc` | 145 | 托盘/外部进程打开写作中心的轻量 IPC。 |
| `writing_generation_permission` | 148 | 批量正文生成的统一许可检查；只读取 PSM，不自动确认大纲或放开权限。 |
| `writing_intelligence_hub` | 1112 | 写作智能中枢 - 筱溪写作系统 V3.1.0 |
| `writing_interface_integrity_checker` | 269 | 写作接口完整性检查器。 |
| `writing_ipc_file_lock` | 67 | 写作中心 IPC 的跨平台跨进程文件锁。 |
| `writing_learning_interface` | 2076 | 写作学习接口 - 版本 1.36.00 |
| `writing_operation_lease` | 359 | 项目级写入门闸：进程内互斥 + 跨进程所有权记录 + 心跳/fencing。 |
| `writing_plan_migration` | 234 | 旧全局任务计划的可回溯、幂等迁移。 |
| `writing_plan_migration_service` | 45 | 项目服务的计划迁移门面：执行迁移并把报告登记到 workspace。 |
| `writing_project_context` | 95 | 写作中心项目上下文用例：创建后登记切换与显式解绑。 |
| `writing_project_creation` | 153 | 写作中心结构化立项用例：跳过 LLM 抽取与二次确认，复用既有创建流水线。 |
| `writing_project_paths` | 79 | 书稿/报告资源路径解析与越界防护（自 writing_project_servi |
| `writing_project_planner` | 609 | 写作项目规划器（Writing Project Planner） |
| `writing_project_planner_support` | 64 | 写作规划器输入归一与有界章节预览。 |
| `writing_project_repair` | 98 | 失效写作计划的项目路径识别与修复候选；只预览，不自动改绑。 |
| `writing_project_service` | 806 | 写作中心项目应用服务：扫描分类、最近项目、路径修复与受控资源解析。 |
| `writing_quality_tracker` | 204 | 写作质量追踪器（WritingQualityTracker）。 |
| `writing_results_assembly` | 101 | 写作中心结果页的章节合并、报告路径与响应组装。 |
| `writing_results_presenter` | 159 | 写作结果展示映射：正式/S1/S2/失败/缺失与 S2 决策可用性。 |
| `writing_state_transitions` | 72 | 创作阶段的合法状态推进路径；不替代 PSM 的身份、审计与前置条件检查。 |
| `writing_technique_injector` | 541 | 写作技巧注入系统 - 版本 1.34.00 |
| `writing_workspace_fields` | 56 | 写作项目工作区的容错字段清洗：坏类型隔离，有效路径保留。 |
| `xiaoxi_engine` | 22 | 筱溪自研四层 LLM 引擎（E 段）。 |
| `xiaoxi_engine.base` | 86 | Provider 抽象：传输层无关的统一调用契约。 |
| `xiaoxi_engine.compat_router` | 59 | 已停用的兼容路由占位层。 |
| `xiaoxi_engine.pipeline` | 9 | E4 五工序管道（xPipeline）—— 全项目网络出口的唯一内脏。 |
| `xiaoxi_engine.pipeline.adaptive_controller` | 103 | AdaptiveController —— 五工序之一（自适应决策，Task 4 |
| `xiaoxi_engine.pipeline.constraint_injector` | 38 | 工序1 约束注入 —— 语义逐行迁移自 config._call_ollama_ |
| `xiaoxi_engine.pipeline.facade` | 139 | EngineFacade —— 五工序管道门面（E4：全项目网络出口的唯一内脏） |
| `xiaoxi_engine.pipeline.local_llm_server` | 486 | 本地推理服务管理器：自动启动/停止本地 LLM 推理服务（零手动操作）。 |
| `xiaoxi_engine.pipeline.param_mapper` | 50 | 工序2 参数映射 —— LLM 参数 -> 各 Provider 传输参数的唯一 |
| `xiaoxi_engine.pipeline.resilience_layer` | 168 | ResilienceLayer —— 错误分类 + 统一重试策略（E5）。 |
| `xiaoxi_engine.pipeline.response_parser` | 83 | ResponseParser —— 五工序之一（回执解析，对等旧版 config |
| `xiaoxi_engine.providers` | 5 | 内置 Provider；OllamaProvider 仅为显式不支持兼容壳，不参 |
| `xiaoxi_engine.providers._openai_protocol` | 191 | OpenAI 兼容协议公共 helper（本地/云端 provider 共享，去 |
| `xiaoxi_engine.providers.gguf_chat_format` | 115 | GGUF 对话模板（chat format）架构级自动推断 —— 本地推理单一事 |
| `xiaoxi_engine.providers.local_gguf_provider` | 357 | 本地 GGUF Provider：进程内直接加载 GGUF 模型文件（零 Oll |
| `xiaoxi_engine.providers.local_llm_provider` | 157 | 本地 LLM Provider：启动独立 llama.cpp 服务并加载显式指定 |
| `xiaoxi_engine.providers.ollama_provider` | 26 | Ollama 推理已永久停用；仅保留韧性层复用的 OOM 判定与显式错误壳。 |
| `xiaoxi_engine.providers.openai_compat_provider` | 224 | OpenAI 兼容 Provider：云端可售卖传输层（E2/E3 新出口）。 |
| `xiaoxi_engine.registry` | 287 | Provider 注册表：按 config.LLM_PROVIDER 真分流（E |
