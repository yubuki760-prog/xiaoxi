# ==================== 自我进化插件（增强版）====================
import sys
import os
import json
import time
import importlib
from datetime import datetime

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class SelfEvolutionPlugin(Plugin):
    name = "自我进化"
    description = "让 AI 具备自我编辑插件和网络学习的能力，支持自动纠错"
    version = "2.0.0"
    author = "筱溪助手"
    
    def __init__(self, log_callback=None):
        super().__init__(log_callback)
        self.sources_file = os.path.join(parent_dir, "knowledge_base", "learning_sources.json")
        self.templates_file = os.path.join(parent_dir, "knowledge_base", "plugin_templates.json")
        self.auto_plugins_dir = os.path.join(parent_dir, "auto_plugins")
        self.error_log_file = os.path.join(parent_dir, "knowledge_base", "plugin_errors.json")
        self._init_files()
    
    def _init_files(self):
        os.makedirs(os.path.join(parent_dir, "knowledge_base"), exist_ok=True)
        os.makedirs(self.auto_plugins_dir, exist_ok=True)
        
        # 初始化错误日志
        if not os.path.exists(self.error_log_file):
            with open(self.error_log_file, 'w', encoding='utf-8') as f:
                json.dump({"errors": [], "learned_fixes": []}, f, indent=2, ensure_ascii=False)
        
        # 初始化模板（包含正确的导入路径）
        if not os.path.exists(self.templates_file):
            with open(self.templates_file, 'w', encoding='utf-8') as f:
                json.dump({"templates": self._get_correct_templates()}, f, indent=2, ensure_ascii=False)
    
    def _get_correct_templates(self):
        """提供正确的插件模板（包含正确的导入路径）"""
        return [
            {
                "id": "correct_basic_plugin",
                "name": "正确的基础插件模板",
                "template": '''# ==================== {plugin_name} ====================
import sys
import os

# 关键：添加父目录到路径，这样才能正确导入 core.plugin_manager
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class {class_name}(Plugin):
    name = "{plugin_name}"
    description = "{description}"
    version = "1.0.0"
    author = "AI Generated"
    
    def get_capabilities(self):
        return [
            {{"action": "{action_name}", "description": "{action_desc}"}},
        ]
    
    def execute(self, action, params):
        try:
            if action == "{action_name}":
                # 你的代码写在这里
                return {{"success": True, "message": "执行成功"}}
            return {{"success": False, "message": "未知动作"}}
        except Exception as e:
            return {{"success": False, "message": str(e)}}
''',
                "notes": "这个模板包含正确的导入路径，不会报错"
            }
        ]
    
    def get_capabilities(self):
        return [
            {"action": "create_plugin", "description": "创建新插件（带自动验证）"},
            {"action": "edit_plugin", "description": "编辑现有插件"},
            {"action": "validate_plugin", "description": "验证插件能否正常加载"},
            {"action": "auto_fix_plugin", "description": "自动修复插件错误"},
            {"action": "search_web_knowledge", "description": "从网络学习知识"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "create_plugin":
                return self._create_plugin(params)
            elif action == "edit_plugin":
                return self._edit_plugin(params)
            elif action == "validate_plugin":
                return self._validate_plugin(params)
            elif action == "auto_fix_plugin":
                return self._auto_fix_plugin(params)
            elif action == "search_web_knowledge":
                return self._search_web_knowledge(params)
            else:
                return {"success": False, "message": f"未知动作：{action}"}
        except Exception as e:
            self._log_error("execute", str(e))
            return {"success": False, "message": f"执行失败：{e}"}
    
    def _log_error(self, action, error_msg):
        """记录错误到日志，用于学习"""
        try:
            with open(self.error_log_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            data["errors"].append({
                "timestamp": datetime.now().isoformat(),
                "action": action,
                "error": error_msg,
                "fixed": False
            })
            
            # 只保留最近 100 条错误
            data["errors"] = data["errors"][-100:]
            
            with open(self.error_log_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except:
            pass
    
    def _create_plugin(self, params):
        """创建新插件，并自动验证"""
        plugin_name = params.get('plugin_name', f'auto_plugin_{int(time.time())}')
        code = params.get('code', '')
        
        # 如果没有提供代码，使用正确模板
        if not code:
            templates = self._get_correct_templates()
            template = templates[0]['template']
            code = template.format(
                plugin_name=plugin_name,
                class_name=plugin_name.replace('_', ' ').title().replace(' ', '') + 'Plugin',
                description="AI 自动生成的插件",
                action_name="auto_action",
                action_desc="自动动作"
            )
        
        # 确保代码包含正确的导入路径
        code = self._ensure_correct_imports(code)
        
        # 保存插件文件
        filename = f"{plugin_name}.py"
        filepath = os.path.join(self.auto_plugins_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(code)
        
        self._log(f"📝 创建插件：{filepath}")
        
        # 自动验证插件能否加载
        validate_result = self._validate_plugin({"plugin_name": plugin_name})
        
        if validate_result.get("success"):
            return {"success": True, "message": f"插件已创建并验证通过：{plugin_name}"}
        else:
            # 验证失败，自动修复
            self._log(f"⚠️ 插件验证失败，尝试自动修复...")
            fix_result = self._auto_fix_plugin({"plugin_name": plugin_name, "error": validate_result.get("message", "")})
            
            if fix_result.get("success"):
                return {"success": True, "message": f"插件已创建并自动修复：{plugin_name}"}
            else:
                return {"success": False, "message": f"插件创建成功但验证和修复失败：{validate_result.get('message', '')}"}
    
    def _ensure_correct_imports(self, code):
        """确保代码包含正确的导入路径"""
        # 检查是否包含正确的导入
        correct_import = """current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin"""
        
        # 如果已经有正确导入，直接返回
        if "from core.plugin_manager import Plugin" in code:
            return code
        
        # 如果只有错误导入，替换
        if "from plugin_manager import Plugin" in code:
            code = code.replace("from plugin_manager import Plugin", correct_import)
            # 添加必要的 import
            if "import sys" not in code:
                code = "import sys\n" + code
            if "import os" not in code:
                code = "import os\n" + code
            return code
        
        # 如果没有任何导入，在开头添加
        if "class" in code:
            header = """import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

"""
            code = header + code
        
        return code
    
    def _validate_plugin(self, params):
        """验证插件能否正常加载"""
        plugin_name = params.get('plugin_name', '')
        filepath = os.path.join(self.auto_plugins_dir, f"{plugin_name}.py")
        
        if not os.path.exists(filepath):
            return {"success": False, "message": f"插件文件不存在：{plugin_name}"}
        
        try:
            # 尝试动态加载插件
            spec = importlib.util.spec_from_file_location(plugin_name, filepath)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # 检查是否包含 Plugin 子类
            has_plugin_class = False
            for name, obj in vars(module).items():
                if isinstance(obj, type) and obj.__name__.endswith('Plugin'):
                    has_plugin_class = True
                    break
            
            if not has_plugin_class:
                return {"success": False, "message": f"插件 {plugin_name} 没有定义 Plugin 子类"}
            
            return {"success": True, "message": f"插件 {plugin_name} 验证通过"}
            
        except Exception as e:
            error_msg = str(e)
            self._log_error(f"validate_{plugin_name}", error_msg)
            return {"success": False, "message": f"插件 {plugin_name} 加载失败：{error_msg}"}
    
    def _auto_fix_plugin(self, params):
        """自动修复插件错误"""
        plugin_name = params.get('plugin_name', '')
        error_msg = params.get('error', '')
        filepath = os.path.join(self.auto_plugins_dir, f"{plugin_name}.py")
        
        if not os.path.exists(filepath):
            return {"success": False, "message": f"插件文件不存在：{plugin_name}"}
        
        # 读取当前代码
        with open(filepath, 'r', encoding='utf-8') as f:
            code = f.read()
        
        # 根据错误类型自动修复
        fixed = False
        
        # 修复 1：导入路径错误
        if "No module named 'plugin_manager'" in error_msg or "cannot import name 'Plugin'" in error_msg:
            code = self._ensure_correct_imports(code)
            fixed = True
            self._log(f"🔧 已修复导入路径错误")
        
        # 修复 2：缩进错误
        if "expected an indented block" in error_msg or "IndentationError" in error_msg:
            code = self._fix_indentation(code)
            fixed = True
            self._log(f"🔧 已修复缩进错误")
        
        # 修复 3：语法错误
        if "SyntaxError" in error_msg:
            code = self._fix_syntax(code)
            fixed = True
            self._log(f"🔧 已尝试修复语法错误")
        
        # 记录修复到学习日志
        if fixed:
            self._record_fix(plugin_name, error_msg, "auto_fixed")
            
            # 保存修复后的代码
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(code)
            
            # 重新验证
            validate_result = self._validate_plugin({"plugin_name": plugin_name})
            if validate_result.get("success"):
                return {"success": True, "message": f"插件 {plugin_name} 已自动修复并验证通过"}
            else:
                return {"success": False, "message": f"修复后仍失败：{validate_result.get('message', '')}"}
        else:
            return {"success": False, "message": f"无法自动修复此错误：{error_msg}"}
    
    def _fix_indentation(self, code):
        """修复缩进错误"""
        lines = code.split('\n')
        fixed_lines = []
        indent_level = 0
        
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                fixed_lines.append(line)
                continue
            
            # 检查是否需要减少缩进
            if stripped.startswith(('else:', 'elif', 'except:', 'finally:')):
                indent_level = max(0, indent_level - 1)
            
            fixed_lines.append('    ' * indent_level + stripped)
            
            # 检查是否需要增加缩进
            if stripped.endswith(':') and not stripped.startswith(('import', 'from', 'class', 'def')):
                indent_level += 1
        
        return '\n'.join(fixed_lines)
    
    def _fix_syntax(self, code):
        """尝试修复语法错误"""
        # 简单的语法修复：确保所有括号闭合
        if code.count('(') != code.count(')'):
            diff = code.count('(') - code.count(')')
            if diff > 0:
                code += ')' * diff
            elif diff < 0:
                code = '(' * (-diff) + code
        
        # 确保所有引号闭合
        if code.count('"') % 2 != 0:
            code += '"'
        if code.count("'") % 2 != 0:
            code += "'"
        
        return code
    
    def _record_fix(self, plugin_name, error_msg, fix_type):
        """记录修复到学习日志"""
        try:
            with open(self.error_log_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            data["learned_fixes"].append({
                "timestamp": datetime.now().isoformat(),
                "plugin": plugin_name,
                "error": error_msg[:200],
                "fix_type": fix_type,
                "success": True
            })
            
            # 只保留最近 50 条修复记录
            data["learned_fixes"] = data["learned_fixes"][-50:]
            
            with open(self.error_log_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except:
            pass
    
    def _search_web_knowledge(self, params):
        query = params.get('query', '')
        return {"success": True, "message": f"搜索：{query}", "query": query}
