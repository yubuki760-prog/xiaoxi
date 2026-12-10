# ==================== 学习引擎插件 ====================
import sys
import os
import json
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class LearningEnginePlugin(Plugin):
    name = "学习引擎"
    description = "让 AI 具备学习和解决问题的能力"
    version = "1.0.0"
    author = "筱溪助手"
    
    def __init__(self, log_callback=None):
        super().__init__(log_callback)
        self.kb_dir = os.path.join(parent_dir, "knowledge_base")
        self._init_kb()
    
    def _init_kb(self):
        os.makedirs(self.kb_dir, exist_ok=True)
        for f in ['solutions.json', 'experiences.json', 'patterns.json']:
            path = os.path.join(self.kb_dir, f)
            if not os.path.exists(path):
                with open(path, 'w', encoding='utf-8') as file:
                    json.dump({"data": []}, file, indent=2, ensure_ascii=False)
    
    def get_capabilities(self):
        return [
            {"action": "record_experience", "description": "记录操作经验"},
            {"action": "search_solution", "description": "搜索解决方案"},
            {"action": "analyze_pattern", "description": "分析操作模式"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "record_experience":
                return self._record_experience(params)
            elif action == "search_solution":
                return self._search_solution(params)
            elif action == "analyze_pattern":
                return self._analyze_pattern(params)
            else:
                return {"success": False, "message": f"未知动作：{action}"}
        except Exception as e:
            return {"success": False, "message": f"执行失败：{e}"}
    
    def _record_experience(self, params):
        exp = {
            "timestamp": datetime.now().isoformat(),
            "user_input": params.get('user_input', ''),
            "action": params.get('action', ''),
            "result": params.get('result', ''),
            "success": params.get('success', False),
        }
        path = os.path.join(self.kb_dir, "experiences.json")
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            data['data'].append(exp)
            data['data'] = data['data'][-1000:]
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return {"success": True, "message": "经验已记录"}
        except:
            return {"success": False, "message": "记录失败"}
    
    def _search_solution(self, params):
        return {"success": True, "message": "搜索功能开发中"}
    
    def _analyze_pattern(self, params):
        return {"success": True, "message": "分析功能开发中"}
