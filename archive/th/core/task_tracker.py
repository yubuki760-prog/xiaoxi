# ==================== 任务追踪系统 ====================
import os
import json
import time
from datetime import datetime
from .config import TASK_TRACKING_DIR, KNOWLEDGE_BASE_DIR, NOVEL_PROJECTS_DIR, LEARNING_PLANS_DIR

class TaskTracker:
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        self.tasks_file = os.path.join(TASK_TRACKING_DIR, "active_tasks.json")
        self.completed_file = os.path.join(TASK_TRACKING_DIR, "completed_tasks.json")
        self.worldview_file = os.path.join(TASK_TRACKING_DIR, "worldviews.json")
        self.learning_plans_file = os.path.join(LEARNING_PLANS_DIR, "learning_plans.json")
        self.current_task = None
        self._init_files()
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _init_files(self):
        os.makedirs(TASK_TRACKING_DIR, exist_ok=True)
        os.makedirs(NOVEL_PROJECTS_DIR, exist_ok=True)
        os.makedirs(LEARNING_PLANS_DIR, exist_ok=True)
        
        if not os.path.exists(self.tasks_file):
            with open(self.tasks_file, 'w', encoding='utf-8') as f:
                json.dump({"active_tasks": []}, f, indent=2, ensure_ascii=False)
        
        if not os.path.exists(self.completed_file):
            with open(self.completed_file, 'w', encoding='utf-8') as f:
                json.dump({"completed_tasks": []}, f, indent=2, ensure_ascii=False)
        
        if not os.path.exists(self.worldview_file):
            with open(self.worldview_file, 'w', encoding='utf-8') as f:
                json.dump({"worldviews": []}, f, indent=2, ensure_ascii=False)
        
        if not os.path.exists(self.learning_plans_file):
            with open(self.learning_plans_file, 'w', encoding='utf-8') as f:
                json.dump({"learning_plans": []}, f, indent=2, ensure_ascii=False)
    
    def start_task(self, task_name, task_type="novel", total_chapters=1, worldview_id=None):
        task = {
            "id": f"task_{int(time.time())}",
            "name": task_name,
            "type": task_type,
            "status": "in_progress",
            "total_chapters": total_chapters,
            "current_chapter": 1,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "worldview_id": worldview_id,
            "chapters": [],
            "worldview_summary": "",
            "characters": [],
            "settings": {},
            "notes": "",
            "inspiration_log": []
        }
        
        with open(self.tasks_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        data["active_tasks"].append(task)
        with open(self.tasks_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        self.current_task = task
        self._log(f"📝 开始任务：{task_name}（共{total_chapters}章）")
        return task
    
    def update_chapter(self, chapter_num, content, save_path=None):
        if not self.current_task:
            return {"success": False, "message": "没有活跃任务"}
        
        if save_path:
            chapter_file = os.path.join(save_path, f"chapter_{chapter_num:03d}.txt")
            with open(chapter_file, 'w', encoding='utf-8') as f:
                f.write(content)
        
        chapter_record = {
            "chapter": chapter_num,
            "content_length": len(content),
            "saved_at": save_path,
            "completed_at": datetime.now().isoformat()
        }
        
        with open(self.tasks_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for task in data["active_tasks"]:
            if task["id"] == self.current_task["id"]:
                existing = False
                for ch in task["chapters"]:
                    if ch["chapter"] == chapter_num:
                        ch.update(chapter_record)
                        existing = True
                        break
                if not existing:
                    task["chapters"].append(chapter_record)
                
                task["current_chapter"] = max(task["current_chapter"], chapter_num + 1)
                task["updated_at"] = datetime.now().isoformat()
                self.current_task = task
                break
        
        with open(self.tasks_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        self._log(f"✅ 第{chapter_num}章已保存（{len(content)}字）")
        return {"success": True, "chapter": chapter_num, "length": len(content)}
    
    def add_inspiration(self, inspiration_text, category="worldview"):
        if not self.current_task:
            return False
        
        inspiration = {
            "id": f"insp_{int(time.time())}",
            "content": inspiration_text,
            "category": category,
            "timestamp": datetime.now().isoformat()
        }
        
        with open(self.tasks_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for task in data["active_tasks"]:
            if task["id"] == self.current_task["id"]:
                task["inspiration_log"].append(inspiration)
                task["updated_at"] = datetime.now().isoformat()
                self.current_task = task
                break
        
        with open(self.tasks_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        return True
    
    def update_worldview(self, worldview_summary, characters=None, settings=None):
        if not self.current_task:
            return False
        
        with open(self.tasks_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for task in data["active_tasks"]:
            if task["id"] == self.current_task["id"]:
                task["worldview_summary"] = worldview_summary
                if characters:
                    task["characters"] = characters
                if settings:
                    task["settings"] = settings
                task["updated_at"] = datetime.now().isoformat()
                self.current_task = task
                break
        
        with open(self.tasks_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        self._save_worldview()
        return True
    
    def _save_worldview(self):
        if not self.current_task:
            return
        
        worldview_id = self.current_task.get("worldview_id", f"world_{int(time.time())}")
        
        with open(self.worldview_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        existing = False
        for wv in data["worldviews"]:
            if wv["id"] == worldview_id:
                wv.update({
                    "summary": self.current_task.get("worldview_summary", ""),
                    "characters": self.current_task.get("characters", []),
                    "settings": self.current_task.get("settings", {}),
                    "updated_at": datetime.now().isoformat(),
                    "related_works": wv.get("related_works", []) + [self.current_task["name"]]
                })
                existing = True
                break
        
        if not existing:
            data["worldviews"].append({
                "id": worldview_id,
                "name": self.current_task["name"],
                "summary": self.current_task.get("worldview_summary", ""),
                "characters": self.current_task.get("characters", []),
                "settings": self.current_task.get("settings", {}),
                "created_at": datetime.now().isoformat(),
                "related_works": [self.current_task["name"]]
            })
        
        with open(self.worldview_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def get_worldview(self, worldview_id):
        with open(self.worldview_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for wv in data["worldviews"]:
            if wv["id"] == worldview_id:
                return wv
        
        return None
    
    def list_worldviews(self):
        with open(self.worldview_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data["worldviews"]
    
    def get_task_context(self):
        if not self.current_task:
            return "\n【任务状态】无活跃任务"
        
        completed = len([c for c in self.current_task["chapters"] if c.get("completed_at")])
        total = self.current_task["total_chapters"]
        
        recent_inspirations = self.current_task.get("inspiration_log", [])[-5:]
        inspiration_text = ""
        if recent_inspirations:
            inspiration_text = "\n【最近灵感交流】\n"
            for insp in recent_inspirations:
                inspiration_text += f"- {insp['content'][:100]}...\n"
        
        return f"""
【当前任务】{self.current_task["name"]}
【进度】已完成 {completed}/{total} 章
【当前章节】第 {self.current_task["current_chapter"]} 章
【任务类型】{self.current_task["type"]}
【世界观】{self.current_task.get("worldview_summary", "未设定")[:200]}
{inspiration_text}
【注意事项】保持角色一致性、情节连贯性、文风统一
"""
    
    def complete_task(self):
        if not self.current_task:
            return {"success": False, "message": "没有活跃任务"}
        
        with open(self.tasks_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        completed_data = {"completed_tasks": []}
        if os.path.exists(self.completed_file):
            with open(self.completed_file, 'r', encoding='utf-8') as f:
                completed_data = json.load(f)
        
        for task in data["active_tasks"]:
            if task["id"] == self.current_task["id"]:
                task["status"] = "completed"
                task["completed_at"] = datetime.now().isoformat()
                completed_data["completed_tasks"].append(task)
                data["active_tasks"].remove(task)
                break
        
        with open(self.tasks_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        with open(self.completed_file, 'w', encoding='utf-8') as f:
            json.dump(completed_data, f, indent=2, ensure_ascii=False)
        
        self._log(f"🎉 任务完成：{self.current_task['name']}")
        self.current_task = None
    
    def get_active_tasks(self):
        with open(self.tasks_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data["active_tasks"]
    
    def switch_task(self, task_id):
        with open(self.tasks_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for task in data["active_tasks"]:
            if task["id"] == task_id:
                self.current_task = task
                self._log(f"🔄 切换到任务：{task['name']}")
                return True
        
        return False
    
    def create_novel_project(self, title, worldview_id=None):
        project_dir = os.path.join(NOVEL_PROJECTS_DIR, f"{title}_{datetime.now().strftime('%Y%m%d')}")
        os.makedirs(project_dir, exist_ok=True)
        
        os.makedirs(os.path.join(project_dir, "chapters"), exist_ok=True)
        os.makedirs(os.path.join(project_dir, "notes"), exist_ok=True)
        os.makedirs(os.path.join(project_dir, "characters"), exist_ok=True)
        
        metadata = {
            "title": title,
            "worldview_id": worldview_id,
            "created_at": datetime.now().isoformat(),
            "project_path": project_dir
        }
        
        with open(os.path.join(project_dir, "metadata.json"), 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        
        return project_dir
    
    def save_learning_plan(self, plan):
        """保存学习计划"""
        with open(self.learning_plans_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        data["learning_plans"].append(plan)
        data["learning_plans"] = data["learning_plans"][-50:]
        
        with open(self.learning_plans_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def get_learning_history(self):
        """获取学习历史"""
        with open(self.learning_plans_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data["learning_plans"]
