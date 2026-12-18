#!/usr/bin/env python3
"""总控开关 —— 真实写入核心配置的设置窗口（迁移自 core/gui.py `_open_settings_popup`）。

与旧版 GUI 总控的本质区别：
- 旧版只 `setattr(config, ...)` 改内存，重启即失效（假开关）；
- 本窗口双通道真写：`core/config.py` 字面量行 + `.env` 键值，重启后依然生效。

默认值契约（用户需求，长期规范）：
1. `core/config_defaults.json` 是唯一默认快照，只随代码修改同步更新；
2. 本窗口（启动器总控）的任何修改 **绝不** 写入默认快照；
3. 「恢复默认」按钮以默认快照为准，全量回写 config.py 并回滚 .env；
4. 总控改动过的 .env 原值记录在 `launcher/master_control_state.json`。

零 core 依赖（纯标准库 + tkinter），满足 PyInstaller 体积红线。
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import re
import shutil
import stat
import tempfile
import time
import tkinter as tk
import tokenize
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk

from . import store

FONT = ("Microsoft YaHei UI", 9)
FONT_B = ("Microsoft YaHei UI", 9, "bold")
MONO = ("Consolas", 8)

BG = "#f5f6f8"
FG = "#2b2f36"
MUTED = "#7a8090"
OK = "#1a7f37"
ERR = "#c62828"

DEFAULTS_NAME = "config_defaults.json"
STATE_NAME = "master_control_state.json"
BACKUP_SUBDIR = Path("backup_files") / "config_writer"

# 与原 GUI 一致：路径/锁/版本等键不进总控界面。
BLACKLIST = {
    'BASE_DIR', 'DEFAULT_SAVE_DIR', 'KNOWLEDGE_BASE_DIR', 'NOVEL_PROJECTS_DIR',
    '_config_lock', '_db_connections', '__path__', 'VERSION', 'OLLAMA_URL',
    'MODEL_NAME', 'LOGS_DIR', 'MACROS_DIR', 'PLUGINS_DIR', 'DATA_DIR',
    'STATE_DIR', 'CHARACTER_FILE', 'WORLD_FILE', 'CONFLICT_FILE', 'PROMPT_TEMPLATES_DIR',
}

# 四分类规则（与原 GUI 一致，前缀命中即归类，否则兜底"其他"）。
CATEGORY_RULES = [
    ("🚀 核心功能开关 (Enable/Auto/Use/Strict)",
     ('ENABLE_', 'AUTO_', 'USE_', 'STRICT_', 'SAFE_', 'REQUIRE_', 'SILENT_')),
    ("📏 阈值、限制与超时 (Max/Min/Timeout/Limit/Interval)",
     ('MAX_', 'MIN_', 'LIMIT_', 'INTERVAL_', 'TIMEOUT_', 'THRESHOLD_', 'BACKUP_', 'CHECKPOINT_')),
    ("📝 大纲与生成专属 (Outline/Chapter/Context/Quality)",
     ('OUTLINE_', 'CHAPTER_', 'CONTEXT_', 'QUALITY_', 'GROWTH_', 'WORLD_', 'FORESHADOWING_')),
    ("⚙️ 其他核心参数", ()),
]
CAT_OTHER = CATEGORY_RULES[-1][0]

# ================= 中英文映射字典（迁移自 core/gui.py） =================
# 未来新增开关时，在这里加一行翻译即可；不加则界面自动显示英文原名。
ZH_MAP = {
    # 核心开关
    "ENABLE_OUTLINE_GENERATION": "启用大纲生成 (关闭则使用占位大纲)",
    "ENABLE_HIERARCHICAL_OUTLINE": "启用动态分卷大纲 (长篇必备)",
    "ENABLE_DEEP_LORE_GENERATION": "启用 DeepLore 深度设定生成 (关闭可加速)",
    "AUTO_OUTLINE_AFTER_CREATION": "项目创建后自动生成大纲",
    "QUALITY_CHECK_ENABLED": "启用章节质量检查 (低分自动重写)",
    "ENABLE_RAG": "启用 RAG 向量记忆检索",
    "ENABLE_SELF_LEARNING_LLM": "启用 LLM 自我学习与反思",
    "ENABLE_PROMPT_DUMP": "启用 Prompt 落盘记录",
    "ENABLE_CHAPTER_SPLIT": "启用章节超时分割",
    "ENABLE_MEMORY_CLEANUP": "启用内存自动清理",
    "DISK_CACHE_ENABLED": "启用磁盘缓存",
    "CACHE_COMPRESSION_ENABLED": "启用缓存压缩",
    "AUTO_LEARNING_ENABLED": "启用自动学习",
    "AUTO_EXECUTE_ENABLED": "启用自动执行",
    "LEARNING_CHECK_ENABLED": "启用学习检查",
    "USE_WEB_SEARCH_FOR_LEARNING": "学习时启用网络搜索",
    "SAFE_MODE": "安全模式",
    "CONSISTENCY_CHECK_ENABLED": "启用一致性检查",
    "STYLE_DRIFT_CHECK_ENABLED": "启用风格漂移检查",
    "AUTO_BACKUP_ENABLED": "启用自动备份",
    "ENABLE_CHECKPOINT": "启用断点续传",
    "ATOMIC_OPERATION_ENABLED": "启用原子操作",
    "MULTI_WORLD_ENABLED": "启用多世界支持",
    "VECTOR_DB_ENABLED": "启用向量数据库",
    "AUTO_CLEANUP_ENABLED": "启用自动清理",
    "CHARACTER_GROWTH_ENABLED": "启用角色成长追踪",
    "FORESHADOWING_AUTO_TRACK": "启用伏笔自动追踪",
    "TRUTH_REVEAL_RHYTHM_ENABLED": "启用真相揭露节奏控制",
    "UNEXPECTED_DEMAND_ENABLED": "启用意外需求处理",
    "FILE_ORGANIZATION_ENABLED": "启用文件组织",
    "PROJECT_ISOLATION_ENABLED": "启用项目隔离",
    "CHAPTER_CARD_ENABLED": "启用章节卡片",
    "CONTEXT_VECTOR_SEARCH_ENABLED": "启用上下文向量搜索",
    "PROFESSIONAL_LOG_ENABLED": "启用专业日志",
    "INTERRUPTION_ENABLED": "启用中断与恢复",
    "SAFE_SHUTDOWN_ENABLED": "启用安全关闭",
    "AUTO_ADAPT_USER_EDITS": "自动适应用户编辑",
    "EDIT_CONFLICT_DETECTION": "启用编辑冲突检测",
    "SILENT_HEALTH_CHECK": "静默健康检查",
    "AUTO_RECONSTRUCT_OUTLINE_ENABLED": "启用大纲自动重构",
    "HEALTH_CHECK_STRICT_MODE": "健康检查严格模式",
    "STRICT_JSON": "强制严格 JSON 输出",
    "USE_SYNTHETIC_FALLBACK_OUTLINE": "使用合成回退大纲",
    "LOG_DEDUPLICATION": "启用日志去重",
    # 阈值与数值
    "VOLUME_SPLIT_THRESHOLD": "分卷章节阈值 (超过此数自动分卷)",
    "CHAPTERS_PER_VOLUME": "每卷默认章节数",
    "MAX_BACKUP_VERSIONS": "最大备份版本数",
    "JSON_EXTRACT_MAX_RETRIES": "JSON 提取最大重试次数",
    "JSON_EXTRACT_BACKOFF": "JSON 提取退避时间 (秒)",
    "MAX_OUTPUT_TOKENS": "最大输出 Token 数",
    "MAX_CONTEXT_TOKENS": "最大上下文 Token 数",
    "TEMPERATURE": "默认生成温度 (0.0-1.0)",
    "REQUEST_TIMEOUT": "全局请求超时 (秒)",
    "SAFE_TIMEOUT": "安全超时时间 (秒)",
    "CHAPTER_TIMEOUT": "章节生成超时 (秒)",
    "INTENT_CONFIDENCE_THRESHOLD": "意图识别置信度阈值",
    "MAX_JSON_TOKENS": "JSON 交互 Token 上限",
    "OUTLINE_MAX_WORKERS": "大纲生成最大并发线程",
    "OUTLINE_MAX_RETRIES_PER_SUBTASK": "大纲子任务最大重试",
    "MEMORY_LIMIT_MB": "内存限制 (MB)",
    "MAX_CACHE_SIZE_MB": "最大缓存大小 (MB)",
    "MAX_LEARNING_ITERATIONS": "最大学习迭代次数",
    "MIN_WORD_COUNT_PER_CHAPTER": "每章最小字数",
    "MAX_WORD_COUNT_PER_CHAPTER": "每章最大字数",
    "DEFAULT_WORD_COUNT_PER_CHAPTER": "每章默认字数",
    "MAX_RETRY_COUNT": "质量检查最大重试次数",
    "RECONCILIATION_INTERVAL": "状态对账间隔 (章)",
    "BACKUP_INTERVAL_CHAPTERS": "自动备份间隔 (章)",
    "CHECKPOINT_INTERVAL_SECONDS": "检查点保存间隔 (秒)",
    "GROWTH_CHECK_INTERVAL_CHAPTERS": "角色成长检查间隔 (章)",
    "WORLD_TRUTH_LEVELS": "世界观真相层级数",
    "CONTEXT_SLIDING_WINDOW_SIZE": "上下文滑动窗口大小 (章)",
    "MAX_CHAPTER_GENERATION_RETRIES": "章节生成最大重试次数",
    "HEALTH_CHECK_INTERVAL_CHAPTERS": "健康检查间隔 (章)",
    "QUALITY_CHECK_TEMPERATURE": "质量检查专用温度",
    # 温控与阈值偏移（.env 注入键，迁移时补充汉化）
    "ENABLE_THERMAL_PROTECTION": "启用温控保护 (超温自动降频)",
    "THERMAL_CAUTION_TEMP": "温控警示温度 (℃)",
    "THERMAL_THROTTLE_TEMP": "温控降频温度 (℃)",
    "THERMAL_CRITICAL_TEMP": "温控临界温度 (℃)",
    "THERMAL_RECOVERY_TEMP": "温控恢复温度 (℃)",
    "TRAE_THRESHOLD_OFFSET_LOW": "TRAE 阈值偏低偏移",
    "TRAE_THRESHOLD_OFFSET_MED": "TRAE 阈值中等偏移",
    "TRAE_THRESHOLD_OFFSET_HIGH": "TRAE 阈值偏高偏移",
    # 迁移补齐：GUI 总控迁入启动器时，对全部剩余 bool 开关补充汉化
    # （2026-10-04，覆盖 config.py 中所有可见开关，实现"开关全汉化"）
    "THERMAL_THROTTLE_MODE": "温控降频模式 (超温时限制性能)",
    "USE_SUMMARY_LAYER": "启用摘要层 (压缩过长对话历史)",
    "USE_TOPIC_BACKUP": "话题切换时自动备份",
    "ENABLE_PLATFORM_DOWNLOAD": "启用平台资源下载",
    "ENABLE_PLATFORM_SEARCH": "启用平台内容搜索",
    "LEARNING_VERIFICATION_ENABLED": "启用学习成果验证",
    "AUTO_CREATE_DIRECTORIES": "自动创建所需目录",
    "REQUIRE_CONFIRM": "危险操作前需人工确认",
    "WORLD_ISOLATION_ENABLED": "启用世界观数据隔离",
    "CLEANUP_REQUIRES_APPROVAL": "清理操作前需人工批准",
    "GROWTH_TRANSITION_CHECK_ENABLED": "启用角色成长阶段过渡检查",
    "MODIFICATION_CONFIRMATION_REQUIRED": "修改核心内容前必须确认",
    "MACHINE_FORMAT_PRIORITY": "机器可读格式优先",
    "HUMAN_FORMAT_EXPORT": "同时导出人类可读格式",
    "PROJECT_LOG_ISOLATION": "启用项目日志隔离",
    "INTERNAL_LOG_ENABLED": "启用内部日志",
    "PROJECT_BLUEPRINT_VALIDATION_ENABLED": "启用项目蓝图校验",
    "HEALTH_CHECK_AUTO_REGENERATE": "健康检查异常时自动重建",
    "USE_ONLY_AI_INTENT": "仅使用 AI 意图识别",
    "AUTO_PLUGIN_APPROVAL_REQUIRED": "插件自动批准需人工确认",
    "AUTO_PLUGIN_DRAFT_ENABLED": "启用插件草稿模式",
    "DOMESTIC_WEB_SEARCH_ENABLED": "启用国内网络搜索",
    "DOWNSTREAM_COMPAT_PATCH_ENABLED": "启用下游兼容补丁",
    "LLM_ACTION_DETECTION_ENABLED": "LLM 动作检测",
    "LLM_EMOTION_DETECTION_ENABLED": "LLM 情绪检测",
    "LLM_GENERAL_LEARNING_STEP_ENABLED": "LLM 通用学习步骤",
    "MEDIA_DRAFT_GENERATION_ENABLED": "媒体内容草稿生成",
    "OUTLINE_REVISION_ENABLED": "启用大纲修订",
    "PLUGIN_SECURITY_SCAN_ENABLED": "启用插件安全扫描",
    "REVISION_SNAPSHOT_ENABLED": "修订时保存快照",
    "SELF_EVOLUTION_ENABLED": "启用自我进化",
    "SETTING_REVISION_ENABLED": "启用设定修订",
    "VECTOR_MEMORY_LLM_RERANK_ENABLED": "向量记忆 LLM 重排序",
    "PROJECT_PREFIX_ENABLED": "启用项目名前缀",
}

# ================= 功能介绍字典（2026-10-05 新增） =================
# 每个开关"改了会影响什么"的简短说明，悬停行时以气泡展示。
# 新增开关时：先在 ZH_MAP 加翻译，再在本字典加一行介绍；缺介绍时按分类兜底。
ZH_DESC = {
    # ---- 核心功能开关 ----
    "ENABLE_OUTLINE_GENERATION": "关闭则写手拿不到分卷大纲、只能用占位大纲，正文结构质量明显下降",
    "ENABLE_HIERARCHICAL_OUTLINE": "按 卷→章 分层生成大纲；关闭则一次性生成全书大纲，超长篇容易被截断",
    "ENABLE_DEEP_LORE_GENERATION": "额外调用 LLM 生成世界观深层设定，设定更丰满但更慢；赶进度可关",
    "AUTO_OUTLINE_AFTER_CREATION": "新项目创建完成后自动跑一遍大纲生成，省去手动触发这一步",
    "QUALITY_CHECK_ENABLED": "每章写完自动评分，低于阈值自动重写；关闭可省 LLM 调用，但质量没有兜底",
    "ENABLE_RAG": "记忆检索走向量语义搜索，长篇前后呼应更准；关闭则退化为关键词匹配",
    "ENABLE_SELF_LEARNING_LLM": "每轮生成后让 LLM 自我反思改进提示词，越写越准，但每轮多耗时",
    "ENABLE_PROMPT_DUMP": "把每次发给 LLM 的完整 Prompt 落盘到 logs 便于调试，会持续占磁盘",
    "ENABLE_CHAPTER_SPLIT": "单章生成超时后自动切分续写防止卡死；关闭则超时直接判失败",
    "ENABLE_MEMORY_CLEANUP": "定期清理运行时缓存，防止内存持续上涨；内存吃紧时务必开启",
    "DISK_CACHE_ENABLED": "LLM 响应落盘缓存，重复请求直接命中，省时间也省 token",
    "CACHE_COMPRESSION_ENABLED": "磁盘缓存压缩存放省空间，读取时多一点解压开销",
    "AUTO_LEARNING_ENABLED": "空闲时段自动执行学习流程，把新知识沉淀进记忆库",
    "AUTO_EXECUTE_ENABLED": "计划与插件任务自动执行，无需人工逐条确认；怕误操作可关",
    "LEARNING_CHECK_ENABLED": "学习结果入库前先校验一遍，防止错误知识污染记忆库",
    "USE_WEB_SEARCH_FOR_LEARNING": "学习时联网补全资料，结果更准但变慢且依赖网络",
    "SAFE_MODE": "高危操作全部拦截、只跑白名单动作；首次跑新项目建议开启",
    "CONSISTENCY_CHECK_ENABLED": "定期检查人物、设定、时间线是否自相矛盾并报告",
    "STYLE_DRIFT_CHECK_ENABLED": "检测文风是否偏离首章基准并提示，保持全书笔调统一",
    "AUTO_BACKUP_ENABLED": "按间隔自动备份项目文件，改坏了可以回滚",
    "ENABLE_CHECKPOINT": "长任务断点续传，中断后从检查点继续而不是从头重来",
    "ATOMIC_OPERATION_ENABLED": "文件写入走临时文件+原子替换，防写到一半崩溃产生坏文件",
    "MULTI_WORLD_ENABLED": "允许一个项目挂多套世界观并行运行",
    "VECTOR_DB_ENABLED": "记忆写入向量数据库；关闭则语义检索失效，只剩平面存储",
    "AUTO_CLEANUP_ENABLED": "自动清理过期临时文件与日志，释放磁盘",
    "CHARACTER_GROWTH_ENABLED": "追踪角色能力与性格随剧情成长，并自动写回设定",
    "FORESHADOWING_AUTO_TRACK": "自动登记伏笔，并在合适章节提示回收",
    "TRUTH_REVEAL_RHYTHM_ENABLED": "控制真相揭露的节奏，避免一次性把底牌泄光",
    "UNEXPECTED_DEMAND_ENABLED": "处理生成过程中冒出的临时需求（插入新设定等）",
    "FILE_ORGANIZATION_ENABLED": "章节与资料文件按规范自动归档",
    "PROJECT_ISOLATION_ENABLED": "多项目数据目录互相隔离，防止串档",
    "CHAPTER_CARD_ENABLED": "自动生成章节卡片（梗概/状态），便于总览全书进度",
    "CONTEXT_VECTOR_SEARCH_ENABLED": "上下文检索走向量搜索，长对话取段更准",
    "PROFESSIONAL_LOG_ENABLED": "输出结构化专业日志，方便排查问题",
    "INTERRUPTION_ENABLED": "任务可中断并记录现场，支持事后恢复",
    "SAFE_SHUTDOWN_ENABLED": "退出前保存状态并释放资源，防止数据丢失",
    "AUTO_ADAPT_USER_EDITS": "检测到你手改过生成内容后，后续生成自动贴合你的改法",
    "EDIT_CONFLICT_DETECTION": "多方同时修改同一文件时提示冲突",
    "SILENT_HEALTH_CHECK": "后台静默体检，不弹窗打扰",
    "AUTO_RECONSTRUCT_OUTLINE_ENABLED": "大纲与正文严重脱节时自动重建大纲",
    "HEALTH_CHECK_STRICT_MODE": "体检按最严标准判定：误报可能变多，但漏报更少",
    "STRICT_JSON": "强制 LLM 输出严格 JSON，解析失败率下降，可能增加重试次数",
    "USE_SYNTHETIC_FALLBACK_OUTLINE": "真实大纲生成失败时用程序合成的占位大纲顶上，保证流程不断",
    "LOG_DEDUPLICATION": "相同日志去重，日志体积更小",
    # ---- 阈值与数值 ----
    "VOLUME_SPLIT_THRESHOLD": "全书章节数超过此值自动分卷",
    "CHAPTERS_PER_VOLUME": "新开一卷默认切多少章",
    "MAX_BACKUP_VERSIONS": "最多保留几份备份，超出后删最旧的",
    "JSON_EXTRACT_MAX_RETRIES": "LLM 返回非法 JSON 时最多重抽几次",
    "JSON_EXTRACT_BACKOFF": "每次重抽之间的等待秒数，给服务端喘息时间",
    "MAX_OUTPUT_TOKENS": "单次生成的输出 token 上限，太小会被截断",
    "MAX_CONTEXT_TOKENS": "发给 LLM 的上下文 token 上限，直接控制成本与可用记忆长度",
    "TEMPERATURE": "生成随机度：0 最保守，1 最放飞，创意与稳定性的平衡杆",
    "REQUEST_TIMEOUT": "单次 LLM 请求最长等待秒数，超时判失败",
    "SAFE_TIMEOUT": "安全校验类子任务的超时上限",
    "CHAPTER_TIMEOUT": "单章生成超时秒数，配合章节分割功能使用",
    "INTENT_CONFIDENCE_THRESHOLD": "意图识别置信度低于此值就转人工或降级处理",
    "MAX_JSON_TOKENS": "JSON 结构交互的 token 上限",
    "OUTLINE_MAX_WORKERS": "大纲生成并行线程数：越大越快也越吃功耗，温控模式下建议调小",
    "OUTLINE_MAX_RETRIES_PER_SUBTASK": "单个大纲子任务失败后的最大重试次数",
    "MEMORY_LIMIT_MB": "进程内存软上限（MB），超过会触发清理",
    "MAX_CACHE_SIZE_MB": "磁盘缓存总量上限（MB），超出按最久未用淘汰",
    "MAX_LEARNING_ITERATIONS": "单次自我学习最多迭代几轮",
    "MIN_WORD_COUNT_PER_CHAPTER": "每章字数参考带下限：低于只作梯度参考与趋势记录，不判不合格、不触发重写（字数永不一票否决）",
    "MAX_WORD_COUNT_PER_CHAPTER": "每章字数参考带上限：偏高仅提示拆章建议，剧情完整优先、不强制",
    "DEFAULT_WORD_COUNT_PER_CHAPTER": "每章目标字数（期望值，参考带±10%，字数只作参考、非硬性配额）",
    "MAX_RETRY_COUNT": "质量检查不达标时最多重写几次",
    "RECONCILIATION_INTERVAL": "每隔多少章做一次进度对账",
    "BACKUP_INTERVAL_CHAPTERS": "每写多少章自动备份一次",
    "CHECKPOINT_INTERVAL_SECONDS": "每隔多少秒保存一次检查点",
    "GROWTH_CHECK_INTERVAL_CHAPTERS": "每隔多少章检查一次角色成长",
    "WORLD_TRUTH_LEVELS": "世界观真相分几层逐步揭露",
    "CONTEXT_SLIDING_WINDOW_SIZE": "上下文滑动窗口保留最近几章",
    "MAX_CHAPTER_GENERATION_RETRIES": "单章失败后最多整体重生成几次",
    "HEALTH_CHECK_INTERVAL_CHAPTERS": "每隔多少章做一次健康检查",
    "QUALITY_CHECK_TEMPERATURE": "质量评分专用温度，调低让评判更稳定",
    # ---- 温控 ----
    "ENABLE_THERMAL_PROTECTION": "温度超过临界值自动降频保护硬件",
    "THERMAL_CAUTION_TEMP": "达到此温度开始提示降温",
    "THERMAL_THROTTLE_TEMP": "达到此温度开始降频",
    "THERMAL_CRITICAL_TEMP": "达到此温度强制暂停任务",
    "THERMAL_RECOVERY_TEMP": "温度降回此值以下恢复满速",
    "TRAE_THRESHOLD_OFFSET_LOW": "TRAE 判定在偏低区间的阈值偏移，微调灵敏度",
    "TRAE_THRESHOLD_OFFSET_MED": "TRAE 判定在中等区间的阈值偏移，微调灵敏度",
    "TRAE_THRESHOLD_OFFSET_HIGH": "TRAE 判定在偏高区间的阈值偏移，微调灵敏度",
    "THERMAL_THROTTLE_MODE": "温控总开关：开=笔记本限功耗保硬件，关=台式性能全开（联动并发数与推理线程）",
    # ---- 其余开关 ----
    "USE_SUMMARY_LAYER": "超长对话先摘要再进上下文，省 token 但细节可能丢失",
    "USE_TOPIC_BACKUP": "话题切换时自动备份一次，防改坏",
    "ENABLE_PLATFORM_DOWNLOAD": "允许下载平台资源（模板/字体等），需要联网",
    "ENABLE_PLATFORM_SEARCH": "允许平台内容搜索功能",
    "LEARNING_VERIFICATION_ENABLED": "学习成果入库前再验证一次来源可靠性",
    "AUTO_CREATE_DIRECTORIES": "缺少的目录自动创建，免手工建",
    "REQUIRE_CONFIRM": "危险操作（删除/覆盖）先弹窗要你确认",
    "WORLD_ISOLATION_ENABLED": "各世界观的数据分开存放互不干扰",
    "CLEANUP_REQUIRES_APPROVAL": "清理前先列出清单等你批准",
    "GROWTH_TRANSITION_CHECK_ENABLED": "角色升级或转阶段时做过渡合理性检查",
    "MODIFICATION_CONFIRMATION_REQUIRED": "修改核心设定前必须确认，防误改",
    "MACHINE_FORMAT_PRIORITY": "存储优先机器可读格式（JSON），解析更稳",
    "HUMAN_FORMAT_EXPORT": "同时导出 Markdown 等人读版本，便于浏览",
    "PROJECT_LOG_ISOLATION": "各项目日志分开放，互不混杂",
    "INTERNAL_LOG_ENABLED": "记录内部步骤日志，排障时用",
    "PROJECT_BLUEPRINT_VALIDATION_ENABLED": "项目蓝图（结构骨架）落盘前校验完整性",
    "HEALTH_CHECK_AUTO_REGENERATE": "体检发现损坏文件自动重建",
    "USE_ONLY_AI_INTENT": "意图识别只走 LLM、不再用规则兜底：更准但更慢",
    "AUTO_PLUGIN_APPROVAL_REQUIRED": "自动安装的插件仍需人工批准一次",
    "AUTO_PLUGIN_DRAFT_ENABLED": "插件先以草稿态运行，确认无害后再正式启用",
    "DOMESTIC_WEB_SEARCH_ENABLED": "搜索走国内可达引擎，适配网络环境",
    "DOWNSTREAM_COMPAT_PATCH_ENABLED": "输出打兼容补丁，适配旧版本下游",
    "LLM_ACTION_DETECTION_ENABLED": "用 LLM 识别剧情中的角色动作",
    "LLM_EMOTION_DETECTION_ENABLED": "用 LLM 识别角色情绪变化",
    "LLM_GENERAL_LEARNING_STEP_ENABLED": "通用学习步骤改由 LLM 提炼",
    "MEDIA_DRAFT_GENERATION_ENABLED": "生成图片/视频等媒体素材草稿",
    "OUTLINE_REVISION_ENABLED": "允许对已生成的大纲做修订",
    "PLUGIN_SECURITY_SCAN_ENABLED": "插件加载前做安全扫描",
    "REVISION_SNAPSHOT_ENABLED": "每次修订前保存快照，改错可回滚",
    "SELF_EVOLUTION_ENABLED": "系统按反馈自我调整代码/策略：效果好但风险高，建议保持关闭",
    "SETTING_REVISION_ENABLED": "允许修订世界观设定条目",
    "VECTOR_MEMORY_LLM_RERANK_ENABLED": "向量检索结果再让 LLM 重排一遍，更准但多一次调用",
    "PROJECT_PREFIX_ENABLED": "输出文件名带项目名前缀，防多项目重名覆盖",
}

# 分类兜底介绍（未收录 ZH_DESC 的键按分类给出通用说明）
CATEGORY_DESC = {
    "🚀 核心功能开关 (Enable/Auto/Use/Strict)": "功能总开关：开启启用对应功能，关闭停用",
    "📏 阈值、限制与超时 (Max/Min/Timeout/Limit/Interval)": "数值参数：调大更宽松/更耗资源，调小更严格/更省",
    "📝 大纲与生成专属 (Outline/Chapter/Context/Quality)": "大纲与章节生成相关参数",
    "⚙️ 其他核心参数": "核心配置参数，改动会写入 core/config.py",
}


# ================================ 工具 ================================
def split_comment(text: str) -> tuple[str, str]:
    """把一行代码拆成 (代码部分, 注释内容)。用 tokenize 精确定位，不怕字符串里的 #。"""
    with contextlib.suppress(tokenize.TokenError, IndentationError, SyntaxError):
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                return text[:tok.start[1]].rstrip(), tok.string.lstrip("#").strip()
    return text, ""


