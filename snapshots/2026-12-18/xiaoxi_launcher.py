#!/usr/bin/env python3
"""筱溪启动器 v2 —— 入口与主窗口。

纯 tkinter + 标准库，零 core 依赖（PyInstaller 体积红线，方案 §5）。
职责：单实例锁、项目根发现、状态区刷新、五个主操作、日志尾巴。

启动链：发现 Python → 预检服务 → preflight.start_gui（detached + stdin=DEVNULL）
       → 三层运行检测（窗口标题 / 健康标记 / pid）。
"""
from __future__ import annotations

import os
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

# 允许源码直跑（python xiaoxi_launcher.py）与 PyInstaller 打包两种形态
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from launcher import __version__, preflight, store  # noqa: E402

# 总控开关（迁移自 core/gui.py 底部总控器）：真实写入 config.py/.env，
# 不修改默认快照 core/config_defaults.json（见 launcher/master_control.py 模块头）
from launcher.master_control import open_master_control  # noqa: E402
from launcher.model_picker import open_model_picker  # noqa: E402
from launcher.settings import open_settings  # noqa: E402

FONT = ("Microsoft YaHei UI", 9)
FONT_B = ("Microsoft YaHei UI", 9, "bold")
FONT_TITLE = ("Microsoft YaHei UI", 16, "bold")
FONT_SUBTITLE = ("Microsoft YaHei UI", 9)
MONO = ("Consolas", 9)

# 现代浅色主题（与主 GUI 同体系，零 PIL 依赖）
C_BG       = "#f8fafc"   # 窗体外围
C_SURFACE  = "#ffffff"   # 卡片表面
C_SOFT     = "#f1f5f9"   # 次级表面
C_BORDER   = "#e2e8f0"   # 细边框
C_TEXT     = "#1e293b"   # 主文本
C_TEXT2    = "#64748b"   # 次级文本
C_TEXT3    = "#94a3b8"   # 弱文本
C_ACCENT   = "#2563eb"   # 主强调色（主按钮 / 选中）
C_ACCENT_H = "#1d4ed8"   # 强调色悬停
C_ACCENT_S = "#eff6ff"   # 强调色浅底
C_BRAND    = "#ec4899"   # 品牌玫瑰色
C_BTN      = "#e2e8f0"   # 中性按钮底
C_BTN_H    = "#cbd5e1"   # 中性按钮悬停
C_SUCCESS  = "#16a34a"   # 成功 / 在线
C_WARNING  = "#d97706"   # 警告 / 离线
C_DANGER   = "#dc2626"   # 危险 / 错误

# 按钮悬停色映射（交互动效）
_BTN_HOVER = {
    C_ACCENT:  C_ACCENT_H,
    C_BRAND:   "#db2777",
    C_DANGER:  "#b91c1c",
    C_WARNING: "#b45309",
    C_SUCCESS: "#15803d",
    C_BTN:     C_BTN_H,
    C_SOFT:    C_BTN_H,
}


def _apply_button_hover(widget):
    """统一按钮交互反馈：手型光标 + 基于底色的悬停加深色。失败静默。"""
    try:
        widget.configure(cursor="hand2")
        base = str(widget.cget("bg")).lower()
        hover = _BTN_HOVER.get(base)
        if hover:
            widget.configure(activebackground=hover,
                             activeforeground=str(widget.cget("fg")))
    except Exception:  # noqa: BLE001
        pass


def _install_global_styles(tk_root):
    """全局样式：按钮扁平化 + 悬停反馈 + ttk 主题色调。"""
    tk_root.option_add("*Button.relief", "flat")
    tk_root.option_add("*Button.borderWidth", 0)
    tk_root.option_add("*Button.cursor", "hand2")
    tk_root.option_add("*Button.font", FONT)
    tk_root.bind_class("Button", "<Map>",
                       lambda evt: _apply_button_hover(evt.widget), add="+")
    try:
        style = ttk.Style(tk_root)
        if "vista" in style.theme_use().lower():
            style.theme_use("clam")
        style.configure("TLabelframe", background=C_BG, bordercolor=C_BORDER,
                        lightcolor=C_BORDER, darkcolor=C_BORDER)
        style.configure("TLabelframe.Label", background=C_BG,
                        foreground=C_TEXT2, font=FONT_B)
        style.configure("TFrame", background=C_BG)
    except Exception:  # noqa: BLE001
        pass

