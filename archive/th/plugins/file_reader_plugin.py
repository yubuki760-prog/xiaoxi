# ==================== 文件读取插件 ====================
import sys
import os

# 添加父目录到路径，这样才能导入 core.plugin_manager
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class FileReaderPlugin(Plugin):
    name = "文件读取"
    description = "读取和识别电脑上的各种文件"
    version = "1.0.0"
    author = "筱溪助手"
    
    def get_capabilities(self):
        return [
            {"action": "read_file", "description": "读取文件内容"},
            {"action": "scan_folder", "description": "扫描文件夹"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "read_file":
                path = params.get('path', '')
                if not path:
                    return {"success": False, "message": "未指定文件路径"}
                if not os.path.exists(path):
                    return {"success": False, "message": f"文件不存在：{path}"}
                if os.path.isdir(path):
                    files = os.listdir(path)
                    return {"success": True, "message": f"文件夹内容：{files[:20]}", "files": files}
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                file_size = os.path.getsize(path)
                return {
                    "success": True, 
                    "message": f"文件内容：{content[:500]}...", 
                    "content": content,
                    "size_bytes": file_size,
                    "lines": len(content.splitlines())
                }
            return {"success": False, "message": "未知动作"}
        except Exception as e:
            return {"success": False, "message": str(e)}
