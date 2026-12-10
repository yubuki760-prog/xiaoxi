# ==================== 动作执行器模块 ====================
import os
import webbrowser
from datetime import datetime
from .config import KNOWLEDGE_BASE_DIR

class ActionExecutor:
    """动作执行器 - 负责真正执行操作，返回执行结果"""
    
    def __init__(self, plugin_manager=None, time_service=None, log_callback=None):
        self.plugin_manager = plugin_manager
        self.time_service = time_service
        self.log_callback = log_callback
        self.save_dir = "D:\\筱溪_操作存档"
        os.makedirs(self.save_dir, exist_ok=True)
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def execute(self, action, params):
        """执行动作，返回结果"""
        try:
            if action == 'get_time':
                return self._get_time()
            elif action == 'open_url':
                return self._open_url(params.get('url', 'https://www.bilibili.com'))
            elif action == 'read_file':
                return self._read_file(params.get('path', ''))
            elif action == 'create_file':
                return self._create_file(params.get('content', ''), params.get('filename', 'temp.txt'))
            elif action == 'get_weather':
                return self._get_weather()
            elif action == 'get_system_stats':
                return self._get_system_stats()
            else:
                return self._execute_plugin(action, params)
        except Exception as e:
            return {"success": False, "message": f"执行失败：{e}"}
    
    def _get_time(self):
        """获取时间"""
        if self.time_service:
            time_str = self.time_service.get_beijing_time()
            return {"success": True, "message": f"当前北京时间：{time_str}", "time": time_str}
        return {"success": False, "message": "时间服务未初始化"}
    
    def _open_url(self, url):
        """打开网页"""
        try:
            webbrowser.open(url)
            self._log(f"✅ 已打开网页：{url}")
            return {"success": True, "message": f"已在浏览器中打开：{url}"}
        except Exception as e:
            return {"success": False, "message": f"打开网页失败：{e}"}
    
    def _read_file(self, path):
        """读取文件"""
        if not path or not os.path.exists(path):
            return {"success": False, "message": f"文件不存在：{path}"}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            self._log(f"✅ 已读取文件：{path}")
            return {"success": True, "message": f"文件内容：{content[:500]}...", "content": content}
        except Exception as e:
            return {"success": False, "message": f"读取失败：{e}"}
    
    def _create_file(self, content, filename):
        """创建文件"""
        try:
            filepath = os.path.join(self.save_dir, filename)
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            self._log(f"✅ 文件已创建：{filepath}")
            return {"success": True, "message": f"文件已保存到：{filepath}", "filepath": filepath}
        except Exception as e:
            return {"success": False, "message": f"创建失败：{e}"}
    
    def _get_weather(self):
        """获取天气"""
        if self.plugin_manager and 'weather_plugin' in self.plugin_manager.plugins:
            plugin = self.plugin_manager.plugins['weather_plugin']
            return plugin.execute('get_weather', {'city': 'current'})
        return {"success": False, "message": "天气插件未加载"}
    
    def _get_system_stats(self):
        """获取系统统计"""
        try:
            import psutil
            cpu = psutil.cpu_percent()
            mem = psutil.virtual_memory().percent
            return {"success": True, "message": f"CPU: {cpu}%, 内存：{mem}%"}
        except:
            return {"success": False, "message": "无法获取系统统计"}
    
    def _execute_plugin(self, action, params):
        """执行插件"""
        if self.plugin_manager:
            return self.plugin_manager.execute_action(action, params)
        return {"success": False, "message": "插件管理器未初始化"}