def py_literal(v) -> str:
    """Python 值 → 可回写 config.py 的字面量文本。"""
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    return repr(v)


def infer_py_type(s: str) -> str:
    """按 core.config._coerce_env_value 语义推断 .env 字符串的类型。"""
    t = s.strip().lower()
    if t in ("true", "yes", "on", "false", "no", "off"):
        return "bool"
    if re.fullmatch(r"[+-]?\d+", t):
        return "int"
    if re.fullmatch(r"[+-]?\d*\.\d+", t):
        return "float"
    return "str"


def _to_type(s: str, want: str, true_token: str = "1"):  # nosec B107 —— 非口令：.env 布尔真值字面量，名称含 token 触发启发式误报
    """把 .env 字符串转成目标类型（失败回退原字符串，交给保存时校验报错）。"""
    t = s.strip()
    try:
        if want == "bool":
            # config.py getenv 行是 `== "X"` 严格比较；.env 覆盖字面量键是 truthy 集合
            if true_token != "1" or t in ("1", "0"):  # nosec B105 —— 同上，布尔字面量比较非口令
                return t == true_token
            return t.lower() in ("true", "yes", "on", "1")
        if want == "int":
            return int(t)
        if want == "float":
            return float(t)
    except ValueError:
        return s
    return s


def env_str(v, orig: str | None = None, kind: str = "literal",  # nosec B107 —— 同上，布尔真值字面量非口令
            true_token: str = "1") -> str:
    """Python 值 → .env 字符串（保持原值书写风格）。"""
    if isinstance(v, bool):
        if kind == "env":  # config.py 里 `os.getenv(...) == true_token`
            false_token = {"1": "0", "true": "false", "yes": "no", "on": "off"}.get(true_token, "0")
            return true_token if v else false_token
        if orig in ("1", "0"):  # .env 原本用 1/0 表示开关，沿用
            return "1" if v else "0"
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    return str(v)


