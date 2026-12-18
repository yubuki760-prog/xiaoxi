import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.config import MACROS_DIR
from core.macro_recorder import MacroRecorder

# GUI 引用
root = None
button_record = None
button_play = None
button_stop = None
status_label = None
macro_recorder = MacroRecorder()

def ensure_macros_dir():
    os.makedirs(MACROS_DIR, exist_ok=True)

def start_recording():
    if not macro_recorder.start_recording():
        return
    status_label.config(text="🔴 正在录制... (按 ESC 停止)", foreground="red")
    button_record.config(state=tk.DISABLED)
    button_play.config(state=tk.DISABLED)

def stop_recording():
    if not macro_recorder.stop_recording():
        return
    status_label.config(text=f"💾 已录制 {len(macro_recorder.recording_data)} 个动作", foreground="orange")
    button_record.config(state=tk.NORMAL)
    button_play.config(state=tk.NORMAL)
    try:
        macro_recorder.save_macro("default")
        status_label.config(text="✅ 已保存", foreground="green")
    except Exception as e:
        status_label.config(text=f"❌ 保存失败：{e}", foreground="red")

def play_macro():
    if macro_recorder.is_recording:
        return
    if macro_recorder.load_macro("default") is None:
        status_label.config(text="⚠️ 未找到 default 宏", foreground="orange")
        return
    status_label.config(text="▶ 正在播放...", foreground="blue")
    button_record.config(state=tk.DISABLED)
    button_play.config(state=tk.DISABLED)
    button_stop.config(state=tk.NORMAL)
    def on_done():
        status_label.config(text="✅ 播放完成", foreground="green")
        button_stop.config(state=tk.DISABLED)
        button_record.config(state=tk.NORMAL)
        button_play.config(state=tk.NORMAL)
    macro_recorder.play_macro(callback=lambda: root.after(0, on_done))

def stop_playback():
    macro_recorder.stop_playback()
    status_label.config(text="⏹ 已停止", foreground="orange")

# GUI
def create_gui():
    global root, button_record, button_play, button_stop, status_label
    
    root = tk.Tk()
    root.title("📼 宏录制器")
    root.geometry("400x300")
    
    ttk.Label(root, text="📼 宏录制器", font=('Helvetica', 16, 'bold')).pack(pady=10)
    
    status_label = ttk.Label(root, text="⚫ 就绪", font=('Helvetica', 12))
    status_label.pack(pady=10)
    
    btn_frame = ttk.Frame(root)
    btn_frame.pack(pady=20)
    
    button_record = ttk.Button(btn_frame, text="🔴 录制", command=start_recording, width=12)
    button_record.pack(side=tk.LEFT, padx=5)
    
    button_play = ttk.Button(btn_frame, text="▶ 播放", command=play_macro, width=12)
    button_play.pack(side=tk.LEFT, padx=5)
    
    button_stop = ttk.Button(btn_frame, text="⏹ 停止", command=stop_playback, width=12, state=tk.DISABLED)
    button_stop.pack(side=tk.LEFT, padx=5)
    
    ttk.Button(root, text="📂 打开宏文件夹", command=lambda: os.startfile(os.path.abspath(MACROS_DIR))).pack(pady=5)  # nosec B606 —— 资源管理器打开固定目录（abspath 常量）
    ttk.Button(root, text="🚪 退出", command=root.destroy).pack(pady=5)
    
    ensure_macros_dir()
    root.mainloop()

if __name__ == "__main__":
    create_gui()
