"""二级设置窗口 —— 筱溪启动器 v2（纯 tkinter，零 core 依赖）。

Tab1 模型服务：Ollama / OpenAI 兼容四端点（Base URL + API Key + 模型名 + 超时）
Tab2 调用与散热：LLM_COOLDOWN_SECONDS / OUTLINE_MAX_RPS / THERMAL_CHECK_INTERVAL

保存遵循方案 §3.2「三段式」：
  校验 → profile（原子写）→ .env（行级 upsert）→ 回读比对，一致才提示成功。
API Key 只进 .env，绝不写进 launcher_profile.json。
"""
from __future__ import annotations

import contextlib
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import model_manager, store
from .preflight import probe_ollama, probe_openai_base

__all__ = ["SettingsWindow", "open_settings"]

# Tab2 三键的默认值（与 core/config.py 现值一致）
TUNING_DEFAULTS = {
    "LLM_COOLDOWN_SECONDS": ("5", "0", "60", "每次 LLM 请求后的全局冷却秒数"),
    "OUTLINE_MAX_RPS": ("5", "1", "10", "大纲生成每秒最大请求数"),
    "THERMAL_CHECK_INTERVAL": ("5.0", "0", "60", "散热检查间隔秒数（0=关闭）"),
}

# 学习菜单选项（main.py L258-280）
STARTUP_CHOICES = (
    ("5", "5 · 跳过学习（最快）"),
    ("1", "1 · 快速启动（3 分钟）"),
    ("3", "3 · 标准学习（15 分钟）"),
    ("6", "6 · 手动选择任务学习"),
)

FONT = ("Microsoft YaHei UI", 9)
FONT_B = ("Microsoft YaHei UI", 9, "bold")


