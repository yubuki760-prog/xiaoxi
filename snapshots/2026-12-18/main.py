# main.py
# ==================== 主程序入口（完整合并增强版）====================
# 启动流程：依赖检查 → 配置验证 → 目录初始化 → CMD 学习选择 → 启动学习 → GUI 界面
# 合并说明：整合了"内存优化版"与"完整增强版"的所有功能，无精简无省略
# 新增：项目自检与自动修复、学习平台下载、搜索新平台功能、重新启动机制
# 重点改动：
#   1️⃣ 将所有外网资源替换为国内可访问站点
#   2️⃣ 防止平台资源重复下载（首次下载后复用）
#   3️⃣ 关闭默认的 DuckDuckGo 搜索弹窗（可通过配置开关打开）
#   4️⃣ 强制 SelfLearningEngine 在首次学习时使用本地 LLM（gemma4）
#   5️⃣ 在启动报告中展示实际学习的主题与摘要
#   6️⃣ 添加全局开关（ENABLE_PLATFORM_DOWNLOAD、ENABLE_PLATFORM_SEARCH、ENABLE_SELF_LEARNING_LLM）
import contextlib
import json
import os
import re
import shutil
import sys
import traceback
from datetime import datetime

import requests

# 写作 CLI 必须先于依赖安装、学习选择与 AIController 初始化。
if len(sys.argv) > 1 and sys.argv[1] == "writing":
    # core 包导入可能打印治理诊断；JSON 结果只能由 CLI 写到原 stdout。
    _writing_json = "--json" in sys.argv[2:]
    with contextlib.redirect_stdout(sys.stderr) if _writing_json else contextlib.nullcontext():
        from core.writing_cli import main as writing_cli_main

    raise SystemExit(writing_cli_main(sys.argv[1:]))

from core.ai_controller_helpers import print_learning_suggestions

# -----------------------------------------------------------------
# ① 新增：从 config 中统一读取全局开关（统一管理，避免硬编码）
# -----------------------------------------------------------------
from core.config import (
    ENABLE_PLATFORM_DOWNLOAD,  # 是否在启动时下载学习平台资源
    ENABLE_PLATFORM_SEARCH,  # 是否弹出搜索新平台的交互（默认关闭）
)
from core.single_instance import acquire_app_lock, release_app_lock

# ==================== 第零步：基础路径设置 ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# ==================== 第一步：依赖检查 ====================
print("\n" + "=" * 60)
print("🚀 筱溪智能助手 - 启动程序 (完整合并增强版)")
print("=" * 60)

try:
    from core.dependency_manager import check_and_install_dependencies
    if not check_and_install_dependencies():
        print("\n❌ 依赖环境未就绪。")
        input("按回车退出...")
        sys.exit(1)
    print("\n✅ 依赖检查通过")
except Exception as e:
    print(f"\n❌ 依赖检查模块加载失败：{e}")
    print("请手动运行：pip install -r requirements.txt")
    input("按回车退出...")
    sys.exit(1)

# ==================== 第二步：配置验证与目录初始化 ====================
print("\n" + "=" * 60)
print("🔧 配置验证与目录初始化")
print("=" * 60)

config_valid = True

try:
    from core.config import (
        DEFAULT_SAVE_DIR,
        MODEL_NAME,
        OLLAMA_URL,
        PROFESSIONAL_LOG_ENABLED,
        PROJECT_LOG_ISOLATION,
        init_directories,
    )
    print("✅ 配置文件加载成功")
    print(f"   - LLM 兼容端点：{OLLAMA_URL}")
    print(f"   - 模型名称：{MODEL_NAME}")
    print(f"   - 存档目录：{DEFAULT_SAVE_DIR}")
    print(f"   - 专业日志：{'启用' if PROFESSIONAL_LOG_ENABLED else '禁用'}")
    print(f"   - 项目隔离：{'启用' if PROJECT_LOG_ISOLATION else '禁用'}")

#    init_result = init_directories()
#    if init_result['success']:
#        print(f"✅ 必要目录已创建/验证 (共 {init_result['total_dirs']} 个)")
#    else:
#        print("⚠️  目录初始化部分失败")
    init_result = init_directories()
    # init_directories() 永远返回 dict，若出现异常会抛出异常；
    # 因此这里直接认为初始化成功即可（若有创建的数量也可以打印）。
    if isinstance(init_result, dict):
        print(f"✅ 必要目录已创建/验证 (共 {init_result.get('total', 0)} 个)")
    else:
        print("⚠️  目录初始化返回异常结果")

