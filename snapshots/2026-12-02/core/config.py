# core/config.py
# ==================== 配置模块（完整增强版 - 质量优先）====================
# ============================================================================
# 【默认值修改规范】(2026-10-04 起生效，修改本文件默认值时必须遵守)
# ----------------------------------------------------------------------------
# 1. 本文件中的配置字面量 = 系统的"默认值"。默认值的唯一快照存放在
#    core/config_defaults.json（由启动器「🎛 总控开关 → 生成默认快照」维护）。
# 2. 以后凡是通过代码修改任何配置默认值，必须【同步更新】
#    core/config_defaults.json 对应键的 value（并保持注释一致），
#    否则启动器「恢复默认」会把旧值写回，造成回退。
# 3. 每次改动默认值，必须在该行行尾注释里加上 【默认值变更 YYYY-MM-DD】
#    标记，例如：
#      MAX_RETRY_COUNT = 3  # 质量检查最大重试次数 【默认值变更 2026-10-04】
# 4. 注意区分：启动器「🎛 总控开关」里改的值会真实写入本文件与 .env，
#    但【不会】更新 config_defaults.json（运行态改动 ≠ 默认值）；
#    只有显式点「生成默认快照」或按本规范手改，才算改默认。
# ============================================================================
import atexit
import json
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

# -------------------------------------------------
# ① 统一路径管理（一次性导入 Path 实例）
# -------------------------------------------------
from .paths import (
    BASE_DIR,
    DEFAULT_SAVE_DIR,
    KNOWLEDGE_BASE_DIR,
    NOVEL_PROJECTS_DIR,
    ensure_path,
)
from .paths import (
    PROMPT_TEMPLATES_DIR as PROMPT_TEMPLATES_DIR,  # 动态经 globals().get 消费（下方 3 处），显式再导出防误删
)

# ================= 🌡️ 温控与功耗限制总开关 =================
# 🌟 温控定位（2026-10-09 解耦修复）：温控只保留「请求后强制冷却暂停」这一种物理
# 散热手段（限功耗 + 强制喘息），不再联动 LLM 并发数与 Ollama 推理线程数。
# 历史缺陷：旧实现用 `1 if THERMAL_THROTTLE_MODE else 4` / `4 if ... else 0` 把温控
# 与并发/线程硬绑，导致 GPU 全层卸载（Ollama num_gpu=999）时仍被压到单线程 + 4 线程，
# 推理被无谓拖慢（用户感知「模型变慢好多」），也与「只限功耗 + 强制暂停」的温控口径不符。
# 解耦后：并发/线程恢复性能默认，散热仅由下面的冷却暂停保证（如需限流请在 .env 覆盖）。
THERMAL_THROTTLE_MODE = True  # 🌟 温控总开关 (True=启用请求后强制冷却暂停；不再联动并发/线程) 【默认值变更 2026-10-09】
LLM_COOLDOWN_SECONDS = 5         # 🌟 每次 LLM 请求后的强制物理冷却时间 (秒)，让硬件喘息
MAX_LLM_CONCURRENCY = 4          # 🌟 最大并发 LLM 请求数 (温控不再压缩为 1) 【默认值变更 2026-10-09】
OLLAMA_MAX_THREADS = 0           # 🌟 限制 Ollama CPU 推理线程数 (0=不限制，用满所有核心；温控不再压缩为 4) 【默认值变更 2026-10-09】

# 全局信号量，用于在操作系统层面硬性限制并发，防止瞬间功耗尖峰
_LLM_CONCURRENCY_SEMAPHORE = threading.Semaphore(MAX_LLM_CONCURRENCY)

# ═══════════════════════════════════════════════════════════════
# 🌟 冷却状态机（引擎级唯一事实源）
# ----------------------------------------------------------------
# 根因修复：ollama_service.py L41 导入 _get_cooldown_remaining /
# _wait_for_cooldown，但 config.py 缺失 → ImportError → 整个
# ollama_service 子系统不可用。
#
# 同时旧 _apply_llm_cooldown 只有 sleep 没有时间戳，与 ollama_service
# 的 "调用前检查冷却" 两套逻辑各自为政，形成打地鼠式双轨冷却。
#
# 引擎级根治：单一 _last_llm_call_end 时间戳 + 锁，三个函数共用：
#   _apply_llm_cooldown()     —— 调用后 sleep（主调用链向后兼容）
#   _get_cooldown_remaining() —— 查询剩余冷却秒数（ollama_service 低级 API 用）
#   _wait_for_cooldown()      —— 调用前阻塞等待（ollama_service 最后一道防线）
# 所有消费者统一读 LLM_COOLDOWN_SECONDS，.env 覆盖即生效，无第二套常量。
# ═══════════════════════════════════════════════════════════════
import time as _cooldown_time

_last_llm_call_end = 0.0          # 上次 LLM 调用结束 epoch 秒数；0=从未调用
_cooldown_state_lock = threading.Lock()


def _get_cooldown_remaining() -> float:
    """查询当前还剩多少秒冷却（0 表示无需冷却）。

    ollama_service.generate() 低级 API 的前置闸门；
    也供任何需要"非阻塞式查询冷却状态"的场景使用。
    """
    if not THERMAL_THROTTLE_MODE or LLM_COOLDOWN_SECONDS <= 0:
        return 0.0
    with _cooldown_state_lock:
        elapsed = _cooldown_time.monotonic() - _last_llm_call_end if _last_llm_call_end > 0 else float("inf")
        remaining = LLM_COOLDOWN_SECONDS - elapsed
        return max(0.0, remaining)


def _wait_for_cooldown(timeout: float | None = None) -> bool:
    """阻塞等待冷却结束（最后一道防线，硬件安全优先）。

    Args:
        timeout: 最长等待秒数；None 表示一直等到结束。
    Returns:
        True 冷却结束；False 超时仍未结束（仅 timeout 非 None 时可能）。
    """
    remaining = _get_cooldown_remaining()
    if remaining <= 0:
        return True
    if timeout is None:
        _cooldown_time.sleep(remaining)
        return True
    if remaining <= timeout:
        _cooldown_time.sleep(remaining)
        return True
    _cooldown_time.sleep(timeout)
    return False


def _mark_llm_call_ended() -> None:
    """记录一次 LLM 调用结束时间（供冷却计数起点）。

    由主调用链在成功/失败后统一调用，保证时间戳唯一事实源。
    """
    global _last_llm_call_end
    if not THERMAL_THROTTLE_MODE or LLM_COOLDOWN_SECONDS <= 0:
        return
    with _cooldown_state_lock:
        _last_llm_call_end = _cooldown_time.monotonic()

# -------------------------------------------------
# ② 线程锁 & 数据库连接
# -------------------------------------------------
_config_lock = threading.Lock()
_db_connections: dict[str, dict[str, Any]] = {}
_db_write_locks: dict[str, threading.Lock] = {}

# ================= 🎛️ 大纲生成模式控制开关 =================
ENABLE_OUTLINE_GENERATION = True       # 开关：是否启用 LLM 生成详细大纲（False 则使用占位大纲，进入状态驱动写作）
ENABLE_HIERARCHICAL_OUTLINE = True     # 开关：是否启用主干+分卷的动态分阶段大纲生成
VOLUME_SPLIT_THRESHOLD = 30            # 阈值：总章节数超过此值时强制启用分卷生成
CHAPTERS_PER_VOLUME = 20               # 参数：每卷包含的默认章节数
OUTLINE_DIR_NAME = "01_大纲"           # 路径：大纲文件存储目录名
ENABLE_DEEP_LORE_GENERATION = True    # 开关：是否生成 DeepLore 设定卡片（False 则跳过，依赖基础大纲）

# ------------------- 用户存档目录 (跨平台兼容) -------------------
NOVEL_WORKS_DIR = ensure_path(Path(DEFAULT_SAVE_DIR, "Novels"))   # 路径：小说成品存档目录
OUTLINES_DIR = ensure_path(Path(DEFAULT_SAVE_DIR, "Outlines"))    # 路径：大纲存档目录
RESEARCH_DIR = ensure_path(Path(DEFAULT_SAVE_DIR, "Research"))    # 路径：研究资料存档目录

MAX_BACKUP_VERSIONS = 3                # 参数：保留最近 N 版备份
BACKUP_SUFFIX_FMT = "_v{ver}.json"     # 格式：备份文件后缀格式
USE_SUMMARY_LAYER = True               # 开关：是否启用摘要层

# ---------- 话题持久化后端 ----------
TOPIC_BACKEND = "sqlite"               # 选项：话题持久化后端 ("json" | "sqlite")
TOPIC_LOAD_MODE = "full"               # 选项：话题加载模式 ("full" | "window" | "summarize")
TOPIC_WINDOW_LIMIT = 600               # 参数：滑动窗口模式下的最大消息数
TOPIC_SUMMARY_LENGTH = 500             # 参数：摘要模式下的最大字符数

# =============================================================================
# LLM JSON 可靠性相关全局配置
# =============================================================================
JSON_EXTRACT_MAX_RETRIES = 3           # 参数：JSON 提取失败时的最大重试次数
JSON_EXTRACT_BACKOFF = 0.5             # 参数：首次退避等待秒数（指数退避）

# 🌟 质量重试阈值（质量检查连续低于此分数则触发重生成）
QUALITY_RETRY_THRESHOLD = 70           # 参数：质量重试阈值（百分制）

# 🌟 日志去重配置
LOG_DEDUPLICATION = True               # 开关：是否启用日志去重（避免重复日志刷屏）

USE_TOPIC_BACKUP = True                # 开关：是否启用话题自动备份

# ------------------- Prompt 记录开关 -------------------
ENABLE_PROMPT_DUMP = os.getenv("ENABLE_PROMPT_DUMP", "1") == "1"  # 开关：是否把所有 Prompt/Response 写磁盘
# 🌟 核心修复：改为基于 BASE_DIR 的绝对路径，防止相对路径导致目录创建错乱
PROMPT_DUMP_DIR = ensure_path(Path(BASE_DIR, os.getenv("PROMPT_DUMP_DIR", "prompt_dump"))) 
PROMPT_BACKUP_INTERVAL = int(os.getenv("PROMPT_BACKUP_INTERVAL", "180"))  # 参数：Prompt 自动备份间隔（秒）

# ------------------- 项目内部目录 -------------------
MACROS_DIR = ensure_path(Path(BASE_DIR, "macros"))                # 路径：宏命令目录
PLUGINS_DIR = ensure_path(Path(BASE_DIR, "plugins"))              # 路径：插件目录
LOGS_DIR = ensure_path(Path(BASE_DIR, "logs"))                    # 路径：全局日志目录
CODE_SANDBOX_DIR = ensure_path(Path(BASE_DIR, "sandbox"))         # 路径：代码执行沙箱目录
PROFILES_DIR = ensure_path(Path(KNOWLEDGE_BASE_DIR, "profiles"))  # 路径：用户配置档案目录
AUTO_PLUGINS_DIR = ensure_path(Path(BASE_DIR, "auto_plugins"))    # 路径：自动生成的插件目录
WEB_CACHE_DIR = ensure_path(Path(BASE_DIR, "web_cache"))          # 路径：网络请求缓存目录
TASK_TRACKING_DIR = ensure_path(Path(BASE_DIR, "task_tracking"))  # 路径：任务追踪目录
LEARNING_PLANS_DIR = ensure_path(Path(BASE_DIR, "learning_plans"))# 路径：学习计划目录
VECTOR_DB_DIR = ensure_path(Path(KNOWLEDGE_BASE_DIR, "vector_db"))# 路径：向量数据库目录
DISK_CACHE_DIR = ensure_path(Path(TASK_TRACKING_DIR, "disk_cache"))# 路径：磁盘缓存目录
REASONING_LOGS_DIR = ensure_path(Path(BASE_DIR, "reasoning_logs"))# 路径：思考引擎日志目录
WORLD_STATES_DIR = ensure_path(Path(BASE_DIR, "world_states"))    # 路径：世界状态目录
CHAPTER_CARDS_DIR = ensure_path(Path(TASK_TRACKING_DIR, "chapter_cards")) # 路径：章节卡片目录