# ============================== 配置解析 ==============================
# 可选类型注解（NAME: str = ...）与纯赋值同权认可；注解限简单类型表达式，
# 复杂注解（含 '=' 或括号）不匹配 = 维持旧行为跳过，防误切。
_ASSIGN_RE = re.compile(r"^([A-Z][A-Z0-9_]*)\s*(?::\s*[A-Za-z_][\w.\[\], ]*)?\s*=\s*(.+)$")
_ENV_KEY_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")


def _match_env_kind(rhs: str):
    """识别 config.py 顶部的 getenv 赋值形态，返回 (kind, inner, true_token)。"""
    patterns = [
        ("int", re.compile(r"^int\(\s*(os\.getenv\([^)]*\))\s*\)$"), "1"),
        ("float", re.compile(r"^float\(\s*(os\.getenv\([^)]*\))\s*\)$"), "1"),
        ("bool", re.compile(r"^(os\.getenv\([^)]*\))\s*==\s*[\"']([^\"']+)[\"']\s*$"), None),
        ("str", re.compile(r"^(os\.getenv\([^)]*\))\s*$"), "1"),
    ]
    for kind, rx, token in patterns:
        m = rx.match(rhs)
        if not m:
            continue
        inner = m.group(1)
        true_token = m.group(2) if kind == "bool" else token
        g = re.match(r"^os\.getenv\(\s*[\"']([A-Za-z_]\w*)[\"']\s*,\s*(.+?)\s*\)$", inner)
        if not g:
            return None
        return kind, g.group(1), g.group(2), true_token
    return None


