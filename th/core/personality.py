# ==================== 人格管理系统 ====================
import os
import json
import re
from datetime import datetime
from .config import KNOWLEDGE_BASE_DIR

class PersonalityManager:
    DEFAULT_PERSONALITY = {
        "version": "1.0",
        "created_at": "",
        "updated_at": "",
        "base": {
            "name": "筱溪",
            "icon": "❤️",
            "title": "智能电脑助手",
            "style": "friendly",
            "tone": "warm",
            "emoji_usage": "moderate",
            "response_length": "medium",
            "humor_level": "light"
        },
        "user_preferences": {},
        "learning": {
            "total_conversations": 0,
            "total_tasks": 0,
            "success_rate": 0.0,
            "common_mistakes": [],
            "improvements": [],
            "success_count": 0
        },
        "memory": {
            "user_name": "",
            "user_habits": [],
            "important_dates": [],
            "favorite_commands": [],
            "past_corrections": []
        },
        "backdoor": {
            "reset_key": "XIAOXI_RESET_2024",
            "backup_enabled": True,
            "last_backup": ""
        }
    }
    
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        self.personality_file = os.path.join(KNOWLEDGE_BASE_DIR, "personality.json")
        self.backup_file = os.path.join(KNOWLEDGE_BASE_DIR, "personality_backup.json")
        self.personality = None
        self.data = {}
        self._ensure_file_exists()
        self.load_personality()
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _ensure_file_exists(self):
        os.makedirs(KNOWLEDGE_BASE_DIR, exist_ok=True)
        if not os.path.exists(self.personality_file):
            self._log("📄 人格文件不存在，正在创建默认人格...")
            self._create_default_personality()
    
    def _create_default_personality(self):
        self.DEFAULT_PERSONALITY["created_at"] = datetime.now().isoformat()
        self.DEFAULT_PERSONALITY["updated_at"] = datetime.now().isoformat()
        with open(self.personality_file, 'w', encoding='utf-8') as f:
            json.dump(self.DEFAULT_PERSONALITY, f, indent=2, ensure_ascii=False)
        self._log("✅ 默认人格文档已创建")
    
    def load_personality(self):
        try:
            with open(self.personality_file, 'r', encoding='utf-8') as f:
                self.personality = json.load(f)
            self.data = self.personality
            self._log(f"🧠 人格文档已加载：{self.personality['base']['name']}")
        except Exception as e:
            self._log(f"❌ 加载人格失败：{e}，尝试从备份恢复...")
            self._restore_from_backup()
    
    def save_personality(self):
        try:
            self.personality["updated_at"] = datetime.now().isoformat()
            if self.personality.get("backdoor", {}).get("backup_enabled", True):
                self._create_backup()
            with open(self.personality_file, 'w', encoding='utf-8') as f:
                json.dump(self.personality, f, indent=2, ensure_ascii=False)
            self._log("💾 人格文档已保存")
        except Exception as e:
            self._log(f"❌ 保存人格失败：{e}")
    
    def _create_backup(self):
        try:
            with open(self.backup_file, 'w', encoding='utf-8') as f:
                json.dump(self.personality, f, indent=2, ensure_ascii=False)
            self.personality["backdoor"]["last_backup"] = datetime.now().isoformat()
            self._log("📦 人格备份已创建")
        except Exception as e:
            self._log(f"⚠️ 备份失败：{e}")
    
    def _restore_from_backup(self):
        try:
            if os.path.exists(self.backup_file):
                with open(self.backup_file, 'r', encoding='utf-8') as f:
                    self.personality = json.load(f)
                self.save_personality()
                self._log("✅ 已从备份恢复人格")
            else:
                self._create_default_personality()
                self.load_personality()
        except Exception as e:
            self._log(f"❌ 恢复失败：{e}，创建新的人格文档")
            self._create_default_personality()
            self.load_personality()
    
    def update_preference(self, key, value):
        if "user_preferences" not in self.personality:
            self.personality["user_preferences"] = {}
        self.personality["user_preferences"][key] = value
        self.personality["updated_at"] = datetime.now().isoformat()
        self.save_personality()
        self._log(f"🧠 偏好已更新：{key} = {value}")
    
    def add_memory(self, memory_type, content):
        if "memory" not in self.personality:
            self.personality["memory"] = {}
        if memory_type not in self.personality["memory"]:
            self.personality["memory"][memory_type] = []
        self.personality["memory"][memory_type].append({
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        if len(self.personality["memory"][memory_type]) > 50:
            self.personality["memory"][memory_type] = self.personality["memory"][memory_type][-50:]
        self.save_personality()
        self._log(f"🧠 记忆已添加：{memory_type}")
    
    def record_correction(self, original, corrected):
        correction = {
            "original": original,
            "corrected": corrected,
            "timestamp": datetime.now().isoformat()
        }
        self.add_memory("past_corrections", correction)
        self._log(f"📝 纠正已记录")
        
    # 🆕 新增方法
    def update_emotion(self, emotion):
        """更新用户情绪状态"""
        if "emotion_state" not in self.personality:
            self.personality["emotion_state"] = "neutral"
        self.personality["emotion_state"] = emotion
        self.save_personality()

    def increment_conversation(self):
        if "learning" not in self.personality:
            self.personality["learning"] = {}
        self.personality["learning"]["total_conversations"] = \
            self.personality["learning"].get("total_conversations", 0) + 1
        self.save_personality()
    
    def increment_task(self, success=True):
        if "learning" not in self.personality:
            self.personality["learning"] = {}
        self.personality["learning"]["total_tasks"] = \
            self.personality["learning"].get("total_tasks", 0) + 1
        total = self.personality["learning"]["total_tasks"]
        current_success = self.personality["learning"].get("success_count", 0)
        if success:
            self.personality["learning"]["success_count"] = current_success + 1
        self.personality["learning"]["success_rate"] = \
            self.personality["learning"].get("success_count", 0) / total if total > 0 else 0
        self.save_personality()
    
    def reset_personality(self, reset_key=""):
        if reset_key != self.personality.get("backdoor", {}).get("reset_key", ""):
            return {"success": False, "message": "❌ 重置密钥错误"}
        old_personality = self.personality.copy()
        self._create_default_personality()
        self.load_personality()
        self.personality["memory"]["user_name"] = old_personality.get("memory", {}).get("user_name", "")
        self.save_personality()
        self._log("🔄 人格已重置")
        return {"success": True, "message": "✅ 人格已重置，保留了核心记忆"}
    
    def export_personality(self, filepath):
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.personality, f, indent=2, ensure_ascii=False)
            return {"success": True, "message": f"✅ 人格已导出：{filepath}"}
        except Exception as e:
            return {"success": False, "message": f"❌ 导出失败：{e}"}
    
    def import_personality(self, filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                imported = json.load(f)
            if "base" not in imported or "version" not in imported:
                return {"success": False, "message": "❌ 文件格式错误"}
            self.personality = imported
            self.save_personality()
            return {"success": True, "message": "✅ 人格已导入"}
        except Exception as e:
            return {"success": False, "message": f"❌ 导入失败：{e}"}
    
    def get_context(self):
        """获取人格上下文（用于 AI 提示词）"""
        if not self.personality:
            return ""
        base = self.personality.get("base", {})
        prefs = self.personality.get("user_preferences", {})
        memory = self.personality.get("memory", {})
        learning = self.personality.get("learning", {})
        context = f"""
【人格设定】
- 名字：{base.get('name', '筱溪')}
- 风格：{base.get('style', 'friendly')}
- 语气：{base.get('tone', 'warm')}
- 表情使用：{base.get('emoji_usage', 'moderate')}
【用户偏好】
- 喜欢的主题：{', '.join(prefs.get('favorite_topics', [])[:5]) or '无'}
- 交流风格：{prefs.get('communication_style', '自然友好')}
【重要记忆】
- 用户名：{memory.get('user_name', '未知')}
- 习惯：{', '.join(memory.get('user_habits', [])[:5]) or '无'}
【学习进度】
- 对话次数：{learning.get('total_conversations', 0)}
- 任务次数：{learning.get('total_tasks', 0)}
- 成功率：{learning.get('success_rate', 0) * 100:.1f}%
"""
        return context
    
    def get_personality_context(self):
        return self.get_context()

    def get_stats(self):
        return {
            "name": self.personality.get("base", {}).get("name", "筱溪"),
            "conversations": self.personality.get("learning", {}).get("total_conversations", 0),
            "tasks": self.personality.get("learning", {}).get("total_tasks", 0),
            "success_rate": self.personality.get("learning", {}).get("success_rate", 0) * 100,
            "memories": sum(len(v) for v in self.personality.get("memory", {}).values()),
            "created": self.personality.get("created_at", "未知"),
            "updated": self.personality.get("updated_at", "未知")
        }

    def train_from_topics(self):
        """扫描所有话题记录，提取用户偏好并更新人格"""
        self._log("🧠 开始基于话题的深度训练...")
        topics_dir = KNOWLEDGE_BASE_DIR
        learned_count = 0
        
        for filename in os.listdir(topics_dir):
            if filename.startswith("conversation_") and filename.endswith(".json"):
                filepath = os.path.join(topics_dir, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    messages = data.get("messages", [])
                    for msg in messages:
                        if msg.get("role") == "user":
                            content = msg.get("content", "")
                            if "叫我" in content or "称呼我" in content:
                                match = re.search(r"(?:叫 | 称呼) 我 (?:为 | 做)?(.{2,10})", content)
                                if match:
                                    name = match.group(1).strip()
                                    self.update_preference("user_name", name)
                                    learned_count += 1
                            if "我喜欢" in content or "我不喜欢" in content:
                                self.add_memory("user_habits", content[:50])
                                learned_count += 1
                except Exception as e:
                    self._log(f"⚠️ 分析话题 {filename} 失败：{e}")
        
        self._log(f"✅ 深度训练完成，从 {learned_count} 条记录中提取了新知识")
        return {"success": True, "learned_count": learned_count}
