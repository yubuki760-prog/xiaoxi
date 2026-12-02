# ==================== GUI 模块（增强学习版）====================
import os
import json
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog, simpledialog
from datetime import datetime
import requests
from .config import MODEL_NAME, MACROS_DIR, PLUGINS_DIR, LOGS_DIR, KNOWLEDGE_BASE_DIR
from .macro_recorder import MacroRecorder
from .plugin_manager import PluginManager
from .ai_controller import AIController

class CompleteAssistantGUI:
    def __init__(self, root, startup_result=None):
        self.root = root
        self.robot_name = "筱溪"
        self.robot_icon = "❤️"
        self.startup_result = startup_result
        
        self.root.title(f"{self.robot_icon} 筱溪 - 智能助手（增强学习版）")
        self.root.geometry("1400x900")
        self.root.minsize(1200, 800)
        self.root.configure(bg='#ffffff')
        
        # 初始化组件
        self.macro_recorder = MacroRecorder(log_callback=self.add_log)
        self.plugin_manager = PluginManager(log_callback=self.add_log)
        
        self.ai_controller = AIController(
            log_callback=self.add_log,
            plugin_manager=self.plugin_manager
        )
        
        self.processing = False
        self.startup_complete = True  # ✅ 启动已在 CMD 完成
        
        self._create_ui()
        self._setup_hotkeys()
        self.root.after(500, self._check_ollama)
        self.root.after(1000, self._load_chat_history)
        self.root.after(1000, self._update_personality_display)
        
        # 显示启动报告（如果有）
        if startup_result:
            self.root.after(1500, lambda: self._show_startup_report(startup_result))
    
    def _show_startup_report(self, startup_result):
        """显示启动报告"""
        report = tk.Toplevel(self.root)
        report.title("📊 启动报告")
        report.geometry("500x400")
        report.configure(bg='#ffffff')
        
        tk.Label(report, text="📊 启动报告", font=('Microsoft YaHei', 14, 'bold'), 
                bg='#ffffff').pack(pady=10)
        
        report_text = scrolledtext.ScrolledText(report, height=15, font=('Microsoft YaHei', 10), bg='#f5f5f5')
        report_text.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        report_content = f"""
✅ 启动完成！

📋 启动结果：
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔌 加载插件：{startup_result.get('plugins_loaded', 0)} 个
📜 加载规则：{startup_result.get('rules_loaded', 0)} 条
⏱️  启动耗时：{startup_result.get('scan_duration_minutes', 0):.1f} 分钟
💡 发现建议：{startup_result.get('recommendations', 0)} 条
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🎯 系统已准备就绪！
"""
        
        report_text.insert(tk.END, report_content)
        report_text.config(state=tk.DISABLED)
        
        tk.Button(report, text="关闭", command=report.destroy, bg='#5b7cfa', 
                 fg='white').pack(pady=10)
    
    def _create_ui(self):
        # ========== 顶部标题栏 ==========
        top = tk.Frame(self.root, bg='#ffffff')
        top.pack(fill=tk.X, padx=15, pady=10)
        
        tk.Label(top, text="❤️ 筱溪", font=('Microsoft YaHei', 16, 'bold'), 
                bg='#ffffff').pack(side=tk.LEFT)
        tk.Label(top, text="智能电脑助手（增强学习版）", 
                font=('Microsoft YaHei', 10), bg='#ffffff', fg='#666666').pack(side=tk.LEFT, padx=10)
        
        self.status_lbl = tk.Label(top, text="⚪ 检查中...", font=('Microsoft YaHei', 9), 
                                   bg='#ffffff', fg='#666666')
        self.status_lbl.pack(side=tk.RIGHT, padx=10)
        
        # ========== 主内容区 - 三栏布局 ==========
        content_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        content_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        left_panel = self._create_left_panel(content_paned)
        content_paned.add(left_panel, weight=1)
        
        center_panel = self._create_center_panel(content_paned)
        content_paned.add(center_panel, weight=2)
        
        right_panel = self._create_right_panel(content_paned)
        content_paned.add(right_panel, weight=1)
        
        # ========== 底部状态栏 ==========
        bottom = tk.Frame(self.root, bg='#ffffff')
        bottom.pack(fill=tk.X, padx=15, pady=5)
        
        self.stats_lbl = tk.Label(bottom, text="📊 统计：加载中...", 
                                  font=('Microsoft YaHei', 9), bg='#ffffff', fg='#666666')
        self.stats_lbl.pack(side=tk.LEFT)
        
        tk.Button(bottom, text="📂 日志", command=lambda: self.open_folder(LOGS_DIR), 
                 bg='#f0f0f0').pack(side=tk.RIGHT, padx=5)
        tk.Button(bottom, text="📂 知识库", command=lambda: self.open_folder(KNOWLEDGE_BASE_DIR), 
                 bg='#f0f0f0').pack(side=tk.RIGHT, padx=5)
        tk.Button(bottom, text="📊 系统状态", command=self.show_system_status, 
                 bg='#f0f0f0').pack(side=tk.RIGHT, padx=5)
        tk.Button(bottom, text="🚪 退出", command=self.root.quit, bg='#ff6b6b', 
                 fg='white').pack(side=tk.RIGHT, padx=5)
    
    def _create_left_panel(self, parent):
        panel = tk.Frame(parent, bg='#f5f5f7', padx=10, pady=10)
        
        personality_card = tk.LabelFrame(panel, text="🧠 人格信息", 
                                        font=('Microsoft YaHei', 10, 'bold'), 
                                        bg='#f5f5f7', padx=10, pady=10)
        personality_card.pack(fill=tk.X, pady=(0, 10))
        
        self.personality_icon = tk.Label(personality_card, text="❤️", 
                                        font=('Segoe UI Emoji', 36), bg='#f5f5f7')
        self.personality_icon.pack(pady=5)
        
        self.personality_name = tk.Label(personality_card, text="筱溪", 
                                        font=('Microsoft YaHei', 12, 'bold'), bg='#f5f5f7')
        self.personality_name.pack()
        
        self.personality_style = tk.Label(personality_card, text="风格：友好", 
                                         font=('Microsoft YaHei', 9), bg='#f5f5f7', fg='#666666')
        self.personality_style.pack(pady=3)
        
        stats_card = tk.LabelFrame(panel, text="📊 学习统计", 
                                  font=('Microsoft YaHei', 10, 'bold'), 
                                  bg='#f5f5f7', padx=10, pady=10)
        stats_card.pack(fill=tk.X, pady=(0, 10))
        
        self.stat_conversations = tk.Label(stats_card, text="💬 对话：0", 
                                          font=('Microsoft YaHei', 9), bg='#f5f5f7', anchor=tk.W)
        self.stat_conversations.pack(fill=tk.X, pady=1)
        
        self.stat_tasks = tk.Label(stats_card, text="✅ 任务：0", 
                                  font=('Microsoft YaHei', 9), bg='#f5f5f7', anchor=tk.W)
        self.stat_tasks.pack(fill=tk.X, pady=1)
        
        self.stat_success = tk.Label(stats_card, text="📈 成功率：0%", 
                                    font=('Microsoft YaHei', 9), bg='#f5f5f7', anchor=tk.W)
        self.stat_success.pack(fill=tk.X, pady=1)
        
        self.stat_knowledge = tk.Label(stats_card, text="📚 知识：0 条", 
                                      font=('Microsoft YaHei', 9), bg='#f5f5f7', anchor=tk.W)
        self.stat_knowledge.pack(fill=tk.X, pady=1)
        
        tk.Button(panel, text="📝 编辑人格", command=self.edit_personality, 
                 bg='#5b7cfa', fg='white').pack(fill=tk.X, pady=2)
        tk.Button(panel, text="🔄 深度训练", command=self.run_training, 
                 bg='#5b7cfa', fg='white').pack(fill=tk.X, pady=2)
        tk.Button(panel, text="🔑 人格管理", command=self.show_personality_menu, 
                 bg='#ff6b9d', fg='white').pack(fill=tk.X, pady=2)
        tk.Button(panel, text="📊 查看规则", command=self.show_permanent_rules, 
                 bg='#f0f0f0').pack(fill=tk.X, pady=2)
        
        return panel
    
    def _create_center_panel(self, parent):
        panel = tk.Frame(parent, bg='#ffffff')
        
        topic_frame = tk.Frame(panel, bg='#ffffff')
        topic_frame.pack(fill=tk.X, pady=(0, 8))
        
        tk.Label(topic_frame, text="📁 话题:", font=('Microsoft YaHei', 9), 
                bg='#ffffff', fg='#666666').pack(side=tk.LEFT)
        
        self.topic_label = tk.Label(topic_frame, text="default", 
                                   font=('Microsoft YaHei', 9, 'bold'), 
                                   bg='#ffffff', fg='#5b7cfa')
        self.topic_label.pack(side=tk.LEFT, padx=5)
        
        btn_frame = tk.Frame(topic_frame, bg='#ffffff')
        btn_frame.pack(side=tk.RIGHT)
        
        tk.Button(btn_frame, text="🆕 新话题", command=self.start_new_topic, 
                 bg='#f0f0f0', width=8).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="📂 加载", command=self.load_topic, 
                 bg='#f0f0f0', width=8).pack(side=tk.LEFT, padx=2)
        
        chat_card = tk.LabelFrame(panel, text="💬 对话", 
                                 font=('Microsoft YaHei', 10, 'bold'), 
                                 bg='#ffffff', padx=10, pady=10)
        chat_card.pack(fill=tk.BOTH, expand=True)
        
        self.chat = scrolledtext.ScrolledText(chat_card, height=25, 
                                             font=('Microsoft YaHei', 10), bg='#f5f5f5')
        self.chat.pack(fill=tk.BOTH, expand=True)
        self.chat.tag_config("user", foreground="#0066cc")
        self.chat.tag_config("ai", foreground="#cc0066")
        self.chat.tag_config("system", foreground="#666666", 
                            font=('Microsoft YaHei', 9, 'italic'))
        self.chat.tag_config("operation", foreground="#009900", 
                            font=('Microsoft YaHei', 9))
        self.chat.config(state=tk.DISABLED)
        
        inp_frame = tk.Frame(panel, bg='#ffffff')
        inp_frame.pack(fill=tk.X, pady=(8, 0))
        
        self.input = tk.Entry(inp_frame, font=('Microsoft YaHei', 11))
        self.input.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8)
        self.input.bind('<Return>', lambda e: self.send())
        
        tk.Button(inp_frame, text="发送", command=self.send, bg='#5b7cfa', 
                 fg='white', width=10).pack(side=tk.LEFT, padx=8)
        
        return panel
    
    def _create_right_panel(self, parent):
        panel = tk.Frame(parent, bg='#f5f5f7', padx=10, pady=10)
        
        file_card = tk.LabelFrame(panel, text="📄 文件操作", 
                                 font=('Microsoft YaHei', 10, 'bold'), 
                                 bg='#f5f5f7', padx=10, pady=10)
        file_card.pack(fill=tk.X, pady=(0, 10))
        
        tk.Button(file_card, text="📂 选择文件", command=self.select_file_to_read, 
                 bg='#f0f0f0').pack(fill=tk.X, pady=2)
        tk.Button(file_card, text="📁 扫描文件夹", command=self.scan_folder, 
                 bg='#f0f0f0').pack(fill=tk.X, pady=2)
        
        macro_card = tk.LabelFrame(panel, text="📼 宏控制", 
                                  font=('Microsoft YaHei', 10, 'bold'), 
                                  bg='#f5f5f7', padx=10, pady=10)
        macro_card.pack(fill=tk.X, pady=(0, 10))
        
        macro_btn_frame = tk.Frame(macro_card, bg='#f5f5f7')
        macro_btn_frame.pack(fill=tk.X, pady=2)
        
        tk.Button(macro_btn_frame, text="🔴", command=self.start_recording, 
                 bg='#ff3b30', fg='white', width=3).pack(side=tk.LEFT, padx=2)
        tk.Button(macro_btn_frame, text="▶", command=self.play_macro, 
                 bg='#34c759', fg='white', width=3).pack(side=tk.LEFT, padx=2)
        tk.Button(macro_btn_frame, text="⏹", command=self.stop_playback, 
                 bg='#ff9500', fg='white', width=3).pack(side=tk.LEFT, padx=2)
        
        self.macro_list = tk.Listbox(macro_card, height=4, font=('Consolas', 8), bg='#ffffff')
        self.macro_list.pack(fill=tk.X, pady=3)
        
        tk.Button(macro_card, text="🔄 刷新", command=self.refresh_macros, 
                 bg='#f0f0f0').pack(fill=tk.X, pady=2)
        
        quick_card = tk.LabelFrame(panel, text="⚡ 快捷操作", 
                                  font=('Microsoft YaHei', 10, 'bold'), 
                                  bg='#f5f5f7', padx=10, pady=10)
        quick_card.pack(fill=tk.X, pady=(0, 10))
        
        tk.Button(quick_card, text="📝 记事本", 
                 command=lambda: self.quick_action('open_app', 'notepad'), 
                 bg='#f0f0f0').pack(fill=tk.X, pady=2)
        tk.Button(quick_card, text="🧮 计算器", 
                 command=lambda: self.quick_action('open_app', 'calc'), 
                 bg='#f0f0f0').pack(fill=tk.X, pady=2)
        tk.Button(quick_card, text="🌐 浏览器", 
                 command=lambda: self.quick_action('open_app', 'chrome'), 
                 bg='#f0f0f0').pack(fill=tk.X, pady=2)
        
        plugin_card = tk.LabelFrame(panel, text="🔌 已加载插件", 
                                   font=('Microsoft YaHei', 10, 'bold'), 
                                   bg='#f5f5f7', padx=10, pady=10)
        plugin_card.pack(fill=tk.BOTH, expand=True)
        
        self.plugin_tree = ttk.Treeview(plugin_card, columns=('name', 'version'), 
                                       show='headings', height=4)
        self.plugin_tree.heading('name', text='插件')
        self.plugin_tree.heading('version', text='版本')
        self.plugin_tree.column('name', width=100)
        self.plugin_tree.column('version', width=50)
        self.plugin_tree.pack(fill=tk.BOTH, expand=True)
        
        tk.Button(plugin_card, text="🔄 刷新插件", command=self.refresh_plugins, 
                 bg='#f0f0f0').pack(fill=tk.X, pady=5)
        
        log_card = tk.LabelFrame(panel, text="📋 日志", 
                                font=('Microsoft YaHei', 10, 'bold'), 
                                bg='#f5f5f7', padx=10, pady=10)
        log_card.pack(fill=tk.X, pady=(10, 0))
        
        self.log_win = scrolledtext.ScrolledText(log_card, height=6, 
                                                font=('Consolas', 8), bg='#ffffff')
        self.log_win.pack(fill=tk.X)
        self.log_win.config(state=tk.DISABLED)
        
        return panel
    def add_log(self, msg):
        def update():
            if hasattr(self, 'log_win'):
                ts = datetime.now().strftime("%H:%M:%S")
                self.log_win.config(state=tk.NORMAL)
                self.log_win.insert(tk.END, f"[{ts}] {msg}\n")
                self.log_win.see(tk.END)
                self.log_win.config(state=tk.DISABLED)
        self.root.after(0, update)
    
    def add_chat(self, sender, msg, msg_type="normal"):
        def update():
            if hasattr(self, 'chat'):
                self.chat.config(state=tk.NORMAL)
                self.chat.insert(tk.END, f"\n{'👤' if sender=='user' else '🤖'} {msg}\n", msg_type)
                self.chat.see(tk.END)
                self.chat.config(state=tk.DISABLED)
                self._update_personality_display()
        self.root.after(0, update)
    
    def send(self):
        """发送消息 - 修复版"""
        if self.processing:
            return
        text = self.input.get().strip()
        if not text:
            return
        self.input.delete(0, tk.END)
        self.add_chat("user", text, "user")
        self.processing = True
        
        def process():
            error_msg = None
            response_text = None
            operation_details = None
            
            try:
                resp = self.ai_controller.ask_ai(text)
                response_text = resp.get('explanation', '')
                
                if resp.get('operation_result'):
                    op_result = resp['operation_result']
                    details = op_result.get('details', {})
                    if details:
                        operation_details = "\n【操作详情】\n"
                        for key, value in details.items():
                            operation_details += f"  • {key}: {value}\n"
                
            except Exception as err:
                error_msg = str(err)
                import traceback
                self.add_log(f"❌ 错误：{err}\n{traceback.format_exc()}")
            finally:
                self.processing = False
            
            # 在主线程中更新 UI
            if error_msg:
                self.add_chat("ai", f"❌ 错误：{error_msg}", "system")
            else:
                if response_text:
                    self.add_chat("ai", response_text, "ai")
                if operation_details:
                    self.add_chat("ai", operation_details, "operation")
        
        threading.Thread(target=process, daemon=True).start()


    
    def _update_personality_display(self):
        try:
            stats = self.ai_controller.get_personality_stats()
            
            if hasattr(self, 'personality_name'):
                self.personality_name.config(text=stats.get('name', '筱溪'))
            if hasattr(self, 'stat_conversations'):
                self.stat_conversations.config(text=f"💬 对话：{stats.get('conversations', 0)}")
            if hasattr(self, 'stat_tasks'):
                self.stat_tasks.config(text=f"✅ 任务：{stats.get('tasks', 0)}")
            if hasattr(self, 'stat_success'):
                self.stat_success.config(text=f"📈 成功率：{stats.get('success_rate', 0):.1f}%")
            if hasattr(self, 'stats_lbl'):
                self.stats_lbl.config(
                    text=f"📊 {stats.get('name', '筱溪')} | 对话：{stats.get('conversations', 0)} | 任务：{stats.get('tasks', 0)}"
                )
            
            if hasattr(self, 'stat_knowledge'):
                knowledge_stats = self.ai_controller.get_knowledge_statistics()
                self.stat_knowledge.config(
                    text=f"📚 知识：{knowledge_stats.get('total', 0)} 条"
                )
        except:
            pass
    
    def _check_ollama(self):
        def check():
            try:
                resp = requests.get("http://localhost:11434/api/tags", timeout=5)
                models = resp.json().get('models', [])
                model_names = [m.get('name', '') for m in models]
                if MODEL_NAME in model_names:
                    self.root.after(0, lambda: self.status_lbl.config(text=f"✅ {MODEL_NAME}", fg="green"))
                else:
                    self.root.after(0, lambda: self.status_lbl.config(text=f"⚠️ {MODEL_NAME} 未找到", fg="orange"))
            except:
                self.root.after(0, lambda: self.status_lbl.config(text="❌ 未连接", fg="red"))
        threading.Thread(target=check, daemon=True).start()
    
    def _load_chat_history(self):
        history = self.ai_controller.get_conversation_history()
        if history:
            self.add_chat("system", f"📚 已加载 {len(history)} 条历史对话", "system")
    
    def start_new_topic(self):
        topic_name = f"topic_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.ai_controller.start_new_topic(topic_name)
        self.topic_label.config(text=topic_name)
        self.chat.config(state=tk.NORMAL)
        self.chat.delete(1.0, tk.END)
        self.chat.config(state=tk.DISABLED)
        self.add_chat("system", f"🆕 新话题：{topic_name}", "system")
    
    def load_topic(self):
        topics = self.ai_controller.get_topic_list()
        if not topics:
            messagebox.showinfo("提示", "暂无其他话题")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("选择话题")
        dialog.geometry("300x350")
        listbox = tk.Listbox(dialog, height=12)
        listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        for topic in topics:
            listbox.insert(tk.END, topic)
        def load_selected():
            selection = listbox.curselection()
            if selection:
                self.ai_controller.current_topic = listbox.get(selection[0])
                self.ai_controller._load_conversation_history()
                self.topic_label.config(text=self.ai_controller.current_topic)
                self._load_chat_history()
            dialog.destroy()
        tk.Button(dialog, text="加载", command=load_selected).pack(pady=10)
    
    def refresh_plugins(self):
        self.plugin_tree.delete(*self.plugin_tree.get_children())
        for name, plugin in self.plugin_manager.plugins.items():
            self.plugin_tree.insert('', tk.END, values=(plugin.name, plugin.version))
    
    def refresh_macros(self):
        self.macro_list.delete(0, tk.END)
        for m in self.macro_recorder.list_macros():
            self.macro_list.insert(tk.END, m)
    
    def select_file_to_read(self):
        filepath = filedialog.askopenfilename(title="选择文件")
        if filepath:
            self.input.delete(0, tk.END)
            self.input.insert(0, f"读取文件：{filepath}")
            self.send()
    
    def scan_folder(self):
        folderpath = filedialog.askdirectory(title="选择文件夹")
        if folderpath:
            self.input.delete(0, tk.END)
            self.input.insert(0, f"扫描文件夹：{folderpath}")
            self.send()
    
    def start_recording(self):
        if self.macro_recorder.start_recording():
            self.add_log("🔴 录制中...")
    
    def play_macro(self):
        selection = self.macro_list.curselection()
        if selection:
            self.macro_recorder.load_macro(self.macro_list.get(selection[0]))
            self.macro_recorder.play_macro()
    
    def stop_playback(self):
        self.macro_recorder.stop_playback()
    
    def quick_action(self, action, target):
        if not self.processing:
            self.add_log(f"快捷：{target}")
            import webbrowser
            if action == 'open_app':
                if target == 'chrome':
                    webbrowser.open('https://www.google.com')
                else:
                    os.system(f'start "" "{target}"')
    
    def open_folder(self, path):
        try:
            os.startfile(path)
        except:
            messagebox.showerror("错误", f"无法打开文件夹：{path}")
    
    def edit_personality(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("✏️ 编辑人格")
        dialog.geometry("400x300")
        dialog.configure(bg='#ffffff')
        
        tk.Label(dialog, text="人格设置", font=('Microsoft YaHei', 12, 'bold'), bg='#ffffff').pack(pady=10)
        
        tk.Label(dialog, text="名字:", bg='#ffffff').pack(anchor=tk.W, padx=20, pady=5)
        name_entry = tk.Entry(dialog, width=40)
        name_entry.pack(padx=20)
        name_entry.insert(0, self.ai_controller.personality.personality.get("base", {}).get("name", "筱溪"))
        
        def save():
            self.ai_controller.personality.update_preference("name", name_entry.get())
            self._update_personality_display()
            dialog.destroy()
            messagebox.showinfo("成功", "人格设置已保存！")
        
        tk.Button(dialog, text="💾 保存", command=save, bg='#5b7cfa', fg='white').pack(pady=20)
    
    def run_training(self):
        result = self.ai_controller.personality.train_from_topics()
        if result.get("success"):
            messagebox.showinfo("训练完成", f"反思完成，更新了 {result.get('learned_count', 0)} 条记忆")
            self._update_personality_display()
    
    def show_personality_menu(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("🔑 人格管理")
        dialog.geometry("350x250")
        dialog.configure(bg='#ffffff')
        
        tk.Label(dialog, text="人格管理", font=('Microsoft YaHei', 12, 'bold'), bg='#ffffff').pack(pady=10)
        
        tk.Button(dialog, text="📤 导出人格", command=self.export_personality, bg='#f0f0f0').pack(fill=tk.X, padx=20, pady=5)
        tk.Button(dialog, text="📥 导入人格", command=self.import_personality, bg='#f0f0f0').pack(fill=tk.X, padx=20, pady=5)
        tk.Button(dialog, text="🔄 重置人格", command=self.reset_personality, bg='#ff6b6b', fg='white').pack(fill=tk.X, padx=20, pady=5)
        tk.Button(dialog, text="关闭", command=dialog.destroy, bg='#f0f0f0').pack(fill=tk.X, padx=20, pady=10)
    
    def export_personality(self):
        filepath = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON 文件", "*.json")])
        if filepath:
            result = self.ai_controller.personality.export_personality(filepath)
            messagebox.showinfo("结果", result.get("message"))
    
    def import_personality(self):
        filepath = filedialog.askopenfilename(filetypes=[("JSON 文件", "*.json")])
        if filepath:
            result = self.ai_controller.personality.import_personality(filepath)
            messagebox.showinfo("结果", result.get("message"))
            self._update_personality_display()
    
    def reset_personality(self):
        key = simpledialog.askstring("重置人格", "请输入重置密钥：", show="*")
        if key:
            result = self.ai_controller.reset_personality(key)
            messagebox.showinfo("结果", result.get("message"))
            self._update_personality_display()
    
    def show_permanent_rules(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("📜 永久规则")
        dialog.geometry("600x500")
        dialog.configure(bg='#ffffff')
        
        tk.Label(dialog, text="📜 永久规则管理", font=('Microsoft YaHei', 12, 'bold'), bg='#ffffff').pack(pady=10)
        
        listbox = tk.Listbox(dialog, height=20, font=('Microsoft YaHei', 10))
        listbox.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        rules = self.ai_controller.get_permanent_rules()
        for rule in rules:
            listbox.insert(tk.END, f"{rule['id'][:8]}... - {rule['rule'][:50]}...")
        
        btn_frame = tk.Frame(dialog, bg='#ffffff')
        btn_frame.pack(fill=tk.X, padx=20, pady=10)
        
        def add_rule():
            rule_text = simpledialog.askstring("添加规则", "请输入规则内容：")
            if rule_text:
                self.ai_controller.add_permanent_rule(rule_text)
                messagebox.showinfo("成功", "规则已添加")
                dialog.destroy()
                self.show_permanent_rules()
        
        def delete_rule():
            selection = listbox.curselection()
            if selection:
                if messagebox.askyesno("确认", "确定删除此规则？"):
                    rule_id = rules[selection[0]]['id']
                    self.ai_controller.permanent_memory.delete_rule(rule_id)
                    dialog.destroy()
                    self.show_permanent_rules()
        
        tk.Button(btn_frame, text="➕ 添加规则", command=add_rule, bg='#5b7cfa', fg='white').pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="🗑️ 删除规则", command=delete_rule, bg='#ff6b6b', fg='white').pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="关闭", command=dialog.destroy, bg='#f0f0f0').pack(side=tk.RIGHT, padx=5)
    
    def show_system_status(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("📊 系统状态")
        dialog.geometry("700x600")
        dialog.configure(bg='#ffffff')
        
        tk.Label(dialog, text="📊 系统完整状态", font=('Microsoft YaHei', 14, 'bold'), bg='#ffffff').pack(pady=10)
        
        status_text = scrolledtext.ScrolledText(dialog, height=30, font=('Consolas', 10), bg='#f5f5f5')
        status_text.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        status = self.ai_controller.get_full_system_status()
        
        status_content = f"""
╔══════════════════════════════════════════════════════╗
║              📊 筱溪智能助手 - 系统状态               ║
╠══════════════════════════════════════════════════════╣

 人格信息
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  名字：{status['personality'].get('name', '筱溪')}
  对话次数：{status['personality'].get('conversations', 0)}
  任务次数：{status['personality'].get('tasks', 0)}
  成功率：{status['personality'].get('success_rate', 0):.1f}%

📚 知识库
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  总知识数：{status['knowledge'].get('total', 0)}
  已验证：{status['knowledge'].get('verified', 0)}
  平均置信度：{status['knowledge'].get('avg_confidence', 0):.2f}

📖 学习统计
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  学习会话：{status['learning'].get('total_learning_sessions', 0)}
  成功率：{status['learning'].get('success_rate', 0)*100:.1f}%
  平均耗时：{status['learning'].get('avg_time_minutes', 0):.1f} 分钟

🔌 插件系统
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  总插件：{status['plugins'].get('total_plugins', 0)}
  活跃：{status['plugins'].get('active_plugins', 0)}
  错误：{status['plugins'].get('total_errors', 0)}
  自动修复：{status['plugins'].get('auto_fixed', 0)}

💾 备份系统
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  总备份：{status['backups'].get('total_backups', 0)}
  存储空间：{status['backups'].get('total_size_mb', 0):.2f} MB

📜 永久规则：{status['permanent_rules']} 条
💬 对话历史：{status['conversation_history']} 条
📋 任务历史：{status['task_history']} 条

╚══════════════════════════════════════════════════════╝
"""
        
        status_text.insert(tk.END, status_content)
        status_text.config(state=tk.DISABLED)
        
        tk.Button(dialog, text="关闭", command=dialog.destroy, bg='#5b7cfa', fg='white').pack(pady=10)
    
    def _setup_hotkeys(self):
        try:
            import keyboard
            keyboard.add_hotkey('f6', lambda: self.start_recording(), suppress=False)
            keyboard.add_hotkey('f7', lambda: self.play_macro(), suppress=False)
            keyboard.add_hotkey('esc', lambda: self.stop_playback(), suppress=False)
            self.add_log("✅ 快捷键已注册：F6/F7/ESC")
        except:
            self.add_log("⚠️ 快捷键注册失败（需要管理员权限）")

# ⚠️ 注意：请直接运行 main.py，不要直接运行此文件
if __name__ == "__main__":
    print("⚠️ 请使用 main.py 启动程序，以获得完整的启动学习功能！")
    root = tk.Tk()
    app = CompleteAssistantGUI(root)
    root.mainloop()