def parse_config(config_path: Path) -> dict:
    """文本解析 config.py，返回 {KEY: entry}（按出现顺序）。

    entry 字段：
      kind     'literal'（字面量赋值）| 'env'（getenv 表达式）| 'injected'（.env 注入）
      py_type  'bool' / 'int' / 'float' / 'str'
      lineno   行号（literal/env 才有）
      value    literal：字面量值；env：getenv 缺省值（转换后）
      comment  行尾注释
      env_key / true_token：env 专属
    """
    entries: dict = {}
    text = config_path.read_text(encoding="utf-8")
    for lineno, raw in enumerate(text.splitlines(), 1):
        m = _ASSIGN_RE.match(raw)
        if not m:
            continue
        key, rhs = m.group(1), m.group(2).strip()
        if key in BLACKLIST:
            continue
        code, comment = split_comment(rhs)
        code = code.strip()
        # ① getenv 表达式（int()/float()/==/裸调用）
        env_hit = _match_env_kind(code)
        if env_hit:
            kind, env_key, def_lit, true_token = env_hit
            try:
                def_val = ast.literal_eval(def_lit)
            except (ValueError, SyntaxError):
                def_val = def_lit.strip("\"'")
            if not isinstance(def_val, str):
                def_val = str(def_val)
            entries[key] = {
                "kind": "env", "py_type": kind, "lineno": lineno,
                "value": _to_type(def_val, kind, true_token),
                "env_key": env_key, "env_default": def_val,
                "true_token": true_token, "comment": comment,
            }
            continue
        # ② 字面量赋值（条件表达式/函数调用 literal_eval 失败 → 跳过，与旧版一致）
        try:
            val = ast.literal_eval(code)
        except (ValueError, SyntaxError):
            continue
        if not isinstance(val, (bool, int, float, str)):
            continue
        entries[key] = {
            "kind": "literal", "py_type": type(val).__name__,
            "lineno": lineno, "value": val, "comment": comment,
        }
    return entries