# ---------- 新增全局开关 ----------
ENABLE_RAG = os.getenv("ENABLE_RAG", "1") == "1"                  # 开关：是否启用向量记忆检索 (RAG)
STRICT_JSON = os.getenv("STRICT_JSON", "1") == "1"                # 开关：Prompt 是否强制只返回 JSON
MAX_SELF_FIX_ROUNDS = int(os.getenv("MAX_SELF_FIX_ROUNDS", "3"))  # 参数：自纠循环上限
OUTLINE_SAMPLING_NUM = int(os.getenv("OUTLINE_SAMPLING_NUM", "5"))# 参数：多温度采样候选数

# ------------------- 数据分类目录 -------------------
DATA_DIR = ensure_path(Path(BASE_DIR, "data"))                    # 路径：数据根目录
DATA_ACTIVE_DIR = ensure_path(Path(DATA_DIR, "active"))           # 路径：活跃数据目录
DATA_ARCHIVE_DIR = ensure_path(Path(DATA_DIR, "archive"))         # 路径：归档数据目录
DATA_CONFIG_DIR = ensure_path(Path(DATA_DIR, "config"))           # 路径：配置数据目录
DATA_TEMP_DIR = ensure_path(Path(DATA_DIR, "temp"))               # 路径：临时数据目录
DB_DIR = ensure_path(Path(DATA_DIR, "db"))                        # 路径：数据库文件目录

EXPERIENCE_DB_DIR = ensure_path(Path(KNOWLEDGE_BASE_DIR, "experience_db")) # 路径：经验库目录
TOPIC_STORAGE_DIR = ensure_path(Path(DATA_CONFIG_DIR, "topics"))           # 路径：话题持久化目录
CURRENT_TOPIC_META = ensure_path(Path(DATA_CONFIG_DIR, "current_topic.txt")) # 路径：当前话题元信息文件

# ------------------- API 配置 -------------------
OLLAMA_URL = "http://localhost:11434/api/chat"  # 地址：Ollama API 端点
MODEL_NAME: str = "qwen3.5:latest"               # 模型：默认使用的 LLM 模型名称（qwen3.5 默认，走 local_gguf 进程内 Vulkan GPU 推理；备用"gemma4:latest"）
# 🌟 治理专项⑥（幽灵常量补全）：gui.py 健康检查 `from .config import OLLAMA_BASE_URL / LOCAL_LLM_BASE_URL`
#    过去两者均未定义 → config.__getattr__ 回退 None（无匹配启发式）→ 虽被调用方 `or 默认值` 兜住，
#    但每次生成刷 [config][WARN] 噪音，且配置意图未显式化（违反「兜底只能作为最终考虑」红线）。
#    base（不含 /api/chat）为服务根地址，供 /api/tags、/v1/models 等健康探测拼接。
OLLAMA_BASE_URL = "http://localhost:11434"      # 地址：Ollama 服务根地址（健康检查用）
LOCAL_LLM_BASE_URL = "http://localhost:8080"    # 地址：llama-server 服务根地址（local_llm 健康检查用） 

# ------------------- 长文本生成配置 -------------------
MAX_OUTPUT_TOKENS = 32000      # 参数：单次生成最大 Token 数
MAX_CONTEXT_TOKENS = 32000     # 参数：最大上下文 Token 数
# 🌟 根因修复（给后来者，重要！）：LLM_NUM_CTX 此前未显式定义，context_builder.py:1040
# 和 context_integrity_engine.py:332 通过 `from .config import LLM_NUM_CTX` 导入时
# 走 __getattr__ 启发式回退得到 None 并刷 [config][WARN]（每次生成 4 条噪音），
# 且 `LLM_NUM_CTX or 8192` 使上下文预算静默降级为 8192*0.7=5734，
# 长章节上下文被过早截断 → 与长篇连贯性目标相悖。此处显式定义消除回退依赖。
LLM_NUM_CTX = 32000            # 参数：LLM 单次推理上下文窗口 Token 数（与 MAX_CONTEXT_TOKENS 对齐）
TEMPERATURE = 0.7              # 参数：默认生成温度
REQUEST_TIMEOUT = 6000         # 参数：长文本请求超时时间（秒）
SAFE_TIMEOUT = 3000            # 参数：安全请求超时时间（秒）
CHAPTER_TIMEOUT = 3000         # 参数：章节生成超时时间（秒）
INTENT_CONFIDENCE_THRESHOLD = 0.6  # 阈值：意图识别置信度阈值
MAX_JSON_TOKENS = 32000        # 参数：JSON 交互专用 Token 上限

# ------------------- 全局开关 -------------------
ENABLE_PLATFORM_DOWNLOAD = True   # 开关：是否启用平台下载功能
ENABLE_PLATFORM_SEARCH = False    # 开关：是否启用平台搜索功能
ENABLE_SELF_LEARNING_LLM = True   # 开关：是否启用 LLM 自我学习

# ==============================================================
# ✨ 大纲多子任务生成 / 并行 / 缓存 参数
# ==============================================================
OUTLINE_SUBTASK_SIZE = 2                       # 参数：每个子任务负责的章节数（1=每章单独调用）
OUTLINE_MAX_WORKERS = 12                       # 参数：并行工作线程数
OUTLINE_MAX_RPS = 5                            # 参数：每秒最多向 Ollama 发起的请求数（防限流）
OUTLINE_MAX_RETRIES_PER_SUBTASK = 3            # 参数：单个子任务最多重试次数
OUTLINE_TEMPERATURES = [0.2, 0.4, 0.6, 0.8, 1.0]  # 列表：子任务温度采样列表
OUTLINE_FALLBACK_MODELS = ["qwen3.5", ""]      # 列表：主模型失效时的备用模型列表
OUTLINE_CACHE_TTL = 86_800                     # 参数：本地 DiskCache 缓存有效期（秒，0=永不过期）

# ------------------- 温度控制 -------------------
DEFAULT_TEMPERATURE = 0.7      # 参数：默认温度
MAX_TEMPERATURE = 1.0          # 参数：最大温度
TEMPERATURE_STEP = 0.15        # 参数：温度调整步长
MAX_OUTLINE_GEN_RETRIES = 4    # 参数：大纲生成最大重试次数

# -------------------------------------------------
# ① 兼容占位常量
# -------------------------------------------------
__path__: str = ""             # 兼容：早期 package-style 导入的模块路径
MAX_OUTLINE_SIMILARITY: float = 0.85  # 阈值：大纲相似度判断阈值

# ------------------- 超时分割配置 -------------------
CHAPTER_GENERATION_TIMEOUT = 1800  # 参数：章节生成超时时间（秒）
ENABLE_CHAPTER_SPLIT = True        # 开关：是否启用章节自动分割
MIN_SPLIT_WORD_COUNT = 1000        # 阈值：触发分割的最小字数
MAX_SPLIT_ATTEMPTS = 3             # 参数：最大分割尝试次数
SPLIT_OVERLAP_WORDS = 200          # 参数：分割时的重叠字数

# ------------------- 内存 & 磁盘缓存 -------------------
MEMORY_LIMIT_MB = 10000             # 阈值：内存使用上限（MB）
ENABLE_MEMORY_CLEANUP = True       # 开关：是否启用内存自动清理
AUTO_SAVE_INTERVAL_SECONDS = 600   # 参数：自动保存间隔（秒）
DISK_CACHE_ENABLED = True          # 开关：是否启用磁盘缓存
MAX_CACHE_SIZE_MB = 10000          # 阈值：磁盘缓存最大容量（MB）
CACHE_COMPRESSION_ENABLED = True   # 开关：是否启用缓存压缩
CACHE_AUTO_CLEANUP_DAYS = 30       # 参数：缓存自动清理天数
CACHE_LOCK_TIMEOUT = 1800          # 参数：缓存锁超时时间（秒）
MAX_DISK_CACHE_INDEX = 1000        # 参数：磁盘缓存索引最大条目数

# ------------------- 自我学习配置 -------------------
AUTO_LEARNING_ENABLED = True       # 开关：是否启用自动学习
AUTO_EXECUTE_ENABLED = True        # 开关：是否启用自动执行
MAX_LEARNING_ITERATIONS = 5        # 参数：最大学习迭代次数
LEARNING_CHECK_ENABLED = True      # 开关：是否启用学习检查
MAX_LEARNING_MINUTES = 0           # 参数：最大学习时间（分钟，0=无限制）

# ------------------- 学习配置 -------------------
MIN_LEARNING_TIME_MINUTES = 0      # 参数：最小学习时间（分钟）
MAX_LEARNING_RESOURCES = 100       # 参数：最大学习资源数
LEARNING_VERIFICATION_ENABLED = True # 开关：是否启用学习验证
AUTO_LEARN_GOAL_COUNT = 5          # 参数：自动学习目标数量
USE_WEB_SEARCH_FOR_LEARNING = True # 开关：是否使用网络搜索辅助学习
LEARNING_HISTORY_FILE = str(DATA_CONFIG_DIR / "learning_history.json")  # 路径：学习历史文件
LEARNING_STATE_FILE = str(DATA_CONFIG_DIR / "learning_state.json")      # 路径：学习状态文件

NOVEL_PROJECTS_ROOT = NOVEL_PROJECTS_DIR   # 兼容：旧名称
OVERALL_OUTLINE_DIR = os.path.join("01_大纲", "overall")  # 路径：总体大纲目录
CHAPTER_OUTLINE_ROOT = os.path.join("01_大纲", "chapter_{num:02d}") # 路径：章节大纲目录模板

AUTO_CREATE_DIRECTORIES = True     # 开关：是否自动创建缺失目录
MIN_SEARCH_QUALITY = 0.6           # 阈值：最小搜索质量分数
SAFE_MODE = False                  # 开关：是否启用安全模式
REQUIRE_CONFIRM = False            # 开关：是否要求用户确认

# ------------------- 长篇小说专用配置 -------------------
MIN_WORD_COUNT_PER_CHAPTER = 1500  # 阈值：每章最小字数
MAX_WORD_COUNT_PER_CHAPTER = 4000  # 阈值：每章最大字数
DEFAULT_WORD_COUNT_PER_CHAPTER = 3000 # 参数：每章默认字数
MAX_OUTLINE_GENERATION_ATTEMPTS = 5   # 参数：大纲生成最大尝试次数

# ------------------- 质量检查配置 -------------------
QUALITY_CHECK_ENABLED = True       # 开关：是否启用质量检查
CONSISTENCY_CHECK_ENABLED = True   # 开关：是否启用一致性检查
STYLE_DRIFT_CHECK_ENABLED = True   # 开关：是否启用风格漂移检查
MAX_RETRY_COUNT = 5                # 参数：最大重试次数
RECONCILIATION_INTERVAL = 5        # 参数：对账间隔（章）

# ------------------- 备份设置 -------------------
AUTO_BACKUP_ENABLED = True         # 开关：是否启用自动备份
BACKUP_INTERVAL_CHAPTERS = 3       # 参数：备份间隔（章）
MAX_BACKUP_COUNT = 10              # 参数：最大备份数量

# ------------------- 断点续传 -------------------
ENABLE_CHECKPOINT = True           # 开关：是否启用断点续传
CHECKPOINT_INTERVAL_SECONDS = 60   # 参数：检查点保存间隔（秒）
ATOMIC_OPERATION_ENABLED = True    # 开关：是否启用原子操作

# ------------------- 多世界支持 -------------------
MULTI_WORLD_ENABLED = True         # 开关：是否启用多世界支持
WORLD_ISOLATION_ENABLED = True     # 开关：是否启用世界隔离

VECTOR_DB_ENABLED = True           # 开关：是否启用向量数据库

# ------------------- 清理策略 -------------------
AUTO_CLEANUP_ENABLED = True        # 开关：是否启用自动清理
CLEANUP_REQUIRES_APPROVAL = True   # 开关：清理是否需要审批

# ------------------- 角色成长追踪配置 -------------------
CHARACTER_GROWTH_ENABLED = True    # 开关：是否启用角色成长追踪
GROWTH_CHECK_INTERVAL_CHAPTERS = 10 # 参数：成长检查间隔（章）
GROWTH_DEVATION_THRESHOLD = 0.4    # 阈值：成长偏差阈值
GROWTH_TRANSITION_CHECK_ENABLED = True # 开关：是否启用成长过渡检查

