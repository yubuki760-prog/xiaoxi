# ==================== 主程序入口 ====================
# 启动流程：CMD 学习 → GUI 界面
import sys
import os
import time
import json
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ==================== 第一步：依赖检查 ====================
print("\n" + "="*60)
print("🚀 筱溪智能助手 - 启动程序")
print("="*60)

from core.dependency_manager import check_and_install_dependencies

if not check_and_install_dependencies():
    print("\n❌ 依赖环境未就绪。")
    input("按回车退出...")
    sys.exit(1)

print("\n✅ 依赖检查通过")

# ==================== 第二步：CMD 学习时间选择 ====================
print("\n" + "="*60)
print("📚 启动学习设置")
print("="*60)

print("""
请选择启动学习时长：

  1. ⚡ 快速学习（5 分钟）
  2. 📖 标准学习（15 分钟）
  3. 📚 深度学习（30 分钟）
  4. 🎓 完整学习（60 分钟）
  5. ⏭️  跳过学习

""")

while True:
    choice = input("请输入选项 (1-5)，默认 15 分钟 [回车]: ").strip()
    
    if choice == "" or choice == "2":
        learning_time = 15
        break
    elif choice == "1":
        learning_time = 5
        break
    elif choice == "3":
        learning_time = 30
        break
    elif choice == "4":
        learning_time = 60
        break
    elif choice == "5":
        learning_time = 0
        break
    else:
        print("⚠️  无效选项，请重新输入")

# ==================== 第三步：执行启动学习 ====================
print("\n" + "="*60)
print("🔄 正在执行启动学习...")
print("="*60)

startup_result = {
    "plugins_loaded": 0,
    "rules_loaded": 0,
    "scan_duration_minutes": 0,
    "recommendations": 0,
    "learning_time_minutes": learning_time,
    "success": False,
    "error": None
}

try:
    start_time = time.time()
    
    # 导入 AI 控制器
    from core.ai_controller import AIController
    
    # 创建 AI 控制器实例（不启动 GUI）
    ai_controller = AIController(log_callback=lambda msg: print(f"  {msg}"))
    
    # 执行启动流程
    print(f"\n📖 学习时长：{learning_time} 分钟")
    print("-"*60)
    
    startup_result = ai_controller.startup(learning_time_minutes=learning_time)
    
    # 计算耗时
    end_time = time.time()
    startup_result["scan_duration_minutes"] = (end_time - start_time) / 60
    startup_result["success"] = True
    
    print("-"*60)
    print(f"\n✅ 启动学习完成！耗时：{startup_result['scan_duration_minutes']:.1f} 分钟")
    
except Exception as e:
    import traceback
    startup_result["error"] = str(e)
    startup_result["success"] = False
    print(f"\n❌ 启动学习失败：{e}")
    traceback.print_exc()
    print("\n⚠️  将继续启动 GUI，但部分功能可能不可用...")
    time.sleep(3)

# ==================== 第四步：显示启动报告 ====================
print("\n" + "="*60)
print("📊 启动报告")
print("="*60)

print(f"""
🔌 加载插件：{startup_result.get('plugins_loaded', 0)} 个
📜 加载规则：{startup_result.get('rules_loaded', 0)} 条
⏱️  启动耗时：{startup_result.get('scan_duration_minutes', 0):.1f} 分钟
💡 发现建议：{startup_result.get('recommendations', 0)} 条
""")

if startup_result.get('success'):
    print("✅ 系统状态：正常")
else:
    print(f"⚠️  系统状态：部分功能受限 - {startup_result.get('error', '未知错误')}")

print("="*60)

# ==================== 第五步：启动 GUI 界面 ====================
print("\n️  正在启动图形界面...")
print("-"*60)

try:
    import tkinter as tk
    import tkinter.messagebox
    
    from core.gui import CompleteAssistantGUI
    
    root = tk.Tk()
    
    # 传递启动结果给 GUI
    app = CompleteAssistantGUI(root, startup_result=startup_result)
    
    def on_closing():
        if tkinter.messagebox.askokcancel("退出", "确定退出筱溪智能助手？"):
            # 保存数据
            try:
                app.ai_controller._save_conversation_history()
                app.ai_controller._save_learning_history()
            except:
                pass
            root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    
    print("✅ GUI 已启动")
    print("-"*60)
    print("💡 提示：按 F6 开始录制宏，F7 播放，ESC 停止")
    print("💡 提示：在聊天中输入'学习'可以触发主动学习")
    print("💡 提示：输入'查看规则'可以管理永久规则")
    print("="*60)
    
    root.mainloop()
    
except Exception as e:
    import traceback
    print(f"\n❌ GUI 启动失败：{e}")
    traceback.print_exc()
    print("\n按回车退出...")
    input()
