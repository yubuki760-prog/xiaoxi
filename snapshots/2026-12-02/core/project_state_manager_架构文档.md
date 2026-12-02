# 项目状态管理器（ProjectStateManager）架构文档 V2.0

> **单一真相源架构，根治状态碎片化问题**

---

## 一、为什么要重构？

### 问题现状
重构前，项目生命周期状态分散在 **28+ 个字段**、**15+ 个文件**中，呈现"多源、多层、不同步"的特征：

| 问题 | 具体表现 | 后果 |
|------|----------|------|
| 状态多源 | `current_project_id` 在 5 处独立维护 | 值不一致，读取结果看运气 |
| 三层状态 | 内存级 `current_task_status` / 持久化 `task_plan.status` / 运行时推导 `context.task_status` | 三者不同步，各说各话 |
| 三套枚举 | TaskPlanner 7种 / TaskStatus 6种 / current_task_status 10种 | 值不匹配，判断失效 |
| 两套"统一状态" | UnifiedStateSync 和 UnifiedStateHub 名字相似但完全独立 | 开发者困惑，功能重叠 |
| 就绪判断分散 | 至少 8 处独立判断"是否可以写作"，条件各不相同 | 有的放行有的拦截，行为不一致 |
| 状态恢复靠猜 | 启动时从 task_planner 扫一遍，猜哪个是活跃项目 | 猜错就拦截或路由错误 |
| 持久化分散 | 6 种不同格式的 JSON 文件散落在各处 | 数据损坏后难以恢复 |

### 架构目标
1. **单一真相源**：所有项目生命周期状态的读写走统一入口
2. **显式状态机**：状态转换有明确合法路径，非法转换拒绝执行
3. **100% 向后兼容**：旧代码完全不用改，通过兼容层自动同步
4. **自愈能力**：启动时自动检测并修复状态不一致
5. **可扩展**：后来者可以通过扩展字段机制添加自定义状态
6. **可诊断**：完整的状态历史和诊断快照，方便排查

---

## 二、架构设计

### 2.1 整体架构图

```
                    ┌─────────────────────────────┐
                    │   ProjectStateManager       │
                    │   (单一真相源, 单例)         │
                    │                             │
                    │  ┌───────────────────────┐  │
                    │  │    ProjectState       │  │
                    │  │  - status (枚举)      │  │
                    │  │  - project_id         │  │
                    │  │  - task_id            │  │
                    │  │  - 进度/标志/元数据    │  │
                    │  │  - _extensions (扩展) │  │
                    │  └───────────────────────┘  │
                    │         ▲                    │
                    │         │ 状态机校验          │
                    │         │ 原子持久化          │
                    │         │ 事件通知            │
                    └─────────┼────────────────────┘
                              │
           ┌──────────────────┼──────────────────┐
           │                  │                  │
     ┌─────▼─────┐    ┌──────▼──────┐    ┌──────▼──────┐
     │ 订阅者    │    │ task_planner│    │UnifiedState-│
     │ (兼容层)  │    │  (持久化)   │    │   Sync 总线  │
     └─────┬─────┘    └──────▲──────┘    └──────▲──────┘
           │                  │                  │
     ┌─────▼─────┐           │                  │
     │AIController│           │                  │
     │ 旧属性     │           │                  │
     │ (完全兼容) │           │                  │
     └───────────┘           │                  │
                             │                  │
                        旧代码读取          其他模块订阅
```

### 2.2 组件职责划分

| 组件 | 职责 | 是真相源吗？ |
|------|------|:---:|
| **ProjectStateManager (PSM)** | 项目生命周期状态的统一管理、状态机、持久化 | ✅ 是 |
| **task_planner** | 任务计划的持久化存储（任务列表、详细配置） | ❌ 兼容层 |
| **UnifiedStateSync (USS)** | 跨模块事件总线（广播 project_id 变更） | ❌ 总线 |
| **AIController 旧属性** | 向后兼容的属性访问方式 | ❌ 兼容视图 |

**优先级规则**：PSM > task_planner > 推导值
- PSM 是唯一真相源，所有变更以 PSM 为准
- task_planner 是持久化兼容层，PSM 变更自动同步过去
- 旧属性是 PSM 的"视图"，只读，写入会被同步回 PSM（未来）

### 2.3 状态机

```
none → planning → spec_confirmed → outline_generating → outline_generated
                                                                 ↓
                                                      outline_confirmed
                                                             ↓
                                                         in_progress
                                                          ↕    ↓
                                                       paused  completed
                                                          ↓
                                                        error (可恢复)
```

**状态说明**：

| 状态 | 含义 | 可写 |
|------|------|:---:|
| `none` | 无活跃项目 | ❌ |
| `planning` | 规划中（用户探讨需求，对应旧的 `planned`） | ❌ |
| `spec_confirmed` | 设定已确认，等待生成大纲 | ❌ |
| `outline_generating` | 正在生成大纲 | ❌ |
| `outline_generated` | 大纲已生成，待用户确认 | ❌ |
| `outline_confirmed` | 大纲已确认，可以开始写作 | ✅ |
| `in_progress` | 写作进行中 | ✅ |
| `paused` | 已暂停 | ✅ |
| `completed` | 全书完成（终态） | ✅ |
| `error` | 出错（可恢复到多个状态） | ❌ |

