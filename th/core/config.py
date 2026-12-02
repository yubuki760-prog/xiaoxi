# ==================== 配置模块 ====================
import os

# API 配置
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "gemma4:latest"

# 长文本生成配置
MAX_OUTPUT_TOKENS = 8192000
MAX_CONTEXT_TOKENS = 16384000
TEMPERATURE = 0.7
REQUEST_TIMEOUT = 600000

# 目录配置
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MACROS_DIR = os.path.join(BASE_DIR, "macros")
PLUGINS_DIR = os.path.join(BASE_DIR, "plugins")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
CODE_SANDBOX_DIR = os.path.join(BASE_DIR, "sandbox")
KNOWLEDGE_BASE_DIR = os.path.join(BASE_DIR, "knowledge_base")
PROFILES_DIR = os.path.join(KNOWLEDGE_BASE_DIR, "profiles")
AUTO_PLUGINS_DIR = os.path.join(BASE_DIR, "auto_plugins")
WEB_CACHE_DIR = os.path.join(BASE_DIR, "web_cache")
TASK_TRACKING_DIR = os.path.join(BASE_DIR, "task_tracking")
NOVEL_PROJECTS_DIR = os.path.join(BASE_DIR, "novel_projects")
LEARNING_PLANS_DIR = os.path.join(BASE_DIR, "learning_plans")

# 自我学习配置
AUTO_LEARNING_ENABLED = True  # 启用自动学习
AUTO_EXECUTE_ENABLED = True  # 启用自动执行（无需用户确认）
MAX_LEARNING_ITERATIONS = 5  # 最大学习迭代次数
LEARNING_CHECK_ENABLED = True  # 启用学习检测

# 网站替代方案
WEBSITE_ALTERNATIVES = {
    "bilibili.com": ["bilibili.tv", "bilibili.co"],
    "google.com": ["google.com.hk", "google.com.tw"],
    "youtube.com": ["youtu.be", "youtube-nocookie.com"],
}

# 安全设置
SAFE_MODE = False
REQUIRE_CONFIRM = False  # 默认不需要确认（支持自主学习）

# 确保目录存在
for d in [MACROS_DIR, PLUGINS_DIR, LOGS_DIR, CODE_SANDBOX_DIR, 
          KNOWLEDGE_BASE_DIR, PROFILES_DIR, AUTO_PLUGINS_DIR, 
          WEB_CACHE_DIR, TASK_TRACKING_DIR, NOVEL_PROJECTS_DIR,
          LEARNING_PLANS_DIR]:
    os.makedirs(d, exist_ok=True)
