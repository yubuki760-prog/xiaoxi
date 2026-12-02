# ==================== 多媒体插件 ====================
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class MultimediaPlugin(Plugin):
    name = "多媒体识别"
    description = "识别图片和视频内容"
    version = "1.0.0"
    author = "筱溪助手"
    
    def get_capabilities(self):
        return [
            {"action": "analyze_image", "description": "分析图片"},
            {"action": "analyze_video", "description": "分析视频"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "analyze_image":
                path = params.get("path", "")
                if not os.path.exists(path):
                    return {"success": False, "message": "文件不存在"}
                file_size = os.path.getsize(path)
                return {"success": True, "message": f"图片已读取：{path}", "size_bytes": file_size}
            elif action == "analyze_video":
                path = params.get("path", "")
                if not os.path.exists(path):
                    return {"success": False, "message": "文件不存在"}
                return {"success": True, "message": f"视频已读取：{path}", "status": "功能开发中"}
            return {"success": False, "message": "未知动作"}
        except Exception as e:
            return {"success": False, "message": str(e)}
