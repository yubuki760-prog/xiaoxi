# ==================== 系统信息插件 ====================
import sys
import os
import platform

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class SystemInfoPlugin(Plugin):
    name = "系统信息"
    description = "获取系统信息、进程管理、资源监控"
    version = "1.0.0"
    author = "筱溪助手"
    
    def get_capabilities(self):
        return [
            {"action": "get_system_info", "description": "获取系统信息"},
            {"action": "get_cpu_usage", "description": "获取 CPU 使用率"},
            {"action": "get_memory_usage", "description": "获取内存使用率"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "get_system_info":
                return {
                    "success": True,
                    "info": {
                        "system": platform.system(),
                        "version": platform.version(),
                        "machine": platform.machine(),
                    }
                }
            elif action == "get_cpu_usage":
                import psutil
                return {"success": True, "cpu_usage": psutil.cpu_percent(interval=1)}
            elif action == "get_memory_usage":
                import psutil
                mem = psutil.virtual_memory()
                return {"success": True, "percent": mem.percent}
            return {"success": False, "message": "未知动作"}
        except Exception as e:
            return {"success": False, "message": str(e)}