LOCK_NAME = "data/config/xiaoxi_launcher.lock"
MAIN_LOG = "logs/xiaoxi_main_runtime.log"
MODEL_FALLBACK = "（core 默认）"


# ---------------------------------------------------------------- 项目根
def resolve_root() -> Path:
    """按优先级找项目根：环境变量 → EXE 目录 → cwd → 源码位置（向上 4 级）。"""
    hints = [
        os.environ.get("XIAOXI_PROJECT_ROOT", ""),
        str(Path(sys.executable).parent),          # 打包 EXE 所在目录
        str(Path.cwd()),
        str(Path(__file__).resolve().parent),      # 源码：launcher 父级即根
    ]
    for h in hints:
        if not h:
            continue
        try:
            cand = store.find_project_root(Path(h))
            if (cand / "main.py").is_file():
                return cand
        except Exception:  # noqa: BLE001
            continue
    return Path.cwd().resolve()


# ---------------------------------------------------------------- 主窗口
class LauncherApp:
    def __init__(self, root_dir: Path):
        self.root_dir = root_dir
        # 校准 provider：以 .env（运行期真相）为准，纠正 profile 与 .env 的漂移，
        # 避免「runtime 实为 ollama(GPU) 却因陈旧 profile 显示 local_gguf(CPU)」。
        self.profile = store.reconcile_profile_provider(root_dir)
        self.busy = False
        self.py_info: dict | None = None
        self._probe_token = 0

        self.tk = tk.Tk()
        self.tk.title("筱溪启动器")
        self.tk.geometry("640x560")
        self.tk.minsize(560, 480)
        self.tk.configure(bg=C_BG)
        self.tk.protocol("WM_DELETE_WINDOW", self._on_close)
        # 全局样式（扁平化 + 悬停反馈 + ttk 主题）
        _install_global_styles(self.tk)
        # ----- 设置窗口图标（打包后从 _MEIPASS 读，源码从项目根读）-----
        try:
            _icon_base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
            _icon_path = _icon_base / "assets" / "xiaoxi_avatar.ico"
            if not _icon_path.is_file():
                _icon_path = Path(__file__).resolve().parent / "assets" / "xiaoxi_avatar.ico"
            if _icon_path.is_file():
                self.tk.iconbitmap(str(_icon_path))
        except Exception:  # noqa: BLE001
            pass

        # 角色头像（tk 原生 PhotoImage 支持 PNG，零 PIL 依赖）
        # 资源路径兼容：PyInstaller 单文件 → sys._MEIPASS；源码 → 项目根
        self._title_avatar_img = None
        try:
            _base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
            _avatar_path = _base / "assets" / "xiaoxi_character" / "xiaoxi_avatar_small.png"
            if not _avatar_path.is_file():
                _avatar_path = Path(__file__).resolve().parent / "assets" / "xiaoxi_character" / "xiaoxi_avatar_small.png"
            if _avatar_path.is_file():
                self._title_avatar_img = tk.PhotoImage(file=str(_avatar_path))
                # 缩小到约 40px
                _w = max(1, self._title_avatar_img.width() // 40)
                _h = max(1, self._title_avatar_img.height() // 40)
                self._title_avatar_img = self._title_avatar_img.subsample(_w, _h)
        except Exception:  # noqa: BLE001
            pass

        self._build()
        self._schedule_initial_probe()
        self._tick()
        self._tick_log()

    # ------------------------------------------------------------ UI
    def _build(self) -> None:
        tk_self = self.tk

        # 品牌卡片区（头像 + 标题 + 版本）
        head = tk.Frame(tk_self, bg=C_BG)
        head.pack(fill="x", padx=20, pady=(18, 10))

        # 左侧：角色头像
        if self._title_avatar_img is not None:
            avatar_wrap = tk.Frame(head, bg=C_BG, width=56, height=56)
            avatar_wrap.pack_propagate(False)
            avatar_wrap.pack(side="left", padx=(0, 14))
            tk.Label(avatar_wrap, image=self._title_avatar_img,
                     bg=C_BG).pack()
        else:
            # 无头像时用品牌色块占位
            tk.Label(head, text="🌸", font=("Segoe UI Emoji", 28),
                     bg=C_BG, fg=C_BRAND).pack(side="left", padx=(2, 14))

        # 右侧：标题 + 副标题
        title_col = tk.Frame(head, bg=C_BG)
        title_col.pack(side="left", fill="x", expand=True)
        tk.Label(title_col, text="筱溪启动器", font=FONT_TITLE,
                 bg=C_BG, fg=C_TEXT, anchor="w").pack(anchor="w")
        tk.Label(title_col,
                 text=f"v{__version__}  ·  轻量二级设置  ·  项目：{self.root_dir}",
                 font=FONT_SUBTITLE, bg=C_BG, fg=C_TEXT3,
                 anchor="w").pack(anchor="w", pady=(2, 0))

        # 分隔线
        tk.Frame(tk_self, bg=C_BORDER, height=1).pack(fill="x", padx=20)

        # 状态区（卡片白底）
        status_card = tk.Frame(tk_self, bg=C_SURFACE,
                               highlightthickness=1,
                               highlightbackground=C_BORDER)
        status_card.pack(fill="x", padx=20, pady=(14, 6))

        status_head = tk.Frame(status_card, bg=C_SURFACE)
        status_head.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(status_head, text="运行环境", font=FONT_B,
                 bg=C_SURFACE, fg=C_TEXT).pack(side="left")

        inner = tk.Frame(status_card, bg=C_SURFACE)
        inner.pack(fill="x", padx=14, pady=(0, 12))
        self.status_labels: dict[str, tk.Label] = {}
        rows = (("python", "Python"), ("dep", "依赖"),
                ("service", "服务"), ("model", "当前模型"), ("run", "运行状态"))
        for i, (key, label) in enumerate(rows):
            row = tk.Frame(inner, bg=C_SURFACE)
            row.grid(row=i, column=0, sticky="we", pady=2)
            inner.grid_columnconfigure(0, weight=1)
            tk.Label(row, text=label, font=FONT, bg=C_SURFACE,
                     fg=C_TEXT3, width=10, anchor="w").pack(side="left")
            val = tk.Label(row, text="检测中…", font=FONT,
                           bg=C_SURFACE, fg=C_TEXT, anchor="w")
            val.pack(side="left")
            self.status_labels[key] = val

        # 主操作按钮区
        bar = tk.Frame(tk_self, bg=C_BG)
        bar.pack(fill="x", padx=20, pady=(8, 4))

        self.btn_start = tk.Button(
            bar, text="▶  启动筱溪", width=18,
            font=("Microsoft YaHei UI", 10, "bold"),
            fg="white", bg=C_ACCENT, activebackground=C_ACCENT_H,
            activeforeground="white", relief="flat", height=2,
            cursor="hand2", command=self.on_start)
        self.btn_start.pack(side="left")
        self.btn_stop = tk.Button(
            bar, text="■  停止", width=10, font=FONT,
            relief="flat", height=2, state="disabled",
            bg=C_BTN, fg=C_TEXT, activebackground=C_BTN_H,
            cursor="hand2", command=self.on_stop)
        self.btn_stop.pack(side="left", padx=(8, 0))

        # 次级操作按钮（两排图标按钮）
        bar2 = tk.Frame(tk_self, bg=C_BG)
        bar2.pack(fill="x", padx=20, pady=(6, 8))
        secondary_buttons = [
            ("🎛  总控开关", self.on_master, C_BRAND),
            ("📁  本地模型文件", self.on_pick_model, None),
            ("⚙  运行与模型设置", self.on_settings, None),
            ("📂  项目目录", self.on_open_dir, None),
            ("📄  日志", self.on_open_log, None),
        ]
        for i, (text, cmd, color) in enumerate(secondary_buttons):
            bg_color = color if color else C_BTN
            fg_color = "white" if color else C_TEXT
            hover = _BTN_HOVER.get(bg_color, C_BTN_H)
            btn = tk.Button(bar2, text=text, font=FONT, relief="flat",
                            padx=12, pady=6, bg=bg_color, fg=fg_color,
                            activebackground=hover,
                            activeforeground=fg_color,
                            cursor="hand2", command=cmd)
            btn.grid(row=0, column=i, padx=(0, 6), sticky="we")
        for i in range(len(secondary_buttons)):
            bar2.grid_columnconfigure(i, weight=1)

        # 日志尾巴（卡片白底）
        log_card = tk.Frame(tk_self, bg=C_SURFACE,
                            highlightthickness=1,
                            highlightbackground=C_BORDER)
        log_card.pack(fill="both", expand=True, padx=20, pady=(6, 4))

        log_head = tk.Frame(log_card, bg=C_SURFACE)
        log_head.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(log_head, text="日志（最近 5 行）", font=FONT_B,
                 bg=C_SURFACE, fg=C_TEXT).pack(side="left")

        self.log_text = tk.Text(
            log_card, height=6, font=MONO, bg=C_SOFT,
            fg=C_TEXT, insertbackground=C_TEXT,
            relief="flat", bd=0, state="disabled", wrap="word",
            padx=10, pady=8)
        self.log_text.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # 底部状态条
        self.var_footer = tk.StringVar(value=f"项目根：{self.root_dir}")
        self.footer_label = tk.Label(
            tk_self, textvariable=self.var_footer,
            font=("Microsoft YaHei UI", 8), bg=C_BG, fg=C_TEXT3, anchor="w")
        self.footer_label.pack(fill="x", padx=20, pady=(2, 12))

    # ------------------------------------------------------------ 刷新
    def _set_footer(self, text: str, color: str = C_TEXT2) -> None:
        self.var_footer.set(text)
        try:
            self.footer_label.config(fg=color)
        except tk.TclError:
            pass

    def _schedule_initial_probe(self) -> None:
        threading.Thread(target=self._probe_env, daemon=True).start()

    def _probe_env(self) -> None:
        """后台探测 Python 与服务，完成后回 UI。"""
        token = self._probe_token + 1
        self._probe_token = token
        try:
            py = preflight.discover_python(self.root_dir)
        except Exception:  # noqa: BLE001
            py = None
        provider = store.resolve_provider(self.root_dir)
        if provider == "ollama":
            svc = {"ok": False, "detail": "Ollama 推理已停用，请改用本地 GGUF 或 API"}
        elif provider == "local_gguf":
            svc = self._probe_local_model()
        else:
            svc = preflight.probe_openai_base(
                self.profile.get("api_base", ""), self.profile.get("api_key", ""),
                timeout=5)

        def apply():
            if token != self._probe_token:
                return
            self.py_info = py
            self._render_env(py, svc, provider)

        try:
            self.tk.after(0, apply)
        except tk.TclError:
            pass

    def _probe_local_model(self) -> dict:
        """本地模型模式：不联网，仅校验模型文件是否存在（Ollama blob 也算）。"""
        env = store.read_env(self.root_dir)
        path = (env.get("LOCAL_GGUF_MODEL_PATH") or "").strip()
        if not path:
            path = (self.profile.get("local_model_path") or "").strip()
        if not path:
            return {"ok": False, "detail": "尚未选择模型",
                    "name": ""}
        p = Path(path)
        if not p.is_file():
            return {"ok": False, "detail": "文件不存在", "name": p.name}
        return {"ok": True,
                "detail": f"{p.stat().st_size / (1 << 30):.2f} GB",
                "name": p.name}

    def _render_env(self, py: dict | None, svc: dict, provider: str) -> None:
        lab = self.status_labels
        if py:
            kind = "pythonw" if py["exe"].lower().endswith("pythonw.exe") else "python"
            lab["python"].config(text=f"✓ {py['version']}（{kind}）", fg=C_SUCCESS)
            miss = [n for n, has in (("tkinter", py["tk"]),
                                     ("requests", py["requests"])) if not has]
            if miss:
                lab["dep"].config(text="✗ 缺少 " + "、".join(miss), fg=C_DANGER)
            else:
                lab["dep"].config(text="✓ tkinter + requests", fg=C_SUCCESS)
        else:
            lab["python"].config(text="✗ 未找到可用解释器", fg=C_DANGER)
            lab["dep"].config(text="✗ 无法探测", fg=C_DANGER)

        if provider == "ollama":
            lab["service"].config(text="○ 不支持 Ollama 推理，请重新选择模型后端", fg=C_DANGER)
            lab["model"].config(text="Ollama 已停用", fg=C_DANGER)
        elif provider == "local_gguf":
            lab["service"].config(
                text=("● 本地模型就绪" if svc["ok"] else "○ 模型文件缺失")
                + f"（{svc.get('detail', '')}）",
                fg=C_SUCCESS if svc["ok"] else C_WARNING)
            lab["model"].config(
                text=svc.get("name") or "（未选择模型文件）",
                fg=C_TEXT if svc["ok"] else C_WARNING)
        else:
            lab["service"].config(
                text="● API 模式（" + (self.profile.get("api_base") or "未配置") + "）",
                fg=C_SUCCESS if svc.get("ok") else C_WARNING)
            lab["model"].config(text=self.profile.get("model_name") or "（未配置）",
                                fg=C_TEXT)
        self._refresh_buttons()

    def _refresh_run(self) -> None:
        """查询一次运行状态并渲染（快：EnumWindows + 文件读，可在主线程）。"""
        try:
            st = preflight.status(self.root_dir)
            self.status_labels["run"].config(
                text=st["label"] + (f"（PID {st['pid']}）" if st["pid"] else ""),
                fg=C_SUCCESS if st["running"] else C_TEXT2)
            self.running = st["running"]
        except Exception:  # noqa: BLE001
            self.running = False
        self._refresh_buttons()

    def _tick(self) -> None:
        """每 1.5s：运行状态 + 按钮可用性。"""
        self._refresh_run()
        self.tk.after(1500, self._tick)

    def _tick_log(self) -> None:
        """每 4s：刷新日志尾巴。"""
        try:
            lines = preflight.tail_log(self.root_dir, MAIN_LOG, lines=5)
        except Exception:  # noqa: BLE001
            lines = ["（日志读取失败）"]
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.insert("1.0", "\n".join(lines))
        self.log_text.see("end")
        self.log_text.config(state="disabled")
        self.tk.after(4000, self._tick_log)

    def _refresh_buttons(self) -> None:
        if self.busy:
            self.btn_start.config(state="disabled")
            self.btn_stop.config(state="disabled")
            return
        runnable = bool(self.py_info)
        self.btn_start.config(state="normal" if runnable else "disabled",
                              text="▶  启动筱溪" if runnable else "▶  未就绪")
        self.btn_stop.config(state="normal" if getattr(self, "running", False)
                             else "disabled")

    # ------------------------------------------------------------ 动作
    def on_start(self) -> None:
        if self.busy:
            return
        if not (self.root_dir / "main.py").is_file():
            messagebox.showerror("启动失败", f"未找到 main.py：\n{self.root_dir}",
                                 parent=self.tk)
            return
        self.busy = True
        self._refresh_buttons()
        self._set_footer("正在检测服务状态…")
        threading.Thread(target=self._start_pipeline, daemon=True).start()

    def _start_pipeline(self) -> None:
        """后台线程：探测服务 →（必要时）请求确认 → 启动 → 回报。"""
        self.profile = store.reconcile_profile_provider(self.root_dir)
        provider = store.resolve_provider(self.root_dir)
        py = self.py_info or preflight.discover_python(self.root_dir)

        def done(fn, *a):
            try:
                self.tk.after(0, lambda: fn(*a))
            except tk.TclError:
                pass

        if not py:
            done(self._start_failed, "未找到可用 Python（缺少 tkinter/requests）")
            return

        if provider == "ollama":
            done(self._start_failed, "不支持 Ollama 推理；请在设置中改选本地 GGUF 或 OpenAI 兼容 API")
            return
        elif provider == "local_gguf":
            svc = self._probe_local_model()
            if not svc["ok"]:
                if self._ask(f"本地模型{svc['detail']}。\n\n"
                             f"现在打开「本地模型文件」选择器吗？",
                             title="模型未就绪"):
                    done(self.on_pick_model)
                else:
                    done(self._start_failed, "已取消（本地模型未就绪）")
                return

        done(self._set_footer, "正在拉起筱溪 GUI…")
        result = preflight.start_gui(
            self.root_dir, py,
            on_step=lambda m: done(self._set_footer, m),
            extra_args=preflight.startup_cli_args(self.profile))
        if result["ok"]:
            done(self._start_ok, result)
        else:
            done(self._start_failed, result["message"])

    def _ask(self, msg: str, title: str = "请确认") -> bool:
        """跨线程安全的 yes/no 弹窗。"""
        box = {"v": False, "ev": threading.Event()}

        def show():
            box["v"] = messagebox.askyesno(title, msg, parent=self.tk)
            box["ev"].set()

        try:
            self.tk.after(0, show)
        except tk.TclError:
            return False
        box["ev"].wait(timeout=120)
        return bool(box["v"])

    def _start_ok(self, result: dict) -> None:
        self.busy = False
        note = "（已自动重试 1 次）" if result.get("retries", 1) > 1 else ""
        self._set_footer(f"✓ {result['message']}{note}", C_SUCCESS)
        self._refresh_run()

    def _start_failed(self, message: str) -> None:
        self.busy = False
        self._set_footer(f"✗ 启动失败：{message}", C_DANGER)
        self._refresh_buttons()
        messagebox.showerror(
            "启动失败",
            f"{message}\n\n查看日志：{self.root_dir / 'logs' / 'pythonw_startup.log'}",
            parent=self.tk)

    def on_stop(self) -> None:
        if self.busy:
            return
        self.busy = True
        self._refresh_buttons()
        self._set_footer("正在停止…")

        def work():
            try:
                r = preflight.stop_gui(self.root_dir)
            except Exception as e:  # noqa: BLE001
                r = {"ok": False, "message": str(e)}

            def apply():
                self.busy = False
                color = C_SUCCESS if r["ok"] else C_DANGER
                self._set_footer(("✓ " if r["ok"] else "✗ ") + r["message"], color)
                self._refresh_buttons()
                if not r["ok"]:
                    messagebox.showwarning("停止", r["message"], parent=self.tk)

            try:
                self.tk.after(0, apply)
            except tk.TclError:
                pass

        threading.Thread(target=work, daemon=True).start()

    def on_pick_model(self) -> None:
        """本地模型文件：浏览 / 扫描 / 下载，确认后写 .env + profile。"""
        def saved(summary: str):
            self.profile = store.load_profile(self.root_dir)
            self._set_footer("✓ " + summary, C_SUCCESS)
            self._probe_env()

        open_model_picker(self.tk, self.root_dir, on_saved=saved)

    def on_settings(self) -> None:
        def saved(summary: str):
            self.profile = store.load_profile(self.root_dir)
            self._set_footer("✓ " + summary, C_SUCCESS)
            self._probe_env()

        open_settings(self.tk, self.root_dir, on_saved=saved)

    def on_master(self) -> None:
        """总控开关：真实写入 core/config.py 与 .env（不更新默认快照）。"""
        def saved(summary: str):
            self._set_footer("✓ " + summary, C_SUCCESS)

        try:
            open_master_control(self.tk, self.root_dir, on_saved=saved)
        except OSError as e:
            messagebox.showerror("总控开关", str(e), parent=self.tk)

    def on_open_dir(self) -> None:
        try:
            os.startfile(str(self.root_dir))  # noqa: S606
        except OSError as e:
            messagebox.showerror("打开目录", str(e), parent=self.tk)

    def on_open_log(self) -> None:
        path = self.root_dir / MAIN_LOG
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("（日志尚未生成）\n", encoding="utf-8")
        try:
            os.startfile(str(path))  # noqa: S606
        except OSError as e:
            messagebox.showerror("打开日志", str(e), parent=self.tk)

    def _on_close(self) -> None:
        if self.busy and not messagebox.askyesno(
                "退出", "仍有操作进行中，确定退出启动器吗？\n（已启动的筱溪不受影响）",
                parent=self.tk):
            return
        self._probe_token += 1
        self.tk.destroy()

    def run(self) -> None:
        self.tk.mainloop()


# ---------------------------------------------------------------- 入口
def main() -> int:
    # Windows：DPI 与进程默认组（让子窗口不闪黑）
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass

    root_dir = resolve_root()
    lock = preflight.PIDLock(root_dir / LOCK_NAME, tag="launcher-v2")
    ok, msg = lock.acquire()
    if not ok:
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning("筱溪启动器", f"{msg}\n请先关闭已打开的启动器窗口。")
        root.destroy()
        return 1

    # 根目录不合法 → 仍然给出可读窗口而不是闪退
    if not (root_dir / "main.py").is_file():
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "筱溪启动器",
            "未定位到项目根目录（缺少 main.py）。\n\n"
            f"查找顺序：XIAOXI_PROJECT_ROOT → EXE 所在目录 → 当前目录。\n"
            f"当前判定：{root_dir}\n\n"
            "请把启动器放到筱溪项目根目录后重试。")
        root.destroy()
        lock.release()
        return 2

    try:
        app = LauncherApp(root_dir)
        app.run()
    finally:
        lock.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
