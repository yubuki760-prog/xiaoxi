import os
import json
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from datetime import datetime
import threading

# 导入核心模块
from plugin_manager import PluginManager
# 导入 AI 控制器（之前的代码）

class PluginAssistantGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("🤖 小智 - 插件增强版")
        self.root.geometry("1100x750")
        
        # 初始化插件管理器
        self.plugin_manager = PluginManager(log_callback=self.add_log)
        self.plugin_manager.load_all_plugins()
        
        self.processing = False
        self._create_ui()
    
    def _create_ui(self):
        main = ttk.Frame(self.root, padding="10")
        main.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏
        title_frame = ttk.Frame(main)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(title_frame, text="🤖 小智 - 插件增强版", 
                 font=('Microsoft YaHei', 18, 'bold')).pack(side=tk.LEFT)
        
        self.plugin_count_lbl = ttk.Label(title_frame, text="🔌 插件：0", font=('Helvetica', 11))
        self.plugin_count_lbl.pack(side=tk.RIGHT)
        
        # 内容区
        paned = ttk.PanedWindow(main, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)
        
        # 左侧 - 聊天区
        chat_frame = ttk.LabelFrame(paned, text="💬 对话", padding="10")
        paned.add(chat_frame, weight=3)
        
        self.chat_log = scrolledtext.ScrolledText(chat_frame, height=20, font=('Microsoft YaHei', 11), wrap=tk.WORD)
        self.chat_log.pack(fill=tk.BOTH, expand=True)
        self.chat_log.config(state=tk.DISABLED)
        
        input_frame = ttk.Frame(chat_frame)
        input_frame.pack(fill=tk.X, pady=(10, 0))
        self.input = ttk.Entry(input_frame, font=('Microsoft YaHei', 12))
        self.input.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.input.bind('<Return>', lambda e: self.send())
        ttk.Button(input_frame, text="发送", command=self.send, width=10).pack(side=tk.LEFT, padx=(10, 0))
        
        # 右侧 - 插件面板
        plugin_frame = ttk.LabelFrame(paned, text="🔌 已加载插件", padding="10")
        paned.add(plugin_frame, weight=1)
        
        # 插件列表
        self.plugin_tree = ttk.Treeview(plugin_frame, columns=('name', 'version', 'actions'), show='headings', height=15)
        self.plugin_tree.heading('name', text='插件名称')
        self.plugin_tree.heading('version', text='版本')
        self.plugin_tree.heading('actions', text='能力数')
        self.plugin_tree.column('name', width=120)
        self.plugin_tree.column('version', width=60)
        self.plugin_tree.column('actions', width=60)
        self.plugin_tree.pack(fill=tk.BOTH, expand=True)
        
        # 插件操作
        btn_frame = ttk.Frame(plugin_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(btn_frame, text="🔄 刷新", command=self.refresh_plugins).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="📂 打开插件目录", command=self.open_plugin_dir).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="📋 查看能力", command=self.show_capabilities).pack(side=tk.LEFT, padx=2)
        
        # 底部日志区
        log_frame = ttk.LabelFrame(main, text="📋 日志", padding="5")
        log_frame.pack(fill=tk.X, pady=(10, 0))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=3, font=('Consolas', 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self.log_text.config(state=tk.DISABLED)
        
        # 更新插件列表
        self.refresh_plugins()
    
    def refresh_plugins(self):
        """刷新插件列表"""
        self.plugin_tree.delete(*self.plugin_tree.get_children())
        
        for plugin_name, plugin in self.plugin_manager.plugins.items():
            caps = plugin.get_capabilities()
            self.plugin_tree.insert('', tk.END, values=(
                plugin.name,
                plugin.version,
                len(caps)
            ))
        
        self.plugin_count_lbl.config(text=f"🔌 插件：{len(self.plugin_manager.plugins)}")
        self.add_log(f"🔄 刷新插件列表：{len(self.plugin_manager.plugins)} 个插件")
    
    def add_log(self, msg):
        def update():
            ts = datetime.now().strftime("%H:%M:%S")
            self.log_text.config(state=tk.NORMAL)
            self.log_text.insert(tk.END, f"[{ts}] {msg}\n")
            self.log_text.see(tk.END)
            self.log_text.config(state=tk.DISABLED)
        self.root.after(0, update)
    
    def add_chat(self, sender, msg):
        def update():
            self.chat_log.config(state=tk.NORMAL)
            tag = "user" if sender == "user" else "ai"
            self.chat_log.insert(tk.END, f"\n{'👤' if sender=='user' else '🤖'} {msg}\n")
            self.chat_log.see(tk.END)
            self.chat_log.config(state=tk.DISABLED)
        self.root.after(0, update)
    
    def send(self):
        if self.processing:
            return
        text = self.input.get().strip()
        if not text:
            return
        self.input.delete(0, tk.END)
        self.add_chat("user", text)
        self.processing = True
        
        # 这里集成 AI 控制器和插件系统
        def process():
            # 先尝试插件匹配
            result = self.try_plugin_action(text)
            if result:
                self.root.after(0, lambda: self.handle_result(result))
            else:
                # 调用 AI
                # result = ai_controller.ask_ai(text)
                self.root.after(0, lambda: self.handle_result({"success": True, "message": "AI 处理中..."}))
        
        threading.Thread(target=process, daemon=True).start()
    
    def try_plugin_action(self, user_input):
        """尝试匹配插件动作"""
        caps = self.plugin_manager.get_all_capabilities()
        user_lower = user_input.lower()
        
        for cap in caps:
            if cap['description'] in user_lower or cap['action'] in user_lower:
                return self.plugin_manager.execute_action(cap['action'], {'user_input': user_input})
        
        return None
    
    def handle_result(self, result):
        self.processing = False
        self.add_chat("ai", result.get('message', ''))
        self.add_log(f"结果：{result.get('message', '')}")
    
    def open_plugin_dir(self):
        os.startfile(os.path.abspath("plugins"))
    
    def show_capabilities(self):
        selection = self.plugin_tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请选择一个插件")
            return
        
        item = self.plugin_tree.item(selection[0])
        plugin_name = item['values'][0]
        
        # 找到对应插件
        for plugin in self.plugin_manager.plugins.values():
            if plugin.name == plugin_name:
                caps = plugin.get_capabilities()
                cap_text = "\n".join([f"• {c['action']}: {c['description']}" for c in caps])
                messagebox.showinfo(f"{plugin_name} - 能力列表", cap_text)
                break


if __name__ == "__main__":
    root = tk.Tk()
    app = PluginAssistantGUI(root)
    root.mainloop()