# ------------------- 角色动态档案（P2：成长/因果/性格/关系/心志 条目流）-------------------
CHARACTER_TIMELINE_ENABLED = True       # 开关：是否启用角色动态档案增量提取与注入
CHARACTER_TIMELINE_MAX_ENTRIES = 120    # 参数：单角色条目上限（超出归档，canon/未闭合因果保护）
CHARACTER_TIMELINE_MAX_PER_CHAPTER = 5  # 参数：单章新增条目上限（防止一次性灌入）
CHARACTER_TIMELINE_VERIFY_ENABLED = True  # 开关：角色条目 LLM 二次语义校验（只 keep/drop，不改写）
CHARACTER_TIMELINE_VERIFY_WINDOW = 200    # 参数：二次校验证据窗口（证据前后各 N 字）
CHARACTER_RELATION_GRAPH_WRITE_ENABLED = True  # 开关：关系类条目过闸后写入项目级关系图

# ------------------- 通用事实管道（P4）-------------------
FACT_PIPELINE_UNIFIED_ENABLED = True  # 开关：全部事实类型合并为每章一次批量校验

# ------------------- 动态分类与动态 Prompt（P5）-------------------
DYNAMIC_KINDS_ENABLED = True     # 开关：临时分类注册表（四道闸 + 项目级落盘）
DYNAMIC_PROMPTS_ENABLED = True   # 开关：按章规划并注入动态 Prompt 模块

# ------------------- 世界观分层揭露配置 -------------------
WORLD_TRUTH_LEVELS = 3             # 参数：世界观真相层级数
DEFAULT_UNLOCK_CHAPTER = 0         # 参数：默认解锁章节
FORESHADOWING_AUTO_TRACK = True    # 开关：是否自动追踪伏笔
TRUTH_REVEAL_RHYTHM_ENABLED = True # 开关：是否启用真相揭露节奏控制

# ------------------- 需求处理配置 -------------------
UNEXPECTED_DEMAND_ENABLED = True   # 开关：是否启用意外需求处理
DEMAND_IMPACT_THRESHOLD = 0.5      # 阈值：需求影响阈值
DEMAND_ANALYSIS_TIMEOUT = 1800     # 参数：需求分析超时时间（秒）
MODIFICATION_CONFIRMATION_REQUIRED = True # 开关：修改是否需要确认

# ------------------- 文件组织配置 -------------------
FILE_ORGANIZATION_ENABLED = True   # 开关：是否启用文件组织
PROJECT_ISOLATION_ENABLED = True   # 开关：是否启用项目隔离
MACHINE_FORMAT_PRIORITY = True     # 开关：是否优先使用机器格式
HUMAN_FORMAT_EXPORT = True         # 开关：是否导出人类格式

PROJECT_DIR_STRUCTURE = {
    "00_工程配置": ["project_config.pickle", "project_config.txt", "thinking_log.pickle", "thinking_log.txt"],
    "01_大纲": ["总体大纲.pickle", "总体大纲.txt", "章节大纲/", "简介.txt"],
}

# ------------------- 章节卡片配置 -------------------
CHAPTER_CARD_ENABLED = True        # 开关：是否启用章节卡片
CHAPTER_CARD_FORMAT = "json"       # 格式：章节卡片格式
CHAPTER_CARD_FIELDS = ["plot_summary", "state_changes", "new_entities", "foreshadowing", "emotional_tone", "key_quotes"] # 列表：卡片包含的字段

# ------------------- 上下文加载策略 -------------------
CONTEXT_SLIDING_WINDOW_SIZE = 3    # 参数：上下文滑动窗口大小（章）
CONTEXT_CARD_RANGE = 20            # 参数：上下文卡片加载范围（章）
CONTEXT_VECTOR_SEARCH_ENABLED = True # 开关：是否启用上下文向量搜索

MAX_CHAPTER_GENERATION_RETRIES = 3 # 参数：章节生成最大重写次数

# ------------------- 剧情弧生成模式配置 -------------------
# 开关：是否启用「剧情弧批量生成」模式（不固定章节数/字数/剧情密度，交由筱溪按弧自由判断）。
# 关闭后自动退回单章逐章生成路径（完全向后兼容）。
ARC_GENERATION_ENABLED = True

# ------------------- 中期记忆配置（V1.40.00）-------------------
# 开关：是否启用「中期记忆」——把 progress_tracker 的 10 章归档压缩块作为
# 「中期剧情纲要」注入前情叙述，修复「只记得最近几章 + 长期伏笔、忘记中期剧情」的断档。
# 短篇（无归档）时零开销、与旧行为逐字节一致。
MIDTERM_MEMORY_ENABLED = True

# ------------------- 剧情流密度引擎配置（V1.40.00）-------------------
# 开关：弧源头加密（组件 D）——把 from_outline_manager 产出的弧的粗事件，
# 经 plot_progression_engine 展开为场景级 Beat 队列（含 type/weight/budget）。
# 只往弧 dict 追加 beats 键，不改既有键；关闭时结果与改前逐字节一致。
ARC_DENSITY_ENRICH_ENABLED = True

# 开关：跨弧连续写作会话（组件 B/C，PlotFlowSession）——把「逐弧独立生成 + 物理拼接」
# 升级为「跨弧单缓冲续写」，接缝退化为普通续写，修复跨弧拼接伤连贯。
# V1.40.00 默认开（真实 LLM 灰度已验证：跨弧接缝为连续续写，非冷拼接）。
# 该开关为弧模式内的最高优先级主路径：开启且会话成功产出时优先走弧流，
# 仅当会话异常/空产出时才显式退回既有逐弧循环（留痕可见，零静默回落）。
PLOT_FLOW_ENGINE_ENABLED = True

# 开关：薄弧告警模式（RC6′）——弧内容非空但 < 2000 字时，由「整弧判失败」
# 改为「薄弧告警并继续分章（可能只产出 1 章）」。默认关（保持旧行为），灰度验证后再开。
ARC_THIN_ARC_WARN_ONLY = False

# ------------------- 日志配置 -------------------
PROFESSIONAL_LOG_ENABLED = True    # 开关：是否启用专业日志（JSONL 格式）
LOG_FORMAT = "jsonl"               # 格式：日志格式
LOG_LEVELS = ["DEBUG", "INFO", "WARN", "ERROR", "REASONING"] # 列表：支持的日志级别
PROJECT_LOG_ISOLATION = True       # 开关：是否启用项目日志隔离
INTERNAL_LOG_ENABLED = False       # 开关：是否启用内部调试日志
LOG_DEDUPLICATION: bool = True     # 开关：同一条 WARN 是否只打印一次

# ------------------- 中断与恢复配置 -------------------
INTERRUPTION_ENABLED = True        # 开关：是否启用中断与恢复
INTERRUPTION_CHECK_INTERVAL = 10   # 参数：中断检查间隔（秒）
SAFE_SHUTDOWN_ENABLED = True       # 开关：是否启用安全关闭

# ------------------- 用户编辑优先配置 -------------------
USER_EDIT_PRIORITY = "highest"     # 选项：用户编辑优先级 ("highest" | "normal")
AUTO_ADAPT_USER_EDITS = True       # 开关：是否自动适应用户编辑
EDIT_CONFLICT_DETECTION = True     # 开关：是否启用编辑冲突检测

# ------------------- 健康检查配置 -------------------
HEALTH_CHECK_INTERVAL_CHAPTERS = 10 # 参数：健康检查间隔（章）
SILENT_HEALTH_CHECK = True         # 开关：是否静默执行健康检查
AUTO_RECONSTRUCT_OUTLINE_ENABLED = True # 开关：是否允许自动重构大纲
AI_AUTONOMY_LEVEL = "high"         # 选项：AI 自主性级别 ("low" | "medium" | "high")
PROJECT_BLUEPRINT_VALIDATION_ENABLED = True # 开关：是否启用项目蓝图验证
HEALTH_CHECK_STRICT_MODE = False   # 开关：健康检查是否启用严格模式（失败即阻断）
HEALTH_CHECK_AUTO_REGENERATE = True # 开关：健康检查失败时是否自动重新生成

# ------------------- 自动化行为开关 -------------------
AUTO_OUTLINE_AFTER_CREATION = True # 开关：创建项目后是否自动生成大纲
USE_SYNTHETIC_FALLBACK_OUTLINE = False # 开关：是否使用合成回退大纲
USE_ONLY_AI_INTENT = False         # 开关：是否仅使用 AI 进行意图识别
QUALITY_CHECK_TEMPERATURE = 0.45   # 参数：质量检查时的 LLM 温度
HEALTH_CHECK_TIMEOUT = 1800        # 参数：健康检查超时时间（秒）

# 版本：系统版本号的权威来源是 core.version_registry.SYSTEM_VERSION。
# 曾在此显式定义 VERSION: str = "1.0.0"（变量冗余活案例：quality_inspector.py 以 getattr(config,'VERSION','unknown') 读取，
# 与 SYSTEM_VERSION 长期不一致）。已根治：删除冗余常量，config.VERSION 统一经 __getattr__ 汇入配置治理引擎
# 规则 R2（VERSION/xxx_VERSION 语义类 → version_registry.SYSTEM_VERSION），单一事实源，杜绝再次分叉。

# ------------------- 业务关键字常量 -------------------
CUSTOM_SETTING_INTENT_KEYWORDS = [
    "设定自定义", "自定义设定", "创建自定义", "我要自定义", "自定义项目",
    "custom setting", "custom setting project", "你自己定义",
]

# ================= 状态文件路径配置 =================
# 🌟 核心修复：直接使用顶部的 BASE_DIR，废弃末尾复杂的 globals() 获取逻辑
STATE_DIR = ensure_path(Path(BASE_DIR, "task_tracking", "states"))
CHARACTER_FILE = str(STATE_DIR / "character_state.json")  # 路径：角色状态文件
WORLD_FILE = str(STATE_DIR / "world_state.json")          # 路径：世界状态文件
CONFLICT_FILE = str(STATE_DIR / "conflict_state.json")    # 路径：冲突状态文件
THOUGHT_LOG_FILE = str(STATE_DIR / "thought_log.json")    # 路径：思考日志文件
PLOT_STATE_FILE = str(STATE_DIR / "plot_state.json")      # 路径：剧情状态文件

# ===== 🌟 治理专项⑥：调用方意图配置显式化（第二刀：消灭「默认值被 __getattr__ 短路」）=====
# 来源：audit_config_refs.py 全库审计清单（A组 getattr 默认值短路 + B组裸引用落魔数回退）。
# 🌟 给后来者（重要性标注，请勿删除本块）：
#    历史病根（静默兜底掩盖缺陷的实锤）：本块常量过去全靠 config.__getattr__ 魔数兜底
#    （ENABLE_*→True、MAX_*→9999、路径→"."、其余→None），而调用方写的
#    getattr(config, "X", 默认值) 中默认值永远不生效——__getattr__ 返回 None 不抛异常，
#    getattr 第三参根本没机会用。典型事故：温控阈值全 None → thermal_guard 静默失效；
#    PRECOND_FLAG 变 "."；日志条数上限变 9999 无限增长。
#    治理原则（红线）：「兜底只能作为最终考虑手段」——配置意图必须显式定义在这里，
#    __getattr__ 只是漏网之鱼的留痕兜底（回退必留痕，见 _log_config_fallback）。
#    新增配置项：在此显式定义（或 .env 加键覆盖，见 _load_env_overrides 契约），
#    禁止写 getattr(config, "新常量", 默认值) 就当配置好了（默认值会被短路）。
#    值语义 = 调用方意图默认值（审计自调用现场），不是魔数启发式。

# —— 温控保护（消费方 core/thermal_guard.py；.env 的 THERMAL_* 覆盖此默认）——
ENABLE_THERMAL_PROTECTION = True    # 开关：热保护总闸
THERMAL_CAUTION_TEMP = 64.0         # ℃：预警阈值（.env 覆盖为 72.0）
THERMAL_THROTTLE_TEMP = 78.0        # ℃：降频阈值（.env 覆盖为 85.0）
THERMAL_CRITICAL_TEMP = 90.0        # ℃：熔断阈值（.env 覆盖为 100.0）
THERMAL_RECOVERY_TEMP = 60.0        # ℃：恢复阈值（.env 覆盖为 68.0）
THERMAL_CHECK_INTERVAL = 5.0        # 秒：温度检查间隔

