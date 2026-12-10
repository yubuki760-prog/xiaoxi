# ==================== 网络研究插件 ====================
import sys
import os
import requests

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class WebResearchPlugin(Plugin):
    name = "网络研究"
    description = "从网络研究和获取知识"
    version = "1.0.0"
    author = "筱溪助手"
    
    def __init__(self, log_callback=None):
        super().__init__(log_callback)
        self.cache_dir = os.path.join(parent_dir, "web_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def get_capabilities(self):
        return [
            {"action": "web_search", "description": "网络搜索"},
            {"action": "fetch_page", "description": "获取网页内容"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "web_search":
                query = params.get('query', '')
                return {"success": True, "message": f"已搜索：{query}"}
            elif action == "fetch_page":
                url = params.get('url', '')
                resp = requests.get(url, timeout=10)
                return {"success": True, "content": resp.text[:500]}
            return {"success": False, "message": "未知动作"}
        except Exception as e:
            return {"success": False, "message": str(e)}
