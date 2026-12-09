# 筱溪（Xiaoxi）早期版本 · 历史存证仓库

> **⚠️ 本仓库的性质（请先读）**
> 这是「筱溪智能助手」**早期版本（2026 年 4–6 月）**的历史存档，唯一目的是**作者权属与开发时间线的存证**。
> 它**不是**当前正在维护的版本，代码质量也**不代表**现在的水平——里面有大量 bug、补丁压补丁的债务和不成熟的设计。
> 原样公开，不做美化，作为个人开发历程的客观记录。

---

## 一、为什么有这个仓库 / 作者声明

- 本仓库由 GitHub 账号 **`yubuki760-prog`** 发布。
- 原作者早期曾使用 GitHub 账号 **`ibuki-laffey`** 发布过同一项目（公开仓库 [ibuki-laffey/xiaoxi](https://github.com/ibuki-laffey/xiaoxi)，内含 `th7.1` 早期源码存档）。
- **`ibuki-laffey` 与 `yubuki760-prog` 为同一作者**。因旧账号 `ibuki-laffey` 开启两步验证（2FA）后丢失了全部恢复因子（恢复码 / 已验证设备 / SSH 密钥均不可用），无法登录旧账号，故在新账号 `yubuki760-prog` 下**复刻并补充**一份更完整的历史存档，以延续存证链。
- 本仓库中 `th7.1/` 目录的源码与旧仓库 `ibuki-laffey/xiaoxi` 中的 `th7.1/` 内容一致；本仓库额外公开了从 `th` 到 `th7.1` 的全部 28 个历史版本快照（见 `versions/` 与 [`VERSION_HISTORY.md`](./VERSION_HISTORY.md)），并将**最初版本 `th`** 额外解压为根目录下的 `th/` 目录（与 `versions/th.zip` 内容完全一致，便于直接在线浏览最初版本的源码原貌）。

> 本仓库的提交时间戳与文件内容，共同构成「筱溪早期版本由本人独立开发、开发时间不晚于 2026 年 6 月」的存证。

此外，`snapshots/` 目录记录**当前正在演进的版本**（区别于上面已封档的早期版本）：从 2026-12-02 起，以日期命名存放「半编译快照」，其余非核心部分保留源码，个人/运行时数据一律排除。每条快照自带 `README.md` 说明其构成。

- **最新快照：[`snapshots/2026-12-09/`](./snapshots/2026-12-09/README.md)** — 668 个 core Python 模块整体编译为**单个 `core.cp311-win_amd64.pyd`**，附详细[更新列表](./snapshots/2026-12-09/UPDATES_2026-12-09.md)与验证记录。
- `snapshots/2026-12-02/` — 上一版：core 按模块编译为多个 `.pyd`。

---

## 二、旧版本（th7.1）功能基本介绍

以下介绍基于本仓库 `th7.1/` 目录的源码（内部代号 th7.1，自称 v3.0「工业级文学创作版」），**客观描述其当时具备的功能，不代表这些功能都稳定可用**：

| 模块 | 功能说明 |
| --- | --- |
| `core/intent_analyzer.py`、`intent_classifier_fewshot.py` | 意图分析：把用户输入分类为「创建项目 / 写大纲 / 写章节 / 闲聊」等，走不同处理链路 |
| `core/outline_manager.py`、`outline_*_generator.py` | 大纲生成与管理：骨架生成 → 细化填充 → 确认落盘，支持多轮生成 |
| `core/chapter_generator.py` | 章节生成：按大纲逐章生成正文，带上下文拼接 |
| `core/world_state_manager.py`、`character_state` 相关 | 世界状态 / 角色状态管理：维护小说的设定、人物、时间线状态 |
| `core/timeline_manager.py`、`reconciliation_engine.py` | 时间线与因果线：追踪事件先后，尝试做前后一致性校验 |
| `core/reasoning_engine.py`、`thought_engine.py` | 推理 / 思考链路：让模型先「想」再输出 |
| `core/gui.py` | 桌面 GUI（基于 tkinter），主交互界面 |
| `core/quality_inspector.py`、`quality_scoring_rules.py` | 质量检查：对生成内容打分 / 自检 |
| `core/self_learning_engine.py`、`knowledge_manager.py` | 自学习 / 知识管理：联网抓取知识、沉淀偏好 |
| `core/llm_utils.py`、`llm_gemma_client.py` | LLM 调用层：当时走 Ollama 本地链路（`call_ollama_safe`） |
| `core/task_planner.py`、`task_executor.py` | 任务计划器 / 执行器：把生成需求拆成任务序列执行 |
| `core/state_manager.py`、`permanent_memory.py` | 状态与持久化记忆 |
| `main.py` | 程序入口 |
| `tests/` | 若干测试脚本（含 mock 全流程、端到端连通性测试） |
| `misc_scripts/` | 当年的调试 / 诊断脚本（历史遗迹，保留原样） |

一句话概括早期版本的能力：**能跑通「创建小说项目 → 生成大纲 → 逐章生成正文」的基本链路**，并尝试加入世界状态、时间线因果、质量自检、自学习等机制；底层对接本地 Ollama 模型。

---

## 三、客观存在的问题（不回避）

早期版本是**纯手工、快速堆叠**出来的（2026 年 4–6 月，约 6 周从 th 迭代到 th7.1），存在大量问题，此处如实记录：

1. **补丁压补丁**：为了赶功能，很多问题是用临时 patch 修的（代码里可见大量 `*_patch.py`、`*_helpers.py`），架构 debt 重。
2. **命名随意、不一致**：存在「工业级」「超级无敌」「绝杀」等自嗨式命名；同类模块命名风格不统一。
3. **巨型文件**：单个模块动辄两三百 KB（如 `ai_controller.py` 258KB），职责过载。
4. **bug 频繁**：版本文件名本身就记录了反复修 bug 的过程（th4.1「修改了一些错误」、th4.2「再次修复」、th6.2「大bug修改」、th6.3「又修了大量的bug」、th7.1「更新了bug」……）。
5. **幻觉问题**：早期生成内容存在事实/设定幻觉，直到 th5.1 才标注「杜绝了幻觉」（实际程度有限）。
6. **错误吞没**：部分链路用 `except: pass` 静默吞错，导致问题被掩盖、难以排查（如写章不落盘却无报错）。
7. **状态持久化脆弱**：初始状态 JSON 失败时世界状态/角色状态不落盘，可能导致项目永久无法继续写章。
8. **性能与资源**：早期 CPU 占用高（th6.7 才标注「优化了cpu利用率」），th7 才改为 GPU 加速 + 温控。
9. **测试不充分**：测试主要是 mock 链路和连通性，覆盖有限。

上传前对 `th7.1/` 做过**轻量功能性修复**（仅修了「完全跑不通」的点，刻意保留大部分历史面貌），详见 [`th7.1/README.md`](./th7.1/README.md)。

---

## 四、仓库内容

```
xiaoxi/
├── README.md            ← 本文件
├── VERSION_HISTORY.md   ← 从 th 到 th7.1 的完整版本演进与更新总结
├── LICENSE              ← 专有软件许可协议（历史原文，署名 ibuki-laffey，与新账号为同一作者）
├── sha256sums.txt       ← versions/ 下各版本包的 SHA256 校验
├── th/                  ← 最初版本（th，2026-04-27）解压源码，保留打包原貌（与 versions/th.zip 一致）
├── th7.1/               ← th7.1 早期源码存档（约 86 个核心模块 + 测试 + 入口）
├── versions/            ← 28 个历史版本压缩包快照（th → th7.1），文件名即开发日志
└── snapshots/           ← 当前版本的半编译快照线（核心编译为 .pyd、源码不公开），以日期命名，从 2026-12-02 起计数
```

版本演进的完整清单与每个版本的更新说明，见 [`VERSION_HISTORY.md`](./VERSION_HISTORY.md)。

---

## 五、许可

本仓库所有内容**保留全部权利**，采用专有许可，详见 [`LICENSE`](./LICENSE)。
未经作者书面许可，禁止用于商业用途、二次分发、反编译、逆向工程或以其它方式提取源码。
本仓库的公开仅为**作者权属与完成时间的存证**，不构成任何权利的放弃或授权。

Copyright © 2026 筱溪（原 GitHub 账号 ibuki-laffey，现账号 yubuki760-prog，同一作者）. All Rights Reserved.
