"""筱溪智能助手 —— PyInstaller 打包专用入口。

与 main.py 的差异：
- 跳过依赖自动安装 / 自动学习 / CMD 选择流程（打包版依赖已内置）
- frozen 模式下 BASE_DIR = exe 所在目录（core/paths.py 同口径）
"""
import contextlib
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parents[1]

os.environ["XIAOXI_PACKAGED"] = "1"
os.environ.setdefault("XIAOXI_PROJECT_ROOT", str(BASE_DIR))
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
os.chdir(BASE_DIR)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "writing":
        _writing_json = "--json" in sys.argv[2:]
        with contextlib.redirect_stdout(sys.stderr) if _writing_json else contextlib.nullcontext():
            from core.writing_cli import main as writing_cli_main

        return writing_cli_main(sys.argv[1:])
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
    app._main_closing = False

    def deferred_startup():
        from core.startup_learning import run_deferred_startup

        result = run_deferred_startup(
            app.ai_controller, learning_time=0, enable_downloads=False, log=print,
        )
        if app._main_closing:
            return

        def report():
            app.startup_result = result
            app.startup_complete = True
            app.add_log("打包版后台初始化完成，可使用写作中心。")

        with contextlib.suppress(Exception):
            root.after(0, report)

    import threading
    startup_thread = threading.Thread(target=deferred_startup, name="xiaoxi-startup", daemon=True)
    app._deferred_startup_thread = startup_thread
    startup_thread.start()

    def on_closing():
        if tkinter.messagebox.askokcancel("退出", "确定退出筱溪智能助手？"):
            app._main_closing = True
            startup_thread.join(timeout=2.0)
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
