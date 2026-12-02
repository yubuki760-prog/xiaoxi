# ==================== 网页工具插件 ====================
import sys
import os
import requests
import webbrowser
from urllib.parse import quote

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class WebToolsPlugin(Plugin):
    name = "网页工具"
    description = "网页浏览、搜索、下载等操作"
    version = "1.0.0"
    author = "筱溪助手"
    
    def get_capabilities(self):
        return [
            {"action": "open_url", "description": "打开网址"},
            {"action": "search_web", "description": "搜索引擎搜索"},
            {"action": "fetch_url", "description": "获取网页内容"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "open_url":
                url = params.get('url', '')
                webbrowser.open(url)
                return {"success": True, "message": f"已打开：{url}"}
            elif action == "search_web":
                query = params.get('query', '')
                url = f"https://www.baidu.com/s?wd={quote(query)}"
                webbrowser.open(url)
                return {"success": True, "message": f"已搜索：{query}"}
            elif action == "fetch_url":
                url = params.get('url', '')
                resp = requests.get(url, timeout=10)
                return {"success": True, "content": resp.text[:500]}
            return {"success": False, "message": "未知动作"}
        except Exception as e:
            return {"success": False, "message": str(e)}