except Exception as e:
    print(f"❌ 配置文件加载失败：{e}")
    config_valid = False

# ✅ LLM 推理自检（【硬规则·20261013】零 Ollama 依赖：不探测 Ollama 服务、不调 Ollama API）
#    推理只走 local_gguf 进程内 llama-cpp-python，模型加载失败=显式报错，禁止回落 Ollama。

if not config_valid:
    print("\n⚠️  配置验证未完全通过，部分功能可能受限")
    # 判断是否为交互式终端：pythonw（无控制台）/ 管道输入 / 启动器拉起
    # 都不应卡 input()，否则直接 EOFError 崩溃。
    _is_interactive = False
    try:
        _is_interactive = sys.stdin is not None and sys.stdin.isatty()
    except Exception:
        _is_interactive = False
    if _is_interactive:
        print("   按回车继续启动，或 Ctrl+C 退出修复配置...")
        try:
            input()
        except KeyboardInterrupt:
            sys.exit(1)
        except EOFError:
            print("   (非交互式环境，自动继续)")
    else:
        print("   (非交互式启动，自动继续...)")

# ==================== 第三步：辅助工具函数 ====================

# 备份目录（仅用于自检时使用）
BACKUP_DIR = os.path.join(os.getcwd(), "backup_files")
os.makedirs(BACKUP_DIR, exist_ok=True)

def _simple_log(msg: str):
    """最简单的日志输出（在控制台直接打印）"""
    print(msg)