# —— 功能开关（调用方意图默认值；过去魔数 True 全开，现显式化）——
AUTO_PLUGIN_APPROVAL_REQUIRED = True     # 自动插件需审批（self_evolution_engine）
AUTO_PLUGIN_DRAFT_ENABLED = True         # 自动插件草稿生成开关
DOMESTIC_WEB_SEARCH_ENABLED = True       # 国内网络检索开关
DOWNSTREAM_COMPAT_PATCH_ENABLED = True   # 下游兼容补丁开关（novel_revision_manager）
LLM_ACTION_DETECTION_ENABLED = True      # LLM 行为检测开关
LLM_EMOTION_DETECTION_ENABLED = True     # LLM 情感检测开关
LLM_GENERAL_LEARNING_STEP_ENABLED = True # LLM 通用学习步开关
MEDIA_DRAFT_GENERATION_ENABLED = True    # 媒体草稿生成开关
OUTLINE_REVISION_ENABLED = True          # 大纲修订开关
PLUGIN_SECURITY_SCAN_ENABLED = True      # 插件安全扫描开关
REVISION_SNAPSHOT_ENABLED = True         # 修订快照开关
SELF_EVOLUTION_ENABLED = True            # 自进化引擎总开关
SETTING_REVISION_ENABLED = True          # 设定修订开关
VECTOR_MEMORY_LLM_RERANK_ENABLED = True  # 向量记忆 LLM 重排开关
PROJECT_PREFIX_ENABLED = False           # 项目路径前缀开关（意图默认关，project_path_manager）
ENABLE_COHERENCE_AUDIT = True            # 连贯性审计调度开关（coherence_audit_scheduler；与 ENABLE_CHECKPOINT 并列，关闭时零开销）

# —— 数值类（调用方意图默认值；过去魔数 9999=无限，现显式化为真实契约值）——
CHAPTER_GEN_MAX_ATTEMPTS = 3             # 章节生成最大重试次数
CHAT_TIMEOUT = 120                       # 秒：单次 LLM 对话超时
HEAVY_OP_TIMEOUT = 300                   # 秒：重型操作超时
# —— 意图识别链路超时预算（V21 重规划 B6；意图分类独立于长文 REQUEST_TIMEOUT）——
INTENT_CLASSIFY_TIMEOUT = 30             # 秒：三引擎意图分类专用超时（不复用 REQUEST_TIMEOUT=6000）
CHAT_RESPONSE_BUDGET = 180               # 秒：chat 含重试与冷却的总预算（超出即降级并告知）
ASK_AI_TOTAL_BUDGET = 300                # 秒：ask_ai 端到端墙钟预算（超预算降级并明确告知用户）
DISALLOWED_INTENT_DECAY = 0.15           # 白名单外意图降权系数（R5：保留观测通道，不置 0）
# —— 意图前置编排器（V21-B9：前置 LLM 粗粒度编排，默认开启、失败静默回退现有链路）——
INTENT_ORCHESTRATOR_ENABLED = True       # 总开关；关闭=与旧三引擎链路逐位等价
INTENT_ORCHESTRATOR_TIMEOUT = 15         # 秒：单次前置编排 LLM 往返上限（≤ INTENT_CLASSIFY_TIMEOUT=30）
INTENT_ORCHESTRATOR_MIN_CONFIDENCE = 0.6 # 编排结果置信度回退阈值（低于即丢弃、走空 hint）
INTENT_ORCHESTRATOR_MIN_CHARS = 12       # 选择性触发长度阈值（短于此跳过编排，省一次本地往返）
MAX_THINKING_LOG_ENTRIES = 500           # 思考日志条数上限（防无限增长）
POWER_OUTLINE_TIER = 3                   # 强力大纲层级
POWER_SETTING_CARD_DEPTH = 3             # 设定卡片分类深度（setting_card_manager；缺失时治理兜底 None 会致 _card_depth>=2 崩溃）
POWER_INSPECT_DEPTH = 3                  # 质检深度挡位: 1=最低限度, 2=均衡, 3=完整（缺失时治理返回None会致>=比较崩溃）
SELF_EVOLUTION_MAX_PAGES = 6             # 自进化单轮最大页数
SELF_EVOLUTION_MAX_QUERIES = 3           # 自进化单轮最大查询数
SETTING_EXTRACTION_HISTORY_LIMIT = 80    # 设定抽取历史条数上限
TOKEN_MAX_CONTEXT = 12000                # 上下文 token 上限
TOKEN_MAX_OUTPUT = 12000                 # 输出 token 上限

# —— 字符串/路径/杂项 ——
PRECOND_FLAG = "precond_ready.flag"      # 前置条件就绪标志文件名（过去误回退为 "."）
PROJECT_PREFIX_FORMAT = "{pid}"          # 项目路径前缀格式
QUALITY_PROFILE = ""                     # 质量档案名（空=默认档案）
THINKING_LOG_FILE = THOUGHT_LOG_FILE     # 思考日志文件（沿用 THOUGHT_LOG_FILE 路径）
VOLUME_ONLY_OUTLINE = None               # 纯卷大纲模式（None=默认关闭）
CHAT_MAX_OUTPUT_TOKENS = None            # 对话输出 token 上限（None=不限）

# —— LLM 上下文（ai_self_upgrade_engine 的 _llm_trace 消费）——
LLM_PROVIDER: str = "openai_compat"      # 【默认·20261130 用户钦定】默认走云端 OpenAI 兼容 API（DeepSeek）；本地 local_gguf 进程内推理保留为可切换备选（零 Ollama 依赖不变）
OPENAI_COMPATIBLE_MODEL: str = "deepseek-chat" # 默认云模型（DeepSeek；.env 可覆盖；空=未启用云模型）
# —— E3 真开关：OpenAI 兼容 Provider 配置（.env 可覆盖；E1 已保证敏感键日志打码）——
OPENAI_API_KEY: str = ""                  # OpenAI / DeepSeek / Moonshot 等兼容服务 API Key（空=未配置）
OPENAI_BASE_URL: str = "https://api.deepseek.com/v1" # 默认兼容服务地址（DeepSeek；自动拼 /chat/completions；.env 可覆盖）
OPENAI_COMPATIBLE_TIMEOUT = 120          # 云端调用超时秒数
# —— 本地推理（自动启停，跳过 Ollama 手动操作）——
LOCAL_LLM_MODEL = ""                     # 模型名（Ollama 模型库中的名字，如 gemma4:latest；空=用 MODEL_NAME）
LOCAL_LLM_PORT = 0                       # 本地服务端口（0=自动选空闲端口）
# —— 本地 GGUF 进程内推理（零 Ollama 服务依赖）——
LOCAL_GGUF_MODEL_PATH = r""  # qwen3.5:latest 权重 blob（5.29GB，GGUF 格式，进程内直接加载）；发布快照已清空本地路径
LOCAL_GGUF_N_CTX = 16384                 # 上下文窗口大小（2026-10-19：8192→16384；实测 32k 可加载但显存逼近 8G 上限，16k 为安全值）
LOCAL_GGUF_N_GPU_LAYERS = -1             # GPU 卸载层数（-1=全部，0=纯 CPU）
LOCAL_GGUF_N_BATCH = 512                 # 批处理大小
LOCAL_GGUF_VERBOSE = False               # llama.cpp 详细日志输出
LOCAL_GGUF_CHAT_FORMAT = "auto"          # 对话模板（auto=按 GGUF 架构自动推断；或显式 chatml/llama-3/gemma/...）
LOCAL_GGUF_COMPAT_ROUTE = False          # 【硬规则·20261013】完全摆脱 Ollama：禁止任何回落/路由到 Ollama 进程（默认关闭；加载失败=显式报错，不静默降级）
OLLAMA_DISABLE_THINKING = True           # compat_20261012：Ollama 请求显式 think=false。推理模型（gemma4 等）默认思考通道在中文 prompt 下只产出思考 token、content 恒空（实测 3/3 复现）；写作产品要的是正文，关闭思考通道
# —— openai_compat 本地端点自愈（回环 base_url 不可达时自动拉起，零 Ollama / 零手动）——
# 语义：LLM_PROVIDER=openai_compat 且 OPENAI_BASE_URL 指向 127.0.0.1/localhost 时，
#      首次调用若端点不可达，自动以 tools/local_openai_server.py 拉起纯 Python 端点
#      （stdlib http.server + llama_cpp，进程内加载 GGUF），等待就绪后继续请求。
LOCAL_OPENAI_AUTOSTART = True            # 回环端点不可达时自动拉起（False=仅报错，不自动起）
LOCAL_OPENAI_PYTHON = ""                 # 拉起所用解释器（空=自动探测 .runtime/python311_full/python.exe）
LOCAL_OPENAI_N_CTX = 16384               # 端点上下文窗口
LOCAL_OPENAI_THREADS = 4                 # CPU 线程数（低发热优先）
LOCAL_OPENAI_GPU_LAYERS = -1             # GPU 卸载层数（-1=全部卸载到 Vulkan GPU；0=纯 CPU）
LOCAL_OPENAI_MAX_TOKENS_CAP = 4096       # 单次输出 token 上限（服务端安全阀，控温/防跑飞）
LOCAL_OPENAI_CHAT_FORMAT = "auto"        # 对话模板（auto=按 GGUF 架构自动推断；或显式 chatml/llama-3/gemma/...；空=GGUF 内嵌模板）
LOCAL_OPENAI_CHAT_TEMPLATE_FILE = ""     # 外部 Jinja 模板文件（优先级最高，如 Ollama 的 template blob）
LOCAL_OPENAI_START_TIMEOUT = 180         # 端点就绪等待上限（秒；首次加载 GGUF 较慢）

# —— 向量存储（self_learning_engine 健康检查探测用）——
VECTOR_STORE_DIR = VECTOR_DB_DIR         # 向量存储目录（与 VECTOR_DB_DIR 同源单一事实）

# NOTE(2026-10-03 审计结案)：NAME/VERSION/XXX 有意不在此定义——
#   NAME/XXX 是文档字符串示例文本（审计正则误报）；
#   VERSION 是 test_45 治理引擎测试的「未定义名探测样本」，定义它会破坏测试语义。

# -------------------------------------------------
# ④ 统一目录初始化
# -------------------------------------------------
def init_directories() -> dict[str, Any]:
    dirs: list[Path] = [
        BASE_DIR, DEFAULT_SAVE_DIR, KNOWLEDGE_BASE_DIR, NOVEL_PROJECTS_DIR,
        NOVEL_WORKS_DIR, OUTLINES_DIR, RESEARCH_DIR, MACROS_DIR, PLUGINS_DIR,
        LOGS_DIR, CODE_SANDBOX_DIR, PROFILES_DIR, AUTO_PLUGINS_DIR, WEB_CACHE_DIR,
        TASK_TRACKING_DIR, LEARNING_PLANS_DIR, VECTOR_DB_DIR, DISK_CACHE_DIR,
        REASONING_LOGS_DIR, WORLD_STATES_DIR, CHAPTER_CARDS_DIR, DATA_DIR,
        DATA_ACTIVE_DIR, DATA_ARCHIVE_DIR, DATA_CONFIG_DIR, DATA_TEMP_DIR,
        DB_DIR, EXPERIENCE_DB_DIR, TOPIC_STORAGE_DIR, PROMPT_DUMP_DIR,
    ]
    created = 0
    for d in dirs:
        if not d.exists():
            ensure_path(d)
            created += 1
    if created:
        print(f"[config] ✅ 创建了 {created} 个缺失目录")
    else:
        print("[config] ✅ 所有目录已就绪")
    return {"created": created, "total": len(dirs)}

init_directories()

# -----------------------------------------------------------------
# 🌟 核心升级：智能 GPU 调度与防 OOM 降级辅助函数
# -----------------------------------------------------------------
def _is_oom_error(err_msg: str) -> bool:
    """判断是否为显存溢出 (OOM) 或 GPU 分配错误"""
    oom_keywords = ["out of memory", "oom", "cuda error", "vram", "alloc", "memory", "ggml"]
    err_lower = str(err_msg).lower()
    return any(kw in err_lower for kw in oom_keywords)

