# 2026-10-07 全量代码扫描断点记录：风险回路 × 连贯性指纹

状态：全部修复（tests/ 全量绿 261）。TDD 红→绿闭环。

## 断链家族 #3：风险自适应 × 极端执行器集成回路

发现：核心集成链整条断裂（hasattr/find_spec 静默守卫 + 模块缺失 + 负载断链 + 持久化键不匹配 + 消费契约缺失 + 回路缺环，共 6 层）。

1. **双模块缺失**：`core/risk_adaptive_engine.py`、`core/extreme_evolution_executor.py`
   全项目+备份快照无源；enhanced_self_healing 的守卫使 5 个回退执行策略恒 False、
   `adjust_risk_after_failure` 回写静默跳过、ai_self_upgrade_engine 引擎态恒 "failed"。
   → 新建两模块（真语义：拉普拉斯风险评估/record_outcome 学习/持久化 + 批量原子执行/回滚）。
2. **负载断链**：`generate_fallback_plan` 的 execution_payload 恒空 operations。
   → 5 策略 payload 全部带真实可执行 operations。
3. **持久化键不匹配**：归档键 `domain|language|operation`（缺失段"-"），查询侧 context 缺
   language 时键不匹配→桶 miss→恒拉普拉斯默认 0.5。
   → `_match_buckets` 查询缺失维度通配 + 归档"-"段作数 + 聚合求和。
4. **消费契约方法缺失**：ai_self_upgrade_engine:634 调 `get_risk_profile()` 不存在
   （AttributeError 被吞成 WARN，画像回路饿死）。
   → 实现四键契约（overall_tolerance/caution_level/extreme_mode_enabled/expires）。
5. **持久化段丢失**：`_ensure_loaded` 丢弃 extreme_mode 段→跨实例读回失败。→ 整载。
6. **回路缺环**：`enable_extreme_mode` 无生产调用方 + 执行结果不进 `record_outcome` +
   `extreme_mode_duration` 配置参数无消费者。
   → `retry_with_extreme_executor` 执行前按配置时长开极端窗口（参数唯一消费点）、
   执行后结果回流画像（healing|python|batch/refactor）。

护栏：tests/test_risk_and_executor_integration_wiring.py（16 测试）。

## 断链家族 #4：连贯性审计指纹（调用侧方法名错配死守卫）

发现：core/coherence_audit_scheduler.py 三处审计
（_audit_neighbor_coherence/_audit_recent_coherence/_audit_full_coherence）
调 `build_fingerprint(content, chapter_num)`——该方法**不存在**
（真实契约名 `extract_chapter_fingerprint(content, chapter_num, context, chapter_outline)`）。
hasattr 守卫恒 False→空壳 ChapterFingerprint→8 维度检查空跑→指纹缓存全空壳。

修复：三处改真契约调用（传 context）；`check_coherence`/result 字段 hasattr 守卫删除
直调（外层 try 收敛降级记录）。core/ 零 `build_fingerprint` 残留。

护栏：tests/test_coherence_audit_fingerprint_wiring.py（3 测试，含 getsource 自检
禁错名 + 禁 `hasattr(self._coherence_engine` 静默守卫）。

## 语义备注

- 角色提及提取依赖 `context["characters"]` 角色表匹配（非文本盲猜）——生产调用必须带角色表。
- 极端模式窗口时长语义：`adaptive_configuration_system.extreme_mode_duration`
  （float 分钟，默认 30，唯一消费点 retry_with_extreme_executor）。
- 失败回流记 regression=True（原子回滚语义）。