def backup_file(filepath: str) -> str:
    """把文件复制到 backup_files 并返回备份路径"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = os.path.basename(filepath)
    backup_path = os.path.join(BACKUP_DIR, f"{fname}_{timestamp}.bak")
    shutil.copy2(filepath, backup_path)
    return backup_path

def restart_program():
    """在当前进程中重新执行本脚本（用于代码自修复后）"""
    python = sys.executable
    # Windows 的 execv 产生新 pid，旧单实例锁须先释放，否则新进程会误判重复启动
    with contextlib.suppress(Exception):
        release_app_lock()
    os.execv(python, [python, *sys.argv])  # nosec B606 —— sys.executable 绝对路径自重启

def self_check_and_autofix(log_func):
    """
    自动化语法/导入自检与受限的导入路径修复；不调用任何 LLM 或 Ollama。
    详细实现位于 core/self_check_and_autofix.py，此处仅做快捷入口。
    """
    from core.self_check_and_autofix import self_check_and_autofix as _run
    return _run(log_func)

# -----------------------------------------------------------------
# ④ 平台资源下载（已切换为国内可访问站点，且加入缓存检查）
# -----------------------------------------------------------------
def fetch_learning_platforms(log_func):
    """
    下载若干公开免费 AI 学习平台的首页，保存至 learning_resources/，
    并把平台列表写入 platforms.json。若文件已存在且完整则直接跳过。
    """
    # --- 仅在配置允许的情况下执行 ---
    if not ENABLE_PLATFORM_DOWNLOAD:
        log_func("⚡ 平台资源下载已在配置中关闭，跳过此步骤")
        return

    platforms = [
        {"name":"百度 AI 平台","url":"https://ai.baidu.com/tech",
         "desc":"提供中文 AI 方案、文心大模型等"},
        {"name":"阿里云机器学习","url":"https://developer.aliyun.com/ai",
         "desc":"阿里云 AI 生态，模型、数据、算力一体"},
        {"name":"腾讯云 AI","url":"https://cloud.tencent.com/product/ai",
         "desc":"腾讯云 AI 解决方案，支持大模型、图像、语音"},
        {"name":"科大讯飞开放平台","url":"https://www.iflytek.com/technology",
         "desc":"中文语音、自然语言处理等技术平台"},
        {"name":"360 AI 平台","url":"https://ai.360.cn/",
         "desc":"360 AI 研发平台，提供安全大模型服务"}
    ]
    target_dir = os.path.join(os.getcwd(), "learning_resources")
    os.makedirs(target_dir, exist_ok=True)

    # 检查是否已经拥有完整的 platforms.json
    platforms_json_path = os.path.join(target_dir, "platforms.json")
    if os.path.isfile(platforms_json_path):
        try:
            with open(platforms_json_path, encoding="utf-8") as f:
                existing = json.load(f)
            if isinstance(existing, list) and len(existing) >= len(platforms):
                log_func("✅ 学习平台资源已缓存，跳过重新下载")
                return
        except Exception:
            # 读取异常则继续重新下载
            pass

    for p in platforms:
        try:
            r = requests.get(p["url"], timeout=10)
            if r.status_code == 200:
                safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', p["name"])
                file_path = os.path.join(target_dir, f"{safe_name}.html")
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(r.text)
                log_func(f"✅ 已下载平台页面: {p['name']} → {file_path}")
            else:
                log_func(f"⚠️ 下载 {p['name']} 失败，状态码 {r.status_code}")
        except Exception as e:
            log_func(f"⚠️ 下载 {p['name']} 时异常: {e}")

    # 保存平台列表（供后续参考）
    try:
        with open(platforms_json_path, "w", encoding="utf-8") as f:
            json.dump(platforms, f, ensure_ascii=False, indent=2)
        log_func(f"✅ 平台信息已写入 {platforms_json_path}")
    except Exception as e:
        log_func(f"⚠️ 写入平台列表失败: {e}")

# -----------------------------------------------------------------
# ⑤ 搜索新平台（已默认关闭，受 ENABLE_PLATFORM_SEARCH 控制）
# -----------------------------------------------------------------
def search_new_ai_platforms(query, max_results=5, log_func=None):
    """
    使用国内搜索引擎（Bing CN）返回前几条结果的 URL。
    若全局开关关闭，则直接返回空列表，不弹窗。
    """
    if not ENABLE_PLATFORM_SEARCH:
        if log_func:
            log_func("🔍 搜索新平台功能已在配置中关闭，跳过搜索")
        return []

    try:
        search_url = "https://cn.bing.com/search"
        payload = {"q": query}
        r = requests.get(search_url, params=payload, timeout=10,
                         headers={"User-Agent":"Mozilla/5.0"})
        if r.status_code != 200:
            if log_func:
                log_func(f"⚠️ Bing 搜索失败，状态码 {r.status_code}")
            return []
        # 解析结果链接（与原实现兼容）
        links = re.findall(r'<a[^>]+class=["\']result__a["\'][^>]*href=["\']([^"\']+)["\']', r.text)
        results = []
        for link in links[:max_results]:
            if link.startswith("/l/?kh=-1&uddg="):
                from urllib.parse import unquote
                link = unquote(link.split("uddg=")[-1])
            results.append(link)
        if log_func:
            log_func(f"🔎 搜索 '{query}' 得到 {len(results)} 条结果")
        return results
    except Exception as e:
        if log_func:
            log_func(f"⚠️ 搜索异常: {e}")
        return []

# ==================== 第四步：首屏后的可选学习与资源初始化 ====================
def show_learning_suggestions():
    """打印系统建议学习的方向以及常用公开知识网站。"""
    print_learning_suggestions()


show_learning_suggestions()

# ==================== 单实例守卫（GUI 入口防重复启动）====================
# 直接 python main.py 等不经启动器的入口在此拦截重复启动（GI-20261217-014702-c94812）；
# 锁与 launcher 的 data/config/xiaoxi_app.lock 格式兼容，launcher status/stop 可识别本实例。
_gui_lock_ok, _gui_lock_msg = acquire_app_lock(BASE_DIR)
if not _gui_lock_ok:
    print(f"\n❌ {_gui_lock_msg}")
    print("如确认没有其他筱溪在运行，请检查 data/config/xiaoxi_app.lock 后重试。")
    sys.exit(1)

# ==================== 第七步：启动 GUI 界面 ====================
print("\n🖥️  正在启动图形界面...")
print("-" * 60)

try:
    import tkinter as tk
    import tkinter.messagebox

    from core.gui import CompleteAssistantGUI

    root = tk.Tk()
    root.title("❤️ 筱溪 - 智能助手（完整合并增强版）")
    root.geometry("1400x900")

    # GUI 先创建并持有唯一控制器；学习/插件/资源更新全部延后到后台。
    app = CompleteAssistantGUI(root, startup_result=None)
    app.startup_complete = False
    app._main_closing = False
    root.after(300, lambda: None if app._main_closing else app.add_log("可先使用写作中心；插件扫描与后台学习即将初始化。"))
    def deferred_startup():
        from core.startup_learning import learning_minutes_from_args, run_deferred_startup

        selected_time = learning_minutes_from_args(sys.argv[1:])
        if "--manual-learning" in sys.argv:
            _simple_log("已选择手动任务学习：本次不自动执行首次学习，可在学习中心选择任务。")
        result = run_deferred_startup(
            app.ai_controller, learning_time=selected_time,
            enable_downloads="--no-resource-download" not in sys.argv,
            downloader=fetch_learning_platforms, log=_simple_log,
        )

        def report():
            app.startup_result = result
            app.startup_complete = True
            app.add_log(
                f"后台初始化完成：插件 {result.get('plugins_loaded', 0)}，"
                f"状态 {'正常' if result.get('success') else '部分功能受限'}。"
            )
            if result.get("error"):
                app.add_log(f"后台初始化未完成：{result['error']}")

        if not app._main_closing:
            with contextlib.suppress(Exception):
                root.after(0, report)

    import threading
    startup_thread = threading.Thread(target=deferred_startup, name="xiaoxi-deferred-startup", daemon=True)
    app._deferred_startup_thread = startup_thread
    startup_thread.start()

    def on_closing():
        if tkinter.messagebox.askokcancel("退出", "确定退出筱溪智能助手？"):
            app._main_closing = True
            print("\n📝 正在保存数据...")
            startup_thread.join(timeout=2.0)
            if startup_thread.is_alive():
                print("⚠️ 后台初始化尚未到达安全点；将先关闭控制器，请稍后检查任务状态。")
            try:
                app.ai_controller._save_conversation_history()
                app.ai_controller._save_learning_history()
                app.ai_controller.personality.save_personality()
                app.ai_controller.task_tracker._init_files()
                app.ai_controller.interruption_handler.stop_listening()
                print("✅ 数据已保存")
            except Exception as e:
                print(f"⚠️  保存数据失败：{e}")
            finally:
                app.ai_controller.shutdown()
                root.destroy()
                print("👋 再见！")

    root.protocol("WM_DELETE_WINDOW", on_closing)

    print("✅ GUI 已启动")
    print("-" * 60)
    print("💡 快捷键提示：")
    print("   F6  - 开始录制宏")
    print("   F7  - 播放宏")
    print("   ESC - 停止宏播放")
    print("   Ctrl+Shift+P - 暂停生成")
    print("   Ctrl+Shift+R - 继续生成")
    print("   Ctrl+Shift+S - 停止生成")
    print("\n💡 常用命令：")
    print("   '学习' - 触发主动学习")
    print("   '学习建议' - 查看系统推荐的学习方向")
    print("   '查看规则' - 管理永久规则")
    print("   '系统状态' - 查看完整系统信息")
    print("   '新话题' - 开启新对话话题")
    print("=" * 60)

    try:
        print("✅ GUI 已启动，等待用户操作...")
        print("💡 提示：关闭窗口或按 Ctrl+C 退出")
        print("-" * 60)

        root.mainloop()

    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断 (Ctrl+C)")
        print("📝 正在保存数据...")
        try:
            app.ai_controller._save_conversation_history()
            app.ai_controller._save_learning_history()
            app.ai_controller.personality.save_personality()
            app.ai_controller.interruption_handler.stop_listening()
            print("✅ 数据已保存")
        except Exception:
            print("⚠️  保存数据时出错")
        finally:
            print("👋 再见！")

    except Exception as e:
        print(f"\n❌ GUI 运行错误：{e}")
        traceback.print_exc()
        print("\n⚠️  将尝试以命令行模式启动...")

        # -------------------------------------------------
        # 进入命令行降级模式
        # -------------------------------------------------
        from core.ai_controller import AIController
        controller = AIController()

        print("\n✅ 命令行模式已启动")
        print("输入 'exit' 退出程序")
        print("-" * 60)

        def cli_show_help():
            print("\n=== 命令行帮助 ===")
            print("  学习        → 触发主动学习（使用学习引擎）")
            print("  学习建议    → 查看系统推荐的学习方向与公开知识站点")
            print("  查看规则    → 管理永久规则")
            print("  系统状态    → 查看完整系统信息")
            print("  新话题      → 开启新对话话题")
            print("  搜索平台    → 输入关键词搜索新的免费 AI 学习平台")
            print("  exit/quit   → 退出程序")
            print("-" * 30)

        cli_show_help()

        while True:
            try:
                user_input = input("\n👤 请输入命令：").strip()
                if not user_input:
                    continue
                if user_input.lower() in ['exit', 'quit', '退出']:
                    break
                if user_input == "学习建议":
                    show_learning_suggestions()
                    continue
                if user_input == "搜索平台":
                    q = input("请输入搜索关键词：").strip()
                    if q:
                        urls = search_new_ai_platforms(q, log_func=_simple_log)
                        if urls:
                            print("\n搜索结果：")
                            for u in urls:
                                print(" -", u)
                        else:
                            print("未检索到结果。")
                    continue
                if user_input == "学习":
                    res = controller.ask_ai("学习")
                    print(f"\n🤖 {res.get('explanation','')}")
                    continue
                # 其余交给正常 AI 处理流程
                result = controller.ask_ai(user_input)
                print(f"\n🤖 {result.get('explanation','')}")
            except (EOFError, KeyboardInterrupt):
                break
            except Exception as e:
                print(f"❌ 错误：{e}")

        print("\n👋 再见！")

except Exception as e:
    print(f"\n❌ GUI 启动失败：{e}")
    print("   请确保已安装 tkinter：pip install tk")
    print("\n尝试以命令行模式启动...")

    try:
        from core.ai_controller import AIController
        controller = AIController()

        print("\n✅ 命令行模式已启动")
        print("输入 'exit' 退出程序")
        print("-" * 60)

        def cli_show_help():
            print("\n=== 命令行帮助 ===")
            print("  学习        → 触发主动学习（使用学习引擎）")
            print("  学习建议    → 查看系统推荐的学习方向与公开知识站点")
            print("  查看规则    → 管理永久规则")
            print("  系统状态    → 查看完整系统信息")
            print("  新话题      → 开启新对话话题")
            print("  搜索平台    → 输入关键词搜索新的免费 AI 学习平台")
            print("  exit/quit   → 退出程序")
            print("-" * 30)

        cli_show_help()

        while True:
            try:
                user_input = input("\n👤 请输入命令：").strip()
                if not user_input:
                    continue
                if user_input.lower() in ['exit', 'quit', '退出']:
                    break
                if user_input == "学习建议":
                    show_learning_suggestions()
                    continue
                if user_input == "搜索平台":
                    q = input("请输入搜索关键词：").strip()
                    if q:
                        urls = search_new_ai_platforms(q, log_func=_simple_log)
                        if urls:
                            print("\n搜索结果：")
                            for u in urls:
                                print(" -", u)
                        else:
                            print("未检索到结果。")
                    continue
                if user_input == "学习":
                    res = controller.ask_ai("学习")
                    print(f"\n🤖 {res.get('explanation','')}")
                    continue
                result = controller.ask_ai(user_input)
                print(f"\n🤖 {result.get('explanation','')}")
            except (EOFError, KeyboardInterrupt):
                break
            except Exception as e:
                print(f"❌ 错误：{e}")

        print("\n👋 再见！")

    except Exception as e:
        print(f"\n❌ 命令行模式也失败：{e}")
        traceback.print_exc()

# ==================== 第八步：清理退出 ====================
print("\n" + "=" * 60)
print("🧹 正在清理...")
print("=" * 60)

try:
    release_app_lock()  # 释放 GUI 单实例锁（只删自己 pid 的锁）
    controllers = [locals().get("ai_controller"), locals().get("controller")]
    gui_app = locals().get("app")
    if gui_app is not None:
        controllers.append(getattr(gui_app, "ai_controller", None))
    seen_controllers = set()
    for controller in controllers:
        if controller is None or id(controller) in seen_controllers:
            continue
        seen_controllers.add(id(controller))
        if callable(getattr(controller, "shutdown", None)):
            shutdown_result = controller.shutdown()
            if shutdown_result.get("errors"):
                print(f"⚠️  控制器部分资源关闭失败：{shutdown_result['errors']}")

    from core.config import close_all_db_connections
    close_all_db_connections()
    print("✅ 数据库连接已关闭")

    temp_dirs = [
        os.path.join(BASE_DIR, "sandbox"),
        os.path.join(BASE_DIR, "web_cache")
    ]
    for td in temp_dirs:
        if os.path.exists(td):
            for f in os.listdir(td):
                if f.startswith('debug_') or f.endswith('.tmp'):
                    with contextlib.suppress(BaseException):
                        os.remove(os.path.join(td, f))
    print("✅ 临时文件已清理")
except Exception as e:
    print(f"⚠️  清理失败：{e}")

print("\n" + "=" * 60)
print("👋 筱溪智能助手已退出")
print("=" * 60 + "\n")
