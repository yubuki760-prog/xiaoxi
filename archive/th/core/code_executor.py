# ==================== 代码执行模块 ====================
import os
import re
import time
import json
from .config import CODE_SANDBOX_DIR
from .logger import action_logger

class CodeExecutor:
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        os.makedirs(CODE_SANDBOX_DIR, exist_ok=True)
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _fix_ai_code(self, code):
        code = code.replace(';', '\n').replace('\\n', '\n').replace('\\t', '    ')
        lines = code.split('\n')
        fixed_lines = []
        indent_level = 0
        in_multiline_string = False
        
        for i, line in enumerate(lines):
            stripped = line.strip()
            triple_quote_count = stripped.count('"""') + stripped.count("'''")
            if triple_quote_count % 2 == 1:
                in_multiline_string = not in_multiline_string
            if in_multiline_string:
                fixed_lines.append(line)
                continue
            if not stripped or stripped.startswith('#'):
                fixed_lines.append(line)
                continue
            if stripped.startswith(('else:', 'elif', 'except:', 'finally:')):
                indent_level = max(0, indent_level - 1)
            fixed_lines.append('    ' * indent_level + stripped)
            if stripped.endswith(':'):
                indent_level += 1
            if i + 1 < len(lines):
                next_stripped = lines[i + 1].strip()
                if next_stripped.startswith(('else:', 'elif', 'except:', 'finally:')):
                    indent_level = max(0, indent_level - 1)
        
        code = '\n'.join(fixed_lines)
        for keyword in ['with', 'if', 'for', 'while', 'try', 'except', 'else', 'elif', 'def', 'class']:
            pattern = rf'({keyword}\s*.+?:)\s*(\S+)'
            code = re.sub(pattern, r'\1\n    \2', code)
        return '\n'.join(line.rstrip() for line in code.split('\n'))
    
    def execute(self, code, description="执行代码"):
        self._log(f"⚙️ 执行代码：{code[:300]}...")
        try:
            code = self._fix_ai_code(code)
            debug_file = os.path.join(CODE_SANDBOX_DIR, f"debug_{int(time.time())}.py")
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(code)
            
            exec_env = {
                'os': os, 'json': json, 'time': time, 'random': __import__('random'),
                'string': __import__('string'), 'datetime': __import__('datetime').datetime,
                'subprocess': __import__('subprocess'), 'shutil': __import__('shutil'),
                'pathlib': __import__('pathlib').Path, 'pyautogui': __import__('pyautogui'),
                'requests': __import__('requests'), 'open': open, 'print': print,
                '__builtins__': __builtins__
            }
            exec(code, exec_env, {})
            action_logger.log("CODE_EXECUTE", code[:500], "成功")
            return {"success": True, "message": f"✅ {description}"}
        except SyntaxError as e:
            error_msg = f"语法错误：{e} (行 {e.lineno})"
            return {"success": False, "message": error_msg}
        except Exception as e:
            return {"success": False, "message": f"执行失败：{e}"}