def _apply_oom_fallback(payload: dict[str, Any]) -> None:
    """触发 OOM 降级策略：减小上下文、减少 GPU 层数，强制退回内存"""
    # 🌟 一劳永逸接入 core.schema_guard（schema 失防治理汇点）：
    # 1) setdefault 对 null 不生效——"options": null 时返回 None，None.get 直接崩；
    # 2) options 内 num_ctx/num_gpu 为 null 时，裸 .get(k, default) 返回 None
    #    （key 存在但值为 None 时 default 不生效）→ None//2 / None>0 算术崩，
    #    且恰好崩在 OOM 高压降级时（系统最脆弱的时刻）。
    from core.schema_guard import ensure_dict, gnum
    options = ensure_dict(payload, "options")
    
    # 1. 将上下文减半 (最低降到 2048，防止 KV Cache 撑爆)
    # 🌟 gnum 防 null 穿透算术：num_ctx 为 null 时裸 .get(k, default) 返回 None → None//2 直接崩
    current_ctx = int(gnum(options, "num_ctx", 8192))
    new_ctx = max(2048, current_ctx // 2)
    options["num_ctx"] = new_ctx

    # 2. 减少 GPU 层数 (强制将部分模型层退回系统内存)
    # 🌟 gnum 防 null 穿透算术：num_gpu 为 null 时裸 .get(k, default) 返回 None → None>0 直接崩
    current_gpu = int(gnum(options, "num_gpu", 999))
    if current_gpu > 0:
        options["num_gpu"] = 50 if current_gpu == 999 else max(0, current_gpu // 2)
        
    print(f"[config] ⚠️ 检测到显存不足 (OOM)，已触发智能降级：num_ctx={new_ctx}, num_gpu={options['num_gpu']}，正在重试...")

# -----------------------------------------------------------------
# ⑧ LLM 选项规范化与冷却控制
# -----------------------------------------------------------------
def normalize_llm_options(options: dict[str, Any]) -> dict[str, Any]:
    """🌟 统一规范化 LLM 调用选项，确保关键参数存在且合理。
    
    所有模块在调用 LLM 时应先通过此函数处理 options，避免各模块各自为政。
    注入 GPU 满载参数、上下文窗口默认值、线程数限制等全局策略。
    """
    # 🌟 一劳永逸接入 core.schema_guard（schema 失防治理汇点）：
    # dict.get(k, default) 对「key 存在但值为 None」不生效（返回 None 而非 default），
    # dict.setdefault 对 null 不替换，"k" not in d 只防缺失不防 null。
    # LLM options 经 base_options.update(user_options) 合并，user 传 "num_gpu": null
    # 会覆盖默认值 → null 穿透 Ollama 引擎层炸。gnum 保证算术/引擎层拿到合法数字。
    from core.schema_guard import gnum

    if not isinstance(options, dict):
        options = {}
    
    normalized = dict(options)
    
    # 确保 num_gpu 存在（GPU 满载）
    # 🌟 schema 失防治理：not in 只防缺失不防显式 null（"num_gpu": null 会直传 Ollama 引擎层炸）
    # 注意 num_gpu=0 是合法值（纯 CPU 模式），必须用 gnum 判 None 而非 or 兜底（or 会误换 falsy 值）
    if gnum(normalized, "num_gpu", None) is None:
        normalized["num_gpu"] = 999

    # 确保 num_ctx 存在（使用 MAX_CONTEXT_TOKENS 作为默认）
    if gnum(normalized, "num_ctx", None) is None:
        # 如果有 num_predict，用它作为参考；否则用全局默认
        # 🌟 gnum 防 null 穿透算术：num_predict 为 null 时裸 .get 返回 None → None * 2 直接崩
        num_predict = int(gnum(normalized, "num_predict", 2048))
        normalized["num_ctx"] = min(max(num_predict * 2, 4096), MAX_CONTEXT_TOKENS if 'MAX_CONTEXT_TOKENS' in globals() else 128000)
    
    # 🌡️ 温控注入：限制 CPU 线程数
    if OLLAMA_MAX_THREADS > 0 and "num_thread" not in normalized:
        normalized["num_thread"] = OLLAMA_MAX_THREADS
    
    # 确保 temperature 在合理范围
    if "temperature" in normalized:
        try:
            t = float(normalized["temperature"])
            normalized["temperature"] = max(0.0, min(2.0, t))
        except (ValueError, TypeError):
            normalized["temperature"] = 0.7
    
    return normalized


def _apply_llm_cooldown() -> None:
    """🌡️ 应用 LLM 调用冷却（温控节流）—— 接入统一冷却状态机。
    
    在连续多次 LLM 调用之间插入延迟，防止硬件过热。
    仅在 THERMAL_THROTTLE_MODE 启用且 LLM_COOLDOWN_SECONDS > 0 时生效。
    
    引擎级接入：本函数是主调用链（call_ollama_safe → engine → provider）
    的后置冷却；ollama_service 低级 API 走前置 _wait_for_cooldown。
    两者共用同一时间戳 _last_llm_call_end，避免双轨冷却互不知道。
    """
    if not THERMAL_THROTTLE_MODE:
        return
    if LLM_COOLDOWN_SECONDS <= 0:
        return
    _mark_llm_call_ended()  # 先记录结束时间
    time.sleep(LLM_COOLDOWN_SECONDS)


def _is_json_truncated(raw_text) -> bool:
    """判断 LLM 返回文本是否为「被截断的 JSON」（而非普通语法错误）。

    🌟 给后来者（重要性标注）：
        本函数是「初始状态生成拆分降级」的触发判据之一
        （见 ai_controller 项目初始化段：`from .config import ... _is_json_truncated ...`）。
        历史缺陷：ai_controller 长期导入本符号，但 config 从未定义 → 导入即抛 ImportError
        → 被外层 `except Exception` 吞掉 → 拆分降级功能永久失效，
        且每次初始状态 JSON 解析失败都直接掉进本地兜底（假成功红线）。
        本函数为纯启发式，无网络、无 LLM、无副作用。

    语义边界（关键，勿凭直觉放宽）：
        只把「结构性未闭合」（未配平的 {} / [] / 未闭合引号）判为截断；
        括号配平但解析失败 = 语法错误，返回 False，交由上层「LLM 语法自动修复」路径处理，
        避免误触发拆分（拆分会白烧一轮 LLM）。
    """
    if not isinstance(raw_text, str):
        return True
    text = raw_text.strip()
    if not text:
        return True
    # 剥离常见 Markdown 围栏（```json ... ```），避免围栏本身导致误判
    if text.startswith("```"):
        text = text.strip("`").strip()
        nl = text.find("\n")
        if nl != -1:
            text = text[nl + 1:].strip()
    try:
        json.loads(text)
        return False
    except (json.JSONDecodeError, ValueError):
        # 解析失败是启发式的预期分支（可能截断、也可能仅语法错误），
        # 转入结构性扫描判定，非静默吞错。
        depth_curly = 0
        depth_square = 0
        in_string = False
        escaped = False
        for ch in text:
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth_curly += 1
            elif ch == "}":
                depth_curly -= 1
            elif ch == "[":
                depth_square += 1
            elif ch == "]":
                depth_square -= 1
        return in_string or depth_curly > 0 or depth_square > 0


def _is_truncated_or_empty(raw_response) -> bool:
    """判断一次 LLM 调用返回是否为「空内容或被截断」。

    🌟 给后来者（重要性标注）：
        与 _is_json_truncated 同源——均为 ai_controller 拆分降级的触发判据，且同为历史
        幽灵符号（config 从未定义）。本函数面向「调用响应对象」而非纯文本，
        兼容 call_ollama_safe 规范化契约 {success, content, error, raw}（见
        xiaoxi_engine/pipeline/response_parser.py），raw 为 Provider 原始报文
        （Ollama 原生截断信号 done_reason == "length"）。

    判据（任一成立即 True）：
        - 响应为 None / 非 dict 非 str → True
        - content 为空或纯空白 → True
        - 显式截断标记：truncated=True / done_reason=="length" / finish_reason=="length"
    """
    if raw_response is None:
        return True
    if isinstance(raw_response, str):
        return not raw_response.strip()
    if not isinstance(raw_response, dict):
        return True
    content = raw_response.get("content", "")
    if content is None or not str(content).strip():
        return True
    if raw_response.get("truncated") is True:
        return True
    _truncation_reasons = ("length", "max_tokens", "max_token")
    for _key in ("done_reason", "finish_reason"):
        if str(raw_response.get(_key, "")).lower() in _truncation_reasons:
            return True
    _raw = raw_response.get("raw")
    if isinstance(_raw, dict):
        for _key in ("done_reason", "finish_reason"):
            if str(_raw.get(_key, "")).lower() in _truncation_reasons:
                return True
    return False


def split_and_merge_call(
    messages: list[dict[str, str]],
    split_strategy: str = "auto",
    model: str | None = None,
    temperature: float = 0.5,
    timeout: int | None = None,
    **kwargs
) -> dict[str, Any]:
    """🌟 智能拆分合并调用：当输出可能被截断时，自动拆分子任务分别调用再合并。
    
    支持的拆分策略：
    - "json_fields": JSON字段拆分（如 character + world 分离生成）
    - "continuation": 续写模式（检测截断后自动续写）
    - "auto": 自动判断
    
    这是一个高级降级机制，作为 call_ollama_safe 的补充。
    """
    import json
    
    if model is None:
        model = _default_chat_model()
    if timeout is None:
        timeout = SAFE_TIMEOUT
    
    # 策略1: JSON字段拆分模式
    if split_strategy == "json_fields":
        # 从 kwargs 中获取需要拆分的字段
        # 🌟 schema 失防治理：kwargs.get 对显式传 None 不生效 → for field in None 直接崩
        from core.schema_guard import glist, gnum
        fields = glist(kwargs, "fields", ["character", "world"])
        merged_result = {}
        all_content_parts = []
        
        for field in fields:
            field_msgs = list(messages)
            # 添加字段拆分提示
            field_msgs.append({
                "role": "user",
                "content": f"请只生成 {field} 字段的内容，输出为纯JSON格式，键名为 '{field}'。"
            })
            
            try:
                field_resp = call_ollama_safe(
                    field_msgs,
                    model=model,
                    temperature=temperature,
                    timeout=timeout,
                    options=normalize_llm_options({
                        "temperature": temperature,
                        # 🌟 gnum 防 null 穿透：per_field_tokens 为 null 时裸 .get 返回 None → Ollama 引擎层炸
                        "num_predict": int(gnum(kwargs, "per_field_tokens", 8192)),
                        "format": "json",
                    })
                )
                
                field_content = field_resp.get("content", "") if isinstance(field_resp, dict) else str(field_resp)
                all_content_parts.append(field_content)
                
                # 尝试解析JSON并合并
                with contextlib.suppress(json.JSONDecodeError, ValueError):
                    field_data = json.loads(field_content)
                    if isinstance(field_data, dict):
                        merged_result.update(field_data)  # 豁免⑤:JSON 多策略解析链——本层失败降级下一策略
                    
            except Exception as e:
                print(f"[config] ⚠️ 拆分调用字段 '{field}' 失败: {e}")
        
        # 如果合并成功，返回合并结果
        if merged_result:
            return {"content": json.dumps(merged_result, ensure_ascii=False), "merged": True}
        # 否则返回拼接的内容
        return {"content": "\n".join(all_content_parts), "merged": False}
    
    # 策略2: 续写模式
    if split_strategy == "continuation":
        # 🌟 schema 失防治理：kwargs.get(k, default) 对显式传 None 不生效（返回 None 而非 default）
        # → range(None) / all_text += None 直接崩。gnum/gstr 保证合法类型。
        from core.schema_guard import gnum, gstr
        max_continuations = int(gnum(kwargs, "max_continuations", 3))
        all_text = gstr(kwargs, "initial_text", "")
        current_msgs = list(messages)

        i = -1  # R3修复：max_continuations<=0 时循环零次，守卫保证下方 i+1 可用
        for i in range(max_continuations):
            try:
                resp = call_ollama_safe(
                    current_msgs,
                    model=model,
                    temperature=temperature,
                    timeout=timeout,
                    options=normalize_llm_options({
                        "temperature": temperature,
                        "num_predict": int(gnum(kwargs, "continuation_tokens", 8192)),
                    })
                )
                
                resp_text = resp.get("content", "") if isinstance(resp, dict) else str(resp)
                all_text += resp_text
                
                # 检查是否完整结束（以结束标点结尾）
                stripped = resp_text.rstrip()
                if stripped and stripped[-1] in ("。", "！", "？", ".", "!", "?", "）", "」", '"', "》", "}"):
                    break
                
                # 准备下一轮续写
                current_msgs = [*list(messages), {"role": "assistant", "content": all_text}, {"role": "user", "content": "请继续输出，直接接着上面的内容往下写，不要重复，不要重新开始。"}]
                
            except Exception as e:
                print(f"[config] ⚠️ 续写第 {i+1} 轮失败: {e}")
                break
        
        return {"content": all_text, "continuations": i + 1}
    
    # 默认：直接调用（降级为普通调用）
    return call_ollama_safe(
        messages,
        model=model,
        temperature=temperature,
        timeout=timeout,
        **kwargs
    )


# -----------------------------------------------------------------
# ⑨ 统一 Ollama 调用
# -----------------------------------------------------------------
def _default_chat_model() -> str:
    """model=None 时的默认模型名（按 provider 分支）。

    修复（2026-12-02）：直连云端 API（LLM_PROVIDER=openai_compat 等）时默认模型名应为
    OPENAI_COMPATIBLE_MODEL（如 deepseek-chat），而非本地 MODEL_NAME（qwen3.5:latest）。
    旧逻辑无条件回填 MODEL_NAME，污染 openai_compat_provider 的 `model or
    OPENAI_COMPATIBLE_MODEL` 兜底，deepseek 报 "you passed qwen3.5:latest"。
    本地 provider（local_gguf/ollama 等）仍用 MODEL_NAME，行为不变。
    """
    if LLM_PROVIDER in ("openai_compat", "openai_compatible", "xiaoxi_api",
                        "deepseek", "dashscope", "volcengine"):
        return OPENAI_COMPATIBLE_MODEL or MODEL_NAME
    return MODEL_NAME


def _call_ollama_safe_original(
    messages: list[dict[str, str]], model: str | None = None, temperature: float = 0.7,
    max_tokens: int = 32000, timeout: int | None = None, **kwargs
) -> dict[str, Any]:
    """统一 LLM 调用入口（E 段引擎收口版）。
    函数名/签名/返回契约与旧版逐字一致 —— conftest 打桩、门面 L1157、全部调用点兼容。"""
    from importlib import import_module as _im
    get_engine_facade = _im(".xiaoxi_engine", __package__).get_engine_facade
    if model is None:
        model = _default_chat_model()
    if timeout is None:
        timeout = SAFE_TIMEOUT
    return get_engine_facade().chat(
        messages, model=model, temperature=temperature,
        max_tokens=max_tokens, timeout=timeout, **kwargs)



def call_ollama_json(
    messages, model=None, temperature=0.0, max_tokens=32000, timeout=SAFE_TIMEOUT,
    retry_max=JSON_EXTRACT_MAX_RETRIES, backoff=JSON_EXTRACT_BACKOFF, enforce_json=True, **extra_kwargs
):
    from importlib import import_module as _im
    _inner_json_wrapper = _im(".llm_utils", __package__).call_ollama_json
    return _inner_json_wrapper(
        messages=messages, model=model, temperature=temperature, max_tokens=max_tokens,
        timeout=timeout, retry_max=retry_max, backoff=backoff, enforce_json=enforce_json, **extra_kwargs
    )
    
# -------------------------------------------------
# ⑥ 数据库连接管理
# -------------------------------------------------
def get_db_connection(db_path: str, timeout: int = 30) -> sqlite3.Connection:
    with _config_lock:
        if db_path not in _db_connections:
            _db_connections[db_path] = {"conn": sqlite3.connect(db_path, timeout=timeout, check_same_thread=False), "last_used": datetime.now().timestamp()}
        else:
            _db_connections[db_path]["last_used"] = datetime.now().timestamp()
        return _db_connections[db_path]["conn"]

def close_db_connection(db_path: str) -> None:
    with _config_lock:
        if db_path in _db_connections:
            with contextlib.suppress(Exception):
                _db_connections[db_path]["conn"].close()  # 豁免④:资源清理/文件探测——清理与探测失败不该升级
            del _db_connections[db_path]

def close_all_db_connections() -> None:
    with _config_lock:
        for info in _db_connections.values():
            with contextlib.suppress(Exception):
                info["conn"].close()  # 豁免④:资源清理/文件探测——清理与探测失败不该升级
        _db_connections.clear()

def get_db_write_lock(db_path: str) -> threading.Lock:
    """获取指定数据库的写锁（线程安全，每个数据库一个独立锁）。"""
    with _config_lock:
        if db_path not in _db_write_locks:
            _db_write_locks[db_path] = threading.Lock()
        return _db_write_locks[db_path]

# -------------------------------------------------
# ⑦ 配置验证函数
# -------------------------------------------------
def check_local_gguf_loadable(path: str) -> tuple[bool, str]:
    """校验 LOCAL_GGUF_MODEL_PATH 指向的 blob 是否为**进程内可加载变体**。

    根因（compat_20261012 / 2026-10-19 E2E 实测）：Ollama 同一模型可存在两种打包——
    runner=llamacpp（标准 GGUF，进程内可加载）与 runner=ggml 等 Ollama 私有打包
    （进程内 llama.cpp 加载必失败，实测 wrong number of tensors；见 shared.gguf_store）。
    discovery(discover_local_models) 只暴露**可加载变体**；配置若指向私有打包 blob，
    文件存在但进程内加载必失败——旧实现仅查 os.path.isfile（见下方 validate_config）
    漏检，运行时便**静默降级**到规则兜底（「假正常」）。此处从源头拦截。

    返回 (ok, error_message)：ok=False 仅当「路径位于某个 Ollama 模型库内、却不在
    可加载列表内」这一**可确证不可加载**的情形；库外自定义路径无法确证不可加载，
    不误报（交由运行时显式报错兜底）。探测本身失败（依赖缺失等）→ 放行不阻断
    （保持配置校验行为不变）。
    """
    try:
        from core.xiaoxi_engine.pipeline.local_llm_server import discover_local_models
        from shared.gguf_store import ollama_store_dirs

        _norm = os.path.normcase(str(path))
        for entry in discover_local_models():
            if os.path.normcase(str(entry.get("path") or "")) == _norm:
                return True, ""
        # 不在可加载列表：若位于 Ollama 模型库内 → 确证为不可加载的私有打包 blob
        for store in ollama_store_dirs():
            _s = os.path.normcase(str(store)).rstrip("\\/")
            if _norm == _s or _norm.startswith(_s + os.sep):
                return False, (
                    "LOCAL_GGUF_MODEL_PATH 指向 Ollama 私有打包 blob（进程内 llama.cpp "
                    f"无法加载，且不在可加载模型列表内）：{path}。请在启动器「本地模型文件」"
                    "中重新选择模型（须为 discovery 列表内的可加载变体）"
                )
    except Exception:
        return True, ""
    return True, ""


def validate_config() -> dict[str, Any]:
    errors, warnings = [], []
    # —— 本地 Ollama 模式校验 ——
    if LLM_PROVIDER == "ollama":
        if not OLLAMA_URL.startswith("http"):
            errors.append("OLLAMA_URL 必须是有效的 HTTP 地址")
        if not MODEL_NAME or len(MODEL_NAME) < 3:
            errors.append("MODEL_NAME 配置无效")
    # —— 本地推理（自动启停）模式校验 ——
    elif LLM_PROVIDER in ("local_llm", "local", "native"):
        # 两种合法形态：LOCAL_LLM_MODEL/MODEL_NAME（Ollama 后端）
        # 或 LOCAL_GGUF_MODEL_PATH（llama-server 后端，见 local_llm_provider._ensure_server）
        target_model = LOCAL_LLM_MODEL or MODEL_NAME
        if not target_model and not LOCAL_GGUF_MODEL_PATH:
            errors.append("LLM_PROVIDER=local_llm 时 LOCAL_LLM_MODEL / MODEL_NAME / LOCAL_GGUF_MODEL_PATH 至少配置一个")
    # —— 本地 GGUF 进程内推理模式校验 ——
    elif LLM_PROVIDER in ("local_gguf", "gguf", "llama_cpp", "llamacpp"):
        if not LOCAL_GGUF_MODEL_PATH:
            errors.append("LLM_PROVIDER=local_gguf 时 LOCAL_GGUF_MODEL_PATH 不能为空")
        elif not __import__("os").path.isfile(LOCAL_GGUF_MODEL_PATH):
            errors.append(f"LOCAL_GGUF_MODEL_PATH 指向的文件不存在: {LOCAL_GGUF_MODEL_PATH}")
        else:
            # 【根因校验】文件存在 ≠ 进程内可加载：补 discovery 成员校验，从源头拦截
            # 「存在但不可加载」→ 运行时静默降级（硬规则：加载失败=显式报错）。
            _ok, _msg = check_local_gguf_loadable(LOCAL_GGUF_MODEL_PATH)
            if not _ok:
                errors.append(_msg)
    # —— OpenAI 兼容 API 模式校验（引擎级：配置缺失必须显式报错，禁止静默回落）——
    elif LLM_PROVIDER in ("openai_compat", "openai_compatible", "xiaoxi_api", "deepseek", "dashscope", "volcengine"):
        if not OPENAI_BASE_URL or not OPENAI_BASE_URL.startswith("http"):
            errors.append("LLM_PROVIDER=云端模式时 OPENAI_BASE_URL 必须是有效的 HTTP 地址")
        if not OPENAI_API_KEY:
            errors.append("LLM_PROVIDER=云端模式时 OPENAI_API_KEY 不能为空")
        target_model = OPENAI_COMPATIBLE_MODEL or MODEL_NAME
        if not target_model or len(target_model) < 2:
            errors.append("LLM_PROVIDER=云端模式时 OPENAI_COMPATIBLE_MODEL 或 MODEL_NAME 必须配置")
    # —— 离线兜底状态（安装器「稍后再选」/未选定模型）——
    # 语义：尚未配置任何 LLM 来源，运行时由 llm_cascade OFFLINE 层级兜底（~25% 质量）。
    # 不算配置错误（新装机合法状态），但给警告引导用户去启动器选模型。
    elif LLM_PROVIDER == "offline":
        warnings.append("LLM_PROVIDER=offline：尚未选定模型，运行在离线兜底状态（请在启动器「本地模型文件」中选择模型）")
    else:
        errors.append(f"未知的 LLM_PROVIDER={LLM_PROVIDER!r}（可选：ollama / local_llm / local_gguf / openai_compat / offline）")
    if MEMORY_LIMIT_MB < 8000:
        warnings.append(f"MEMORY_LIMIT_MB ({MEMORY_LIMIT_MB}) 可能过低")
    if CHAPTER_GENERATION_TIMEOUT < 1800:
        warnings.append(f"CHAPTER_GENERATION_TIMEOUT ({CHAPTER_GENERATION_TIMEOUT}) 可能过短")
    errors.extend(f"目录不可写：{test_dir}" for test_dir in [KNOWLEDGE_BASE_DIR, TASK_TRACKING_DIR, NOVEL_PROJECTS_DIR, DEFAULT_SAVE_DIR] if not os.access(str(test_dir), os.W_OK))
    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

# -----------------------------------------------------------------
# ⑯ 配置导出/导入/重置
# -----------------------------------------------------------------
def export_config(filepath: str | None = None) -> dict[str, Any]:
    if filepath is None:
        filepath = str(KNOWLEDGE_BASE_DIR / f"config_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    # 安全红线：API Key 绝不明文导出；云端模式仅导出 base_url/model 等非敏感字段
    api_block = {
        "provider": LLM_PROVIDER,
        "ollama_url": OLLAMA_URL,
        "model_name": MODEL_NAME,
    }
    if LLM_PROVIDER != "ollama":
        api_block["openai_base_url"] = OPENAI_BASE_URL
        api_block["openai_compatible_model"] = OPENAI_COMPATIBLE_MODEL
        api_block["openai_api_key"] = "***" if OPENAI_API_KEY else ""  # 永远脱敏
    config_data = {
        "export_timestamp": datetime.now().isoformat(),
        "paths": {"base_dir": str(BASE_DIR), "default_save_dir": str(DEFAULT_SAVE_DIR)},
        "api": api_block,
    }
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        return {"success": True, "filepath": filepath}
    except Exception as e:
        return {"success": False, "error": str(e)}

def import_config(filepath: str) -> dict[str, Any]:
    if not os.path.exists(filepath):
        return {"success": False, "error": "配置文件不存在"}
    try:
        with open(filepath, encoding="utf-8") as f:
            cfg = json.load(f)
        return {"success": True, "imported_keys": len(cfg)}
    except Exception as e:
        return {"success": False, "error": str(e)}

def reset_config_to_default() -> dict[str, Any]:
    global MODEL_NAME, TEMPERATURE, MAX_OUTPUT_TOKENS
    MODEL_NAME, TEMPERATURE, MAX_OUTPUT_TOKENS = "qwen3.5:latest", 0.7, 32000
    init_directories()
    return {"success": True, "message": "配置已重置为默认值"}

@atexit.register
def cleanup_on_exit() -> None:
    close_all_db_connections()
# -------------------------------------------------
# ⑩ Prompt 模板目录（2026-10-17 下沉至 core/paths.py 纯 stdlib 叶子，断 config↔prompt_manager 静态环）
# 此处仅 re-export 保兼容（prompt_builder / ai_controller_helpers 等仍 from .config import）；
# 双分支探测（core/prompt_templates 优先、根目录回退）+ makedirs 逻辑逐字保留在 paths.py。
# -------------------------------------------------

# 🌟 治理专项⑥：.env 配置契约载入面（一劳永逸汇点，禁止逐键 os.getenv 打地鼠）
def _coerce_env_value(raw: str) -> Any:
    """'.env' 字符串值 → Python 类型智能转换（bool/int/float/str）。"""
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        return s[1:-1]  # 引号包裹 = 强制按字符串
    low = s.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    with contextlib.suppress(ValueError):
        return int(s)  # 豁免⑦:解析容错链——非法输入回退（契约内）
    with contextlib.suppress(ValueError):
        return float(s)  # 豁免⑦:解析容错链——非法输入回退（契约内）
    return s


# E1 密钥脱敏：.env 载入报告中敏感键的值只显示 ***（原实现明文打印全部键值上屏）。
_SENSITIVE_ENV_MARKERS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "DSN")


def _mask_env_value(key: str, value: str) -> str:
    """E1 密钥脱敏：敏感键的值在任何日志/报告中只显示 ***。

    契约：标记匹配不区分大小写（KEY/SECRET/TOKEN/PASSWORD/DSN）；
    非敏感键原样透传（可运维性）。只影响日志展示，globals() 覆盖语义不受影响。
    """
    if any(m in str(key).upper() for m in _SENSITIVE_ENV_MARKERS):
        return "***"
    return value


def _load_env_overrides() -> None:
    """.env 契约载入（兑现 .env 文件头契约：「此文件中的配置会覆盖 core/config.py 中的默认值」）。

    🌟 给后来者（重要性标注）：本函数是 .env 配置契约的唯一实现点。
    历史 bug（静默兜底掩盖缺陷的实锤）：契约声明了覆盖语义，但全项目无人解析 .env，
    用户配置（THERMAL_* 温控阈值等）完全断链 → 运行时落入 __getattr__ 魔数回退
    （温度阈值变 None），thermal_guard 的 getattr 默认值又被 __getattr__ 短路，
    温控静默失效——三层兜底互相打架，谁都没兜住。
    新增配置项只需在 .env 加键值（自动生效），禁止再逐个写 os.getenv（打地鼠）。
    安全约束：只接受全大写常量命名约定的键（配置命名约定），绝不覆盖 dunder/模块内部名。
    边界说明：覆盖发生在模块加载尾部，模块级早期计算的派生常量不跟随覆盖；
    运行时读取 config.XXX 的消费方（如 thermal_guard）拿到的是覆盖后真值。
    """
    env_path = Path(BASE_DIR, ".env")
    if not env_path.exists():
        return  # .env 缺失是合法场景（全默认运行），不算回退
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except Exception as e:
        print(f"[config][WARN] .env 读取失败（跳过覆盖，使用 config.py 默认值）：{type(e).__name__}: {e}", file=sys.stderr)
        return
    loaded = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, val = s.partition("=")
        key = key.strip()
        if not (key.isidentifier() and key.isupper() and not key.startswith("__")):
            continue
        try:
            value = _coerce_env_value(val)
        except Exception as e:
            print(f"[config][WARN] .env 键 '{key}' 值解析失败，跳过：{type(e).__name__}: {e}", file=sys.stderr)
            continue
        globals()[key] = value  # 契约语义：覆盖 config.py 默认值
        # E1：敏感键打码后再进报告（globals 里的真值不受影响）
        loaded.append(f"{key}={_mask_env_value(key, value)!r}")
    if loaded:
        print(f"[config] ✅ .env 契约载入 {len(loaded)} 项配置覆盖：" + ", ".join(loaded))


def _initialize_prompt_manager() -> None:
    prompt_dir = globals().get("PROMPT_TEMPLATES_DIR", "./prompt_templates")
    try: 
        os.makedirs(str(prompt_dir), exist_ok=True)
    except Exception as e: 
        print(f"[config] ⚠️ 创建 Prompt 模板目录失败: {e}")
    try:
        from .prompt_manager import PromptManager
        PromptManager.init(prompt_dir)
    except Exception as e: 
        print(f"[config] ⚠️ PromptManager 初始化失败: {e}")

def _ensure_prompt_templates() -> None:
    prompt_dir = globals().get("PROMPT_TEMPLATES_DIR", "./prompt_templates")
    # 🌟 核心修复：将 project_plan.txt 加入必需模板列表
    required = ["intent_understanding.txt", "quality_check.txt", "health_check.txt", "outline_generation.txt", "chapter_writing.txt", "project_plan.txt"]
    for fname in required:
        fpath = os.path.join(str(prompt_dir), fname)
        if not os.path.isfile(fpath):
            try:
                # 🌟 核心修复：为 project_plan.txt 写入真实的默认 Prompt，而不是无用的占位符
                if fname == "project_plan.txt":
                    content = """你是严谨的小说工程规划师。请根据以下项目元信息生成详细的工程执行计划。

【项目元信息】
{{ project_meta | tojson }}

【策划铁律】
1. 核心卖点 (selling_points) 必须极具网文吸引力（3条）。
2. 力量体系 (power_system) 必须分前、中、后期详细描述。
3. 核心冲突 (core_conflict) 必须一句话概括主线悬念。
4. 高潮节点 (climax_nodes) 至少规划 3 个预期的大高潮。

只返回纯 JSON，绝不输出 Markdown 标记或废话：
{
  "selling_points": ["卖点1", "卖点2", "卖点3"],
  "power_system": {"early": "前期体系", "mid": "中期体系", "late": "后期体系"},
  "core_conflict": "核心冲突描述",
  "climax_nodes": ["高潮节点1", "高潮节点2", "高潮节点3"]
}"""
                else:
                    content = f"# Placeholder template for {fname}\n"
                    
                with open(fpath, "w", encoding="utf-8") as f: 
                    f.write(content)
            except Exception as e: 
                print(f"[config] ⚠️ 创建占位模板 {fname} 失败: {e}")

# =====================================================================
# 👉 Ⅷ.5 get_singleton 线程安全单例工厂
# =====================================================================
# 🌟 架构级根本修复：plot_progression_engine / system_health_monitor 等模块
# 在模块顶部硬导入 `from core.config import get_singleton`，之前缺失导致
# ImportError → 触发降级保护。现在提供正式实现，消除所有降级路径。
import contextlib
import threading as _singleton_threading

_singleton_instances: dict[str, Any] = {}
_singleton_locks: dict[str, "_singleton_threading.Lock"] = {}


def get_singleton(factory, key: str):
    """线程安全的单例获取器。

    首次调用时执行 factory() 创建实例并缓存，后续调用直接返回缓存实例。
    采用双重检查锁（double-checked locking）保证线程安全且避免重复创建。

    Args:
        factory: 无参可调用对象，用于创建实例
        key: 单例缓存键（全局唯一）

    Returns:
        Any: factory() 创建的实例（全局唯一）
    """
    inst = _singleton_instances.get(key)
    if inst is not None:
        return inst
    lock = _singleton_locks.setdefault(key, _singleton_threading.Lock())
    with lock:
        inst = _singleton_instances.get(key)
        if inst is None:
            inst = factory()
            _singleton_instances[key] = inst
    return inst


# =====================================================================
# 👉 Ⅷ-2. 工件特性开关（artifact feature toggles）
# =====================================================================
#
# 🌟 给后来者（重要性标注）：
# 本区块统一管理"工件类特性"的开关查询。
# 所谓工件（artifact），指系统在运行过程中产出的辅助性产物——
# 如人类可读大纲、向量记忆文件、prompt dump、调试快照等。
# 这些工件不影响核心写作质量，但会影响调试能力、可观测性和存储开销。
#
# 为什么不直接用 ENABLE_XXX 常量？
#   1. 工件种类多，逐个定义常量会让 config 顶部膨胀且分散
#   2. 调用方需要 hasattr 防护（因为工件特性增减频繁），统一函数更简洁
#   3. 未来可以接入动态配置/远程开关，只需改这一处
#
# 命名规则：is_artifact_enabled(feature_name: str, default: bool) -> bool
# - feature_name: 工件特性名，小写蛇形，如 "human_readable", "vector_memory"
# - default: 默认值，调用方根据自身重要性决定默认开/关
#
# 兼容性：本函数是新增接口，不影响任何现有常量和逻辑。
# 旧代码中用 hasattr(config, "is_artifact_enabled") 防护的路径会自动走通。

_ARTIFACT_FEATURE_DEFAULTS = {
    # 工件名 → 默认是否启用
    "human_readable": False,   # 人类可读的大纲/设定文件（影响存储但方便调试）
    "vector_memory": True,     # 向量记忆（提升长期连贯性但有存储开销）
    "prompt_dump": False,      # Prompt dump（调试用，生产环境建议关闭）
    "debug_snapshot": False,   # 调试快照（开发用，生产环境建议关闭）
    "chapter_audit_log": True, # 章节审计日志（质量保障，建议开启）
}


def is_artifact_enabled(feature_name: str, default: bool = False) -> bool:
    """查询指定工件特性是否启用。

    🌟 给后来者：这是工件特性的唯一入口。新增工件开关请在上方
    _ARTIFACT_FEATURE_DEFAULTS 字典中添加，不要另起函数。

    优先级（从高到低）：
    1. 环境变量覆盖：ARTIFACT_<FEATURE_NAME> = true/false
       （方便 CI/测试临时开关，无需改代码）
    2. _ARTIFACT_FEATURE_DEFAULTS 字典中的显式默认值
    3. 调用方传入的 default 参数

    Args:
        feature_name: 工件特性名，小写蛇形
        default: 兜底默认值（当特性名未登记时使用）

    Returns:
        bool: 该工件特性是否启用
    """
    # 1) 环境变量覆盖（全大写前缀）
    env_key = "ARTIFACT_" + feature_name.upper()
    env_val = os.environ.get(env_key)
    if env_val is not None:
        return env_val.lower() in ("1", "true", "yes", "on")

    # 2) 显式默认值
    if feature_name in _ARTIFACT_FEATURE_DEFAULTS:
        return _ARTIFACT_FEATURE_DEFAULTS[feature_name]

    # 3) 调用方兜底默认
    # 🌟 注意：走到这里说明该特性未登记，建议补充到上方字典中
    # 但不抛错——工件特性是非核心的，缺失不应影响主流程
    return default


# =====================================================================
# 👉 Ⅸ. __getattr__ 万能兜底
# =====================================================================
_CONFIG_GOVERNANCE_SENTINEL = object()


def get_effective_config(name: str, default: Any = None) -> Any:
    """读取指定配置常量的「有效值」（显式定义优先，缺失回退 default）。

    🌟 给后来者（重要性标注）：本函数是 ai_controller 等调用方期待的
    「有效配置读取」入口，历史上未显式定义——调用方
    ``config.get_effective_config('ENABLE_DEEP_LORE_GENERATION', True)``
    被 __getattr__ 的 get_xxx_config 自适应层接管（返回 default）。虽返回值
    恰好正确（default=True），但每次调用都触发配置回退留痕，属「依赖兜底」
    形态。现显式定义，消除对自适应兜底的依赖：常量已定义则取其真实值，
    未定义才用调用方 default。
    """
    if name in globals():
        return globals()[name]
    return default


def __getattr__(name: str):
    if os.getenv("CONFIG_DEBUG", "0") == "1":
        print(f"[CONFIG] ⚠️ 未在 config 中显式定义常量 '{name}'，使用智能回退默认值。")

    # 🌟 配置治理引擎（config_governance_engine）接入汇点：
    # 对未显式定义的常量先走三规则治理（R1-调用方意图学习 / R2-语义类别 / R3-并行观察），
    # 学习值/语义值胜出，启发式值保持并行观察（行为零变化）。
    _fallback_values = {
        "MAX_OUTLINE_SIMILARITY": 0.85,
        "__path__": "",
        "PROMPT_TEMPLATES_DIR": globals().get("PROMPT_TEMPLATES_DIR", "./prompt_templates"),
    }
    if name in _fallback_values:
        # 🌟 治理专项⑥：显式表回退同样留痕（「回退必留痕」无例外，仅 dunder 静默）
        _log_config_fallback(name, _fallback_values[name], "显式回退表")
        return _fallback_values[name]

    if name.isupper():
        # 1) 治理引擎路径（config_governance_engine）——学习值/语义类别值胜出
        try:
            from core.config_governance_engine import get_config_governance_engine
            _governance = get_config_governance_engine()
            _evidence = _governance.resolve_with_evidence(name)
            # 🌟 schema 失防治理：governed_value 为 null 时裸 .get 返回 None 而非哨兵，
            # 误判为「已治理」→ return None 用 None 覆盖配置值（配置污染）。
            # gget 保证 null 与缺失等价回落哨兵，身份判定 `is not SENTINEL` 仍准确。
            from core.schema_guard import gget
            _governed = gget(_evidence, "governed_value", _CONFIG_GOVERNANCE_SENTINEL)
            if _governed is not _CONFIG_GOVERNANCE_SENTINEL and gget(_evidence, "rule", "") in (
                "R1-调用方意图学习", "R2-语义类别"
            ):
                return _governed
            # R3-并行观察：继续走原启发式返回（行为零变化）
        except Exception as _ge:
            # 治理引擎自身异常不得影响原有行为（回落启发式）——
            # 🌟 但绝不静默吞错（原裸 except:pass 会把治理引擎故障完全藏起来）：留痕后回落
            print(f"[config][WARN] 治理引擎异常（已回落启发式回退）：{type(_ge).__name__}: {_ge}", file=sys.stderr)
        # 2) 原智能回退启发式（保持向后兼容，行为零变化）——回退必留痕，见 _magic_fallback
        return _magic_fallback(name)

    # 🌟 函数式配置自适应治理层（Function-style Config Adaptive Governance）
    #
    # 给后来者（重要性标注）：
    # 这不是兜底——这是基于命名约定的**自适应推断**。
    # 当调用方访问一个未定义的配置函数（如 is_xxx_enabled、get_xxx_config）时，
    # 我们不直接抛 AttributeError 打断主流程，而是根据函数名模式
    # 自适应地生成一个合理的默认函数。
    #
    # 设计原则：
    # 1. 自适应优先，兜底最后——先尝试从命名模式推断意图，再考虑兜底
    # 2. 每次自适应必留痕——方便后续补充正式定义
    # 3. 不影响已定义的函数——只有真正缺失时才触发
    # 4. 螺丝钉式——这层是可选增强，就算去掉（回到直接 raise）也不会破坏逻辑，
    #    只是会暴露更多 AttributeError
    #
    # 支持的模式：
    # - is_xxx_enabled(feature, default=False) → 布尔开关查询，返回 default
    # - get_xxx_config(key, default=None) → 配置字典查询，返回 default
    #
    # 兼容性：完全向后兼容。已定义的函数不会走到这里。
    if name.startswith("is_") and name.endswith("_enabled"):
        # 自适应：布尔开关查询函数
        feature_stub = name[3:-8]  # 提取 "xxx" 部分
        _log_config_fallback(name, f"<adaptive:is_{feature_stub}_enabled>",
                             "函数式配置自适应: is_xxx_enabled 模式")
        def _adaptive_is_enabled(feature_name: str, default: bool = False) -> bool:
            # 🌟 自适应函数：未登记的特性开关，直接返回调用方提供的 default
            # 这是合理行为——工件特性不影响核心质量，缺失时用调用方默认值即可
            # 但留痕确保开发者知道这里有一个未正式登记的特性
            return default
        return _adaptive_is_enabled

    if name.startswith("get_") and name.endswith("_config"):
        # 自适应：配置字典查询函数
        config_stub = name[4:-7]
        _log_config_fallback(name, f"<adaptive:get_{config_stub}_config>",
                             "函数式配置自适应: get_xxx_config 模式")
        def _adaptive_get_config(key: str | None = None, default=None):
            if key is None:
                return {}
            return default
        return _adaptive_get_config

    msg = f"module 'core.config' has no attribute '{name}'"
    raise AttributeError(msg)


def _log_config_fallback(name: str, value: Any, rule: str) -> None:
    """配置回退统一留痕（治理专项⑥：消灭静默兜底）。

    🌟 给后来者（重要性标注）：本函数是「兜底必须可观测」红线的落地点。
    红线原文：「兜底只能作为最终考虑手段，不能遇见问题首先考虑兜底」。
    兜底本身因向后兼容必须保留（全库大量 config.XXX 引用依赖回退层），
    但每一次回退发生都必须喊出来——静默的兜底会把「常量拼错/配置缺失」
    这类真实缺陷完美掩盖到线上事故时才爆发。
    新增任何回退路径必须调用本函数留痕，禁止 print 后吞、禁止裸 except:pass。
    """
    # dunder 不留痕（__path__ 等会被导入系统探测性访问，留痕会刷屏噪音）
    if name.startswith("__") and name.endswith("__"):
        return
    print(f"[config][WARN] 常量 '{name}' 未定义，已回退为 {value!r}（规则: {rule}）。"
          f"请在 core/config.py 显式定义该常量，消除对兜底的依赖。", file=sys.stderr)


def _magic_fallback(name: str) -> Any:
    """启发式魔数回退（配置解析的最终兜底层）——回退必留痕，禁止静默。

    🌟 危险方向标注（改语义前必读，勿凭直觉"修正"）：
       ENABLE_*/AUTO_*/USE_* 等 → True   =「缺失默认全开」
       MAX_*/LIMIT_*/TIMEOUT_* 等 → 9999 =「缺失默认无限」
       这是历史兼容语义，全库可能有行为依赖此默认。反转方向（如缺失默认关/默认小值）
       会静默改变全库行为——要改必须走全库引用审计 + 全量回归，不是改这一个返回值。
    """
    if any(p in name for p in ["ENABLE_", "AUTO_", "USE_", "IS_", "ALLOW_", "REQUIRE_"]):
        _log_config_fallback(name, True, "布尔前缀启发式→True（缺失默认全开，历史语义）")
        return True
    if any(p in name for p in ["MAX_", "LIMIT_", "TIMEOUT_", "INTERVAL_", "COUNT_"]):
        _log_config_fallback(name, 9999, "上限前缀启发式→9999（缺失默认无限，历史语义）")
        return 9999
    if name.startswith("MIN_"):
        _log_config_fallback(name, 0, "MIN_ 前缀启发式→0")
        return 0
    if any(p in name for p in ["_DIR", "_PATH", "_FILE"]):
        _log_config_fallback(name, ".", "路径后缀启发式→'.'（当前工作目录）")
        return "."
    _log_config_fallback(name, None, "无匹配启发式→None")
    return None

# 🌟 .env 契约覆盖在全部显式常量定义后执行（覆盖语义见 _load_env_overrides 注释）
# 热重载基线：记录 .env 覆盖前的出厂默认值，供 reload_env_overrides() 先回滚再重放
_ENV_RELOAD_KEYS = (
    "LLM_PROVIDER", "OPENAI_BASE_URL", "OPENAI_API_KEY", "OPENAI_COMPATIBLE_MODEL",
    "LLM_API_TIMEOUT", "OPENAI_COMPATIBLE_TIMEOUT",
    "LOCAL_GGUF_MODEL_PATH", "LOCAL_OPENAI_AUTOSTART", "OLLAMA_BASE_URL", "MODEL_NAME",
    "LOCAL_OPENAI_CHAT_FORMAT", "LOCAL_OPENAI_CHAT_TEMPLATE_FILE", "LOCAL_GGUF_CHAT_FORMAT",
)
_ENV_RELOAD_DEFAULTS = {k: globals().get(k) for k in _ENV_RELOAD_KEYS}
_load_env_overrides()
_initialize_prompt_manager()
_ensure_prompt_templates()


def reload_env_overrides() -> dict[str, Any]:
    """重新载入 .env 并覆盖模块级配置（provider 热切换，免重启进程）。

    与启动时 _load_env_overrides() 同源同语义；额外先把热切换相关键回滚到出厂默认，
    再重放 .env —— 否则 .env 中被删除的键会残留旧值（切换不干净）。
    返回本次生效的关键项快照，供 GUI 状态栏/日志展示切换结果。
    """
    for _k, _v in _ENV_RELOAD_DEFAULTS.items():
        globals()[_k] = _v
    _load_env_overrides()
    return {k: globals().get(k) for k in _ENV_RELOAD_KEYS}



# 🌟 架构级根本修复：接入 UnifiedErrorHandler（所有 LLM 调用错误都统一处理）
# 旧问题：每个地方自己 try-except，逻辑分散，容易遗漏！
# 新逻辑：所有 LLM 调用都经过这个包装器！错误都由 UnifiedErrorHandler 统一处理！
def call_ollama_safe(
    messages: list[dict[str, str]], model: str | None = None, temperature: float = 0.7,
    max_tokens: int = 32000, timeout: int | None = None, **kwargs
) -> dict[str, Any]:
    """
    统一包装 Ollama API 调用（接入 UnifiedErrorHandler 版）
    
    这个函数是原来的 call_ollama_safe 函数的包装器！
    所有调用都经过这里！错误都由 UnifiedErrorHandler 统一处理！
    """
    # V21-B6：可选预算经 kwargs 传入（不新增带类型形参，避免影响类型检查）：
    # 传入时把本次 timeout 收敛到 min(timeout, budget)；缺省=不生效，行为不变。
    _budget = kwargs.pop("budget", None)
    if isinstance(_budget, (int, float)) and not isinstance(_budget, bool):
        _b = max(1, int(_budget))
        timeout = _b if timeout is None else min(int(timeout), _b)
    try:
        # 调用原来的函数
        return _call_ollama_safe_original(messages, model, temperature, max_tokens, timeout, **kwargs)
    except Exception as e:
        # 🌟 架构级根本修复：把错误交给 UnifiedErrorHandler 统一处理！
        with contextlib.suppress(Exception):
            from core.unified_error_handler import get_error_handler
            get_error_handler().handle_error(
                module="config",
                function="call_ollama_safe",
                error=e,
                context={
                    "model": model,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "timeout": timeout,
                }
            )  # 错误处理失败不影响主流程！  # 豁免②:import 可选探测——依赖缺失=功能降级（正常路径）
            
        # 重新抛出错误！让原来的错误处理逻辑继续工作！
        raise


# V21-B7（D13）：规范名别名。`call_ollama_safe` 为历史名（实经引擎门面，非直连 Ollama）；
# 新调用点请用 `llm_chat_safe`，旧名保留过渡。二者为同一函数对象，行为完全一致。
llm_chat_safe = call_ollama_safe
