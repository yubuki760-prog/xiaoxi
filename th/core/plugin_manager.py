# ==================== 插件管理模块 ====================
import os
import sys
import importlib
import inspect

class Plugin:
    name = "未命名插件"
    description = "无描述"
    version = "1.0.0"
    author = "未知"
    
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def get_capabilities(self):
        return []
    
    def execute(self, action, params):
        raise NotImplementedError

class PluginManager:
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        self.plugins = {}
        self.plugin_registry = {}
        
        from .config import PLUGINS_DIR
        self.plugin_dir = PLUGINS_DIR
        
        os.makedirs(self.plugin_dir, exist_ok=True)
        self._create_init_file()
        self.load_all_plugins()
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _create_init_file(self):
        init_path = os.path.join(self.plugin_dir, "__init__.py")
        if not os.path.exists(init_path):
            with open(init_path, 'w', encoding='utf-8') as f:
                f.write("# 插件目录\n")
    
    def load_all_plugins(self):
        if self.plugin_dir not in sys.path:
            sys.path.append(self.plugin_dir)
        
        for filename in os.listdir(self.plugin_dir):
            if filename.endswith(".py") and filename != "__init__.py":
                module_name = filename[:-3]
                try:
                    module = importlib.import_module(module_name)
                    for name, obj in inspect.getmembers(module):
                        if inspect.isclass(obj) and issubclass(obj, Plugin) and obj != Plugin:
                            instance = obj(log_callback=self._log)
                            self.plugins[module_name] = instance
                            for cap in instance.get_capabilities():
                                self.plugin_registry[cap.get('action', '')] = instance
                            self._log(f"✅ 加载插件：{module_name}")
                except Exception as e:
                    self._log(f"❌ 加载插件 {filename} 失败：{e}")
    
    def get_all_capabilities(self):
        capabilities = []
        for plugin in self.plugins.values():
            capabilities.extend(plugin.get_capabilities())
        return capabilities
    
    def execute_action(self, action, params):
        if action in self.plugin_registry:
            return self.plugin_registry[action].execute(action, params)
        return {"success": False, "message": f"未知动作：{action}"}
    
    def get_plugin_list(self):
        return [
            {"name": p.name, "version": p.version, "author": p.author, "description": p.description}
            for p in self.plugins.values()
        ]
