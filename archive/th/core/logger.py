# ==================== 日志模块 ====================
import os
from datetime import datetime
from .config import LOGS_DIR

class ActionLogger:
    def __init__(self):
        os.makedirs(LOGS_DIR, exist_ok=True)
        self.log_file = os.path.join(LOGS_DIR, f"ai_actions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    
    def log(self, action, details, result=""):
        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(f"[{timestamp}] {action}\n")
                f.write(f"  详情：{details}\n")
                f.write(f"  结果：{result}\n")
                f.write("-" * 50 + "\n")
        except:
            pass

action_logger = ActionLogger()