**状态值兼容性**：
- 新代码用 `ProjectStatus` 枚举
- 旧代码用字符串（如 `"planned"`, `"in_progress"`）
- `ProjectStatus.from_string()` 支持所有旧值
- `status.to_legacy()` 转换为旧格式（`planning` → `planned`）

---

## 三、接入指南（后来者必读）

### 3.1 快速开始

```python
from core.project_state_manager import get_project_state_manager, ProjectStatus

# 获取单例
psm = get_project_state_manager()
psm.initialize(log_callback=my_logger)  # 只需要初始化一次

# 读取状态
if psm.is_ready_for_writing():
    # 可以开始写作
    pass

status = psm.get_status()
project_id = psm.get_project_id()

# 状态转换（经过状态机校验）
psm.transition_to(
    ProjectStatus.IN_PROGRESS,
    reason="用户点击开始写作",
    source="my_module",
)
```

### 3.2 添加自定义状态字段（扩展机制）

如果你的模块需要存储额外的项目状态，**不要直接在 AIController 上加属性**，请使用扩展字段机制：

```python
# 第一步：注册扩展字段（模块初始化时调用一次）
psm.register_extension_field(
    "quality_inspector.last_check_time",   # 字段名（建议用模块名前缀）
    default_value=None,                    # 默认值
    description="上一次质量检查时间戳",      # 字段描述
)

# 第二步：读取
last_check = psm.get_extension("quality_inspector.last_check_time")

# 第三步：写入
psm.set_extension(
    "quality_inspector.last_check_time",
    time.time(),
    source="quality_inspector",
)
```

**扩展字段的特性**：
- ✅ 自动持久化（随项目状态一起保存）
- ✅ 自动触发订阅者通知
- ✅ 不影响核心字段的兼容性
- ✅ 可以通过 `psm.list_extension_fields()` 查看已注册的扩展

### 3.3 订阅状态变更

如果你的模块需要在状态变更时执行操作：

```python
def on_state_changed(old_state, new_state):
    if old_state.status != new_state.status:
        print(f"状态变更: {old_state.status} → {new_state.status}")

psm.subscribe("my_module_name", on_state_changed)

# 取消订阅
psm.unsubscribe("my_module_name")
```

### 3.4 诊断和排查

```python
# 获取诊断快照
snap = psm.get_diagnostic_snapshot()
print(snap["status_name"])
print(snap["is_ready_for_writing"])
print(snap["recent_history"])  # 最近5次状态转换

# 打印完整诊断报告
print(psm.print_diagnostic_report())
```

---

## 四、自愈机制

### 4.1 自愈级别

| 级别 | 行为 | 跳过确认步骤？ |
|------|------|:---:|
| `conservative` | 只修确定无疑的（如 project_id 和 status 不一致） | ❌ |
| `moderate` (默认) | 修不一致 + 大纲存在推导到 `outline_generated` | ❌ |
| `aggressive` | 尽量推导，可能跳过确认 | ✅ 不推荐 |

### 4.2 自愈检查项（moderate 级别）

1. **有 project_id 但状态为 none** → 从 task_plan 恢复
2. **大纲文件存在但 outline_exists=False** → 标记存在
3. **大纲存在但状态是早期（planning/spec_confirmed/outline_generating）** → 升级到 `outline_generated`
4. **outline_confirmed=True 但状态不可写** → 升级到 `outline_confirmed`
5. **creation_allowed 与状态不一致** → 按状态修正

---

## 五、常见问题

### Q1: 我直接改 `self.current_project_id` 会生效吗？
**A**: 目前会生效（写入 `__dict__`），但**不会**同步回 PSM。推荐改用：
```python
psm.set_project_info(project_id=new_id, source="my_module")
```
未来版本会做双向同步拦截。

### Q2: 旧代码检查 `task_plan['status'] == 'planned'` 还能用吗？
**A**: 可以用。PSM 状态变更会自动同步到 task_planner，而且 `planning` 状态会以 legacy 格式 `'planned'` 写入。

### Q3: PSM 和 UnifiedStateSync 是什么关系？
**A**: PSM 是真相源（存储状态），USS 是总线（广播变更事件）。PSM 状态变更时会自动同步到 USS 总线。

### Q4: 两个项目目录同名会冲突吗？
**A**: 不会。持久化文件名用项目目录的 basename，如果重名会覆盖。如果你有多个同名项目目录（不同路径），建议用 task_id 作为 project_id。

### Q5: 状态转换失败了怎么办？
**A**: 检查日志，会输出 "非法状态转换被拒绝" 的警告。如果确实需要转换，确认是合法路径；如果是特殊恢复场景，可以用 `force=True` 参数（谨慎使用）。

---

## 六、文件位置

| 文件 | 说明 |
|------|------|
| `core/project_state_manager.py` | PSM 核心实现 |
| `core/ai_controller.py` | AIController 接入点（搜索 `V20.0-ARCH`） |
| `task_tracking/project_states/` | PSM 持久化文件目录 |
| `core/项目状态碎片化代码分析报告.md` | 重构前的问题分析 |

---

## 七、版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| V2.0 | 2026-09-09 | 完整架构重写：legacy 映射、分级自愈、task_planner 双向同步、扩展字段机制、诊断报告 |
| V1.0 | 2026-09-09 | 初始版本：基础状态管理、状态机、持久化、订阅者 |
