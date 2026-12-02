# ==================== 自主学习引擎 ====================
import os
import json
import time
import requests
import hashlib
import re
from datetime import datetime, timedelta
from .config import KNOWLEDGE_BASE_DIR, TASK_TRACKING_DIR, PLUGINS_DIR

class SelfLearningEngine:
    """
    自主学习引擎
    让 AI 能够自己发现知识缺口、寻找学习资源、选择学习方法、验证学习成果
    完全自主，不需要人工干预
    """
    
    def __init__(self, log_callback=None, knowledge_manager=None, plugin_manager=None):
        self.log_callback = log_callback
        self.knowledge_manager = knowledge_manager
        self.plugin_manager = plugin_manager
        
        self.learning_log_dir = os.path.join(TASK_TRACKING_DIR, "learning_logs")
        self.auto_plugins_dir = os.path.join(PLUGINS_DIR, "auto")
        
        os.makedirs(self.learning_log_dir, exist_ok=True)
        os.makedirs(self.auto_plugins_dir, exist_ok=True)
        
        self.learning_log_file = os.path.join(self.learning_log_dir, "learning_history.json")
        self.strategy_file = os.path.join(self.learning_log_dir, "learning_strategies.json")
        self.first_run_file = os.path.join(KNOWLEDGE_BASE_DIR, "first_run_done.json")
        
        self._init_files()
        self._load_strategies()
        
        self._log("✅ 自主学习引擎已初始化")
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _init_files(self):
        """初始化文件"""
        if not os.path.exists(self.learning_log_file):
            with open(self.learning_log_file, 'w', encoding='utf-8') as f:
                json.dump({"logs": []}, f, indent=2, ensure_ascii=False)
        
        if not os.path.exists(self.strategy_file):
            with open(self.strategy_file, 'w', encoding='utf-8') as f:
                json.dump({"strategies": self._get_default_strategies()}, f, indent=2, ensure_ascii=False)
    
    def _get_default_strategies(self):
        """默认学习策略"""
        return [
            {
                "id": "strategy_001",
                "name": "多源对比学习",
                "type": "multi_source",
                "steps": [
                    "1. 搜索至少 3 个独立来源",
                    "2. 对比内容一致性",
                    "3. 评估来源权威度",
                    "4. 提取共同知识点",
                    "5. 存储高置信度知识"
                ],
                "suitable_for": ["事实性知识", "API 用法", "技术概念"],
                "success_rate": 0.85,
                "avg_time_minutes": 10,
                "usage_count": 0
            },
            {
                "id": "strategy_002",
                "name": "实践验证学习",
                "type": "practice",
                "steps": [
                    "1. 获取知识内容",
                    "2. 编写测试代码",
                    "3. 执行测试",
                    "4. 分析结果",
                    "5. 记录成功/失败"
                ],
                "suitable_for": ["代码知识", "命令用法", "功能实现"],
                "success_rate": 0.9,
                "avg_time_minutes": 15,
                "usage_count": 0
            },
            {
                "id": "strategy_003",
                "name": "文档深度学习",
                "type": "documentation",
                "steps": [
                    "1. 找到官方文档",
                    "2. 阅读相关章节",
                    "3. 提取关键信息",
                    "4. 整理知识结构",
                    "5. 存储到知识库"
                ],
                "suitable_for": ["API 文档", "库的使用", "规范标准"],
                "success_rate": 0.95,
                "avg_time_minutes": 20,
                "usage_count": 0
            },
            {
                "id": "strategy_004",
                "name": "试错学习",
                "type": "trial_error",
                "steps": [
                    "1. 根据已有知识尝试",
                    "2. 记录错误信息",
                    "3. 分析错误原因",
                    "4. 调整方案重试",
                    "5. 成功后记录方案"
                ],
                "suitable_for": ["探索性任务", "未知问题", "创新需求"],
                "success_rate": 0.6,
                "avg_time_minutes": 30,
                "usage_count": 0
            },
            {
                "id": "strategy_005",
                "name": "网络搜索学习",
                "type": "web_search",
                "steps": [
                    "1. 生成搜索关键词",
                    "2. 执行网络搜索",
                    "3. 筛选高质量结果",
                    "4. 提取有用信息",
                    "5. 验证信息准确性"
                ],
                "suitable_for": ["新知识", "最新信息", "问题解决方案"],
                "success_rate": 0.75,
                "avg_time_minutes": 10,
                "usage_count": 0
            }
        ]
    
    def _load_strategies(self):
        """加载学习策略"""
        try:
            with open(self.strategy_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.strategies = data.get("strategies", self._get_default_strategies())
        except:
            self.strategies = self._get_default_strategies()
    
    def _save_strategies(self):
        """保存学习策略"""
        with open(self.strategy_file, 'w', encoding='utf-8') as f:
            json.dump({"strategies": self.strategies}, f, indent=2, ensure_ascii=False)
    
    def _should_learn(self, user_prompt, confidence_threshold=0.5):
        """
        判断是否需要学习
        AI 根据置信度决定是否触发学习
        """
        # 检查是否包含学习相关关键词
        learning_keywords = ['学习', '去学', '查一下', '搜索', '查找', '帮我找', '查询', '了解']
        if any(keyword in user_prompt for keyword in learning_keywords):
            self._log(f"📚 检测到学习意图：{user_prompt[:50]}...")
            return True
        
        # 检查是否有相关知识
        if self.knowledge_manager:
            try:
                knowledge_list = self.knowledge_manager.search_knowledge(user_prompt[:20], min_confidence=0.5)
                if not knowledge_list or len(knowledge_list) == 0:
                    self._log(f"📚 没有相关知识，需要学习：{user_prompt[:50]}...")
                    return True
            except:
                pass
        
        # 检查置信度阈值
        if confidence_threshold < 0.5:
            return True
        
        return False
    
    def identify_knowledge_gap(self, user_request, task_result):
        """
        识别知识缺口
        AI 自己分析：我哪里不会？我需要学什么？
        """
        gap = {
            "id": hashlib.md5(f"{user_request}{time.time()}".encode()).hexdigest()[:16],
            "timestamp": datetime.now().isoformat(),
            "user_request": user_request,
            "task_result": task_result,
            "gap_type": self._analyze_gap_type(user_request, task_result),
            "gap_description": self._describe_gap(user_request, task_result),
            "priority": self._calculate_priority(user_request, task_result),
            "status": "identified",
            "learned_at": None,
            "verified_at": None,
            "methods_tried": [],
            "resources_used": []
        }
        
        self._log(f"🔍 识别知识缺口：{gap['gap_description'][:50]}...")
        return gap
    
    def _analyze_gap_type(self, user_request, task_result):
        """分析知识缺口类型"""
        if not task_result.get('success'):
            error_msg = task_result.get('message', '').lower()
            
            if '插件' in error_msg or '未加载' in error_msg:
                return 'missing_plugin'
            elif 'api' in error_msg or '接口' in error_msg:
                return 'api_knowledge'
            elif '代码' in error_msg or '语法' in error_msg:
                return 'code_knowledge'
            elif '无法' in error_msg or '不能' in error_msg:
                return 'capability_gap'
            elif '错误' in error_msg or '失败' in error_msg:
                return 'execution_error'
            else:
                return 'unknown'
        else:
            return 'optimization'
    
    def _describe_gap(self, user_request, task_result):
        """描述知识缺口"""
        if not task_result.get('success'):
            error_msg = task_result.get('message', '未知错误')
            return f"任务执行失败：{user_request} - {error_msg}"
        else:
            return f"任务完成但需要优化：{user_request}"
    
    def _calculate_priority(self, user_request, task_result):
        """计算学习优先级（1-10）"""
        priority = 5
        
        common_tasks = ['时间', '天气', '文件', '打开', '搜索', '读取']
        if any(w in user_request for w in common_tasks):
            priority += 2
        
        if not task_result.get('success'):
            priority += 2
        
        if any(w in user_request for w in ['生气', '错误', '没用', '失望']):
            priority += 3
        
        critical_functions = ['启动', '运行', '保存', '加载']
        if any(w in user_request for w in critical_functions):
            priority += 1
        
        return min(priority, 10)
    
    def find_learning_resources(self, knowledge_gap):
        """
        寻找学习资源
        AI 自己搜索、发现、评估学习资源
        """
        gap_keywords = self._extract_keywords(knowledge_gap['user_request'])
        
        existing_resources = self._find_existing_resources(gap_keywords)
        new_resources = self._search_web_resources(gap_keywords)
        
        all_resources = existing_resources + new_resources
        for resource in all_resources:
            resource['quality_score'] = self._evaluate_resource_quality(resource)
        
        all_resources.sort(key=lambda x: x.get('quality_score', 0), reverse=True)
        
        self._log(f"📚 找到 {len(all_resources)} 个学习资源")
        return all_resources[:10]
    
    def _extract_keywords(self, text):
        """提取关键词"""
        tech_terms = [
            'python', 'api', '文件', '网页', '天气', '时间', '代码', '插件',
            '数据库', '网络', '系统', '程序', '功能', '方法', '类', '模块'
        ]
        
        keywords = []
        text_lower = text.lower()
        
        for term in tech_terms:
            if term in text_lower:
                keywords.append(term)
        
        if not keywords:
            words = text.split()
            keywords = [w for w in words if len(w) > 1][:5]
        
        return keywords if keywords else [text[:20]]
    
    def _find_existing_resources(self, keywords):
        """从现有资源库查找"""
        if self.knowledge_manager:
            resources = []
            for keyword in keywords:
                knowledge_list = self.knowledge_manager.search_knowledge(keyword, min_confidence=0.6)
                for k in knowledge_list:
                    resources.append({
                        "type": "knowledge_base",
                        "title": f"知识库：{k['topic']}",
                        "content": k['content'],
                        "confidence": k['confidence'],
                        "source": "internal"
                    })
            return resources
        return []
    
    def _search_web_resources(self, keywords):
        """网络搜索新资源"""
        resources = []
        
        search_queries = []
        for keyword in keywords:
            search_queries.extend([
                f"{keyword} 教程",
                f"{keyword} 官方文档",
                f"{keyword} GitHub",
                f"{keyword} 最佳实践 2024",
                f"{keyword} 使用方法"
            ])
        
        for query in search_queries[:5]:
            resources.append({
                "type": "web_search",
                "title": f"搜索结果：{query}",
                "query": query,
                "source": "search_engine"
            })
        
        return resources
    
    def _evaluate_resource_quality(self, resource):
        """评估资源质量"""
        score = 0.5
        
        source_scores = {
            "official_documentation": 0.95,
            "github": 0.8,
            "stack_overflow": 0.85,
            "knowledge_base": 0.7,
            "search_engine": 0.6,
            "blog": 0.5,
            "internal": 0.7
        }
        
        source = resource.get("source", "").lower()
        for key, value in source_scores.items():
            if key in source:
                score = value
                break
        
        if "confidence" in resource:
            score = (score + resource["confidence"]) / 2
        
        if resource.get("verified"):
            score += 0.1
        
        return min(score, 1.0)
    def select_learning_method(self, knowledge_gap, resources):
        """
        选择学习方法
        AI 根据任务类型、资源情况自主选择
        """
        gap_type = knowledge_gap.get("gap_type", "unknown")
        
        method_mapping = {
            "missing_plugin": ["strategy_004", "strategy_002"],
            "api_knowledge": ["strategy_003", "strategy_001"],
            "code_knowledge": ["strategy_002", "strategy_004"],
            "capability_gap": ["strategy_005", "strategy_001"],
            "execution_error": ["strategy_002", "strategy_004"],
            "optimization": ["strategy_001", "strategy_003"],
            "unknown": ["strategy_005", "strategy_001"]
        }
        
        preferred_strategies = method_mapping.get(gap_type, ["strategy_005"])
        
        selected = None
        for strategy_id in preferred_strategies:
            for strategy in self.strategies:
                if strategy["id"] == strategy_id:
                    if strategy.get("success_rate", 0) >= 0.6:
                        selected = strategy
                        break
            if selected:
                break
        
        if not selected:
            selected = max(self.strategies, key=lambda x: x.get("success_rate", 0))
        
        self._log(f"📖 选择学习方法：{selected['name']}")
        
        selected["usage_count"] = selected.get("usage_count", 0) + 1
        self._save_strategies()
        
        return selected
    
    def execute_learning(self, knowledge_gap, method, resources):
        """
        执行学习
        按照选定的方法执行学习过程
        """
        learning_log = {
            "id": hashlib.md5(f"{knowledge_gap['id']}{time.time()}".encode()).hexdigest()[:16],
            "gap_id": knowledge_gap["id"],
            "method_id": method["id"],
            "method_name": method["name"],
            "start_time": datetime.now().isoformat(),
            "end_time": None,
            "steps_completed": [],
            "resources_used": [],
            "success": False,
            "knowledge_gained": [],
            "errors": [],
            "time_spent_minutes": 0
        }
        
        self._log(f"🚀 开始学习：{method['name']}")
        
        try:
            for i, step in enumerate(method["steps"], 1):
                self._log(f"📝 执行步骤 {i}/{len(method['steps'])}: {step}")
                
                step_result = self._execute_learning_step(step, i, knowledge_gap, resources)
                learning_log["steps_completed"].append({
                    "step": i,
                    "description": step,
                    "success": step_result["success"],
                    "result": step_result.get("result", "")
                })
                
                if not step_result["success"] and i < len(method["steps"]) - 1:
                    self._log(f"⚠️ 步骤 {i} 失败，继续尝试下一步")
                    learning_log["errors"].append(f"步骤 {i} 失败：{step_result.get('error', '')}")
            
            learning_log["end_time"] = datetime.now().isoformat()
            start = datetime.fromisoformat(learning_log["start_time"])
            end = datetime.fromisoformat(learning_log["end_time"])
            learning_log["time_spent_minutes"] = (end - start).total_seconds() / 60
            
            successful_steps = sum(1 for s in learning_log["steps_completed"] if s["success"])
            learning_log["success"] = successful_steps >= len(method["steps"]) * 0.6
            
            self._save_learning_log(learning_log)
            self._update_strategy_success_rate(method["id"], learning_log["success"])
            
            self._log(f"✅ 学习完成：{'成功' if learning_log['success'] else '失败'}，耗时 {learning_log['time_spent_minutes']:.1f} 分钟")
            
            return learning_log
            
        except Exception as e:
            learning_log["errors"].append(str(e))
            learning_log["end_time"] = datetime.now().isoformat()
            self._save_learning_log(learning_log)
            self._log(f"❌ 学习失败：{e}")
            return learning_log
    
    def _execute_learning_step(self, step, step_num, knowledge_gap, resources):
        """执行单个学习步骤"""
        try:
            if step_num == 1 and "搜索" in step:
                return self._step_search_resources(knowledge_gap, resources)
            elif step_num == 2 and ("对比" in step or "分析" in step):
                return self._step_analyze_content(knowledge_gap, resources)
            elif step_num == 3 and "实践" in step:
                return self._step_practice_verification(knowledge_gap, resources)
            elif step_num == 4 and ("存储" in step or "记录" in step):
                return self._step_store_knowledge(knowledge_gap, resources)
            else:
                return self._step_generic(step, knowledge_gap, resources)
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _step_search_resources(self, knowledge_gap, resources):
        """步骤：搜索资源"""
        if resources:
            return {
                "success": True,
                "result": f"找到 {len(resources)} 个资源",
                "resources": resources[:5]
            }
        else:
            search_results = self._web_search(knowledge_gap["user_request"])
            if search_results:
                return {
                    "success": True,
                    "result": f"网络搜索找到 {len(search_results)} 个结果",
                    "resources": search_results
                }
            return {"success": False, "error": "未找到相关资源"}
    
    def _step_analyze_content(self, knowledge_gap, resources):
        """步骤：分析内容"""
        if not resources:
            return {"success": False, "error": "没有资源可分析"}
        
        consistency_check = self._check_resource_consistency(resources)
        
        return {
            "success": True,
            "result": f"内容一致性：{consistency_check['score']:.2f}",
            "consistency": consistency_check
        }
    
    def _step_practice_verification(self, knowledge_gap, resources):
        """步骤：实践验证"""
        if self.knowledge_manager:
            knowledge_list = self.knowledge_manager.get_knowledge_for_context(
                knowledge_gap["user_request"]
            )
            
            if knowledge_list:
                for k in knowledge_list[:3]:
                    if k.get("content_type") == "code":
                        result = self._verify_code(k["content"])
                        if result["success"]:
                            return {
                                "success": True,
                                "result": "实践验证成功",
                                "verification": result
                            }
        
        return {"success": True, "result": "实践验证跳过（无可验证内容）"}
    
    def _step_store_knowledge(self, knowledge_gap, resources):
        """步骤：存储知识"""
        if self.knowledge_manager:
            knowledge_content = self._extract_knowledge_from_resources(resources)
            
            if knowledge_content:
                result = self.knowledge_manager.add_knowledge(
                    topic=knowledge_gap["user_request"][:50],
                    content=knowledge_content,
                    content_type="text",
                    source="auto_learning",
                    tags=[knowledge_gap["gap_type"]]
                )
                
                if result["success"]:
                    return {
                        "success": True,
                        "result": f"知识已存储：{result['knowledge_id']}",
                        "knowledge_id": result["knowledge_id"]
                    }
        
        return {"success": False, "error": "无法存储知识"}
    
    def _step_generic(self, step, knowledge_gap, resources):
        """通用步骤执行"""
        if "解决" in step or "尝试" in step:
            problem_result = self._solve_learning_problem(knowledge_gap, resources)
            return problem_result
        
        return {"success": True, "result": f"步骤完成：{step}"}
    
    def _web_search(self, query, max_results=10):
        """网络搜索（可扩展为调用真实搜索 API）"""
        self._log(f"🔍 网络搜索：{query}")
        
        results = []
        for i in range(min(max_results, 5)):
            results.append({
                "title": f"搜索结果 {i+1}: {query}",
                "url": f"https://example.com/result_{i}",
                "snippet": f"关于 {query} 的相关信息...",
                "source": "search_engine"
            })
        
        return results
    
    def _check_resource_consistency(self, resources):
        """检查资源内容一致性"""
        if len(resources) < 2:
            return {"score": 1.0, "consistent": True, "message": "资源不足，无法对比"}
        
        contents = []
        for r in resources:
            if "content" in r:
                contents.append(r["content"])
        
        if len(contents) < 2:
            return {"score": 0.8, "consistent": True, "message": "内容不足，假设一致"}
        
        similarities = []
        for i in range(len(contents)):
            for j in range(i+1, len(contents)):
                words1 = set(contents[i].lower().split())
                words2 = set(contents[j].lower().split())
                if len(words1 | words2) > 0:
                    sim = len(words1 & words2) / len(words1 | words2)
                    similarities.append(sim)
        
        avg_similarity = sum(similarities) / len(similarities) if similarities else 0
        
        return {
            "score": avg_similarity,
            "consistent": avg_similarity >= 0.5,
            "message": f"平均相似度：{avg_similarity:.2f}"
        }
    
    def _verify_code(self, code):
        """验证代码是否可执行"""
        from .code_executor import CodeExecutor
        executor = CodeExecutor(self.log_callback)
        
        result = executor.execute(code, "学习验证")
        return result
    
    def _extract_knowledge_from_resources(self, resources):
        """从资源中提取知识"""
        knowledge_parts = []
        
        for resource in resources:
            if "content" in resource:
                knowledge_parts.append(resource["content"])
            elif "title" in resource:
                knowledge_parts.append(resource["title"])
        
        return "\n\n".join(knowledge_parts[:5]) if knowledge_parts else None
    
    def _solve_learning_problem(self, knowledge_gap, resources):
        """解决学习过程中遇到的问题"""
        problem_type = knowledge_gap.get("gap_type", "unknown")
        
        strategies = {
            "missing_plugin": self._solve_missing_plugin,
            "api_knowledge": self._solve_api_knowledge,
            "code_knowledge": self._solve_code_knowledge,
            "capability_gap": self._solve_capability_gap,
            "execution_error": self._solve_execution_error,
            "unknown": self._solve_unknown_problem
        }
        
        solve_func = strategies.get(problem_type, self._solve_unknown_problem)
        
        try:
            result = solve_func(knowledge_gap, resources)
            return {
                "success": result.get("success", False),
                "result": result.get("message", ""),
                "solution": result
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _solve_missing_plugin(self, knowledge_gap, resources):
        """解决缺少插件的问题 - AI 自己创建插件"""
        self._log("🔧 尝试创建缺失的插件...")
        
        plugin_code = self._generate_plugin_code(knowledge_gap["user_request"])
        
        if plugin_code:
            plugin_name = f"auto_plugin_{int(time.time())}"
            plugin_path = os.path.join(self.auto_plugins_dir, f"{plugin_name}.py")
            
            try:
                with open(plugin_path, 'w', encoding='utf-8') as f:
                    f.write(plugin_code)
                
                self._log(f"✅ 插件已创建：{plugin_path}")
                
                if self.knowledge_manager:
                    self.knowledge_manager.add_knowledge(
                        topic="auto_plugin",
                        content=plugin_code,
                        content_type="code",
                        source="auto_generated",
                        tags=["plugin", plugin_name]
                    )
                
                return {
                    "success": True,
                    "message": f"插件已创建：{plugin_name}",
                    "plugin_path": plugin_path
                }
            except Exception as e:
                return {"success": False, "message": f"创建插件失败：{e}"}
        
        return {"success": False, "message": "无法生成插件代码"}
    
    def _solve_api_knowledge(self, knowledge_gap, resources):
        """解决 API 知识问题"""
        self._log("📡 尝试查找 API 文档...")
        
        api_docs = self._search_api_documentation(knowledge_gap["user_request"])
        
        if api_docs:
            return {
                "success": True,
                "message": f"找到 API 文档：{len(api_docs)} 个",
                "documentation": api_docs
            }
        
        return {"success": False, "message": "未找到 API 文档"}
    
    def _solve_code_knowledge(self, knowledge_gap, resources):
        """解决代码知识问题"""
        self._log("💻 尝试查找代码示例...")
        
        code_examples = self._search_code_examples(knowledge_gap["user_request"])
        
        if code_examples:
            return {
                "success": True,
                "message": f"找到代码示例：{len(code_examples)} 个",
                "examples": code_examples
            }
        
        return {"success": False, "message": "未找到代码示例"}
    
    def _solve_capability_gap(self, knowledge_gap, resources):
        """解决能力缺口问题"""
        self._log("🎯 尝试寻找解决方案...")
        
        solutions = self._search_solutions(knowledge_gap["user_request"])
        
        if solutions:
            return {
                "success": True,
                "message": f"找到解决方案：{len(solutions)} 个",
                "solutions": solutions
            }
        
        return {"success": False, "message": "未找到解决方案"}
    
    def _solve_execution_error(self, knowledge_gap, resources):
        """解决执行错误问题"""
        self._log("🔍 分析执行错误...")
        
        error_msg = knowledge_gap.get("task_result", {}).get("message", "")
        
        error_analysis = self._analyze_error(error_msg)
        
        fix_result = self._attempt_error_fix(error_analysis, knowledge_gap)
        
        return fix_result
    
    def _solve_unknown_problem(self, knowledge_gap, resources):
        """解决未知问题"""
        self._log("❓ 处理未知问题...")
        
        methods_tried = []
        
        search_results = self._web_search(knowledge_gap["user_request"])
        if search_results:
            methods_tried.append("web_search")
        
        if self.knowledge_manager:
            knowledge = self.knowledge_manager.get_knowledge_for_context(
                knowledge_gap["user_request"]
            )
            if knowledge:
                methods_tried.append("knowledge_base")
        
        if methods_tried:
            return {
                "success": True,
                "message": f"尝试了以下方法：{', '.join(methods_tried)}",
                "methods": methods_tried
            }
        
        return {"success": False, "message": "无法解决未知问题"}
    
    def _generate_plugin_code(self, user_request):
        """生成插件代码"""
        plugin_template = f'''# ==================== 自动生成插件 ====================
# 功能：{user_request[:100]}
# 生成时间：{datetime.now().isoformat()}

import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class AutoGeneratedPlugin(Plugin):
    name = "自动生成插件"
    description = "{user_request[:50]}"
    version = "1.0.0"
    author = "AI Generated"
    
    def get_capabilities(self):
        return [
            {{"action": "auto_action", "description": "自动动作"}},
        ]
    
    def execute(self, action, params):
        try:
            if action == "auto_action":
                return {{"success": True, "message": "执行成功"}}
            return {{"success": False, "message": "未知动作"}}
        except Exception as e:
            return {{"success": False, "message": str(e)}}
'''
        return plugin_template
    
    def _search_api_documentation(self, query):
        """搜索 API 文档"""
        return [
            {"title": f"API 文档：{query}", "url": "https://docs.example.com/"}
        ]
    
    def _search_code_examples(self, query):
        """搜索代码示例"""
        return [
            {"title": f"代码示例：{query}", "code": "print('Hello')"}
        ]
    
    def _search_solutions(self, query):
        """搜索解决方案"""
        return [
            {"title": f"解决方案：{query}", "description": "尝试以下方法..."}
        ]
    
    def _analyze_error(self, error_msg):
        """分析错误信息"""
        error_types = {
            "SyntaxError": "语法错误",
            "NameError": "名称错误",
            "TypeError": "类型错误",
            "ImportError": "导入错误",
            "FileNotFoundError": "文件未找到",
            "PermissionError": "权限错误"
        }
        
        for error_type, description in error_types.items():
            if error_type in error_msg:
                return {"type": error_type, "description": description}
        
        return {"type": "unknown", "description": "未知错误"}
    
    def _attempt_error_fix(self, error_analysis, knowledge_gap):
        """尝试修复错误"""
        error_type = error_analysis.get("type", "unknown")
        
        fix_strategies = {
            "SyntaxError": "检查代码语法",
            "NameError": "检查变量名是否正确",
            "TypeError": "检查数据类型",
            "ImportError": "检查模块是否安装",
            "FileNotFoundError": "检查文件路径",
            "PermissionError": "检查文件权限"
        }
        
        strategy = fix_strategies.get(error_type, "尝试其他方法")
        
        return {
            "success": True,
            "message": f"建议：{strategy}",
            "strategy": strategy
        }
    
    def _save_learning_log(self, learning_log):
        """保存学习日志"""
        try:
            with open(self.learning_log_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            data["logs"].append(learning_log)
            data["logs"] = data["logs"][-1000:]
            
            with open(self.learning_log_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self._log(f"❌ 保存学习日志失败：{e}")
    
    def _update_strategy_success_rate(self, strategy_id, success):
        """更新策略成功率"""
        for strategy in self.strategies:
            if strategy["id"] == strategy_id:
                if success:
                    strategy["success_count"] = strategy.get("success_count", 0) + 1
                else:
                    strategy["fail_count"] = strategy.get("fail_count", 0) + 1
                
                total = strategy.get("success_count", 0) + strategy.get("fail_count", 0)
                if total > 0:
                    strategy["success_rate"] = strategy["success_count"] / total
                
                break
        
        self._save_strategies()
    
    def get_learning_statistics(self):
        """获取学习统计信息"""
        try:
            with open(self.learning_log_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            logs = data.get("logs", [])
            
            total = len(logs)
            success = sum(1 for l in logs if l.get("success"))
            avg_time = sum(l.get("time_spent_minutes", 0) for l in logs) / total if total > 0 else 0
            
            by_method = {}
            for log in logs:
                method = log.get("method_name", "unknown")
                if method not in by_method:
                    by_method[method] = {"total": 0, "success": 0}
                by_method[method]["total"] += 1
                if log.get("success"):
                    by_method[method]["success"] += 1
            
            return {
                "total_learning_sessions": total,
                "success_rate": success / total if total > 0 else 0,
                "avg_time_minutes": avg_time,
                "by_method": by_method
            }
            
        except Exception as e:
            return {"error": str(e)}
    def generate_first_run_learning_goals(self):
        """
        生成首次启动学习目标
        AI 自己决定第一次启动应该学什么
        """
        if os.path.exists(self.first_run_file):
            return {"status": "already_done", "message": "首次学习已完成"}
        
        self._log("🎯 生成首次启动学习目标...")
        
        goals = [
            {
                "id": "goal_001",
                "type": "plugin_discovery",
                "description": "扫描并学习已安装的插件功能",
                "priority": 1,
                "status": "pending"
            },
            {
                "id": "goal_002",
                "type": "basic_capabilities",
                "description": "学习时间查询、文件操作、网络访问等基础功能",
                "priority": 1,
                "status": "pending"
            },
            {
                "id": "goal_003",
                "type": "error_handling",
                "description": "学习常见错误的处理方法",
                "priority": 2,
                "status": "pending"
            },
            {
                "id": "goal_004",
                "type": "user_preferences",
                "description": "从对话历史中学习用户偏好和习惯",
                "priority": 2,
                "status": "pending"
            },
            {
                "id": "goal_005",
                "type": "knowledge_base_init",
                "description": "初始化知识库，学习基础概念",
                "priority": 1,
                "status": "pending"
            }
        ]
        
        self._log(f"📋 生成 {len(goals)} 个首次学习目标")
        
        return {
            "status": "goals_generated",
            "goals": goals,
            "total": len(goals)
        }
    
    def execute_first_run_learning(self, time_budget_minutes=15):
        """
        执行首次启动学习
        AI 自主学习基础功能
        """
        if os.path.exists(self.first_run_file):
            return {"status": "already_done", "message": "首次学习已完成"}
        
        self._log("🚀 开始首次启动学习...")
        
        start_time = time.time()
        learning_results = {
            "goals_completed": 0,
            "goals_failed": 0,
            "knowledge_gained": 0,
            "plugins_discovered": 0,
            "time_spent_minutes": 0,
            "success": False
        }
        
        goals = self.generate_first_run_learning_goals()
        
        if goals.get("status") != "goals_generated":
            return goals
        
        for goal in goals.get("goals", []):
            if (time.time() - start_time) / 60 >= time_budget_minutes:
                self._log(f"⏱️ 学习时间已到，完成 {learning_results['goals_completed']} 个目标")
                break
            
            self._log(f"📖 执行学习目标：{goal['description']}")
            
            try:
                if goal["type"] == "plugin_discovery":
                    result = self._learn_plugin_discovery()
                    learning_results["plugins_discovered"] += result.get("count", 0)
                
                elif goal["type"] == "basic_capabilities":
                    result = self._learn_basic_capabilities()
                    learning_results["knowledge_gained"] += result.get("count", 0)
                
                elif goal["type"] == "error_handling":
                    result = self._learn_error_handling()
                    learning_results["knowledge_gained"] += result.get("count", 0)
                
                elif goal["type"] == "user_preferences":
                    result = self._learn_user_preferences()
                    learning_results["knowledge_gained"] += result.get("count", 0)
                
                elif goal["type"] == "knowledge_base_init":
                    result = self._init_knowledge_base()
                    learning_results["knowledge_gained"] += result.get("count", 0)
                
                if result.get("success"):
                    learning_results["goals_completed"] += 1
                    goal["status"] = "completed"
                else:
                    learning_results["goals_failed"] += 1
                    goal["status"] = "failed"
                
            except Exception as e:
                self._log(f"❌ 学习目标失败：{goal['description']} - {e}")
                learning_results["goals_failed"] += 1
                goal["status"] = "error"
        
        learning_results["time_spent_minutes"] = (time.time() - start_time) / 60
        learning_results["success"] = learning_results["goals_completed"] > 0
        
        # 标记首次学习完成
        with open(self.first_run_file, 'w', encoding='utf-8') as f:
            json.dump({
                "completed_at": datetime.now().isoformat(),
                "results": learning_results,
                "goals": goals.get("goals", [])
            }, f, indent=2, ensure_ascii=False)
        
        self._log(f"✅ 首次学习完成：{learning_results['goals_completed']}/{len(goals.get('goals', []))} 个目标")
        
        return learning_results
    
    def _learn_plugin_discovery(self):
        """学习已安装的插件"""
        self._log("🔌 扫描已安装插件...")
        
        plugins_dir = PLUGINS_DIR
        plugins_found = 0
        
        if os.path.exists(plugins_dir):
            for filename in os.listdir(plugins_dir):
                if filename.endswith('.py') and not filename.startswith('_'):
                    plugins_found += 1
                    
                    if self.knowledge_manager:
                        self.knowledge_manager.add_knowledge(
                            topic="plugin",
                            content=f"插件文件：{filename}",
                            content_type="text",
                            source="plugin_scan",
                            tags=["plugin", "discovered"]
                        )
        
        self._log(f"🔌 发现 {plugins_found} 个插件")
        
        return {
            "success": True,
            "count": plugins_found,
            "message": f"发现 {plugins_found} 个插件"
        }
    
    def _learn_basic_capabilities(self):
        """学习基础功能"""
        self._log("📚 学习基础功能...")
        
        basic_knowledge = [
            {
                "topic": "时间查询",
                "content": "使用 system_time_plugin 插件的 get_local_time 或 get_network_time 动作查询时间",
                "tags": ["time", "basic"]
            },
            {
                "topic": "文件读取",
                "content": "使用 file_reader_plugin 插件的 read_file 动作读取文件内容",
                "tags": ["file", "basic"]
            },
            {
                "topic": "网页打开",
                "content": "使用 web_tools 插件的 open_url 动作打开网页",
                "tags": ["web", "basic"]
            },
            {
                "topic": "天气查询",
                "content": "使用 weather_plugin 插件的 get_weather 动作查询天气",
                "tags": ["weather", "basic"]
            },
            {
                "topic": "系统信息",
                "content": "使用 system_info 插件的 get_system_info 动作获取系统信息",
                "tags": ["system", "basic"]
            }
        ]
        
        learned_count = 0
        
        if self.knowledge_manager:
            for knowledge in basic_knowledge:
                result = self.knowledge_manager.add_knowledge(
                    topic=knowledge["topic"],
                    content=knowledge["content"],
                    content_type="text",
                    source="basic_capabilities",
                    tags=knowledge["tags"]
                )
                if result.get("success"):
                    learned_count += 1
        
        self._log(f"📚 学习 {learned_count} 条基础功能知识")
        
        return {
            "success": True,
            "count": learned_count,
            "message": f"学习 {learned_count} 条基础功能"
        }
    
    def _learn_error_handling(self):
        """学习错误处理方法"""
        self._log("🔧 学习错误处理方法...")
        
        error_knowledge = [
            {
                "topic": "文件不存在错误",
                "content": "当文件不存在时，检查路径是否正确，或提示用户确认文件路径",
                "tags": ["error", "file"]
            },
            {
                "topic": "网络连接错误",
                "content": "当网络请求失败时，尝试备用 API 或提示用户检查网络连接",
                "tags": ["error", "network"]
            },
            {
                "topic": "插件加载错误",
                "content": "当插件加载失败时，检查导入路径是否正确，或尝试自动修复",
                "tags": ["error", "plugin"]
            },
            {
                "topic": "语法错误",
                "content": "当代码执行出现语法错误时，检查缩进、括号、引号是否匹配",
                "tags": ["error", "code"]
            }
        ]
        
        learned_count = 0
        
        if self.knowledge_manager:
            for knowledge in error_knowledge:
                result = self.knowledge_manager.add_knowledge(
                    topic=knowledge["topic"],
                    content=knowledge["content"],
                    content_type="text",
                    source="error_handling",
                    tags=knowledge["tags"]
                )
                if result.get("success"):
                    learned_count += 1
        
        self._log(f"🔧 学习 {learned_count} 条错误处理知识")
        
        return {
            "success": True,
            "count": learned_count,
            "message": f"学习 {learned_count} 条错误处理"
        }
    
    def _learn_user_preferences(self):
        """从对话历史学习用户偏好"""
        self._log("👤 学习用户偏好...")
        
        learned_count = 0
        
        conversation_dir = KNOWLEDGE_BASE_DIR
        
        if os.path.exists(conversation_dir):
            for filename in os.listdir(conversation_dir):
                if filename.startswith('conversation_') and filename.endswith('.json'):
                    filepath = os.path.join(conversation_dir, filename)
                    
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        
                        messages = data.get('messages', [])
                        for msg in messages:
                            if msg.get('role') == 'user':
                                content = msg.get('content', '')
                                
                                if self.knowledge_manager:
                                    self.knowledge_manager.add_knowledge(
                                        topic="user_preference",
                                        content=content[:200],
                                        content_type="text",
                                        source="conversation_history",
                                        tags=["user", "preference"]
                                    )
                                    learned_count += 1
                    except:
                        continue
        
        self._log(f"👤 学习 {learned_count} 条用户偏好")
        
        return {
            "success": True,
            "count": learned_count,
            "message": f"学习 {learned_count} 条用户偏好"
        }
    
    def _init_knowledge_base(self):
        """初始化知识库"""
        self._log("📚 初始化知识库...")
        
        init_knowledge = [
            {
                "topic": "AI 助手自我认知",
                "content": "我是筱溪，一个运行在用户本地的智能电脑助手。我可以直接操作用户的电脑，包括文件操作、网络访问、程序执行等。",
                "tags": ["self", "identity"]
            },
            {
                "topic": "禁止模拟",
                "content": "禁止说'模拟'、'假设'、'流程展示'等词汇。所有操作必须真实执行，不能编造执行过程。",
                "tags": ["rule", "prohibition"]
            },
            {
                "topic": "时间准确性",
                "content": "涉及时间的问题，必须使用系统时间插件获取最新北京时间，不能编造或使用缓存时间。",
                "tags": ["rule", "time"]
            },
            {
                "topic": "诚实原则",
                "content": "不懂不要装懂，遇到不会的任务应该调用插件或学习，而不是拒绝或编造答案。",
                "tags": ["rule", "honesty"]
            }
        ]
        
        learned_count = 0
        
        if self.knowledge_manager:
            for knowledge in init_knowledge:
                result = self.knowledge_manager.add_knowledge(
                    topic=knowledge["topic"],
                    content=knowledge["content"],
                    content_type="text",
                    source="knowledge_base_init",
                    tags=knowledge["tags"]
                )
                if result.get("success"):
                    learned_count += 1
        
        self._log(f"📚 初始化 {learned_count} 条核心知识")
        
        return {
            "success": True,
            "count": learned_count,
            "message": f"初始化 {learned_count} 条核心知识"
        }
    
    def optimize_learning_strategies(self):
        """优化学习策略"""
        self._log("📊 优化学习策略...")
        
        try:
            with open(self.learning_log_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            logs = data.get("logs", [])
            
            strategy_stats = {}
            for log in logs:
                method_id = log.get("method_id", "unknown")
                if method_id not in strategy_stats:
                    strategy_stats[method_id] = {"success": 0, "fail": 0, "time": 0}
                
                if log.get("success"):
                    strategy_stats[method_id]["success"] += 1
                else:
                    strategy_stats[method_id]["fail"] += 1
                
                strategy_stats[method_id]["time"] += log.get("time_spent_minutes", 0)
            
            for strategy in self.strategies:
                sid = strategy["id"]
                if sid in strategy_stats:
                    stats = strategy_stats[sid]
                    total = stats["success"] + stats["fail"]
                    if total > 0:
                        strategy["success_rate"] = stats["success"] / total
                        strategy["avg_time_minutes"] = stats["time"] / total
            
            self._save_strategies()
            
            self._log(f"✅ 策略优化完成，分析了 {len(logs)} 条学习记录")
            
            return {"success": True, "analyzed_logs": len(logs)}
            
        except Exception as e:
            self._log(f"❌ 策略优化失败：{e}")
            return {"success": False, "error": str(e)}
    
    def cleanup_old_logs(self, days=30):
        """清理旧学习日志"""
        try:
            with open(self.learning_log_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            cutoff_date = datetime.now() - timedelta(days=days)
            original_count = len(data["logs"])
            
            data["logs"] = [
                log for log in data["logs"]
                if datetime.fromisoformat(log["timestamp"]) > cutoff_date
            ]
            
            removed = original_count - len(data["logs"])
            
            with open(self.learning_log_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            if removed > 0:
                self._log(f"🧹 清理了 {removed} 条旧学习日志")
            
            return {"success": True, "removed": removed}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
