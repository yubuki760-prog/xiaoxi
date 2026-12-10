# ==================== AI 插件自动加载器 ====================
import os
import sys
import importlib
import importlib.util
import hashlib
import json
import shutil
from datetime import datetime
from .config import PLUGINS_DIR, KNOWLEDGE_BASE_DIR

class PluginAutoLoader:
    """
    AI 插件自动加载器
    扫描、加载、验证 AI 自主创建的插件
    支持插件自我修复和更新
    """
    
    def __init__(self, log_callback=None, plugin_manager=None):
        self.log_callback = log_callback
        self.plugin_manager = plugin_manager
        
        self.auto_plugins_dir = os.path.join(PLUGINS_DIR, "auto")
        self.plugin_registry_file = os.path.join(KNOWLEDGE_BASE_DIR, "auto_plugins_registry.json")
        self.plugin_errors_file = os.path.join(KNOWLEDGE_BASE_DIR, "auto_plugin_errors.json")
        self.backups_dir = os.path.join(KNOWLEDGE_BASE_DIR, "backups", "plugins")
        
        os.makedirs(self.auto_plugins_dir, exist_ok=True)
        os.makedirs(self.backups_dir, exist_ok=True)
        os.makedirs(KNOWLEDGE_BASE_DIR, exist_ok=True)
        
        self._init_registry()
        self._log("✅ AI 插件自动加载器已初始化")
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _init_registry(self):
        """初始化插件注册表"""
        if not os.path.exists(self.plugin_registry_file):
            with open(self.plugin_registry_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "plugins": [],
                    "last_scan": None,
                    "total_loaded": 0
                }, f, indent=2, ensure_ascii=False)
        
        if not os.path.exists(self.plugin_errors_file):
            with open(self.plugin_errors_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "errors": [],
                    "auto_fixed": []
                }, f, indent=2, ensure_ascii=False)
    
    def _load_registry(self):
        """加载插件注册表"""
        try:
            with open(self.plugin_registry_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {"plugins": [], "last_scan": None, "total_loaded": 0}
    
    def _save_registry(self, registry):
        """保存插件注册表"""
        with open(self.plugin_registry_file, 'w', encoding='utf-8') as f:
            json.dump(registry, f, indent=2, ensure_ascii=False)
    
    def _load_errors(self):
        """加载错误日志"""
        try:
            with open(self.plugin_errors_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {"errors": [], "auto_fixed": []}
    
    def _save_errors(self, errors_data):
        """保存错误日志"""
        with open(self.plugin_errors_file, 'w', encoding='utf-8') as f:
            json.dump(errors_data, f, indent=2, ensure_ascii=False)
    
    def scan_and_load_plugins(self):
        """
        扫描并加载所有 AI 自创插件
        启动时自动调用
        """
        self._log("🔍 开始扫描 AI 自创插件...")
        
        registry = self._load_registry()
        loaded_count = 0
        error_count = 0
        
        # 扫描 auto 目录下的所有 .py 文件
        if os.path.exists(self.auto_plugins_dir):
            for filename in os.listdir(self.auto_plugins_dir):
                if filename.endswith('.py') and not filename.startswith('_'):
                    plugin_path = os.path.join(self.auto_plugins_dir, filename)
                    
                    try:
                        # 验证插件
                        validation = self._validate_plugin(plugin_path)
                        
                        if validation["success"]:
                            # 加载插件
                            load_result = self._load_plugin(plugin_path, filename)
                            
                            if load_result["success"]:
                                loaded_count += 1
                                self._register_plugin(filename, validation, load_result)
                                self._log(f"✅ 加载插件：{filename}")
                            else:
                                error_count += 1
                                self._record_error(filename, load_result["error"])
                        else:
                            error_count += 1
                            self._record_error(filename, validation["error"])
                            
                            # 尝试自动修复
                            fix_result = self._auto_fix_plugin(plugin_path, validation["error"])
                            if fix_result["success"]:
                                self._log(f"🔧 插件已自动修复：{filename}")
                    
                    except Exception as e:
                        error_count += 1
                        self._record_error(filename, str(e))
                        self._log(f"❌ 加载插件失败 {filename}: {e}")
        
        registry["last_scan"] = datetime.now().isoformat()
        registry["total_loaded"] = loaded_count
        self._save_registry(registry)
        
        self._log(f"📊 插件扫描完成：加载 {loaded_count} 个，失败 {error_count} 个")
        
        return {
            "success": True,
            "loaded": loaded_count,
            "errors": error_count
        }
    
    def _validate_plugin(self, plugin_path):
        """
        验证插件文件是否有效
        检查语法、导入、类定义等
        """
        result = {
            "success": False,
            "errors": [],
            "warnings": []
        }
        
        # 检查文件是否存在
        if not os.path.exists(plugin_path):
            result["errors"].append("文件不存在")
            return result
        
        # 检查文件大小
        file_size = os.path.getsize(plugin_path)
        if file_size == 0:
            result["errors"].append("文件为空")
            return result
        if file_size > 1024 * 1024:  # 大于 1MB 警告
            result["warnings"].append("文件过大")
        
        # 检查语法
        try:
            with open(plugin_path, 'r', encoding='utf-8') as f:
                code = f.read()
            compile(code, plugin_path, 'exec')
            result["success"] = True
        except SyntaxError as e:
            result["errors"].append(f"语法错误：行{e.lineno} - {e.msg}")
            result["success"] = False
        except Exception as e:
            result["errors"].append(f"读取失败：{e}")
            result["success"] = False
        
        # 检查是否包含必要的导入
        if result["success"]:
            if 'from core.plugin_manager import Plugin' not in code:
                result["warnings"].append("缺少 Plugin 导入，尝试自动修复")
            
            if 'class' not in code:
                result["errors"].append("未找到类定义")
                result["success"] = False
            
            if 'def execute' not in code:
                result["warnings"].append("未找到 execute 方法")
        
        return result
    
    def _load_plugin(self, plugin_path, filename):
        """
        加载插件模块
        动态导入并注册到插件管理器
        """
        result = {
            "success": False,
            "module": None,
            "error": None
        }
        
        try:
            # 确保插件目录在 Python 路径中
            if self.auto_plugins_dir not in sys.path:
                sys.path.insert(0, self.auto_plugins_dir)
            
            # 动态加载模块
            module_name = filename[:-3]  # 去掉 .py
            spec = importlib.util.spec_from_file_location(module_name, plugin_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            result["module"] = module
            result["success"] = True
            
            # 注册到插件管理器
            if self.plugin_manager:
                self._register_to_plugin_manager(module, filename)
            
        except Exception as e:
            result["error"] = str(e)
            result["success"] = False
        
        return result
    
    def _register_to_plugin_manager(self, module, filename):
        """注册插件到插件管理器"""
        try:
            # 查找 Plugin 子类
            for name in dir(module):
                obj = getattr(module, name)
                if isinstance(obj, type) and name.endswith('Plugin') and name != 'Plugin':
                    # 创建插件实例
                    plugin_instance = obj(log_callback=self.log_callback)
                    
                    # 注册到插件管理器
                    self.plugin_manager.plugins[filename[:-3]] = plugin_instance
                    
                    # 注册能力
                    for cap in plugin_instance.get_capabilities():
                        self.plugin_manager.plugin_registry[cap.get('action', '')] = plugin_instance
                    
                    self._log(f"🔌 注册插件能力：{filename[:-3]} - {cap.get('action', '')}")
                    
        except Exception as e:
            self._log(f"❌ 注册插件失败：{e}")
    
    def _register_plugin(self, filename, validation, load_result):
        """注册插件到注册表"""
        registry = self._load_registry()
        
        # 检查是否已存在
        existing = None
        for plugin in registry["plugins"]:
            if plugin["filename"] == filename:
                existing = plugin
                break
        
        plugin_info = {
            "filename": filename,
            "path": os.path.join(self.auto_plugins_dir, filename),
            "hash": self._calculate_file_hash(os.path.join(self.auto_plugins_dir, filename)),
            "loaded_at": datetime.now().isoformat(),
            "validation": validation,
            "usage_count": existing["usage_count"] + 1 if existing else 0,
            "last_used": datetime.now().isoformat(),
            "is_active": True
        }
        
        if existing:
            # 更新现有记录
            for i, plugin in enumerate(registry["plugins"]):
                if plugin["filename"] == filename:
                    registry["plugins"][i] = plugin_info
                    break
        else:
            # 添加新记录
            registry["plugins"].append(plugin_info)
        
        self._save_registry(registry)
    
    def _calculate_file_hash(self, filepath):
        """计算文件哈希值"""
        hasher = hashlib.md5()
        with open(filepath, 'rb') as f:
            buf = f.read()
            hasher.update(buf)
        return hasher.hexdigest()
    
    def _record_error(self, filename, error_msg):
        """记录插件错误"""
        errors_data = self._load_errors()
        
        error_record = {
            "filename": filename,
            "error": error_msg,
            "timestamp": datetime.now().isoformat(),
            "fixed": False
        }
        
        errors_data["errors"].append(error_record)
        errors_data["errors"] = errors_data["errors"][-100:]  # 只保留最近 100 条
        
        self._save_errors(errors_data)
    
    def _auto_fix_plugin(self, plugin_path, error_msg):
        """
        自动修复插件错误
        尝试常见修复方案
        """
        result = {
            "success": False,
            "fixed": False,
            "method": None
        }
        
        # 备份原文件
        backup_path = self._backup_plugin(plugin_path)
        
        try:
            with open(plugin_path, 'r', encoding='utf-8') as f:
                code = f.read()
            
            fixed = False
            
            # 修复 1: 添加缺失的导入
            if '缺少 Plugin 导入' in error_msg or 'No module named' in error_msg:
                code = self._add_missing_imports(code)
                fixed = True
                result["method"] = "add_imports"
            
            # 修复 2: 修复缩进错误
            if 'IndentationError' in error_msg or 'expected an indented block' in error_msg:
                code = self._fix_indentation(code)
                fixed = True
                result["method"] = "fix_indentation"
            
            # 修复 3: 修复语法错误
            if 'SyntaxError' in error_msg:
                code = self._fix_syntax(code)
                fixed = True
                result["method"] = "fix_syntax"
            
            if fixed:
                # 保存修复后的代码
                with open(plugin_path, 'w', encoding='utf-8') as f:
                    f.write(code)
                
                # 验证修复是否成功
                validation = self._validate_plugin(plugin_path)
                if validation["success"]:
                    result["success"] = True
                    result["fixed"] = True
                    
                    # 记录修复
                    errors_data = self._load_errors()
                    errors_data["auto_fixed"].append({
                        "filename": os.path.basename(plugin_path),
                        "original_error": error_msg,
                        "fix_method": result["method"],
                        "timestamp": datetime.now().isoformat()
                    })
                    self._save_errors(errors_data)
                    
                    self._log(f"🔧 插件自动修复成功：{os.path.basename(plugin_path)}")
                else:
                    # 修复失败，恢复备份
                    self._restore_plugin(plugin_path, backup_path)
                    result["success"] = False
                    self._log(f"⚠️ 插件修复失败，已恢复备份")
            else:
                # 无法自动修复，恢复备份
                self._restore_plugin(plugin_path, backup_path)
                result["success"] = False
                
        except Exception as e:
            # 出错时恢复备份
            self._restore_plugin(plugin_path, backup_path)
            result["success"] = False
            self._log(f"❌ 自动修复出错：{e}")
        
        return result
    
    def _backup_plugin(self, plugin_path):
        """备份插件文件"""
        filename = os.path.basename(plugin_path)
        backup_name = f"{filename}.{datetime.now().strftime('%Y%m%d_%H%M%S')}.bak"
        backup_path = os.path.join(self.backups_dir, backup_name)
        
        shutil.copy2(plugin_path, backup_path)
        self._log(f"💾 备份插件：{filename} → {backup_path}")
        
        return backup_path
    
    def _restore_plugin(self, plugin_path, backup_path):
        """恢复插件备份"""
        if os.path.exists(backup_path):
            shutil.copy2(backup_path, plugin_path)
            self._log(f"🔄 恢复插件：{os.path.basename(plugin_path)}")
            return True
        return False
    
    def _add_missing_imports(self, code):
        """添加缺失的导入语句"""
        required_imports = [
            "import sys",
            "import os",
            "from core.plugin_manager import Plugin"
        ]
        
        # 检查是否已有导入
        for imp in required_imports:
            if imp not in code:
                code = imp + "\n" + code
        
        # 添加路径设置
        path_setup = """
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)
"""
        if 'sys.path.insert' not in code:
            # 在第一个 import 后插入
            lines = code.split('\n')
            insert_pos = 0
            for i, line in enumerate(lines):
                if line.startswith('import') or line.startswith('from'):
                    insert_pos = i + 1
                else:
                    break
            
            lines.insert(insert_pos, path_setup)
            code = '\n'.join(lines)
        
        return code
    
    def _fix_indentation(self, code):
        """修复缩进错误"""
        lines = code.split('\n')
        fixed_lines = []
        indent_level = 0
        in_multiline_string = False
        
        for line in lines:
            stripped = line.strip()
            
            # 检查多行字符串
            triple_quote_count = stripped.count('"""') + stripped.count("'''")
            if triple_quote_count % 2 == 1:
                in_multiline_string = not in_multiline_string
            
            if in_multiline_string:
                fixed_lines.append(line)
                continue
            
            # 空行或注释
            if not stripped or stripped.startswith('#'):
                fixed_lines.append(line)
                continue
            
            # 检查是否需要减少缩进
            if stripped.startswith(('else:', 'elif', 'except:', 'finally:')):
                indent_level = max(0, indent_level - 1)
            
            # 添加正确的缩进
            fixed_lines.append('    ' * indent_level + stripped)
            
            # 检查是否需要增加缩进
            if stripped.endswith(':') and not stripped.startswith(('import', 'from', 'class', 'def')):
                indent_level += 1
        
        return '\n'.join(fixed_lines)
    
    def _fix_syntax(self, code):
        """尝试修复语法错误"""
        # 修复括号不匹配
        if code.count('(') != code.count(')'):
            diff = code.count('(') - code.count(')')
            if diff > 0:
                code += ')' * diff
            elif diff < 0:
                code = '(' * (-diff) + code
        
        # 修复引号不匹配
        if code.count('"') % 2 != 0:
            code += '"'
        if code.count("'") % 2 != 0:
            code += "'"
        
        # 修复冒号后缺少换行
        code = code.replace(': ', ':\n    ')
        
        return code
    def get_plugin_list(self):
        """获取所有 AI 自创插件列表"""
        registry = self._load_registry()
        return registry["plugins"]
    
    def get_plugin_info(self, filename):
        """获取单个插件信息"""
        registry = self._load_registry()
        
        for plugin in registry["plugins"]:
            if plugin["filename"] == filename:
                return plugin
        
        return None
    
    def unload_plugin(self, filename):
        """卸载插件"""
        registry = self._load_registry()
        
        # 从注册表移除
        for i, plugin in enumerate(registry["plugins"]):
            if plugin["filename"] == filename:
                registry["plugins"].pop(i)
                break
        
        self._save_registry(registry)
        
        # 从插件管理器移除
        if self.plugin_manager:
            plugin_key = filename[:-3]
            if plugin_key in self.plugin_manager.plugins:
                del self.plugin_manager.plugins[plugin_key]
            
            # 从能力注册表移除
            for action, plugin in list(self.plugin_manager.plugin_registry.items()):
                if plugin == self.plugin_manager.plugins.get(plugin_key):
                    del self.plugin_manager.plugin_registry[action]
        
        self._log(f"🗑️ 卸载插件：{filename}")
        
        return {"success": True}
    
    def deactivate_plugin(self, filename):
        """停用插件（不删除，只是标记为 inactive）"""
        registry = self._load_registry()
        
        for plugin in registry["plugins"]:
            if plugin["filename"] == filename:
                plugin["is_active"] = False
                break
        
        self._save_registry(registry)
        self._log(f"⏸️ 停用插件：{filename}")
        
        return {"success": True}
    
    def activate_plugin(self, filename):
        """激活插件"""
        registry = self._load_registry()
        
        for plugin in registry["plugins"]:
            if plugin["filename"] == filename:
                plugin["is_active"] = True
                break
        
        self._save_registry(registry)
        self._log(f"▶️ 激活插件：{filename}")
        
        return {"success": True}
    
    def delete_plugin(self, filename):
        """删除插件文件"""
        plugin_path = os.path.join(self.auto_plugins_dir, filename)
        
        if not os.path.exists(plugin_path):
            return {"success": False, "message": "插件文件不存在"}
        
        # 先备份
        backup_path = self._backup_plugin(plugin_path)
        
        try:
            # 卸载插件
            self.unload_plugin(filename)
            
            # 删除文件
            os.remove(plugin_path)
            
            self._log(f"🗑️ 删除插件：{filename}")
            
            return {"success": True, "backup": backup_path}
            
        except Exception as e:
            self._log(f"❌ 删除插件失败：{e}")
            return {"success": False, "error": str(e)}
    
    def update_plugin(self, filename, new_code):
        """更新插件代码"""
        plugin_path = os.path.join(self.auto_plugins_dir, filename)
        
        if not os.path.exists(plugin_path):
            return {"success": False, "message": "插件文件不存在"}
        
        # 备份原文件
        backup_path = self._backup_plugin(plugin_path)
        
        try:
            # 写入新代码
            with open(plugin_path, 'w', encoding='utf-8') as f:
                f.write(new_code)
            
            # 验证新代码
            validation = self._validate_plugin(plugin_path)
            
            if validation["success"]:
                # 重新加载插件
                self.unload_plugin(filename)
                load_result = self._load_plugin(plugin_path, filename)
                
                if load_result["success"]:
                    self._register_plugin(filename, validation, load_result)
                    self._log(f"✅ 插件已更新：{filename}")
                    return {"success": True}
                else:
                    # 加载失败，恢复备份
                    self._restore_plugin(plugin_path, backup_path)
                    return {"success": False, "message": "新代码加载失败，已恢复备份"}
            else:
                # 验证失败，恢复备份
                self._restore_plugin(plugin_path, backup_path)
                return {"success": False, "message": "新代码验证失败，已恢复备份", "errors": validation["errors"]}
        
        except Exception as e:
            # 出错时恢复备份
            self._restore_plugin(plugin_path, backup_path)
            return {"success": False, "error": str(e)}
    
    def get_plugin_errors(self, filename=None):
        """获取插件错误日志"""
        errors_data = self._load_errors()
        
        if filename:
            # 返回特定插件的错误
            return [e for e in errors_data["errors"] if e["filename"] == filename]
        else:
            # 返回所有错误
            return errors_data["errors"]
    
    def get_auto_fixes(self):
        """获取自动修复记录"""
        errors_data = self._load_errors()
        return errors_data["auto_fixed"]
    
    def clear_old_errors(self, days=30):
        """清理旧错误日志"""
        errors_data = self._load_errors()
        
        cutoff_date = datetime.now() - timedelta(days=days)
        original_count = len(errors_data["errors"])
        
        errors_data["errors"] = [
            e for e in errors_data["errors"]
            if datetime.fromisoformat(e["timestamp"]) > cutoff_date
        ]
        
        removed = original_count - len(errors_data["errors"])
        
        self._save_errors(errors_data)
        
        if removed > 0:
            self._log(f"🧹 清理了 {removed} 条旧错误日志")
        
        return {"success": True, "removed": removed}
    
    def get_statistics(self):
        """获取插件统计信息"""
        registry = self._load_registry()
        errors_data = self._load_errors()
        
        plugins = registry["plugins"]
        
        total = len(plugins)
        active = sum(1 for p in plugins if p.get("is_active", True))
        total_usage = sum(p.get("usage_count", 0) for p in plugins)
        
        # 按使用次数排序
        most_used = sorted(plugins, key=lambda x: x.get("usage_count", 0), reverse=True)[:5]
        
        # 错误统计
        total_errors = len(errors_data["errors"])
        auto_fixed = len(errors_data["auto_fixed"])
        
        return {
            "total_plugins": total,
            "active_plugins": active,
            "inactive_plugins": total - active,
            "total_usage": total_usage,
            "most_used": most_used,
            "total_errors": total_errors,
            "auto_fixed": auto_fixed,
            "last_scan": registry.get("last_scan")
        }
    
    def export_registry(self, filepath):
        """导出插件注册表"""
        registry = self._load_registry()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(registry, f, indent=2, ensure_ascii=False)
        
        self._log(f"📤 导出插件注册表：{filepath}")
        return {"success": True}
    
    def import_registry(self, filepath):
        """导入插件注册表"""
        if not os.path.exists(filepath):
            return {"success": False, "message": "文件不存在"}
        
        with open(filepath, 'r', encoding='utf-8') as f:
            registry = json.load(f)
        
        self._save_registry(registry)
        
        self._log(f"📥 导入插件注册表：{filepath}")
        return {"success": True}
    
    def backup_all_plugins(self, backup_dir=None):
        """备份所有 AI 自创插件"""
        if not backup_dir:
            backup_dir = os.path.join(KNOWLEDGE_BASE_DIR, "backups", "plugins", 
                                      datetime.now().strftime('%Y%m%d_%H%M%S'))
        
        os.makedirs(backup_dir, exist_ok=True)
        
        backup_count = 0
        for plugin in self.get_plugin_list():
            plugin_path = os.path.join(self.auto_plugins_dir, plugin["filename"])
            if os.path.exists(plugin_path):
                shutil.copy2(plugin_path, backup_dir)
                backup_count += 1
        
        self._log(f"💾 备份 {backup_count} 个插件到：{backup_dir}")
        return {"success": True, "backup_dir": backup_dir, "count": backup_count}
    
    def check_plugin_updates(self):
        """检查插件是否有更新（通过哈希对比）"""
        registry = self._load_registry()
        updates = []
        
        for plugin in registry["plugins"]:
            plugin_path = plugin["path"]
            if os.path.exists(plugin_path):
                current_hash = self._calculate_file_hash(plugin_path)
                if current_hash != plugin.get("hash"):
                    updates.append({
                        "filename": plugin["filename"],
                        "old_hash": plugin.get("hash"),
                        "new_hash": current_hash,
                        "detected_at": datetime.now().isoformat()
                    })
                    
                    # 更新注册表中的哈希
                    plugin["hash"] = current_hash
        
        if updates:
            self._save_registry(registry)
            self._log(f"🔄 检测到 {len(updates)} 个插件有更新")
        
        return {"success": True, "updates": updates}
    
    def get_plugin_dependencies(self, filename):
        """分析插件依赖"""
        plugin_path = os.path.join(self.auto_plugins_dir, filename)
        
        if not os.path.exists(plugin_path):
            return {"success": False, "message": "插件文件不存在"}
        
        dependencies = {
            "imports": [],
            "modules": [],
            "plugins": []
        }
        
        with open(plugin_path, 'r', encoding='utf-8') as f:
            code = f.read()
        
        # 提取 import 语句
        import_pattern = r'^(?:import|from)\s+([\w.]+)'
        matches = re.findall(import_pattern, code, re.MULTILINE)
        
        for match in matches:
            module = match.split('.')[0]
            if module not in dependencies["modules"]:
                dependencies["modules"].append(module)
            
            if 'plugin' in module.lower():
                dependencies["plugins"].append(module)
        
        dependencies["imports"] = matches
        
        return {"success": True, "dependencies": dependencies}
    
    def validate_all_plugins(self):
        """验证所有插件"""
        registry = self._load_registry()
        results = {
            "total": 0,
            "valid": 0,
            "invalid": 0,
            "details": []
        }
        
        for plugin in registry["plugins"]:
            plugin_path = plugin["path"]
            results["total"] += 1
            
            if os.path.exists(plugin_path):
                validation = self._validate_plugin(plugin_path)
                
                if validation["success"]:
                    results["valid"] += 1
                    results["details"].append({
                        "filename": plugin["filename"],
                        "status": "valid"
                    })
                else:
                    results["invalid"] += 1
                    results["details"].append({
                        "filename": plugin["filename"],
                        "status": "invalid",
                        "errors": validation["errors"]
                    })
            else:
                results["invalid"] += 1
                results["details"].append({
                    "filename": plugin["filename"],
                    "status": "missing"
                })
        
        self._log(f"📊 插件验证完成：{results['valid']} 有效，{results['invalid']} 无效")
        
        return results
    
    def cleanup_unused_plugins(self, days=90):
        """清理长期未使用的插件"""
        registry = self._load_registry()
        
        cutoff_date = datetime.now() - timedelta(days=days)
        removed = []
        
        for plugin in registry["plugins"][:]:
            last_used = plugin.get("last_used")
            if last_used:
                last_used_date = datetime.fromisoformat(last_used)
                if last_used_date < cutoff_date and plugin.get("usage_count", 0) == 0:
                    # 删除插件文件
                    plugin_path = plugin["path"]
                    if os.path.exists(plugin_path):
                        os.remove(plugin_path)
                    removed.append(plugin["filename"])
                    registry["plugins"].remove(plugin)
        
        self._save_registry(registry)
        
        if removed:
            self._log(f"🧹 清理了 {len(removed)} 个长期未使用的插件")
        
        return {"success": True, "removed": removed}