def classify(key: str) -> str:
    for cat, prefixes in CATEGORY_RULES:
        if prefixes and key.startswith(prefixes):
            return cat
    return CAT_OTHER


# ============================== 写入管理器 ==============================
class ConfigManager:
    """解析 / 双通道写入 / 恢复默认，全部落盘到真实核心文件。"""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.config_path = self.root / "core" / "config.py"
        self.defaults_path = self.root / "core" / DEFAULTS_NAME
        self.state_path = self.root / "launcher" / STATE_NAME
        self.entries: dict = {}
        self.env: dict = {}
        self.reload()

    # ---------------- 读 ----------------
    def reload(self) -> None:
        self.entries = parse_config(self.config_path)
        self.env = store.read_env(self.root)
        # .env 中未被 config.py 定义的键 = 运行时注入键（_load_env_overrides）
        known = set(self.entries) | {e.get("env_key") for e in self.entries.values()}
        for k, v in self.env.items():
            if (k in BLACKLIST or k in known or not k.isidentifier()
                    or not k.isupper() or k.startswith("__")):
                continue
            self.entries[k] = {
                "kind": "injected", "py_type": infer_py_type(v),
                "value": v, "comment": "",
            }

    def display_keys(self) -> list:
        return list(self.entries)

    def current(self, key: str):
        e = self.entries[key]
        if e["kind"] == "injected":
            return _to_type(self.env[key], e["py_type"])
        if e["kind"] == "literal":
            if key in self.env:
                return _to_type(self.env[key], e["py_type"])
            return e["value"]
        # env
        env_key = e["env_key"]
        if env_key in self.env:
            return _to_type(self.env[env_key], e["py_type"], e["true_token"])
        return e["value"]

    # ---------------- 状态文件（总控改动记录） ----------------
    def _load_state(self) -> dict:
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}

    def _save_state(self, state: dict) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def _remember_env_original(self, env_key: str) -> None:
        """首次被总控改动的 .env 键记录原值（None=原本不存在），恢复默认时回滚。"""
        state = self._load_state()
        orig = state.setdefault("env_original", {})
        if env_key not in orig:
            orig[env_key] = self.env.get(env_key)
            self._save_state(state)

    # ---------------- 备份 ----------------
    def _backup(self) -> Path | None:
        try:
            ts = time.strftime("%Y%m%d_%H%M%S")
            bdir = self.root / BACKUP_SUBDIR / ts
            bdir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.config_path, bdir / "config.py")
            env_path = store.env_path(self.root)
            if env_path.exists():
                shutil.copy2(env_path, bdir / ".env")
            return bdir
        except OSError:
            return None

    # ---------------- 写 config.py ----------------
    def _write_config(self, updates: dict) -> None:
        """updates: {KEY: (value, comment_or_None)}；None 表示保留行上现有注释。"""
        fresh = parse_config(self.config_path)  # 写前重解析，防行号漂移
        lines = self.config_path.read_text(encoding="utf-8").splitlines(keepends=True)
        for key, (val, comment) in updates.items():
            e = fresh.get(key)
            if not e or e["kind"] != "literal":
                msg = f"{key}: 在 config.py 中找不到字面量行，跳过写入"
                raise RuntimeError(msg)
            idx = e["lineno"] - 1
            raw = lines[idx]
            ending = "\r\n" if raw.endswith("\r\n") else ("\n" if raw.endswith("\n") else "")
            body = raw[: len(raw) - len(ending)] if ending else raw
            code, line_comment = split_comment(body)
            if not code.startswith(key):
                msg = f"{key}: 第 {e['lineno']} 行结构异常，中止写入"
                raise RuntimeError(msg)
            use_comment = comment if comment is not None else line_comment
            new_line = f"{key} = {py_literal(val)}"
            if use_comment:
                new_line += f"  # {use_comment}"
            lines[idx] = new_line + ending
        bdir = self._backup()
        text = "".join(lines)
        # 堡垒只读锁兼容：GUI 运行时 lock_core_files() 会把 config.py 设为
        # 只读，写前临时解锁、写后按原权限恢复（2026-10-04 总控真写需求）。
        orig_mode = self.config_path.stat().st_mode
        was_readonly = not os.access(str(self.config_path), os.W_OK)
        if was_readonly:
            os.chmod(self.config_path, orig_mode | stat.S_IWRITE)
        # 临时文件必须与目标同目录（同卷），os.replace 才是原子替换；
        # 注意 mkstemp 第一个位置参数是 suffix，目录要用 dir= 关键字传。
        fd, tmp = tempfile.mkstemp(dir=str(self.config_path.parent),
                                   prefix=".config_", suffix=".py.tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            os.replace(tmp, self.config_path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
            if was_readonly:
                os.chmod(self.config_path, orig_mode)
        self.last_backup = bdir

    # ---------------- 保存（双通道真写） ----------------
    def apply(self, changes: dict) -> tuple[bool, str]:
        """changes: {KEY: 新值}。返回 (ok, summary_or_error)。"""
        self.reload()
        # 只保留真正变化的键
        changes = {k: v for k, v in changes.items()
                   if k in self.entries and v != self.current(k)}
        if not changes:
            return True, "没有需要写入的改动"

        literal_updates: dict = {}
        env_updates: dict = {}          # .env 键名 → 字符串值
        n_literal = n_env = 0
        try:
            for key, val in changes.items():
                e = self.entries[key]
                # 类型闸门：写前校验，避免"写入成功但语义非法"的半吊子状态
                want = e["py_type"]
                if want == "bool" and not isinstance(val, bool):
                    return False, f"类型不匹配：{key} 应为开关(True/False)，收到 {val!r}"
                if want == "int" and not (isinstance(val, int)
                                          and not isinstance(val, bool)):
                    return False, f"类型不匹配：{key} 应为整数，收到 {val!r}"
                if want == "float" and not (isinstance(val, (int, float))
                                            and not isinstance(val, bool)):
                    return False, f"类型不匹配：{key} 应为数字，收到 {val!r}"
                if e["kind"] == "literal":
                    literal_updates[key] = (val, None)  # 保留现有注释
                    n_literal += 1
                    if key in self.env:  # 双通道：.env 已有同名覆盖 → 两处同写
                        env_updates[key] = env_str(val, self.env[key], "literal")
                elif e["kind"] == "env":
                    env_updates[e["env_key"]] = env_str(
                        val, self.env.get(e["env_key"]), "env", e["true_token"])
                else:  # injected
                    env_updates[key] = env_str(val, self.env.get(key), "injected")
            n_env = len(env_updates)

            if literal_updates:
                self._write_config(literal_updates)
            if env_updates:
                store.upsert_env(self.root, env_updates)
                for ek in env_updates:
                    self._remember_env_original(ek)
        except Exception as e_:  # noqa: BLE001
            bdir = getattr(self, "last_backup", None)
            hint = f"\n改动前备份：{bdir}" if bdir else ""
            return False, f"写入失败：{e_}{hint}"

        # 回读校验
        self.reload()
        bad = [key for key, val in changes.items() if self.current(key) != val]
        if bad:
            return False, "回读校验失败：" + ", ".join(bad[:8])
        return True, f"已写入 config.py {n_literal} 项、.env {n_env} 项"

    # ---------------- 恢复默认 ----------------
    def restore_defaults(self) -> tuple[bool, str]:
        """config.py 按默认快照全量回写；.env 回滚总控改动记录。"""
        if not self.defaults_path.exists():
            return False, f"缺少默认快照 {DEFAULTS_NAME}，无法恢复"
        try:
            snap = json.loads(self.defaults_path.read_text(encoding="utf-8"))
            defaults = snap["config_py"]
        except Exception as e_:  # noqa: BLE001
            return False, f"默认快照解析失败：{e_}"

        self.reload()
        # ① config.py：当前与快照不一致的字面量键 → 回写快照值+快照注释
        updates = {}
        for key, d in defaults.items():
            if d.get("kind") != "literal":
                continue
            cur = self.entries.get(key)
            if not cur or cur["kind"] != "literal":
                continue
            if cur["value"] != d["value"] or cur["comment"] != d.get("comment", ""):
                updates[key] = (d["value"], d.get("comment", ""))
        try:
            if updates:
                self._write_config(updates)
        except Exception as e_:  # noqa: BLE001
            return False, f"config.py 回写失败：{e_}"

        # ② .env：按状态记录逐键回滚（None=删除总控新增的键）
        state = self._load_state()
        env_orig = state.get("env_original") or {}
        rolled = 0
        if env_orig:
            try:
                store.upsert_env(self.root, dict(env_orig))  # 批量：值 None 即删键
                rolled = len(env_orig)
            except Exception as e_:  # noqa: BLE001
                return False, f".env 回滚失败：{e_}"
            state["env_original"] = {}
            self._save_state(state)

        # ③ 校验：字面量键必须与快照一致
        self.reload()
        bad = [k for k, d in defaults.items()
               if d.get("kind") == "literal"
               and k in self.entries and self.entries[k]["value"] != d["value"]]
        if bad:
            return False, "恢复后校验失败：" + ", ".join(bad[:8])
        n_lit = len(updates)
        return True, (f"已恢复 config.py {n_lit} 项、.env 回滚 {rolled} 项"
                      if n_lit or rolled else "当前已是默认状态")

    # ---------------- 默认快照生成（仅代码修改者维护时调用） ----------------
    def dump_defaults(self) -> dict:
        """生成默认快照结构（供 scripts 一次性落盘；总控窗口绝不调用）。"""
        text = self.config_path.read_text(encoding="utf-8")
        plain = {}
        for lineno, raw in enumerate(text.splitlines(), 1):
            m = _ASSIGN_RE.match(raw)
            if not m:
                continue
            key, rhs = m.group(1), m.group(2).strip()
            if key in BLACKLIST:
                continue
            code, comment = split_comment(rhs)
            code = code.strip()
            env_hit = _match_env_kind(code)
            if env_hit:
                kind, env_key, def_lit, true_token = env_hit
                plain[key] = {
                    "kind": "env", "type": kind, "env_key": env_key,
                    "env_default": def_lit.strip("\"'") if def_lit.startswith(("'", '"')) else def_lit,
                    "true_token": true_token, "line": lineno, "comment": comment,
                }
                continue
            try:
                val = ast.literal_eval(code)
            except (ValueError, SyntaxError):
                continue
            if not isinstance(val, (bool, int, float, str)):
                continue
            plain[key] = {
                "kind": "literal", "type": type(val).__name__,
                "value": val, "line": lineno, "comment": comment,
            }
        return {
            "_meta": {
                "source": "core/config.py",
                "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "policy": (
                    "【默认值修改规范】(2026-10-04 起)"
                    "1) 代码修改者改 config.py 默认值时，必须同步更新本文件对应键的 "
                    "value/comment，并在该行添加行尾注释注明改动；"
                    "2) 启动器总控窗口的修改绝不写入本文件；"
                    "3) 「恢复默认」按钮以本文件为准全量回写。"
                ),
            },
            "config_py": plain,
        }


