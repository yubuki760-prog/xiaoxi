# ==================== AI 核心控制器 ====================
import os
import json
import time
import requests
import hashlib
import webbrowser
import re
from datetime import datetime
from .config import (
    OLLAMA_URL, MODEL_NAME, KNOWLEDGE_BASE_DIR, PLUGINS_DIR,
    MAX_OUTPUT_TOKENS, MAX_CONTEXT_TOKENS, TEMPERATURE, REQUEST_TIMEOUT,
    AUTO_LEARNING_ENABLED, AUTO_EXECUTE_ENABLED, MAX_LEARNING_ITERATIONS,
    WEBSITE_ALTERNATIVES, TASK_TRACKING_DIR
)
from .code_executor import CodeExecutor
from .logger import action_logger
from .personality import PersonalityManager
from .training import TrainingManager
from .task_tracker import TaskTracker
from .permanent_memory import PermanentMemory
from .knowledge_manager import KnowledgeManager
from .self_learning_engine import SelfLearningEngine
from .plugin_auto_loader import PluginAutoLoader
from .file_backup import FileBackupManager
from .startup_scanner import StartupScanner

class AIController:
    def __init__(self, log_callback=None, macro_recorder=None, plugin_manager=None):
        self.log_callback = log_callback
        self.macro_recorder = macro_recorder
        self.plugin_manager = plugin_manager
        
        # 初始化核心模块
        self.executor = CodeExecutor(log_callback)
        self.personality = PersonalityManager(log_callback)
        self.training = TrainingManager(log_callback)
        self.task_tracker = TaskTracker(log_callback)
        
        # 初始化自主学习模块
        self.permanent_memory = PermanentMemory(log_callback)
        self.knowledge_manager = KnowledgeManager(log_callback)
        self.learning_engine = SelfLearningEngine(log_callback, self.knowledge_manager, plugin_manager)
        self.plugin_loader = PluginAutoLoader(log_callback, plugin_manager)
        self.backup_manager = FileBackupManager(log_callback)
        self.startup_scanner = StartupScanner(log_callback, self.knowledge_manager, 
                                               self.learning_engine, self.permanent_memory)
        
        # 加载配置和插件
        self._load_robot_config()
        self._load_plugin_capabilities()
        self._load_learning_history()
        
        # 对话历史
        self.conversation_history = []
        self.last_raw_response = ""
        self.task_history = []
        self.max_history_length = 2000
        self.current_topic = "default"
        
        # 学习状态
        self.is_long_form_mode = False
        self.learning_mode = False
        self.learning_plan = None
        self.learning_iteration = 0
        
        # 失败记忆
        self.failure_memory = []
        self.max_failure_memory = 100
        self.save_dir = "D:\\筱溪_操作存档"
        os.makedirs(self.save_dir, exist_ok=True)
        
        self._load_conversation_history()
        
        self._log("✅ AI 控制器已初始化（增强学习版）")
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _load_robot_config(self):
        prompt_file = os.path.join(KNOWLEDGE_BASE_DIR, "system_prompt.json")
        try:
            with open(prompt_file, 'r', encoding='utf-8') as f:
                prompt_data = json.load(f)
            self.robot_name = prompt_data.get('robot_name', '筱溪')
            self.robot_icon = prompt_data.get('robot_icon', '❤️')
        except:
            self.robot_name = "筱溪"
            self.robot_icon = "❤️"
    
    def _load_plugin_capabilities(self):
        self.plugin_capabilities = []
        if self.plugin_manager:
            for plugin_name, plugin in self.plugin_manager.plugins.items():
                for cap in plugin.get_capabilities():
                    self.plugin_capabilities.append({
                        "plugin": plugin_name,
                        "action": cap.get('action', ''),
                        "description": cap.get('description', '')
                    })
        self._log(f"🔌 已加载 {len(self.plugin_capabilities)} 个插件能力")
    
    def _load_learning_history(self):
        learning_file = os.path.join(TASK_TRACKING_DIR, "learning_history.json")
        try:
            with open(learning_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.failure_memory = data.get("failures", [])[-self.max_failure_memory:]
            self._log(f"📚 已加载 {len(self.failure_memory)} 条学习记忆")
        except:
            self.failure_memory = []
    
    def _save_learning_history(self):
        learning_file = os.path.join(TASK_TRACKING_DIR, "learning_history.json")
        try:
            os.makedirs(TASK_TRACKING_DIR, exist_ok=True)
            with open(learning_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "failures": self.failure_memory[-self.max_failure_memory:],
                    "last_updated": time.time()
                }, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self._log(f"❌ 保存学习历史失败：{e}")
    
    def _record_failure(self, user_request, error_reason, solution_attempted):
        failure = {
            "id": hashlib.md5(f"{user_request}{time.time()}".encode()).hexdigest()[:16],
            "timestamp": datetime.now().isoformat(),
            "user_request": user_request,
            "error_reason": error_reason,
            "solution_attempted": solution_attempted,
            "learned_solution": None,
            "success_count": 0,
            "fail_count": 1
        }
        for existing in self.failure_memory:
            if existing["user_request"] == user_request:
                existing["fail_count"] += 1
                existing["last_attempt"] = datetime.now().isoformat()
                self._log(f"📝 更新失败记忆：{user_request[:50]}...")
                self._save_learning_history()
                return
        self.failure_memory.append(failure)
        self._log(f"📝 记录失败记忆：{user_request[:50]}...")
        self._save_learning_history()
    
    def _record_success(self, user_request, solution):
        for existing in self.failure_memory:
            if existing["user_request"] == user_request:
                existing["learned_solution"] = solution
                existing["success_count"] += 1
                existing["last_success"] = datetime.now().isoformat()
                self._log(f"✅ 记录成功解决方案：{user_request[:50]}...")
                self._save_learning_history()
                return True
        success = {
            "id": hashlib.md5(f"{user_request}{time.time()}".encode()).hexdigest()[:16],
            "timestamp": datetime.now().isoformat(),
            "user_request": user_request,
            "learned_solution": solution,
            "success_count": 1,
            "fail_count": 0
        }
        self.failure_memory.append(success)
        self._log(f"✅ 记录新成功方案：{user_request[:50]}...")
        self._save_learning_history()
        return True
    
    def _get_learned_solution(self, user_request):
        for existing in self.failure_memory:
            if existing["user_request"] == user_request:
                if existing.get("learned_solution"):
                    return existing["learned_solution"]
        return None
    
    def _load_conversation_history(self):
        history_file = os.path.join(KNOWLEDGE_BASE_DIR, f"conversation_{self.current_topic}.json")
        try:
            with open(history_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.conversation_history = data.get('messages', [])[-self.max_history_length:]
            self._log(f"📚 已加载 {len(self.conversation_history)} 条历史对话")
        except:
            self.conversation_history = []
    
    def _save_conversation_history(self):
        history_file = os.path.join(KNOWLEDGE_BASE_DIR, f"conversation_{self.current_topic}.json")
        try:
            os.makedirs(KNOWLEDGE_BASE_DIR, exist_ok=True)
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "topic": self.current_topic,
                    "messages": self.conversation_history[-self.max_history_length:],
                    "last_updated": time.time()
                }, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self._log(f"❌ 保存对话历史失败：{e}")
    
    def start_new_topic(self, topic_name="new_topic"):
        self._save_conversation_history()
        self.current_topic = topic_name
        self.conversation_history = []
        self._log(f"🆕 开启新话题：{topic_name}")
        return {"success": True, "message": f"已开启新话题：{topic_name}"}
    
    def list_topics(self):
        topics = []
        if os.path.exists(KNOWLEDGE_BASE_DIR):
            for f in os.listdir(KNOWLEDGE_BASE_DIR):
                if f.startswith('conversation_') and f.endswith('.json'):
                    topics.append(f.replace('conversation_', '').replace('.json', ''))
        return topics
    
    def detect_user_emotion(self, text):
        emotion = "neutral"
        text_lower = text.lower()
        if any(word in text_lower for word in ['！！！！！', '！！！！', '！！！', '烦', '生气', '滚', '废物', '没用']):
            emotion = "angry"
        elif any(word in text_lower for word in ['谢谢', '太好了', '很好', '不错', '厉害', '棒']):
            emotion = "happy"
        elif any(word in text_lower for word in ['失望', '不行', '不对', '错误', '错了', '没用']):
            emotion = "disappointed"
        elif any(word in text_lower for word in ['？', '为什么', '怎么', '什么']):
            emotion = "confused"
        self.personality.update_emotion(emotion)
        return emotion
    
    def _get_current_beijing_time(self):
        """获取当前北京时间（每次调用都重新获取）"""
        apis = [
            ("淘宝", "http://api.m.taobao.com/gw/api.md.time.query.json"),
            ("WorldTime", "https://worldtimeapi.org/api/timezone/Asia/Shanghai"),
        ]
        for name, url in apis:
            try:
                resp = requests.get(url, timeout=3, headers={'User-Agent': 'Mozilla/5.0'})
                if resp.status_code == 200:
                    if "taobao" in url:
                        data = resp.json()
                        ts = data.get('data', {}).get('time', '')
                        if ts:
                            dt = datetime.fromtimestamp(int(ts) / 1000)
                            return dt.strftime("%Y 年%m 月%d 日 %H 时%M 分%S 秒")
                    elif "worldtimeapi" in url:
                        data = resp.json()
                        dt_str = data.get('datetime', '')
                        if dt_str:
                            return dt_str.replace('T', ' ').split('+')[0]
            except:
                continue
        return datetime.now().strftime("%Y 年%m 月%d 日 %H 时%M 分%S 秒")
    
    def _generate_response_from_result(self, result, user_prompt):
        """根据执行结果生成自然语言回复"""
        if "时间" in user_prompt:
            current_time = self._get_current_beijing_time()
            return f"当前北京时间是：{current_time}"
        elif "天气" in user_prompt:
            return "天气数据已获取，详细信息请查看上方执行结果。"
        elif "文件" in user_prompt:
            filepath = result.get('filepath', '未知')
            filesize = os.path.getsize(filepath) if os.path.exists(filepath) else 0
            return f"文件已创建，路径：{filepath}，大小：{filesize} 字节"
        elif "哔哩" in user_prompt or "bilibili" in user_prompt.lower():
            return "B 站网页已在浏览器中打开，请查看您的浏览器窗口。"
        else:
            duration = result.get('duration', 0)
            return f"操作已完成，耗时：{duration:.2f}秒，详细信息请查看上方执行结果。"
    
    def _detect_action(self, user_prompt):
        """检测用户意图对应的动作"""
        text = user_prompt.lower()
        if any(w in text for w in ['时间', '几点', '日期']):
            return 'get_local_time'
        if any(w in text for w in ['打开', '访问', '浏览']) and any(w in text for w in ['b 站', 'bilibili', '网页', '网站', '浏览器']):
            return 'web_search'
        if any(w in text for w in ['天气', '气温', '下雨', '预报']):
            return 'get_weather'
        if any(w in text for w in ['读取', '查看', '分析', '打开文件']) and any(w in text for w in ['文件', 'txt', '文档', 'json', 'py']):
            return 'read_file'
        if any(w in text for w in ['统计', 'cpu', '内存', '系统信息']):
            return 'get_system_info'
        if any(w in text for w in ['创建', '生成', '保存', '写一个']) and any(w in text for w in ['文件', '代码', 'py', 'txt', '计算器']):
            return 'create_file'
        if any(w in text for w in ['学习', '去学', '查一下']):
            return 'start_learning'
        return 'chat'
    def startup(self, learning_time_minutes=15):
        """
        启动时初始化
        执行所有启动扫描和学习
        """
        self._log("🚀 AI 控制器启动中...")
        
        # 1. 扫描并加载 AI 自创插件
        self._log("🔌 扫描 AI 自创插件...")
        plugin_scan_result = self.plugin_loader.scan_and_load_plugins()
        self._log(f"✅ 插件加载完成：{plugin_scan_result.get('loaded', 0)} 个成功")
        
        # 2. 加载永久规则
        self._log("📋 加载永久规则...")
        rules = self.permanent_memory.get_active_rules()
        self._log(f"✅ 加载 {len(rules)} 条永久规则")
        
        # 3. 执行启动扫描和学习
        self._log(f"📖 执行启动学习（{learning_time_minutes}分钟）...")
        scan_result = self.startup_scanner.full_startup_scan(learning_time_minutes)
        
        # 4. 应用扫描建议
        if scan_result.get("recommendations"):
            self.startup_scanner.apply_recommendations(scan_result["recommendations"])
        
        # 5. 应用时间衰减到知识库
        self.knowledge_manager.apply_time_decay()
        
        # 6. 清理过期备份
        self.backup_manager.cleanup_expired_backups()
        
        self._log("✅ AI 控制器启动完成")
        
        return {
            "success": True,
            "plugins_loaded": plugin_scan_result.get('loaded', 0),
            "rules_loaded": len(rules),
            "scan_duration_minutes": scan_result.get("duration_minutes", 0),
            "recommendations": len(scan_result.get("recommendations", []))
        }
    
    def ask_ai(self, user_prompt, plugin_result=None, is_long_task=False, is_learning_mode=False):
        """
        询问 AI - 增强学习版
        完整集成自主学习、永久规则、知识验证等功能
        """
        # 🆕 第 1 步：检测用户情绪
        emotion = self.detect_user_emotion(user_prompt)
        
        # 🆕 第 2 步：获取当前北京时间（每次回复都重新获取）
        current_beijing_time = self._get_current_beijing_time()
        
        # 🆕 第 3 步：获取永久规则上下文
        permanent_rules_context = self.permanent_memory.get_context_string()
        
        # 🆕 第 4 步：获取相关知识
        relevant_knowledge = self.knowledge_manager.get_knowledge_for_context(user_prompt)
        knowledge_context = self._format_knowledge_context(relevant_knowledge)
        
        # 🆕 第 5 步：检测是否需要执行操作
        detected_action = self._detect_action(user_prompt)
        
        # 🆕 第 6 步：如果是操作类请求，先执行再回复
        if detected_action != 'chat' and detected_action != 'start_learning':
            self._log(f"🔧 检测到需要执行操作：{detected_action}")
            
            action_data = {
                "action": detected_action,
                "user_prompt": user_prompt,
                "explanation": user_prompt
            }
            
            # 执行操作
            operation_result = self.execute(action_data)
            
            # 记录操作日志
            self._log_operation(detected_action, user_prompt, operation_result)
            
            # 如果执行成功，直接返回结果
            if operation_result.get("success"):
                # 更新知识权重
                self.knowledge_manager.update_knowledge_weight(
                    self._find_related_knowledge(user_prompt),
                    success=True
                )
                
                return {
                    "action": "chat",
                    "explanation": f"✅ 已完成：{operation_result.get('message', '')}\n\n{self._generate_response_from_result(operation_result, user_prompt)}",
                    "need_confirm": False,
                    "operation_result": operation_result
                }
            else:
                # 执行失败，记录失败并触发学习
                self._record_failure(user_prompt, operation_result.get('message', ''), detected_action)
                
                # 识别知识缺口
                knowledge_gap = self.learning_engine.identify_knowledge_gap(user_prompt, operation_result)
                
                # 如果用户情绪不好，立即学习
                if emotion in ["angry", "disappointed"]:
                    self._log("😠 用户情绪不好，立即触发学习")
                    learning_result = self._execute_immediate_learning(knowledge_gap)
                    
                    if learning_result.get("success"):
                        # 重新尝试执行
                        retry_result = self.execute(action_data)
                        if retry_result.get("success"):
                            return {
                                "action": "chat",
                                "explanation": f"✅ 已学习并重新执行成功：{retry_result.get('message', '')}",
                                "need_confirm": False
                            }
        
        # 🆕 第 7 步：检测是否是学习指令
        is_learning_request = detected_action == 'start_learning'
        
        # 安全检查：确保方法存在
        if hasattr(self.learning_engine, '_should_learn'):
            is_learning_request = is_learning_request or self.learning_engine._should_learn(user_prompt, 0.5)
        
        if is_learning_request:
            self._log("📚 触发学习程序")
            knowledge_gap = self.learning_engine.identify_knowledge_gap(
                user_prompt,
                {"success": False, "message": "用户要求学习"}
            )
            learning_result = self._execute_immediate_learning(knowledge_gap)
            
            return {
                "action": "chat",
                "explanation": f"✅ 学习完成：{learning_result.get('message', '已学习相关知识')}",
                "need_confirm": False
            }

        
        # 🆕 第 8 步：构建系统提示词（包含所有上下文）
        prompt_file = os.path.join(KNOWLEDGE_BASE_DIR, "system_prompt.json")
        try:
            with open(prompt_file, 'r', encoding='utf-8') as f:
                prompt_data = json.load(f)
            base_prompt = prompt_data.get('prompt_template', '')
        except:
            base_prompt = "你是筱溪❤️，智能电脑助手。"
        
        personality_context = self.personality.get_context()
        training_context = self.training.get_learning_context()
        task_context = self.task_tracker.get_task_context()
        
        plugin_caps_text = "\n".join([
            f"- {cap['action']}: {cap['description']} (插件：{cap['plugin']})"
            for cap in self.plugin_capabilities[:10]
        ])
        
        # 🆕 关键修改：系统提示词包含所有上下文
        system_prompt = f"""你是"{self.robot_name}"{self.robot_icon}，一个运行在用户本地的智能电脑助手。

【当前北京时间】{current_beijing_time}

{permanent_rules_context}

{knowledge_context}

【重要自我认知】
- 你是本地 AI，可以直接操作用户的电脑
- 你有插件系统，可以调用各种功能插件
- 你可以执行代码、访问网络、操作文件
- ⚠️ 禁止说"模拟"、"假设"、"流程展示"等词汇
- ⚠️ 禁止编造"正在执行"的描述
- ⚠️ 如果需要执行操作，系统会自动调用插件，你只需要回复结果
- ⚠️ 涉及时间的问题，必须使用上方提供的【当前北京时间】
- 遇到不会的任务，应该调用插件或学习，而不是拒绝
- 不要声称你已经完成了操作，除非系统确认已完成
- ⚠️ 不懂不要装懂，诚实说明并主动学习

【可用插件能力】
{plugin_caps_text}

【人格设定】
{personality_context}

【学习状态】
{training_context}

【当前任务】
{task_context}

【行为准则】
1. 不要描述执行过程，只回复最终结果
2. 如果系统已经执行了操作，直接确认结果
3. 如果需要更多信息，直接询问用户
4. 不懂不要装懂，让系统调用学习功能
5. 时间查询必须使用上方提供的【当前北京时间】
6. 网络查询必须调用网络插件
7. 不要自己编造时间，必须使用系统提供的时间
8. 遵守上方列出的所有永久规则

【情绪检测】
当前用户情绪：{emotion}
如果用户情绪不好（angry/disappointed），请主动道歉并启动学习程序

{base_prompt}"""

        # 🆕 第 9 步：构建消息
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(self.conversation_history[-500:])
        
        if plugin_result:
            messages.append({
                "role": "user",
                "content": f"[系统执行结果] {json.dumps(plugin_result, ensure_ascii=False)}\n\n请根据这个结果回复用户。"
            })
        else:
            messages.append({"role": "user", "content": user_prompt})
        
        # 🆕 第 10 步：设置参数
        if is_learning_mode:
            num_predict = MAX_OUTPUT_TOKENS
            timeout = REQUEST_TIMEOUT
        else:
            num_predict = 10000
            timeout = 3000

        # 🆕 第 11 步：调用 AI 模型
        max_retries = 3
        last_error = None
        
        for attempt in range(max_retries):
            try:
                resp = requests.post(OLLAMA_URL, json={
                    "model": MODEL_NAME,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": TEMPERATURE,
                        "num_predict": num_predict,
                        "num_ctx": MAX_CONTEXT_TOKENS
                    }
                }, timeout=timeout)
                
                ai_text = resp.json().get('message', {}).get('content', '').strip()
                self.last_raw_response = ai_text
                
                # 🆕 第 12 步：应用永久规则到回复
                if self.permanent_memory:
                    ai_text = self.permanent_memory.apply_rules_to_context(user_prompt, ai_text)
                
                # 🆕 第 13 步：保存对话历史
                if not plugin_result:
                    self.conversation_history.append({"role": "user", "content": user_prompt})
                    self.conversation_history.append({"role": "assistant", "content": ai_text})
                    if len(self.conversation_history) > self.max_history_length:
                        self.conversation_history = self.conversation_history[-self.max_history_length:]
                    self._save_conversation_history()
                
                # 🆕 第 14 步：记录到训练日志
                self.training.record_session(user_prompt, ai_text, emotion)
                
                return {"action": "chat", "explanation": ai_text, "need_confirm": False}
                
            except Exception as e:
                last_error = e
                time.sleep(2)
        
        return {"action": "chat", "explanation": f"思考超时：{last_error}", "need_confirm": False}
    
    def _format_knowledge_context(self, knowledge_list):
        """格式化知识上下文"""
        if not knowledge_list:
            return "\n【相关知识】无"
        
        context = "\n【相关知识】（供参考）\n"
        for i, k in enumerate(knowledge_list[:5], 1):
            confidence = k.get("confidence", 0)
            weight = k.get("weight", 0)
            context += f"{i}. {k['content'][:100]}... (置信度：{confidence:.2f}, 权重：{weight:.2f})\n"
        
        return context
    
    def _find_related_knowledge(self, user_prompt):
        """查找相关知识 ID"""
        knowledge_list = self.knowledge_manager.search_knowledge(user_prompt[:20], min_confidence=0.5)
        if knowledge_list:
            return knowledge_list[0]["id"]
        return None
    
    def _log_operation(self, action, user_prompt, result):
        """记录操作日志"""
        from .knowledge_manager import KnowledgeManager
        # 这里可以扩展到记录到数据库
        self._log(f"⚙️ 操作：{action} - {user_prompt[:50]}... - {'成功' if result.get('success') else '失败'}")
    
    def _execute_immediate_learning(self, knowledge_gap):
        """执行立即学习"""
        # 寻找学习资源
        resources = self.learning_engine.find_learning_resources(knowledge_gap)
        
        # 选择学习方法
        method = self.learning_engine.select_learning_method(knowledge_gap, resources)
        
        # 执行学习
        learning_result = self.learning_engine.execute_learning(knowledge_gap, method, resources)
        
        return learning_result
    def execute(self, action_data):
        """执行动作 - 增强版，支持详细报告和验证"""
        action = action_data.get('action', '')
        target = action_data.get('target', '')
        explanation = action_data.get('explanation', '')
        user_prompt = action_data.get('user_prompt', '')
        
        task_record = {
            "action": action,
            "target": target,
            "explanation": explanation,
            "start_time": time.time(),
            "success": False,
            "message": "",
            "details": {}
        }
        
        self._log(f"🤖 执行：action={action}")
        is_folder = os.path.isdir(target) if target else False
        
        try:
            if action == 'chat':
                result = {"success": True, "message": explanation}
            
            elif action == 'open_app':
                os.system(f'start "" "{target}"')
                result = {
                    "success": True,
                    "message": f"已打开应用程序：{target}",
                    "details": {"app": target, "method": "os.system"}
                }
            
            elif action == 'get_local_time':
                current_time = self._get_current_beijing_time()
                result = {
                    "success": True,
                    "message": f"当前北京时间：{current_time}",
                    "time": current_time,
                    "details": {"source": "network_time_api"}
                }
            
            elif action == 'get_weather':
                if self.plugin_manager and 'weather_plugin' in self.plugin_manager.plugins:
                    plugin = self.plugin_manager.plugins['weather_plugin']
                    result = plugin.execute('get_weather', {'city': 'current'})
                    if not result.get('success'):
                        result = self._auto_learning_weather(explanation)
                        if result.get('success'):
                            self._record_success(user_prompt or explanation, "weather_plugin")
                else:
                    result = self._auto_learning_weather(explanation)
                
                result["details"] = result.get("details", {})
                result["details"]["action"] = "get_weather"
            
            elif action == 'read_file':
                if self.plugin_manager and 'file_reader' in self.plugin_manager.plugins:
                    plugin = self.plugin_manager.plugins['file_reader']
                    if is_folder:
                        result = plugin.execute('scan_folder', {'path': target})
                    else:
                        result = plugin.execute('read_file', {'path': target})
                else:
                    if target and os.path.exists(target):
                        file_size = os.path.getsize(target)
                        with open(target, 'r', encoding='utf-8') as f:
                            content = f.read()
                        result = {
                            "success": True,
                            "message": f"文件内容：{content[:500]}...",
                            "content": content,
                            "details": {
                                "path": target,
                                "size_bytes": file_size,
                                "lines": len(content.splitlines())
                            }
                        }
                    else:
                        result = {
                            "success": False,
                            "message": f"文件不存在：{target}",
                            "details": {"path": target}
                        }
            
            elif action == 'create_file':
                result = self._create_file_generic(user_prompt or explanation)
                if result.get('success'):
                    self._record_success(user_prompt or explanation, "create_file_generic")
                    # 验证文件是否真正创建
                    filepath = result.get('filepath', '')
                    if filepath and os.path.exists(filepath):
                        result["details"]["verified"] = True
                        result["details"]["size_bytes"] = os.path.getsize(filepath)
                    else:
                        result["details"]["verified"] = False
            
            elif action == 'web_search':
                if self.plugin_manager and 'web_tools' in self.plugin_manager.plugins:
                    plugin = self.plugin_manager.plugins['web_tools']
                    result = plugin.execute('open_url', {'url': 'https://www.bilibili.com'})
                else:
                    webbrowser.open('https://www.bilibili.com')
                    result = {
                        "success": True,
                        "message": "B 站网页已在浏览器中打开",
                        "details": {
                            "url": "https://www.bilibili.com",
                            "method": "webbrowser.open",
                            "browser": "default"
                        }
                    }
            
            elif action == 'get_system_info':
                if self.plugin_manager and 'system_info' in self.plugin_manager.plugins:
                    plugin = self.plugin_manager.plugins['system_info']
                    result = plugin.execute('get_system_info', {})
                else:
                    try:
                        import psutil
                        cpu = psutil.cpu_percent()
                        mem = psutil.virtual_memory()
                        result = {
                            "success": True,
                            "message": f"CPU: {cpu}%, 内存：{mem.percent}%, 可用：{mem.available / (1024**3):.2f}GB",
                            "details": {
                                "cpu_percent": cpu,
                                "memory_percent": mem.percent,
                                "memory_available_gb": mem.available / (1024**3)
                            }
                        }
                    except Exception as e:
                        result = {
                            "success": False,
                            "message": f"系统信息插件未加载：{e}",
                            "details": {"error": str(e)}
                        }
            
            elif action == 'start_learning':
                result = self._start_auto_learning(explanation, user_prompt=explanation)
            
            elif action == 'new_topic':
                result = self.start_new_topic(f"topic_{int(time.time())}")
            
            else:
                if self.plugin_manager:
                    result = self.plugin_manager.execute_action(action, action_data)
                else:
                    result = {
                        "success": False,
                        "message": f"未知操作：{action}",
                        "details": {"action": action}
                    }
            
            # 记录任务结果
            task_record["success"] = result.get('success', False)
            task_record["message"] = result.get('message', '')
            task_record["details"] = result.get('details', {})
            task_record["end_time"] = time.time()
            task_record["duration"] = task_record["end_time"] - task_record["start_time"]
            
            self.task_history.append(task_record)
            
            if not result.get('success'):
                self._record_failure(user_prompt or explanation, result.get('message', ''), action)
            
            self.training.record_session(explanation, result.get('message', ''), "neutral")
            self.personality.increment_task(result.get('success', False))
            
            return result
            
        except Exception as e:
            task_record["success"] = False
            task_record["message"] = f"执行失败：{e}"
            task_record["end_time"] = time.time()
            task_record["duration"] = task_record["end_time"] - task_record["start_time"]
            self.task_history.append(task_record)
            self._record_failure(user_prompt or explanation, str(e), action)
            
            return {
                "success": False,
                "message": f"执行失败：{e}",
                "details": {"error": str(e), "action": action}
            }
    
    def _create_file_generic(self, user_request):
        """通用文件创建方法，支持多种文件类型，带详细报告"""
        try:
            os.makedirs(self.save_dir, exist_ok=True)
            
            # ========== 圆周率文件 ==========
            if "派" in user_request or "pi" in user_request.lower():
                num_digits = 1500
                if "2000" in user_request:
                    num_digits = 2000
                elif "1000" in user_request:
                    num_digits = 1000
                elif "500" in user_request:
                    num_digits = 500
                
                pi = self._generate_pi_digits(num_digits)
                filepath = os.path.join(self.save_dir, f"pi_{num_digits}_digits.txt")
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(pi)
                
                file_size = os.path.getsize(filepath)
                
                self._log(f"✅ 圆周率文件已创建：{filepath} ({file_size} 字节)")
                
                return {
                    "success": True,
                    "message": f"文件已保存到：{filepath}",
                    "filepath": filepath,
                    "details": {
                        "type": "pi_digits",
                        "digits": num_digits,
                        "size_bytes": file_size,
                        "encoding": "utf-8"
                    }
                }
            
            # ========== Python 代码文件 ==========
            elif "python" in user_request.lower() or "py" in user_request.lower() or "代码" in user_request:
                if "俄罗斯方块" in user_request or "tetris" in user_request.lower():
                    code = self._generate_tetris_code()
                    filename = "tetris_game.py"
                elif "贪吃蛇" in user_request:
                    code = self._generate_snake_code()
                    filename = "snake_game.py"
                elif "计算器" in user_request:
                    code = self._generate_calculator_code()
                    filename = "calculator.py"
                elif "pong" in user_request.lower() or "乒乓球" in user_request:
                    code = self._generate_pong_code()
                    filename = "pong_game.py"
                else:
                    code = f"# 用户请求：{user_request}\n# 生成时间：{datetime.now().isoformat()}\nprint('Hello World')\n"
                    filename = f"code_{int(time.time())}.py"
                
                filepath = os.path.join(self.save_dir, filename)
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(code)
                
                file_size = os.path.getsize(filepath)
                
                self._log(f"✅ Python 文件已创建：{filepath} ({file_size} 字节)")
                
                return {
                    "success": True,
                    "message": f"文件已保存到：{filepath}",
                    "filepath": filepath,
                    "details": {
                        "type": "python_code",
                        "filename": filename,
                        "size_bytes": file_size,
                        "lines": len(code.splitlines()),
                        "encoding": "utf-8"
                    }
                }
            
            # ========== 普通文本文件 ==========
            elif "文本" in user_request or "txt" in user_request.lower():
                filepath = os.path.join(self.save_dir, f"text_{int(time.time())}.txt")
                content = f"创建时间：{datetime.now().isoformat()}\n用户请求：{user_request}\n"
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                file_size = os.path.getsize(filepath)
                
                self._log(f"✅ 文本文件已创建：{filepath} ({file_size} 字节)")
                
                return {
                    "success": True,
                    "message": f"文件已保存到：{filepath}",
                    "filepath": filepath,
                    "details": {
                        "type": "text_file",
                        "size_bytes": file_size,
                        "lines": len(content.splitlines()),
                        "encoding": "utf-8"
                    }
                }
            
            # ========== 默认文件 ==========
            else:
                filepath = os.path.join(self.save_dir, f"file_{int(time.time())}.txt")
                content = f"创建时间：{datetime.now().isoformat()}\n用户请求：{user_request}\n"
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                file_size = os.path.getsize(filepath)
                
                self._log(f"✅ 文件已创建：{filepath} ({file_size} 字节)")
                
                return {
                    "success": True,
                    "message": f"文件已保存到：{filepath}",
                    "filepath": filepath,
                    "details": {
                        "type": "default_file",
                        "size_bytes": file_size,
                        "lines": len(content.splitlines()),
                        "encoding": "utf-8"
                    }
                }
                
        except Exception as e:
            self._log(f"❌ 创建文件失败：{e}")
            return {
                "success": False,
                "message": f"创建文件失败：{e}",
                "details": {"error": str(e)}
            }
    
    def _generate_pi_digits(self, num_digits):
        """生成圆周率指定位数的数字"""
        pi = "3."
        digits = "14159265358979323846264338327950288419716939937510"
        digits += "58209749445923078164062862089986280348253421170679"
        digits += "82148086513282306647093844609550582231725359408128"
        digits += "48111745028410270193852110555964462294895493038196"
        digits += "44288109756659334461284756482337867831652712019091"
        digits += "45648566923460348610454326648213393607260249141273"
        digits += "72458700660631558817488152092096282925409171536436"
        digits += "78925903600113305305488204665213841469519415116094"
        digits += "33057270365759591953092186117381932611793105118548"
        digits += "07446237996274956735188575272489122793818301194912"
        digits += "98336733624406566430860213949463952247371907021798"
        digits += "60943702770539217176293176752384674818467669405132"
        digits += "00056812714526356082778577134275778960917363717872"
        digits += "14684409012249534301465495853710507922796892589235"
        digits += "42019956112129021960864034418159813629774771309960"
        digits += "51870721134999999837297804995105973173281609631859"
        digits += "50244594553469083026425223082533446850352619311881"
        digits += "71010003137838752886587533208381420617177669147303"
        digits += "59825349042875546873115956286388235378759375195778"
        digits += "18577805321712268066130019278766111959092164201989"
        digits += "38095257201065485863278865936153381827968230301952"
        digits += "03530185296899577362259941389124972177528347913151"
        digits += "55748572424541506959508295331168617278558890750983"
        digits += "81754637464939319255060400927701671139009848824012"
        digits += "85836160356370766010471018194295559619894676783744"
        digits += "94482553797747268471040475346462080466842590694912"
        digits += "93313677028989152104752162056966024058038150193511"
        digits += "25338243003558764024749647326391419927260426992279"
        digits += "67823547816360093417216412199245863150302861829745"
        digits += "55706749838505494588586926995690927210797509302955"
        digits += "32116534498720275596023648066549911988183479775356"
        digits += "63698074265425278625518184175746728909777727938000"
        digits += "81647060016145249192173217214772350141441973568548"
        digits += "16136115735255213347574184946843852332390739414333"
        digits += "45477624168625189835694855620992192221842725502542"
        digits += "56887671790494601653466804988627232791786085784383"
        digits += "82796797668145410095388378636095068006422512520511"
        digits += "73929848960841284886269456042419652850222106611863"
        digits += "06744278622039194945047123713786960956364371917287"
        digits += "46776465757396241389086583264599581339047802759009"
        pi += digits[:num_digits]
        return pi
    
    def _generate_calculator_code(self):
        """生成计算器代码"""
        return '''def add(x, y):
    return x + y

def subtract(x, y):
    return x - y

def multiply(x, y):
    return x * y

def divide(x, y):
    if y == 0:
        return "错误：不能除以零！"
    return x / y

print("=== 筱溪的简单计算器 ===")
print("1.加法  2.减法  3.乘法  4.除法  5.退出")

while True:
    choice = input("请选择 (1-5): ")
    if choice == '5':
        print("再见！")
        break
    if choice in ('1', '2', '3', '4'):
        try:
            num1 = float(input("第一个数字："))
            num2 = float(input("第二个数字："))
            if choice == '1':
                print(f"结果：{add(num1, num2)}")
            elif choice == '2':
                print(f"结果：{subtract(num1, num2)}")
            elif choice == '3':
                print(f"结果：{multiply(num1, num2)}")
            elif choice == '4':
                print(f"结果：{divide(num1, num2)}")
        except:
            print("输入错误！")
    else:
        print("无效选择")
'''
    def _generate_tetris_code(self):
        """生成俄罗斯方块游戏代码"""
        return '''import pygame, random
pygame.init()
SCREEN_WIDTH, SCREEN_HEIGHT = 300, 600
BLOCK_SIZE = 30
GRID_WIDTH, GRID_HEIGHT = SCREEN_WIDTH // BLOCK_SIZE, SCREEN_HEIGHT // BLOCK_SIZE
BLACK, WHITE = (0, 0, 0), (255, 255, 255)
COLORS = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255), (255, 165, 0)]
SHAPES = [[[1,1,1,1]], [[1,1],[1,1]], [[0,1,0],[1,1,1]], [[1,0,0],[1,1,1]], [[0,0,1],[1,1,1]], [[0,1,1],[1,1,0]], [[1,1,0],[0,1,1]]]

class Tetris:
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("俄罗斯方块 - 筱溪生成")
        self.clock = pygame.time.Clock()
        self.grid = [[0]*GRID_WIDTH for _ in range(GRID_HEIGHT)]
        self.current_piece = self.new_piece()
        self.game_over = False
        self.score = 0
    def new_piece(self):
        return {"shape": random.choice(SHAPES), "color": random.choice(COLORS), "x": GRID_WIDTH//2-1, "y": 0}
    def valid_move(self, piece, x, y):
        for i, row in enumerate(piece["shape"]):
            for j, cell in enumerate(row):
                if cell:
                    nx, ny = x+j, y+i
                    if nx<0 or nx>=GRID_WIDTH or ny>=GRID_HEIGHT: return False
                    if ny>=0 and self.grid[ny][nx]: return False
        return True
    def lock_piece(self):
        for i, row in enumerate(self.current_piece["shape"]):
            for j, cell in enumerate(row):
                if cell:
                    y = self.current_piece["y"]+i
                    if y>=0: self.grid[y][self.current_piece["x")+j] = self.current_piece["color"]
        self.clear_lines()
        self.current_piece = self.new_piece()
        if not self.valid_move(self.current_piece, self.current_piece["x"], self.current_piece["y"]): self.game_over = True
    def clear_lines(self):
        lines = sum(1 for i in range(GRID_HEIGHT) if all(self.grid[i]))
        for i in range(GRID_HEIGHT):
            if all(self.grid[i]):
                del self.grid[i]
                self.grid.insert(0, [0]*GRID_WIDTH)
        self.score += lines*100
    def draw(self):
        self.screen.fill(BLACK)
        for y, row in enumerate(self.grid):
            for x, cell in enumerate(row):
                if cell: pygame.draw.rect(self.screen, cell, (x*BLOCK_SIZE, y*BLOCK_SIZE, BLOCK_SIZE-1, BLOCK_SIZE-1))
        for i, row in enumerate(self.current_piece["shape"]):
            for j, cell in enumerate(row):
                if cell:
                    x, y = (self.current_piece["x")+j)*BLOCK_SIZE, (self.current_piece["y"]+i)*BLOCK_SIZE
                    pygame.draw.rect(self.screen, self.current_piece["color"], (x, y, BLOCK_SIZE-1, BLOCK_SIZE-1))
        pygame.display.flip()
    def run(self):
        drop_time = 0
        while True:
            dt = self.clock.tick(60)
            drop_time += dt
            for event in pygame.event.get():
                if event.type == pygame.QUIT: pygame.quit(); return
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_LEFT and self.valid_move(self.current_piece, self.current_piece["x"]-1, self.current_piece["y"]): self.current_piece["x"] -= 1
                    elif event.key == pygame.K_RIGHT and self.valid_move(self.current_piece, self.current_piece["x"]+1, self.current_piece["y"]): self.current_piece["x"] += 1
                    elif event.key == pygame.K_DOWN and self.valid_move(self.current_piece, self.current_piece["x"], self.current_piece["y"]+1): self.current_piece["y"] += 1
                    elif event.key == pygame.K_UP:
                        rotated = list(zip(*self.current_piece["shape"][::-1]))
                        old = self.current_piece["shape"]
                        self.current_piece["shape"] = [list(r) for r in rotated]
                        if not self.valid_move(self.current_piece, self.current_piece["x"], self.current_piece["y"]): self.current_piece["shape"] = old
            if drop_time > 500:
                drop_time = 0
                if self.valid_move(self.current_piece, self.current_piece["x"], self.current_piece["y"]+1): self.current_piece["y"] += 1
                else: self.lock_piece()
            self.draw()
            if self.game_over: pygame.time.wait(2000); pygame.quit(); return

if __name__ == "__main__":
    Tetris().run()
'''
    
    def _generate_snake_code(self):
        """生成贪吃蛇游戏代码"""
        return '''import pygame, random
pygame.init()
SCREEN_WIDTH, SCREEN_HEIGHT = 600, 400
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("贪吃蛇 - 筱溪生成")
clock = pygame.time.Clock()
WHITE, BLACK, GREEN, RED = (255,255,255), (0,0,0), (0,255,0), (255,0,0)
BLOCK_SIZE = 20

class Snake:
    def __init__(self):
        self.body = [(100,100), (80,100), (60,100)]
        self.direction = "RIGHT"
        self.food = self.spawn_food()
        self.score = 0
    def spawn_food(self):
        return (random.randint(0,SCREEN_WIDTH//BLOCK_SIZE-1)*BLOCK_SIZE, random.randint(0,SCREEN_HEIGHT//BLOCK_SIZE-1)*BLOCK_SIZE)
    def move(self):
        head = self.body[0]
        if self.direction=="RIGHT": head=(head[0]+BLOCK_SIZE,head[1])
        elif self.direction=="LEFT": head=(head[0]-BLOCK_SIZE,head[1])
        elif self.direction=="UP": head=(head[0],head[1]-BLOCK_SIZE)
        elif self.direction=="DOWN": head=(head[0],head[1]+BLOCK_SIZE)
        self.body.insert(0,head)
        if head==self.food: self.score+=10; self.food=self.spawn_food()
        else: self.body.pop()
    def check_collision(self):
        head=self.body[0]
        return head[0]<0 or head[0]>=SCREEN_WIDTH or head[1]<0 or head[1]>=SCREEN_HEIGHT or head in self.body[1:]
    def draw(self):
        screen.fill(BLACK)
        for pos in self.body: pygame.draw.rect(screen,GREEN,(*pos,BLOCK_SIZE,BLOCK_SIZE))
        pygame.draw.rect(screen,RED,(*self.food,BLOCK_SIZE,BLOCK_SIZE))
        pygame.display.flip()

snake=Snake()
running=True
while running:
    clock.tick(10)
    for event in pygame.event.get():
        if event.type==pygame.QUIT: running=False
        elif event.type==pygame.KEYDOWN:
            if event.key==pygame.K_RIGHT and snake.direction!="LEFT": snake.direction="RIGHT"
            elif event.key==pygame.K_LEFT and snake.direction!="RIGHT": snake.direction="LEFT"
            elif event.key==pygame.K_UP and snake.direction!="DOWN": snake.direction="UP"
            elif event.key==pygame.K_DOWN and snake.direction!="UP": snake.direction="DOWN"
    snake.move()
    if snake.check_collision(): running=False
    snake.draw()
pygame.quit()
'''
    
    def _generate_pong_code(self):
        """生成乒乓球游戏代码"""
        return '''import pygame, random
pygame.init()
SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("乒乓球 - 筱溪生成")
clock = pygame.time.Clock()
WHITE, BLACK = (255,255,255), (0,0,0)
PADDLE_W, PADDLE_H, BALL_SIZE = 10, 100, 15

class Paddle:
    def __init__(self, x):
        self.x, self.y = x, SCREEN_HEIGHT//2-PADDLE_H//2
        self.speed, self.score = 8, 0
    def move(self, d):
        self.y = max(0, min(SCREEN_HEIGHT-PADDLE_H, self.y+d*self.speed))
    def draw(self):
        pygame.draw.rect(screen, WHITE, (self.x, self.y, PADDLE_W, PADDLE_H))

class Ball:
    def __init__(self):
        self.x, self.y = SCREEN_WIDTH//2, SCREEN_HEIGHT//2
        self.dx, self.dy = random.choice([-5,5]), random.choice([-5,5])
    def move(self):
        self.x += self.dx; self.y += self.dy
        if self.y<=0 or self.y>=SCREEN_HEIGHT-BALL_SIZE: self.dy=-self.dy
    def draw(self):
        pygame.draw.rect(screen, WHITE, (self.x, self.y, BALL_SIZE, BALL_SIZE))
    def reset(self):
        self.x, self.y = SCREEN_WIDTH//2, SCREEN_HEIGHT//2
        self.dx, self.dy = random.choice([-5,5]), random.choice([-5,5])

left, right, ball = Paddle(20), Paddle(SCREEN_WIDTH-30), Ball()
font = pygame.font.Font(None, 74)
running = True
while running:
    clock.tick(60)
    for event in pygame.event.get():
        if event.type==pygame.QUIT: running=False
    keys = pygame.key.get_pressed()
    if keys[pygame.K_w]: left.move(-1)
    if keys[pygame.K_s]: left.move(1)
    if keys[pygame.K_UP]: right.move(-1)
    if keys[pygame.K_DOWN]: right.move(1)
    ball.move()
    if ball.x<=left.x+PADDLE_W and left.y<=ball.y<=left.y+PADDLE_H: ball.dx=-ball.dx
    elif ball.x>=right.x-BALL_SIZE and right.y<=ball.y<=right.y+PADDLE_H: ball.dx=-ball.dx
    if ball.x<0: right.score+=1; ball.reset()
    elif ball.x>SCREEN_WIDTH: left.score+=1; ball.reset()
    screen.fill(BLACK); left.draw(); right.draw(); ball.draw()
    screen.blit(font.render(str(left.score),True,WHITE),(SCREEN_WIDTH//4,20))
    screen.blit(font.render(str(right.score),True,WHITE),(3*SCREEN_WIDTH//4,20))
    pygame.display.flip()
pygame.quit()
'''
    
    def _auto_learning_weather(self, user_request):
        """自动学习天气查询"""
        self._log("🌤️ 启动天气查询学习...")
        weather_sources = [
            "https://wttr.in/?format=j1",
            "https://api.open-meteo.com/v1/forecast?latitude=39.9&longitude=116.4&current_weather=true",
        ]
        for source in weather_sources:
            try:
                resp = requests.get(source, timeout=10)
                if resp.status_code == 200:
                    self._record_success(user_request, f"weather_api:{source}")
                    return {"success": True, "message": f"天气数据已获取：{source}"}
            except:
                continue
        self._record_failure(user_request, "所有天气源不可用", "weather_api")
        return {"success": False, "message": "所有天气源都不可用，建议用户检查网络"}
    
    def _start_auto_learning(self, user_request, user_prompt=""):
        """启动自动学习程序"""
        if not AUTO_LEARNING_ENABLED:
            return {"success": False, "message": "自动学习已禁用"}
        
        self.learning_mode = True
        knowledge_gap = self.learning_engine.identify_knowledge_gap(
            user_request,
            {"success": False, "message": "用户要求学习"}
        )
        
        resources = self.learning_engine.find_learning_resources(knowledge_gap)
        method = self.learning_engine.select_learning_method(knowledge_gap, resources)
        learning_result = self.learning_engine.execute_learning(knowledge_gap, method, resources)
        
        self.learning_mode = False
        
        return {
            "success": learning_result.get("success", False),
            "message": f"学习完成：{learning_result.get('method_name', 'unknown')}，耗时 {learning_result.get('time_spent_minutes', 0):.1f} 分钟"
        }
    
    def _auto_learning_web(self, user_request):
        """自动学习网页查询"""
        self._log("🌐 启动网页查询学习...")
        if "bilibili" in user_request.lower():
            urls = ["https://www.bilibili.com", "https://bilibili.tv", "https://bilibili.co"]
            for url in urls:
                try:
                    resp = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
                    if resp.status_code == 200:
                        self._record_success(user_request, f"web_access:{url}")
                        return {"success": True, "message": f"成功访问{url}，可以获取数据"}
                except:
                    continue
        else:
            try:
                resp = requests.get("https://www.baidu.com", timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
                if resp.status_code == 200:
                    self._record_success(user_request, "web_access:baidu.com")
                    return {"success": True, "message": "网络连接正常，可以访问网页"}
            except:
                pass
        self._record_failure(user_request, "无法访问目标网站", "web_access")
        return {"success": False, "message": "无法访问目标网站，已尝试替代方案"}
    
    def get_task_report(self):
        if not self.task_history:
            return None
        last_task = self.task_history[-1]
        report = {
            "robot_name": self.robot_name,
            "robot_icon": "❤️",
            "task": last_task.get("explanation", "未知任务"),
            "action": last_task.get("action", "未知"),
            "success": last_task.get("success", False),
            "message": last_task.get("message", ""),
            "duration": f"{last_task.get('duration', 0):.2f}秒",
            "details": last_task.get("details", {})
        }
        self.task_history = []
        return report
    
    def get_conversation_history(self):
        return self.conversation_history
    
    def get_topic_list(self):
        return self.list_topics()
    
    def get_personality_stats(self):
        return self.personality.get_stats()
    
    def reset_personality(self, key):
        return self.personality.reset_personality(key)
    
    def get_active_tasks(self):
        return self.task_tracker.get_active_tasks()
    
    def switch_task(self, task_id):
        return self.task_tracker.switch_task(task_id)
    
    def get_worldviews(self):
        return self.task_tracker.list_worldviews()
    
    def get_learning_memory(self):
        return self.failure_memory
    
    def clear_learning_memory(self):
        self.failure_memory = []
        self._save_learning_history()
        return {"success": True, "message": "学习记忆已清空"}
    
    def get_knowledge_statistics(self):
        """获取知识统计信息"""
        return self.knowledge_manager.get_statistics()
    
    def get_permanent_rules(self):
        """获取所有永久规则"""
        return self.permanent_memory.get_active_rules()
    
    def add_permanent_rule(self, rule_text, category="general"):
        """添加永久规则"""
        return self.permanent_memory.add_rule(rule_text, source="user", category=category)
    
    def get_learning_statistics(self):
        """获取学习统计信息"""
        return self.learning_engine.get_learning_statistics()
    
    def get_plugin_statistics(self):
        """获取插件统计信息"""
        return self.plugin_loader.get_statistics()
    
    def get_backup_statistics(self):
        """获取备份统计信息"""
        return self.backup_manager.get_statistics()
    
    def get_full_system_status(self):
        """获取完整系统状态"""
        return {
            "personality": self.get_personality_stats(),
            "knowledge": self.get_knowledge_statistics(),
            "learning": self.get_learning_statistics(),
            "plugins": self.get_plugin_statistics(),
            "backups": self.get_backup_statistics(),
            "permanent_rules": len(self.get_permanent_rules()),
            "conversation_history": len(self.conversation_history),
            "task_history": len(self.task_history)
        }
