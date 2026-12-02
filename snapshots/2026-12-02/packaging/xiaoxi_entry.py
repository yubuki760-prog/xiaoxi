"""筱溪智能助手 —— PyInstaller 打包专用入口。

与 main.py 的差异：
- 跳过依赖自动安装 / 自动学习 / CMD 选择流程（打包版依赖已内置）
- frozen 模式下 BASE_DIR = exe 所在目录（core/paths.py 同口径）
"""
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parents[1]

os.environ["XIAOXI_PACKAGED"] = "1"
os.environ.setdefault("XIAOXI_PROJECT_ROOT", str(BASE_DIR))
os.chdir(BASE_DIR)


def main():
    try:
        from core.config import init_directories
        init_directories()
    except Exception as e:
        print(f"⚠️ 目录初始化失败：{e}")

    import tkinter as tk
    import tkinter.messagebox

    from core.gui import CompleteAssistantGUI

    root = tk.Tk()
    root.title("❤️ 筱溪 - 智能助手（完整合并增强版）")
    root.geometry("1400x900")

    app = CompleteAssistantGUI(root, startup_result=None)

    def on_closing():
        if tkinter.messagebox.askokcancel("退出", "确定退出筱溪智能助手？"):
            try:
                app.ai_controller._save_conversation_history()
                app.ai_controller._save_learning_history()
                app.ai_controller.personality.save_personality()
                app.ai_controller.interruption_handler.stop_listening()
            except Exception:
                pass
            finally:
                root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