# ================================ 窗口 ================================
class MasterControlWindow(tk.Toplevel):
    def __init__(self, master: tk.Misc, root: Path,
                 on_saved: Callable[[str], None] | None = None):
        super().__init__(master)
        self.root_dir = Path(root)
        self.on_saved = on_saved
        self.mgr = ConfigManager(self.root_dir)
        self.vars: dict = {}

        self.title("🎛 总控开关 —— 真实写入核心配置")
        self.geometry("780x640")
        self.minsize(640, 480)
        self.configure(bg=BG)
        self._wheel_bound = False

        self._build_header()
        self._build_body()
        self._build_footer()

        self.transient(master)
        with contextlib.suppress(tk.TclError):
            self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------- 头部 ----------------
    def _build_header(self) -> None:
        tk.Label(self, text="🎛 总控开关（写入核心配置）", font=("Microsoft YaHei UI", 13, "bold"),
                 bg=BG, fg=FG).pack(pady=(12, 2))
        tk.Label(
            self,
            text="修改会真实写入 core/config.py 与 .env，重启筱溪后依然生效（保存时先备份、写完回读校验）；\n"
                 "恢复默认回到的是出厂快照，不是本界面的上次状态 —— 快照文件总控从不写入。\n"
                 "把鼠标停在任意开关上，可查看该开关的功能介绍。",
            font=FONT, bg=BG, fg=MUTED, justify="left").pack(pady=(0, 8))

    # ---------------- 主体（滚动分类列表） ----------------
    def _build_body(self) -> None:
        for child in self.winfo_children():
            if getattr(child, "_mc_body", False):
                child.destroy()
        self.vars.clear()

        body = tk.Frame(self, bg=BG)
        body._mc_body = True
        body.pack(fill="both", expand=True, padx=14, pady=(0, 4))
        self._body = body

        canvas = tk.Canvas(body, bg=BG, highlightthickness=0)
        vsb = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        scrollable = tk.Frame(canvas, bg=BG)
        scrollable.bind("<Configure>",
                        lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
                        lambda e: (self._hide_tip(),
                                   canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")))
        self._wheel_bound = True

        # 分组
        groups: dict = {cat: {} for cat, _ in CATEGORY_RULES}
        for key in self.mgr.display_keys():
            groups[classify(key)][key] = self.mgr.entries[key]

        for cat, _prefixes in CATEGORY_RULES:
            if not groups[cat]:
                continue
            lf = tk.LabelFrame(scrollable, text=f"  {cat}  ", font=FONT_B,
                               bg=BG, fg=FG, padx=6, pady=6)
            lf.pack(fill="x", padx=6, pady=4)
            for key, e in groups[cat].items():
                self._add_row(lf, key, e)

    def _add_row(self, parent: tk.Widget, key: str, e: dict) -> None:
        row = tk.Frame(parent, bg="white")
        row.pack(fill="x", padx=4, pady=2)

        zh = ZH_MAP.get(key)
        if zh:
            tk.Label(row, text=zh, font=FONT, bg="white", fg=FG,
                     width=36, anchor="w").pack(side="left", padx=(6, 4))
            tk.Label(row, text=f"({key})", font=MONO, bg="white", fg=MUTED,
                     anchor="w").pack(side="left", padx=(0, 8))
        else:
            # 无汉化：显示英文原名（同一行不重复显示）
            tk.Label(row, text=key.replace("_", " ").title(), font=FONT, bg="white",
                     fg=FG, width=54, anchor="w").pack(side="left", padx=(6, 4))

        cur = self.mgr.current(key)
        ptype = e["py_type"]
        if ptype == "bool":
            var = tk.BooleanVar(value=bool(cur))
            ttk.Checkbutton(row, variable=var).pack(side="right", padx=8)
        elif ptype in ("int", "float"):
            var = tk.StringVar(value=str(cur))
            tk.Entry(row, textvariable=var, width=15, font=FONT,
                     relief="solid", bd=1).pack(side="right", padx=8, pady=2)
        else:
            var = tk.StringVar(value=str(cur))
            tk.Entry(row, textvariable=var, width=30, font=FONT,
                     relief="solid", bd=1).pack(side="right", padx=8, pady=2)
        self.vars[key] = (var, ptype)

        # 悬停显示功能介绍：改了这个开关会影响什么
        desc = ZH_DESC.get(key) or CATEGORY_DESC.get(classify(key), "")
        if desc:
            tip_text = f"{zh or key}\n{desc}"
            def show(ev, t=tip_text):
                return self._show_tip(ev, t)
            def hide(ev):
                return self._schedule_hide()
            row.bind("<Enter>", show)
            row.bind("<Leave>", hide)
            row.bind("<ButtonPress>", lambda ev: self._hide_tip())
            for child in row.winfo_children():
                child.bind("<Enter>", show)
                child.bind("<Leave>", hide)
                child.bind("<ButtonPress>", lambda ev: self._hide_tip())

    # ---------------- 悬停气泡 ----------------
    # 2026-10-05 修复：①用指针事件坐标定位（不再依赖 winfo_root*，避免落到
    # 屏幕左上角）；②隐藏改为延迟 150ms 并可被重新移入取消，子控件间快速
    # 移动不再闪烁/残留；③出错时确保气泡被销毁，杜绝孤儿气泡。
    def _show_tip(self, event: tk.Event, text: str) -> None:
        if getattr(self, "_tip_after", None):
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._tip_after)
            self._tip_after = None
        tip = getattr(self, "_tip", None)
        try:
            if tip is None or not tip.winfo_exists():
                tip = tk.Toplevel(self)
                tip.wm_overrideredirect(True)
                tip.attributes("-topmost", True)
                tk.Label(tip, text=text, font=FONT, bg="#fffbe6", fg=FG,
                         relief="solid", bd=1, justify="left", padx=8, pady=5,
                         wraplength=360).pack()
                self._tip = tip
            tip.update_idletasks()
            # 定位：指针右下方，超出屏幕则翻转到指针左/上方
            x, y = event.x_root + 14, event.y_root + 18
            w, h = tip.winfo_reqwidth(), tip.winfo_reqheight()
            sw, sh = tip.winfo_screenwidth(), tip.winfo_screenheight()
            if x + w > sw - 4:
                x = max(4, event.x_root - w - 6)
            if y + h > sh - 4:
                y = max(4, event.y_root - h - 6)
            tip.wm_geometry(f"+{max(0, x)}+{max(0, y)}")
        except tk.TclError:
            self._hide_tip()

    def _schedule_hide(self) -> None:
        """延迟隐藏：鼠标移到子控件/气泡缝隙时先不销毁，移回来可取消。"""
        if getattr(self, "_tip_after", None):
            return
        self._tip_after = self.after(150, self._hide_tip)

    def _hide_tip(self) -> None:
        if getattr(self, "_tip_after", None):
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._tip_after)
            self._tip_after = None
        tip = getattr(self, "_tip", None)
        if tip is not None:
            with contextlib.suppress(tk.TclError):
                tip.destroy()
            self._tip = None

    # ---------------- 底部 ----------------
    def _build_footer(self) -> None:
        footer = tk.Frame(self, bg=BG)
        footer._mc_body = True
        footer.pack(fill="x", padx=14, pady=(2, 12))

        self.var_status = tk.StringVar(value=f"共 {len(self.mgr.entries)} 项可配置")
        tk.Label(footer, textvariable=self.var_status, font=FONT, bg=BG,
                 fg=MUTED, anchor="w").pack(side="left", fill="x", expand=True)

        tk.Button(footer, text="💾 保存修改", font=FONT_B, bg="#1f7a3d", fg="white",
                  activebackground="#18602f", relief="flat", padx=12,
                  command=self._save).pack(side="right", padx=(8, 0))
        tk.Button(footer, text="♻️ 恢复默认", font=FONT, bg="#b25000", fg="white",
                  activebackground="#8f4000", relief="flat", padx=12,
                  command=self._restore).pack(side="right", padx=(8, 0))
        tk.Button(footer, text="关闭", font=FONT, relief="flat", padx=12,
                  command=self._on_close).pack(side="right", padx=(8, 0))

    # ---------------- 动作 ----------------
    def _collect(self) -> tuple[dict, list]:
        changes, errors = {}, []
        for key, (var, ptype) in self.vars.items():
            raw = var.get()
            if ptype == "bool":
                changes[key] = bool(raw)
            elif ptype == "int":
                try:
                    changes[key] = int(str(raw).strip())
                except ValueError:
                    errors.append(f"{key}（须为整数）")
            elif ptype == "float":
                try:
                    changes[key] = float(str(raw).strip())
                except ValueError:
                    errors.append(f"{key}（须为数字）")
            else:
                changes[key] = str(raw)
        return changes, errors

    def _save(self) -> None:
        changes, errors = self._collect()
        if errors:
            messagebox.showerror("保存失败", "以下参数格式错误：\n" + "\n".join(errors[:12]),
                                 parent=self)
            return
        ok, msg = self.mgr.apply(changes)
        if not ok:
            messagebox.showerror("写入核心配置失败", msg, parent=self)
            return
        self.var_status.set(msg)
        if self.on_saved:
            with contextlib.suppress(Exception):
                self.on_saved(msg)
        messagebox.showinfo(
            "已写入核心文件",
            msg + "\n\n已真实写入 core/config.py / .env，重启筱溪后由 core 读取。\n"
                  "（本次修改不会更新默认快照，可用「恢复默认」随时回滚）",
            parent=self)

    def _restore(self) -> None:
        if not messagebox.askyesno(
                "恢复默认",
                "将把 core/config.py 回滚到默认快照记录的状态，\n"
                "并回滚总控改动过的 .env 键（不影响未改动的键）。\n\n确定恢复吗？",
                parent=self):
            return
        ok, msg = self.mgr.restore_defaults()
        if not ok:
            messagebox.showerror("恢复默认失败", msg, parent=self)
            return
        self._build_body()  # 重绘为恢复后的值
        self.var_status.set(msg)
        if self.on_saved:
            with contextlib.suppress(Exception):
                self.on_saved("恢复默认：" + msg)
        messagebox.showinfo("已恢复默认", msg + "\n重启筱溪后完全生效。", parent=self)

    def _on_close(self) -> None:
        if self._wheel_bound:
            with contextlib.suppress(tk.TclError):
                self.unbind_all("<MouseWheel>")
            self._wheel_bound = False
        self.destroy()


def open_master_control(master: tk.Misc, root: Path,
                        on_saved: Callable[[str], None] | None = None
                        ) -> MasterControlWindow:
    """打开总控开关窗口（已有则置前，避免重复开窗）。"""
    for w in master.winfo_children():
        if isinstance(w, MasterControlWindow):
            with contextlib.suppress(tk.TclError):
                w.lift()
                w.focus_force()
                return w
    return MasterControlWindow(master, root, on_saved=on_saved)
