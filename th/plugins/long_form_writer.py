# ==================== 长文本写作插件 ====================
import sys
import os
import json

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin
from core.task_tracker import TaskTracker
from datetime import datetime

class LongFormWriterPlugin(Plugin):
    name = "长文本写作"
    description = "专门用于完成长篇小说、大型文档等长篇写作任务"
    version = "1.0.0"
    author = "筱溪助手"
    
    def __init__(self, log_callback=None):
        super().__init__(log_callback)
        self.task_tracker = TaskTracker(log_callback)
        self.desktop_path = os.path.join(
            os.environ.get('USERPROFILE', 'C:\\Users\\Administrator'), 
            'Desktop'
        )
    
    def get_capabilities(self):
        return [
            {"action": "start_novel", "description": "开始小说创作任务"},
            {"action": "write_chapter", "description": "撰写章节"},
            {"action": "continue_novel", "description": "继续未完成小说"},
            {"action": "save_novel", "description": "保存小说到桌面"},
            {"action": "get_novel_progress", "description": "获取小说进度"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "start_novel":
                return self._start_novel(params)
            elif action == "write_chapter":
                return self._write_chapter(params)
            elif action == "continue_novel":
                return self._continue_novel(params)
            elif action == "save_novel":
                return self._save_novel(params)
            elif action == "get_novel_progress":
                return self._get_novel_progress()
            else:
                return {"success": False, "message": f"未知动作：{action}"}
        except Exception as e:
            return {"success": False, "message": f"执行失败：{e}"}
    
    def _start_novel(self, params):
        """开始小说创作"""
        title = params.get('title', '未命名小说')
        chapters = params.get('chapters', 10)
        genre = params.get('genre', '通用')
        outline = params.get('outline', '')
        
        # 创建小说文件夹
        novel_dir = os.path.join(self.desktop_path, f"小说_{title}_{datetime.now().strftime('%Y%m%d')}")
        os.makedirs(novel_dir, exist_ok=True)
        
        # 保存大纲
        if outline:
            with open(os.path.join(novel_dir, "大纲.txt"), 'w', encoding='utf-8') as f:
                f.write(outline)
        
        # 启动任务追踪
        self.task_tracker.start_task(title, "novel", chapters)
        
        # 保存元数据
        metadata = {
            "title": title,
            "genre": genre,
            "total_chapters": chapters,
            "outline": outline,
            "created_at": datetime.now().isoformat(),
            "save_path": novel_dir
        }
        with open(os.path.join(novel_dir, "元数据.json"), 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        
        self._log(f"📖 开始创作：{title}（{chapters}章）")
        return {
            "success": True,
            "message": f"小说项目已创建：{novel_dir}",
            "novel_dir": novel_dir,
            "task_id": self.task_tracker.current_task["id"]
        }
    
    def _write_chapter(self, params):
        """撰写章节"""
        chapter_num = params.get('chapter', 1)
        content = params.get('content', '')
        
        if not self.task_tracker.current_task:
            return {"success": False, "message": "没有活跃的小说任务"}
        
        novel_dir = params.get('novel_dir', self.desktop_path)
        result = self.task_tracker.update_chapter(chapter_num, content, novel_dir)
        
        return result
    
    def _continue_novel(self, params):
        """继续未完成小说"""
        tasks = self.task_tracker.get_active_tasks()
        if not tasks:
            return {"success": False, "message": "没有未完成的任务"}
        
        # 返回最后一个活跃任务
        last_task = tasks[-1]
        self.task_tracker.current_task = last_task
        
        return {
            "success": True,
            "message": f"继续任务：{last_task['name']}",
            "current_chapter": last_task["current_chapter"],
            "total_chapters": last_task["total_chapters"],
            "completed_chapters": len(last_task["chapters"])
        }
    
    def _save_novel(self, params):
        """合并保存小说"""
        if not self.task_tracker.current_task:
            return {"success": False, "message": "没有活跃任务"}
        
        novel_dir = params.get('novel_dir', self.desktop_path)
        title = self.task_tracker.current_task["name"]
        
        # 合并所有章节
        full_content = f"# {title}\n\n"
        chapters = sorted(self.task_tracker.current_task["chapters"], 
                         key=lambda x: x["chapter"])
        
        for ch in chapters:
            chapter_file = os.path.join(novel_dir, f"chapter_{ch['chapter']:03d}.txt")
            if os.path.exists(chapter_file):
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    full_content += f"\n\n## 第{ch['chapter']}章\n\n"
                    full_content += f.read()
        
        # 保存完整版本
        full_path = os.path.join(novel_dir, f"{title}_完整版.txt")
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(full_content)
        
        # 完成任务
        self.task_tracker.complete_task()
        
        total_words = len(full_content)
        self._log(f"🎉 小说完成：{total_words}字")
        
        return {
            "success": True,
            "message": f"小说已保存：{full_path}",
            "total_words": total_words,
            "total_chapters": len(chapters)
        }
    
    def _get_novel_progress(self):
        """获取小说进度"""
        if not self.task_tracker.current_task:
            return {"success": False, "message": "没有活跃任务"}
        
        task = self.task_tracker.current_task
        completed = len(task["chapters"])
        total = task["total_chapters"]
        
        return {
            "success": True,
            "title": task["name"],
            "completed": completed,
            "total": total,
            "progress": f"{completed}/{total} 章 ({completed/total*100:.1f}%)"
        }