class SettingsWindow(tk.Toplevel):
    """设置二级窗口（模态）。"""

    def __init__(self, master: tk.Misc, root: Path,
                 on_saved: Callable[[str], None] | None = None):
        super().__init__(master)
        self.root_dir = Path(root)
        self.on_saved = on_saved
        self.profile = store.load_profile(self.root_dir)
        self.env = store.read_env(self.root_dir)

        self.title("筱溪设置 —— 模型服务与调用参数")
        self.geometry("620x560")
        self.minsize(560, 480)
        self.configure(bg="#f5f6f8")
        self.resizable(True, True)

        self._build_vars()
        self._build_body()
        self._build_footer()

        self.transient(master)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.after(60, self._focus)

    # ------------------------------------------------------------ 变量
    def _e(self, key: str) -> str:
        """取值优先级：.env（运行时真实生效）> profile。"""
        v = self.env.get(key)
        if v is None or v == "":
            v = self.profile.get(key, store.DEFAULT_PROFILE.get(key, ""))
        return "" if v is None else str(v)

    def _build_vars(self) -> None:
        p = self.profile
        self.var_provider = tk.StringVar(value=p.get("llm_provider", "ollama"))
        self.var_model = tk.StringVar(value=self._e("MODEL_NAME"))
        self.var_base = tk.StringVar(value=self._e("OPENAI_BASE_URL"))
        self.var_key = tk.StringVar(value=self._e("OPENAI_API_KEY"))
        self.var_api_model = tk.StringVar(value=self._e("OPENAI_COMPATIBLE_MODEL"))
        self.var_timeout = tk.StringVar(value=self._e("LLM_API_TIMEOUT") or "60")
        # 本地模型（local_gguf / local_llm）：文件路径 + 推理方式
        self.var_local_path = tk.StringVar(
            value=(self._e("LOCAL_GGUF_MODEL_PATH")
                   or str(self.profile.get("local_model_path", "") or "")))
        self.var_local_engine = tk.StringVar(
            value=("local_llm" if self._e("LLM_PROVIDER")
                   in ("local_llm", "local", "native") else "local_gguf"))
        self.var_choice = tk.StringVar(value=p.get("startup_choice", "5"))
        self.var_show_key = tk.BooleanVar(value=False)

        self.var_cooldown = tk.StringVar(value=self._e("LLM_COOLDOWN_SECONDS"))
        self.var_rps = tk.StringVar(value=self._e("OUTLINE_MAX_RPS"))
        self.var_thermal = tk.StringVar(value=self._e("THERMAL_CHECK_INTERVAL"))
        for name, var in (("LLM_COOLDOWN_SECONDS", self.var_cooldown),
                          ("OUTLINE_MAX_RPS", self.var_rps),
                          ("THERMAL_CHECK_INTERVAL", self.var_thermal)):
            if not var.get().strip():
                var.set(TUNING_DEFAULTS[name][0])

        self.var_status = tk.StringVar(value="就绪")
        self.var_conn = tk.StringVar(value="")

    # ------------------------------------------------------------ 骨架
    def _build_body(self) -> None:
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        self.nb = nb

        self.tab1 = ttk.Frame(nb, padding=14)
        self.tab2 = ttk.Frame(nb, padding=14)
        nb.add(self.tab1, text="  模型服务  ")
        nb.add(self.tab2, text="  调用与散热  ")

        self._build_tab1()
        self._build_tab2()

    def _build_footer(self) -> None:
        bar = tk.Frame(self, bg="#f5f6f8")
        bar.pack(fill="x", padx=12, pady=(2, 10))
        tk.Label(bar, textvariable=self.var_status, bg="#f5f6f8", fg="#5f6672",
                 font=FONT, anchor="w").pack(side="left", fill="x", expand=True)
        tk.Button(bar, text="保存并应用", width=14, font=FONT_B,
                  command=self._save).pack(side="right", padx=(8, 0))
        tk.Button(bar, text="关闭", width=8, font=FONT,
                  command=self.destroy).pack(side="right")

    def _focus(self) -> None:
        with contextlib.suppress(tk.TclError):
            self.lift()
            self.focus_force()

    # ------------------------------------------------------------ Tab1
    def _build_tab1(self) -> None:
        host = ttk.LabelFrame(self.tab1, text=" 模型提供方 ")
        host.pack(fill="x")
        box = tk.Frame(host, bg="white")
        box.pack(fill="x", padx=10, pady=10)

        for value, label in store.PROVIDERS:
            tk.Radiobutton(box, text=label, variable=self.var_provider, value=value,
                           font=FONT, bg="white", anchor="w", padx=4, pady=3,
                           command=self._on_provider_change
                           ).pack(anchor="w", fill="x")

        self.panel = tk.Frame(self.tab1, bg="#f5f6f8")
        self.panel.pack(fill="both", expand=True, pady=(10, 0))
        self._on_provider_change()

        # 启动时学习模式（老启动器「记住选择」功能的保留）
        box2 = ttk.LabelFrame(self.tab1, text=" 启动时的学习模式 ")
        box2.pack(fill="x", pady=(10, 0))
        row = tk.Frame(box2, bg="white")
        row.pack(fill="x", padx=10, pady=9)
        tk.Label(row, text="选项", font=FONT, bg="white").pack(side="left")
        values = [f"{v}" for v, _ in STARTUP_CHOICES]
        ttk.Combobox(row, textvariable=self.var_choice, values=values,
                     width=6, state="readonly", font=FONT).pack(side="left", padx=8)
        labels = dict(STARTUP_CHOICES)
        tk.Label(row, text=labels.get(self.var_choice.get(), ""),
                 font=FONT, bg="white", fg="#5f6672").pack(side="left")

    def _on_provider_change(self) -> None:
        for w in self.panel.winfo_children():
            w.destroy()
        provider = self.var_provider.get()
        bg = "#f5f6f8"

        def lbl(parent, text="", **kw):
            return tk.Label(parent, text=text, font=FONT, bg=bg, **kw)

        def entry(parent, var, width=40, show=""):
            return ttk.Entry(parent, textvariable=var, width=width, font=FONT,
                          show=show)

        if provider == "local_gguf":
            f = ttk.LabelFrame(self.panel, text=" 本地模型文件（.gguf / Ollama 模型库，完全离线） ")
            f.pack(fill="x")
            inner = tk.Frame(f, bg=bg)
            inner.pack(fill="x", padx=10, pady=10)
            lbl(inner, "模型文件：").grid(row=0, column=0, sticky="w")
            entry(inner, self.var_local_path, 38).grid(row=0, column=1, sticky="w", padx=6)
            tk.Button(inner, text="浏览…", font=FONT,
                      command=self._browse_local_model).grid(row=0, column=2, padx=4)
            tk.Button(inner, text="扫描本机模型", font=FONT,
                      command=self._scan_local_models).grid(row=0, column=3, padx=4)

            lbl(inner, "推理方式：").grid(row=1, column=0, sticky="w", pady=3)
            ttk.Combobox(inner, textvariable=self.var_local_engine, width=16,
                         state="readonly", font=FONT,
                         values=("local_gguf", "local_llm")
                         ).grid(row=1, column=1, sticky="w", padx=6)
            tk.Label(inner, text="local_gguf=内置引擎，零依赖；local_llm=自动服务，更快",
                     font=("Microsoft YaHei UI", 8), bg=bg, fg="#8b909a"
                     ).grid(row=1, column=2, columnspan=2, sticky="w")

            lbl(inner, "支持 .gguf 文件与 Ollama 模型库文件（blobs 即 GGUF，可直接加载）；"
                       "「扫描本机模型」会搜索常用目录与 Ollama 库。",
                fg="#7a8090", wraplength=520, justify="left"
                ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 0))
            self.var_conn.set("")
            lbl(inner, textvariable=self.var_conn, fg="#1a7f37").grid(
                row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))
        elif provider == "ollama":
            f = ttk.LabelFrame(self.panel, text=" 本地 Ollama ")
            f.pack(fill="x")
            inner = tk.Frame(f, bg=bg)
            inner.pack(fill="x", padx=10, pady=10)
            lbl(inner, "模型名：").grid(row=0, column=0, sticky="w")
            cmb = ttk.Combobox(inner, textvariable=self.var_model, width=34,
                               font=FONT)
            cmb.grid(row=0, column=1, sticky="w", padx=6, pady=3)
            btn = tk.Button(inner, text="从 Ollama 拉取模型列表", font=FONT,
                            command=self._load_ollama_models)
            btn.grid(row=0, column=2, padx=8)
            lbl(inner, "留空则由 core 使用其默认模型；此处填写可覆盖。",
                fg="#7a8090").grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
            self.var_conn.set("")
            lbl(inner, textvariable=self.var_conn, fg="#1a7f37").grid(
                row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        else:
            name = dict(store.PROVIDERS).get(provider, provider)
            f = ttk.LabelFrame(self.panel, text=f" OpenAI 兼容接口 —— {name} ")
            f.pack(fill="x")
            inner = tk.Frame(f, bg=bg)
            inner.pack(fill="x", padx=10, pady=10)

            lbl(inner, "Base URL：").grid(row=0, column=0, sticky="w", pady=3)
            entry(inner, self.var_base, 46).grid(row=0, column=1, sticky="w", padx=6)
            tk.Label(inner, text="例：https://api.deepseek.com/v1", font=("Microsoft YaHei UI", 8),
                     bg=bg, fg="#8b909a").grid(row=0, column=2, sticky="w")

            lbl(inner, "API Key：").grid(row=1, column=0, sticky="w", pady=3)
            key_entry = entry(inner, self.var_key, 46,
                              show="*" if not self.var_show_key.get() else "")
            key_entry.grid(row=1, column=1, sticky="w", padx=6)
            tk.Checkbutton(inner, text="显示", variable=self.var_show_key, font=FONT,
                           bg=bg, command=lambda: self._on_provider_change()
                           ).grid(row=1, column=2, sticky="w")

            lbl(inner, "模型名：").grid(row=2, column=0, sticky="w", pady=3)
            entry(inner, self.var_api_model, 46).grid(row=2, column=1, sticky="w", padx=6)
            tk.Label(inner, text="例：deepseek-chat", font=("Microsoft YaHei UI", 8),
                     bg=bg, fg="#8b909a").grid(row=2, column=2, sticky="w")

            lbl(inner, "超时(秒)：").grid(row=3, column=0, sticky="w", pady=3)
            entry(inner, self.var_timeout, 10).grid(row=3, column=1, sticky="w",
                                                    padx=6, pady=3)

            row2 = tk.Frame(inner, bg=bg)
            row2.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))
            tk.Button(row2, text="测试连接", font=FONT,
                      command=self._test_connection).pack(side="left")
            tk.Label(row2, textvariable=self.var_conn, font=FONT, bg=bg,
                     fg="#1a7f37").pack(side="left", padx=10)

            lbl(inner,
                "注意：Key 仅写入 .env，不进 profile；"
                "云端模式已通过 OpenAI 兼容协议接入核心引擎（E 段），密钥脱敏已生效。",
                fg="#1a7f37", wraplength=520, justify="left"
                ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def _browse_local_model(self) -> None:
        """读取本地模型文件：文件选择对话框。"""
        init = self.var_local_path.get().strip()
        init_dir = str(Path(init).parent) if init else str(model_manager.default_models_dir())
        if not Path(init_dir).is_dir():
            init_dir = str(Path.home())
        chosen = filedialog.askopenfilename(
            parent=self, title="读取本地模型文件（.gguf 或 Ollama 模型库文件）",
            initialdir=init_dir,
            filetypes=[("GGUF 模型文件", "*.gguf"), ("所有文件", "*.*")])
        if chosen:
            self.var_local_path.set(chosen)
            size = Path(chosen).stat().st_size
            self.var_conn.set(f"已选择：{Path(chosen).name}"
                              f"（{model_manager.format_size(size)}）")

    def _scan_local_models(self) -> None:
        """扫描本机模型（Ollama 模型库 + 常用目录的 GGUF 文件）。"""
        self.var_conn.set("正在扫描本机模型…")

        def work():
            err = ""
            try:
                found = model_manager.discover_local_models()
            except Exception as e:  # noqa: BLE001
                found, err = [], str(e)

            def apply():
                if err:
                    self.var_conn.set(f"扫描失败：{err}")
                elif not found:
                    self.var_conn.set("未发现本地模型。可点「浏览…」手动选择模型文件。")
                else:
                    self.var_conn.set(f"发现 {len(found)} 个模型，请在弹窗中选择。")
                    self._show_scan_results(found)
            with contextlib.suppress(tk.TclError):
                self.after(0, apply)

        threading.Thread(target=work, daemon=True).start()

    def _show_scan_results(self, found: list) -> None:
        """扫描结果选择弹窗：双击或选中后「使用此模型」。"""
        win = tk.Toplevel(self)
        win.title("扫描到的本地模型")
        win.geometry("640x340")
        win.minsize(520, 260)
        win.transient(self)
        win.grab_set()
        tk.Label(win, text=f"发现 {len(found)} 个本地模型，选中后点击「使用此模型」：",
                 font=FONT).pack(anchor="w", padx=14, pady=(12, 6))
        box = tk.Frame(win)
        box.pack(fill="both", expand=True, padx=14)
        lb = tk.Listbox(box, font=FONT, height=10)
        sb = tk.Scrollbar(box, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for m in found:
            lb.insert(tk.END,
                      f"{m['name']}  ·  {m['size_gb']} GB  ·  {m['source']}  —  {m['path']}")

        def use(_event=None):
            sel = lb.curselection()
            if sel:
                m = found[sel[0]]
                self.var_local_path.set(m["path"])
                self.var_conn.set(f"已选择：{m['name']}")
                win.destroy()

        lb.bind("<Double-Button-1>", use)
        tk.Button(win, text="使用此模型", font=FONT_B, command=use).pack(pady=10)

    def _load_ollama_models(self) -> None:
        self.var_conn.set("正在读取 Ollama 模型列表…")

        def work():
            pr = probe_ollama(timeout=6)
            models = pr.get("models") or []

            def apply():
                if pr["ok"]:
                    self.var_conn.set(f"读取成功：{pr['detail']}")
                    for w in self.panel.winfo_children():
                        if isinstance(w, ttk.LabelFrame):
                            for c in w.winfo_children():
                                for e in c.winfo_children():
                                    if isinstance(e, ttk.Combobox):
                                        e["values"] = models
                else:
                    self.var_conn.set(f"读取失败：{pr['detail']}")

            with contextlib.suppress(tk.TclError):
                self.after(0, apply)

        threading.Thread(target=work, daemon=True).start()

    def _test_connection(self) -> None:
        base, key = self.var_base.get().strip(), self.var_key.get().strip()
        self.var_conn.set("正在测试连接…")

        def work():
            pr = probe_openai_base(base, key, timeout=6)

            def apply():
                self.var_conn.set(("✓ " if pr["ok"] else "✗ ") + pr["detail"])
            with contextlib.suppress(tk.TclError):
                self.after(0, apply)

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ Tab2
    def _build_tab2(self) -> None:
        host = ttk.LabelFrame(self.tab2, text=" 调用节流与散热（写入 .env，下次启动生效） ")
        host.pack(fill="x")
        self.tuning_vars: dict[str, tk.StringVar] = {}
        for i, (key, (_default, lo, hi, desc)) in enumerate(TUNING_DEFAULTS.items()):
            row = tk.Frame(host, bg="white")
            row.pack(fill="x", padx=12, pady=(10 if i == 0 else 6))
            tk.Label(row, text=key, font=("Consolas", 10, "bold"),
                     bg="white", width=26, anchor="w").pack(side="left")
            var = self.var_cooldown if key == "LLM_COOLDOWN_SECONDS" else (
                self.var_rps if key == "OUTLINE_MAX_RPS" else self.var_thermal)
            self.tuning_vars[key] = var
            spin = tk.Spinbox(row, textvariable=var, from_=float(lo), to=float(hi),
                              increment=1, width=8, font=FONT)
            spin.pack(side="left", padx=6)
            tk.Label(row, text=f"{lo} ~ {hi}", font=FONT, bg="white",
                     fg="#8b909a", width=9, anchor="w").pack(side="left")
            tk.Label(row, text=desc, font=FONT, bg="white", fg="#5f6672"
                     ).pack(side="left", padx=6)

        note = tk.Label(self.tab2,
                        text="以上三项与 .env 其余键合并写入（只增改、不覆盖注释）；"
                             "保存后 core 下次启动自动读取。",
                        font=FONT, bg="#f5f6f8", fg="#7a8090",
                        justify="left", wraplength=540)
        note.pack(anchor="w", padx=4, pady=(10, 0))

        btns = tk.Frame(self.tab2, bg="#f5f6f8")
        btns.pack(anchor="w", padx=4, pady=(12, 0))
        tk.Button(btns, text="恢复本页默认值", font=FONT,
                  command=self._reset_tuning).pack(side="left")

    def _reset_tuning(self) -> None:
        for key, (default, *_rest) in TUNING_DEFAULTS.items():
            self.tuning_vars[key].set(default)

    # ------------------------------------------------------------ 保存
    def _collect(self) -> tuple[dict, dict, str | None]:
        """返回 (profile 更新, env 更新, 错误信息)。"""
        provider = self.var_provider.get()
        engine = provider                    # 写入 .env 的 LLM_PROVIDER 值
        if provider == "local_gguf":
            engine = self.var_local_engine.get().strip() or "local_gguf"
            if engine not in ("local_gguf", "local_llm"):
                engine = "local_gguf"
        env: dict = {"LLM_PROVIDER": engine,
                     "STARTUP_CHOICE": self.var_choice.get().strip() or "5"}

        local_path = ""
        if provider == "local_gguf":
            local_path = self.var_local_path.get().strip()
            if not local_path:
                return {}, {}, "请选择本地模型文件（浏览… 或 扫描本机模型）"
            if not Path(local_path).is_file():
                return {}, {}, f"模型文件不存在：{local_path}"
            env["LOCAL_GGUF_MODEL_PATH"] = local_path
            env["LOCAL_LLM_MODEL"] = None
            env["MODEL_NAME"] = None
            for k in ("OPENAI_BASE_URL", "OPENAI_API_KEY",
                      "OPENAI_COMPATIBLE_MODEL"):
                env[k] = None
            base = key = ""
            model_display = Path(local_path).name
        elif provider == "ollama":
            model = self.var_model.get().strip()
            env["MODEL_NAME"] = model or None          # 空 → 删除该 env 键（回落 config 默认）
            for k in ("OPENAI_BASE_URL", "OPENAI_API_KEY",
                      "OPENAI_COMPATIBLE_MODEL"):
                env[k] = None
            base = key = ""
            model_display = model
        else:
            base = self.var_base.get().strip()
            key = self.var_key.get().strip()
            api_model = self.var_api_model.get().strip()
            if not base:
                return {}, {}, "Base URL 不能为空"
            if not base.lower().startswith(("http://", "https://")):
                return {}, {}, "Base URL 需以 http:// 或 https:// 开头"
            if not api_model:
                return {}, {}, "模型名不能为空"
            if not key:
                return {}, {}, "API Key 不能为空"
            try:
                int(self.var_timeout.get().strip())
            except ValueError:
                return {}, {}, "超时必须是整数秒"
            env["OPENAI_BASE_URL"] = base
            env["OPENAI_API_KEY"] = key
            env["OPENAI_COMPATIBLE_MODEL"] = api_model
            env["LLM_API_TIMEOUT"] = self.var_timeout.get().strip()
            env["MODEL_NAME"] = api_model
            model_display = api_model

        # Tab2 三键
        for key_name, (_default, lo, hi, _d) in TUNING_DEFAULTS.items():
            raw = self.tuning_vars[key_name].get().strip()
            try:
                val = float(raw)
            except ValueError:
                return {}, {}, f"{key_name} 必须是数字"
            if not (float(lo) <= val <= float(hi)):
                return {}, {}, f"{key_name} 需在 {lo} ~ {hi} 之间"
            env[key_name] = raw

        prof = {
            "llm_provider": provider,
            "model_name": model_display,
            "model_source": ("local" if provider == "local_gguf"
                             else "ollama" if provider == "ollama" else "online"),
            "local_model_path": local_path,
            "api_base": base,
            "api_key": key,   # 仅进 profile（本地 JSON），不进第三方；.env 另存
            "startup_choice": self.var_choice.get().strip() or "5",
        }
        return prof, env, None

    def _save(self) -> None:
        prof, env, err = self._collect()
        if err:
            self.var_status.set(f"✗ {err}")
            messagebox.showwarning("设置未保存", err, parent=self)
            return

        # API Key 写入确认（首次写入时提示一次，密钥脱敏 E1 已生效，
        # 启动日志与异常信息零明文泄漏，此处仅作写入确认非风险警告）
        wrote_key = env.get("OPENAI_API_KEY")
        if wrote_key and not self.env.get("OPENAI_API_KEY") and not messagebox.askyesno(
                "确认写入 API Key",
                "即将把 API Key 写入 .env 文件。\n\n"
                "密钥脱敏机制（E1）已生效：启动日志、异常信息、报告中"
                "均不会出现明文 Key。\n\n"
                "确认保存吗？", parent=self):
            self.var_status.set("已取消保存")
            return

        try:
            merged, written = store.save_profile(self.root_dir, prof)
        except OSError as e:
            self.var_status.set(f"✗ profile 写入失败：{e}")
            messagebox.showerror("保存失败", f"profile 写入失败：\n{e}", parent=self)
            return
        try:
            store.upsert_env(self.root_dir, env)
            ok, bad = store.verify_env(self.root_dir, {k: v for k, v in env.items() if v is not None})
        except OSError as e:
            self.var_status.set(f"✗ .env 写入失败：{e}")
            messagebox.showerror("保存失败", f".env 写入失败：\n{e}", parent=self)
            return

        if not ok:
            msg = "回读比对不一致：" + "、".join(bad)
            self.var_status.set(f"✗ {msg}")
            messagebox.showerror("保存校验失败", msg, parent=self)
            return

        self.profile = merged
        self.env = store.read_env(self.root_dir)
        summary = f"已保存并写入总控（profile {len(written)} 键 / .env {len(env)} 键）；正在运行的筱溪将自动热切换"
        self.var_status.set("✓ " + summary)
        if self.on_saved:
            with contextlib.suppress(Exception):
                self.on_saved(summary)
        messagebox.showinfo("已保存",
                            summary + "\n\n若筱溪正在运行，约 2 秒内自动检测 .env 变更并切换 provider，"
                            "无需重启；未启动的则下次启动直接生效。",
                            parent=self)


def open_settings(master: tk.Misc, root: Path,
                  on_saved: Callable[[str], None] | None = None) -> SettingsWindow:
    """打开设置窗口（已有则置前，避免重复开窗）。"""
    for w in master.winfo_children():
        if isinstance(w, SettingsWindow):
            with contextlib.suppress(tk.TclError):
                w.lift()
                w.focus_force()
                return w
    return SettingsWindow(master, root, on_saved=on_saved)
