#!/usr/bin/env python3
"""本地模型文件选择器 + 模型下载对话框（tkinter，零 core 依赖）。

为「分发场景」服务：别人拿到安装包后，无需理解 .env / Ollama，
在启动器里点一个按钮即可：
  ① 浏览…        手动选一个 .gguf 文件（含 Ollama blobs 里的 GGUF）
  ② 扫描本机模型  自动发现常见目录与 Ollama 模型库
  ③ 下载模型…     从 hf-mirror.com 镜像下载内置清单里的 GGUF（断点续传）

确认后直接写 .env（LLM_PROVIDER / LOCAL_GGUF_MODEL_PATH）与
profile JSON，与 launcher/settings.py 的保存链路完全一致。
"""
from __future__ import annotations

import contextlib
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from . import model_manager, store

FONT = ("Microsoft YaHei UI", 9)
MONO = ("Consolas", 9)

_ENGINES = (
    ("local_gguf", "进程内加载（零服务，稳妥）"),
    ("local_llm", "llama-server 后台服务（更快）"),
)


# ----------------------------------------------------------------- 工具
def _fmt_size(num_bytes: float) -> str:
    return model_manager.format_size(num_bytes)


def _current_selection(root_dir: Path) -> tuple[str, str]:
    """返回 (当前模型路径, 当前推理引擎)。.env 优先，profile 兜底。"""
    env = store.read_env(root_dir)
    path = (env.get("LOCAL_GGUF_MODEL_PATH") or "").strip()
    engine = (env.get("LLM_PROVIDER") or "").strip()
    if not path:
        prof = store.load_profile(root_dir)
        path = (prof.get("local_model_path") or "").strip()
    if engine not in ("local_gguf", "local_llm"):
        engine = "local_gguf"
    return path, engine


def save_local_model(root_dir: Path, model_path: str,
                     engine: str = "local_gguf") -> None:
    """把本地模型选择落盘（.env + profile），与 settings._collect 契约一致。"""
    if engine not in ("local_gguf", "local_llm"):
        engine = "local_gguf"
    env = {
        "LLM_PROVIDER": engine,
        "LOCAL_GGUF_MODEL_PATH": model_path,
        "LOCAL_LLM_MODEL": None,
        "MODEL_NAME": None,
        "OPENAI_BASE_URL": None,
        "OPENAI_API_KEY": None,
        "OPENAI_COMPATIBLE_MODEL": None,
    }
    prof = {
        "llm_provider": "local_gguf",
        "model_name": Path(model_path).name,
        "model_source": "local",
        "local_model_path": model_path,
        "api_base": "",
        "api_key": "",
        "startup_choice": store.load_profile(root_dir).get("startup_choice", "5"),
    }
    store.save_profile(root_dir, prof)
    store.upsert_env(root_dir, env)
    store.verify_env(root_dir, {k: v for k, v in env.items() if v is not None})


# ------------------------------------------------------------ 下载对话框
def open_download_dialog(parent: tk.Misc,
                         on_done=None) -> None:
    """模型下载对话框（双来源 + 筛选 + 二级量化版本选择）。

    结构：
      ┌─────────────────────────────────────────────┐
      │  [ Ollama 官方库 | HF 国内镜像 ]            ← Tab 切换来源
      │  🔍 [搜索框............] [搜索] [刷新]       ← 搜索
      │  大小：[不限 ▾]  排序：[热度 ▾]             ← 筛选
      │  标签：[text] [vision] [tools] ...          ← 功能标签筛选
      ├─────────────────────────────────────────────┤
      │  模型家族卡片列表（可滚动，点击进入二级）    ← 一级：家族列表
      │   ┌──────────────────────────────────────┐ │
      │   │ qwen2.5                            │ │
      │   │ 中文对话模型 · 41.9M 下载 · 7 种参数│ │
      │   │ [text] [vision] [tools] [查看版本→]│ │
      │   └──────────────────────────────────────┘ │
      ├─────────────────────────────────────────────┤
      │  ⬇ 当前下载：qwen2.5:3b-instruct-q4_K_M     ← 下载进度区
      │  [========== progress bar ==========] 45%   │
      │  [开始下载] [取消] [关闭]                    │
      └─────────────────────────────────────────────┘

    点击「查看版本」→ 打开二级窗口，列出所有量化版本，选一个下载。
    """
    win = tk.Toplevel(parent)
    win.title("下载模型")
    win.geometry("720x640")
    win.minsize(640, 520)
    win.transient(parent.winfo_toplevel())

    state: dict[str, Any] = {
        "cancel": False,
        "running": False,
        "path": "",
        "search_thread": None,
        "current_source": "ollama",     # "ollama" 或 "hf"
        "families": [],                 # 当前显示的家族列表
        "size_filter": "all",           # 大小筛选
        "sort_by": "pulls",             # 排序方式
        "active_tags": set(),           # 选中的功能标签
        "all_tags": [],                 # 当前来源可用的标签
    }

    # ---- Tab 切换 ----
    nb = ttk.Notebook(win)
    nb.pack(fill="x", padx=14, pady=(12, 4))

    # Ollama 页 / HF 页（共享同一套筛选+列表控件，切 tab 时换数据源）
    frm_ollama = tk.Frame(nb)
    frm_hf = tk.Frame(nb)
    nb.add(frm_ollama, text=" 🌐 Ollama 官方库 ")
    nb.add(frm_hf, text=" 🤗 HF 国内镜像 ")

    def on_tab_changed(_e=None):
        idx = nb.index(nb.select())
        state["current_source"] = "ollama" if idx == 0 else "hf"
        state["families"] = []
        state["active_tags"] = set()
        refresh_list()

    nb.bind("<<NotebookTabChanged>>", on_tab_changed)

    # ---- 搜索 + 筛选条 ----
    filter_frame = ttk.LabelFrame(win, text=" 搜索与筛选 ")
    filter_frame.pack(fill="x", padx=14, pady=4)

    row1 = tk.Frame(filter_frame)
    row1.pack(fill="x", padx=10, pady=(6, 2))

    var_search = tk.StringVar(value="")
    ent = tk.Entry(row1, textvariable=var_search, font=FONT)
    ent.pack(side="left", fill="x", expand=True)
    ent.bind("<Return>", lambda _e: do_search())

    btn_search = tk.Button(row1, text="🔍 搜索", font=FONT,
                           padx=12, command=lambda: do_search())
    btn_search.pack(side="left", padx=(6, 0))

    btn_refresh = tk.Button(row1, text="↺ 刷新", font=FONT,
                            padx=8, command=lambda: do_search(refresh=True))
    btn_refresh.pack(side="left", padx=(4, 0))

    row2 = tk.Frame(filter_frame)
    row2.pack(fill="x", padx=10, pady=2)

    tk.Label(row2, text="大小：", font=FONT).pack(side="left")
    var_size = tk.StringVar(value="全部")
    size_opts = [
        ("全部", "all"),
        ("< 1 GB", "1g"),
        ("1 ~ 4 GB", "1-4g"),
        ("4 ~ 8 GB", "4-8g"),
        ("8 GB 以上", "8g+"),
    ]
    cb_size = ttk.Combobox(row2, textvariable=var_size, state="readonly",
                           values=[o[0] for o in size_opts], width=10)
    cb_size.pack(side="left")

    def on_size_changed(_e=None):
        for label, key in size_opts:
            if var_size.get() == label:
                state["size_filter"] = key
                break
        render_families()

    cb_size.bind("<<ComboboxSelected>>", on_size_changed)

    tk.Label(row2, text="　排序：", font=FONT).pack(side="left")
    var_sort = tk.StringVar(value="热度优先")
    sort_opts = [
        ("热度优先", "pulls"),
        ("名称 A→Z", "name"),
        ("更新时间", "updated"),
    ]
    cb_sort = ttk.Combobox(row2, textvariable=var_sort, state="readonly",
                           values=[o[0] for o in sort_opts], width=10)
    cb_sort.pack(side="left")

    def on_sort_changed(_e=None):
        for label, key in sort_opts:
            if var_sort.get() == label:
                state["sort_by"] = key
                break
        render_families()

    cb_sort.bind("<<ComboboxSelected>>", on_sort_changed)

    var_status = tk.StringVar(value="输入关键词搜索，或直接浏览推荐模型")
    tk.Label(filter_frame, textvariable=var_status,
             font=("Microsoft YaHei UI", 8), fg="#7a8090"
             ).pack(anchor="w", padx=10, pady=(0, 6))

    # ---- 标签筛选行 ----
    tag_frame = tk.Frame(filter_frame)
    tag_frame.pack(fill="x", padx=10, pady=(0, 6))
    tk.Label(tag_frame, text="标签：", font=FONT).pack(side="left")
    tag_buttons: dict[str, tk.Button] = {}

    def refresh_tag_bar():
        for b in tag_buttons.values():
            b.destroy()
        tag_buttons.clear()
        if not state["all_tags"]:
            return
        for tag in state["all_tags"][:12]:
            active = tag in state["active_tags"]
            bg = "#2563eb" if active else "#e2e8f0"
            fg = "white" if active else "#334155"
            def _make_btn(t=tag, bg=bg, fg=fg):
                b = tk.Button(tag_frame, text=t, font=("Microsoft YaHei UI", 8),
                              bg=bg, fg=fg, relief="flat", padx=8, pady=1,
                              command=lambda: toggle_tag(t))
                b.pack(side="left", padx=2, pady=1)
                tag_buttons[t] = b
            _make_btn(tag)

    def toggle_tag(tag: str):
        if tag in state["active_tags"]:
            state["active_tags"].remove(tag)
        else:
            state["active_tags"].add(tag)
        refresh_tag_bar()
        render_families()

    # ---- 模型家族列表（可滚动） ----
    list_box = ttk.LabelFrame(win, text=" 模型家族（点击卡片查看所有版本，选择后下载） ")
    list_box.pack(fill="both", expand=True, padx=14, pady=4)

    canvas = tk.Canvas(list_box, highlightthickness=0, height=300)
    vsb = ttk.Scrollbar(list_box, orient="vertical", command=canvas.yview)
    list_frame = tk.Frame(canvas)
    list_frame.bind("<Configure>", lambda e: canvas.configure(
        scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=list_frame, anchor="nw",
                         width=660)
    canvas.configure(yscrollcommand=vsb.set)
    canvas.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
    vsb.pack(side="right", fill="y", pady=4)

    # 鼠标滚轮
    def _on_wheel(e):
        canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

    canvas.bind_all("<MouseWheel>", _on_wheel)

    card_widgets: list[tk.Widget] = []

    # ---- 下载进度区 ----
    dest_dir = model_manager.default_models_dir()
    tk.Label(win, text=f"下载目录：{dest_dir}",
             font=("Microsoft YaHei UI", 8), fg="#7a8090",
             wraplength=660, justify="left").pack(anchor="w", padx=14, pady=(6, 2))

    var_prog = tk.StringVar(value="尚未开始")
    prog = ttk.Progressbar(win, maximum=1000)
    prog.pack(fill="x", padx=14, pady=(4, 2))
    tk.Label(win, textvariable=var_prog, font=MONO).pack(anchor="w", padx=14)

    # ---- 底部按钮 ----
    bar = tk.Frame(win)
    bar.pack(fill="x", padx=14, pady=12)

    def _set_buttons(running: bool):
        btn_cancel.config(state="normal" if running else "disabled")

    btn_cancel = tk.Button(bar, text="取消下载", font=FONT, width=12,
                           state="disabled",
                           command=lambda: cancel_download())
    btn_cancel.pack(side="left")
    tk.Button(bar, text="关闭", font=FONT, width=10,
              command=win.destroy).pack(side="right")

    # ============================================================
    # 逻辑：搜索 / 渲染 / 二级窗口 / 下载
    # ============================================================
    def _extracted_tags(families):
        """从家族列表里汇总所有标签，按出现频率排序。"""
        counts: dict[str, int] = {}
        for f in families:
            for t in f.tags:
                counts[t] = counts.get(t, 0) + 1
        return [t for t, _ in sorted(counts.items(), key=lambda x: -x[1])]

    def do_search(refresh: bool = False):
        """后台线程搜索。"""
        if state["running"]:
            messagebox.showinfo("下载中", "当前有下载任务，请先取消或等待完成。",
                                parent=win)
            return

        query = var_search.get().strip()
        if not query and not refresh and state["families"]:
            return  # 已有内容就不重复请求

        var_status.set("⏳ 正在从网络加载最新模型列表…")
        btn_search.config(state="disabled")
        btn_refresh.config(state="disabled")

        # 列表区显示明显的加载中提示
        for w in card_widgets:
            w.destroy()
        card_widgets.clear()
        loading_frame = tk.Frame(list_frame)
        loading_frame.pack(fill="x", padx=10, pady=50)
        card_widgets.append(loading_frame)
        # 转圈 emoji + 提示文字
        tk.Label(loading_frame, text="⏳",
                 font=("Microsoft YaHei UI", 28),
                 fg="#3b82f6").pack()
        tk.Label(loading_frame, text="正在从网络加载最新模型…",
                 font=("Microsoft YaHei UI", 11, "bold"),
                 fg="#334155").pack(pady=(6, 2))
        tk.Label(loading_frame,
                 text="首次加载约需 2-5 秒，请稍候",
                 font=("Microsoft YaHei UI", 9),
                 fg="#94a3b8").pack()

        def worker():
            src = state["current_source"]
            try:
                if src == "ollama":
                    fams = model_manager.search_ollama_families(
                        query, limit=40, timeout=20)
                else:
                    fams = model_manager.search_hf_families(
                        query, limit=30, timeout=20)
                win.after(0, lambda: on_search_done(fams, None))
            except model_manager.SearchError as e:
                win.after(0, lambda msg=str(e): on_search_done([], msg))
            except Exception as e:
                win.after(0, lambda msg=str(e): on_search_done([], msg))

        state["search_thread"] = threading.Thread(target=worker, daemon=True)
        state["search_thread"].start()

    def on_search_done(families: list, error: str | None):
        try:
            btn_search.config(state="normal")
            btn_refresh.config(state="normal")
            if error:
                var_status.set(f"✗ 搜索失败：{error}")
                # 列表区显示错误提示
                for w in card_widgets:
                    with contextlib.suppress(tk.TclError):
                        w.destroy()
                card_widgets.clear()
                err_frame = tk.Frame(list_frame)
                err_frame.pack(fill="x", padx=10, pady=40)
                card_widgets.append(err_frame)
                tk.Label(err_frame, text="⚠",
                         font=("Microsoft YaHei UI", 24),
                         fg="#ef4444").pack()
                tk.Label(err_frame, text="加载失败",
                         font=("Microsoft YaHei UI", 11, "bold"),
                         fg="#334155").pack(pady=(6, 2))
                tk.Label(err_frame, text=str(error),
                         font=("Microsoft YaHei UI", 9),
                         fg="#ef4444", wraplength=400,
                         justify="center").pack()
                tk.Button(err_frame, text="↺ 重试",
                          font=FONT, padx=16, pady=4,
                          command=lambda: do_search(refresh=True)
                          ).pack(pady=10)
                return
            state["families"] = list(families)
            state["all_tags"] = _extracted_tags(families)
            state["active_tags"] = set()
            n = len(families)
            src_name = "Ollama" if state["current_source"] == "ollama" else "HF"
            var_status.set(f"找到 {n} 个模型家族 · {src_name} 实时数据")
            refresh_tag_bar()
            render_families()
        except Exception as e:
            # 渲染异常兜底：至少恢复按钮、显示错误
            try:
                btn_search.config(state="normal")
                btn_refresh.config(state="normal")
                var_status.set(f"✗ 渲染出错：{e}")
            except Exception:
                pass

    def _passes_size_filter(fam) -> bool:
        """大小筛选：用 variants 的话需要先拿，这里用家族参数规模粗筛。"""
        sf = state["size_filter"]
        if sf == "all":
            return True
        # 从 tag 或 param_sizes 里找参数规模
        sizes = []
        ps = fam.extra.get("param_sizes", []) if hasattr(fam, "extra") else []
        sizes.extend(ps)
        if not sizes:
            for t in fam.tags:
                m = re.match(r'^([\d.]+)B$', t)
                if m:
                    sizes.append(f"{float(m.group(1)):g}B")
        if not sizes:
            # 没有尺寸信息的不过滤掉，免得用户看不到
            return True
        # 只要有一个尺寸符合就算
        for s in sizes:
            try:
                gb = float(s.rstrip("Bb"))
            except ValueError:
                continue
            if sf == "1g" and gb < 1:
                return True
            if sf == "1-4g" and 1 <= gb < 4:
                return True
            if sf == "4-8g" and 4 <= gb < 8:
                return True
            if sf == "8g+" and gb >= 8:
                return True
        return False

    def _passes_tag_filter(fam) -> bool:
        if not state["active_tags"]:
            return True
        fam_tags_lower = {t.lower() for t in fam.tags}
        return all(t.lower() in fam_tags_lower for t in state["active_tags"])

    def render_families():
        """根据当前筛选条件重绘家族卡片列表。"""
        for w in card_widgets:
            with contextlib.suppress(tk.TclError):
                w.destroy()
        card_widgets.clear()

        fams = list(state["families"])
        # 标签筛选
        fams = [f for f in fams if _passes_tag_filter(f)]
        # 大小筛选
        fams = [f for f in fams if _passes_size_filter(f)]
        # 排序
        if state["sort_by"] == "name":
            fams.sort(key=lambda f: f.name.lower())
        elif state["sort_by"] == "updated":
            fams.sort(key=lambda f: f.updated_at or "", reverse=True)
        else:  # pulls
            fams.sort(key=lambda f: f.pulls, reverse=True)

        if not fams:
            lbl = tk.Label(list_frame,
                           text="（暂无结果，试试调整筛选条件或换个关键词）",
                           font=FONT, fg="#94a3b8")
            lbl.pack(anchor="w", padx=10, pady=30)
            card_widgets.append(lbl)
            canvas.yview_moveto(0)
            return

        for fam in fams:
            card = tk.Frame(list_frame, bg="#ffffff",
                            highlightbackground="#e2e8f0",
                            highlightthickness=1)
            card.pack(fill="x", padx=6, pady=3)
            card_widgets.append(card)

            # 悬停效果
            def _enter(e, c=card):
                c.configure(bg="#f1f5f9")
            def _leave(e, c=card):
                c.configure(bg="#ffffff")
            card.bind("<Enter>", _enter)
            card.bind("<Leave>", _leave)

            # 标题行
            head = tk.Frame(card, bg="#ffffff")
            head.pack(fill="x", padx=10, pady=(8, 2))
            head.bind("<Enter>", _enter)
            head.bind("<Leave>", _leave)

            title_font = ("Microsoft YaHei UI", 10, "bold")
            tk.Label(head, text=fam.name, font=title_font, fg="#1e293b",
                     bg="#ffffff").pack(side="left")

            # 热度
            pulls_text = ""
            if fam.pulls > 0:
                if fam.pulls >= 1_000_000:
                    pulls_text = f"🔥 {fam.pulls/1_000_000:.1f}M"
                elif fam.pulls >= 1_000:
                    pulls_text = f"⬇ {fam.pulls/1_000:.1f}K"
                else:
                    pulls_text = f"⬇ {fam.pulls}"
            if pulls_text:
                tk.Label(head, text=pulls_text, font=("Microsoft YaHei UI", 8),
                         fg="#64748b", bg="#ffffff").pack(side="right")

            # 来源徽标
            src_icon = "🦙 Ollama" if fam.source == "ollama" else "🤗 HF"
            src_bg = "#fdf2f8" if fam.source == "ollama" else "#eff6ff"
            src_fg = "#be185d" if fam.source == "ollama" else "#1d4ed8"
            src_lbl = tk.Label(head, text=src_icon, font=("Microsoft YaHei UI", 8),
                               bg=src_bg, fg=src_fg, padx=6, pady=1)
            src_lbl.pack(side="right", padx=(0, 8))

            # 描述
            if fam.description:
                desc = fam.description[:100] + ("…" if len(fam.description) > 100 else "")
                desc_lbl = tk.Label(card, text=desc, font=FONT,
                                    fg="#64748b", bg="#ffffff",
                                    wraplength=580, justify="left")
                desc_lbl.pack(anchor="w", padx=10, pady=(0, 4))

            # 标签行
            tag_row = tk.Frame(card, bg="#ffffff")
            tag_row.pack(fill="x", padx=10, pady=(0, 4))

            shown = 0
            for t in fam.tags[:8]:
                if len(t) > 15:
                    continue
                tk.Label(tag_row, text=t,
                         font=("Microsoft YaHei UI", 7),
                         bg="#f1f5f9", fg="#475569",
                         padx=5, pady=1).pack(side="left", padx=1)
                shown += 1

            # 「查看版本」按钮
            btn = tk.Button(card, text="查看所有版本 →",
                            font=("Microsoft YaHei UI", 8, "bold"),
                            fg="#2563eb", bg="#ffffff",
                            relief="flat", cursor="hand2",
                            command=lambda f=fam: open_variants_dialog(f))
            btn.pack(anchor="e", padx=10, pady=(0, 8))

            # 点击卡片区域也能打开（排除「查看所有版本」按钮，
            # 否则按钮的 command 与 <Button-1> 会各触发一次，弹出两个窗口）
            def _bind_click(w, btn=btn, fam=fam):
                if w is btn:
                    return
                w.bind("<Button-1>", lambda e, f=fam: open_variants_dialog(f))
                for c in w.winfo_children():
                    _bind_click(c)
            _bind_click(card)
            # 悬停改色
            def _bind_hover(w, card=card):
                w.bind("<Enter>", lambda e, c=card: c.configure(bg="#f1f5f9"))
                w.bind("<Leave>", lambda e, c=card: c.configure(bg="#ffffff"))
            for child in card.winfo_children():
                _bind_hover(child)

        canvas.yview_moveto(0)

    def open_variants_dialog(fam: model_manager.ModelFamily):
        """二级窗口：显示该家族所有量化版本，选一个下载。"""
        if state["running"]:
            messagebox.showinfo("下载中", "当前有下载任务，请先取消或等待完成。",
                                parent=win)
            return

        # 防重复打开：同一家族的窗口已存在则直接聚焦
        existing = state.get("variant_win")
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return
            except tk.TclError:
                pass
        state["variant_win"] = None

        dlg = tk.Toplevel(win)
        state["variant_win"] = dlg
        dlg.title(f"{fam.name} — 选择版本")
        dlg.geometry("560x520")
        dlg.minsize(480, 400)
        dlg.transient(win)
        dlg.protocol("WM_DELETE_WINDOW",
                     lambda: (state.__setitem__("variant_win", None),
                              dlg.destroy()))

        vstate: dict[str, Any] = {
            "variants": [],
            "loading": True,
            "size_filter": "all",
            "quant_filter": "all",
        }

        # 信息头
        head = tk.Frame(dlg)
        head.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(head, text=fam.name,
                 font=("Microsoft YaHei UI", 13, "bold"),
                 fg="#1e293b").pack(side="left")
        src_icon = "🦙 Ollama" if fam.source == "ollama" else "🤗 HF"
        tk.Label(head, text=src_icon,
                 font=("Microsoft YaHei UI", 9),
                 bg="#f1f5f9", fg="#475569", padx=8, pady=2
                 ).pack(side="right")

        # 元信息行：热度 / 更新时间 / 标签
        meta = tk.Frame(dlg)
        meta.pack(fill="x", padx=14, pady=(2, 2))
        if fam.pulls:
            pulls_txt = f"🔥 {fam.pulls / 1e6:.1f}M 次下载" if fam.pulls > 1_000_000 \
                else f"🔥 {fam.pulls / 1e3:.0f}K 次下载" if fam.pulls > 1_000 \
                else f"🔥 {fam.pulls} 次下载"
            tk.Label(meta, text=pulls_txt, font=("Microsoft YaHei UI", 8),
                     fg="#ea580c").pack(side="left", padx=(0, 12))
        if fam.updated_at:
            tk.Label(meta, text=f"🕒 更新于 {fam.updated_at}",
                     font=("Microsoft YaHei UI", 8),
                     fg="#64748b").pack(side="left", padx=(0, 12))
        if fam.tags:
            for t in fam.tags[:5]:
                tk.Label(meta, text=t,
                         font=("Microsoft YaHei UI", 7),
                         bg="#e0e7ff", fg="#4338ca",
                         padx=6, pady=1).pack(side="left", padx=1)

        if fam.description:
            tk.Label(dlg, text=fam.description,
                     font=FONT, fg="#64748b",
                     wraplength=500, justify="left"
                     ).pack(anchor="w", padx=14, pady=(4, 6))

        # 筛选条
        filt = tk.Frame(dlg)
        filt.pack(fill="x", padx=14, pady=4)

        tk.Label(filt, text="参数量：", font=FONT).pack(side="left")
        var_p = tk.StringVar(value="全部")
        cb_p = ttk.Combobox(filt, textvariable=var_p, state="readonly",
                            values=["全部"], width=8)
        cb_p.pack(side="left")

        tk.Label(filt, text="　量化：", font=FONT).pack(side="left")
        var_q = tk.StringVar(value="全部")
        cb_q = ttk.Combobox(filt, textvariable=var_q, state="readonly",
                            values=["全部"], width=10)
        cb_q.pack(side="left")

        var_vstatus = tk.StringVar(value="⏳ 正在加载版本列表…")
        tk.Label(dlg, textvariable=var_vstatus,
                 font=("Microsoft YaHei UI", 8), fg="#7a8090"
                 ).pack(anchor="w", padx=14, pady=(2, 2))

        # 版本列表
        vlist_frame = ttk.LabelFrame(dlg, text=" 可选版本（点击选择） ")
        vlist_frame.pack(fill="both", expand=True, padx=14, pady=4)

        vcanvas = tk.Canvas(vlist_frame, highlightthickness=0)
        vsb2 = ttk.Scrollbar(vlist_frame, orient="vertical",
                             command=vcanvas.yview)
        vinner = tk.Frame(vcanvas)
        vinner.bind("<Configure>", lambda e: vcanvas.configure(
            scrollregion=vcanvas.bbox("all")))
        vcanvas.create_window((0, 0), window=vinner, anchor="nw", width=490)
        vcanvas.configure(yscrollcommand=vsb2.set)
        vcanvas.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        vsb2.pack(side="right", fill="y", pady=4)

        var_pick = tk.StringVar(value="")
        variant_rows: list[tk.Widget] = []

        # 初始加载中提示（大字居中，让用户一眼看到正在加载）
        _vloading = tk.Frame(vinner)
        _vloading.pack(fill="x", padx=10, pady=40)
        tk.Label(_vloading, text="⏳",
                 font=("Microsoft YaHei UI", 24),
                 fg="#3b82f6").pack()
        tk.Label(_vloading, text="正在获取版本信息…",
                 font=("Microsoft YaHei UI", 10, "bold"),
                 fg="#334155").pack(pady=(6, 2))
        tk.Label(_vloading,
                text="从 Ollama 实时拉取，请稍候",
                font=("Microsoft YaHei UI", 9),
                fg="#94a3b8").pack()
        variant_rows.append(_vloading)

        def _apply_filters():
            vs = list(vstate["variants"])
            p = var_p.get()
            q = var_q.get()
            if p != "全部":
                vs = [v for v in vs if v.params == p]
            if q != "全部":
                vs = [v for v in vs if v.quant == q]
            return vs

        def _render_variants():
            for w in variant_rows:
                with contextlib.suppress(tk.TclError):
                    w.destroy()
            variant_rows.clear()

            vs = _apply_filters()
            if not vs:
                lbl = tk.Label(vinner, text="（暂无匹配版本）",
                               font=FONT, fg="#94a3b8")
                lbl.pack(anchor="w", padx=10, pady=20)
                variant_rows.append(lbl)
                return

            for v in vs:
                row = tk.Frame(vinner, bg="#ffffff",
                               highlightbackground="#e2e8f0",
                               highlightthickness=1)
                row.pack(fill="x", padx=4, pady=2)
                variant_rows.append(row)

                rb = tk.Radiobutton(row, variable=var_pick, value=v.id,
                                    bg="#ffffff", activebackground="#ffffff",
                                    command=lambda: _update_select())
                rb.pack(side="left", padx=6, pady=6)

                # 版本名
                name_lbl = tk.Label(row, text=v.file,
                                    font=("Microsoft YaHei UI", 9, "bold"),
                                    fg="#1e293b", bg="#ffffff")
                name_lbl.pack(side="left", padx=2, pady=6)

                # 大小
                if v.size > 0:
                    sz = _fmt_size(v.size)
                    sz_color = "#2563eb"
                else:
                    sz = "⏳ 计算中"
                    sz_color = "#94a3b8"
                size_lbl = tk.Label(row, text=sz,
                         font=("Microsoft YaHei UI", 9),
                         fg=sz_color, bg="#ffffff",
                         )
                size_lbl.pack(side="right", padx=10)
                # 存引用，便于异步更新大小
                row._size_label = size_lbl  # type: ignore[attr-defined]
                row._variant_id = v.id      # type: ignore[attr-defined]

                # 参数+量化标签
                tag_r = tk.Frame(row, bg="#ffffff")
                tag_r.pack(side="right", padx=8)
                if v.params:
                    tk.Label(tag_r, text=v.params,
                             font=("Microsoft YaHei UI", 7),
                             bg="#dbeafe", fg="#1d4ed8",
                             padx=5, pady=1).pack(side="left", padx=1)
                if v.quant:
                    tk.Label(tag_r, text=v.quant,
                             font=("Microsoft YaHei UI", 7),
                             bg="#dcfce7", fg="#15803d",
                             padx=5, pady=1).pack(side="left", padx=1)

        def _update_select():
            pass

        def _on_p_changed(_e=None):
            _render_variants()

        def _on_q_changed(_e=None):
            _render_variants()

        cb_p.bind("<<ComboboxSelected>>", _on_p_changed)
        cb_q.bind("<<ComboboxSelected>>", _on_q_changed)

        # 下载按钮
        bar2 = tk.Frame(dlg)
        bar2.pack(fill="x", padx=14, pady=12)

        def do_download():
            vid = var_pick.get()
            if not vid:
                messagebox.showwarning("未选择", "请先选择一个版本。", parent=dlg)
                return
            # 找到对应 variant
            v = None
            for x in vstate["variants"]:
                if x.id == vid:
                    v = x
                    break
            if v is None:
                return
            dlg.destroy()
            start_download(v)

        btn_down = tk.Button(bar2, text="⬇ 开始下载", font=FONT,
                             width=14, bg="#2563eb", fg="white",
                             command=do_download)
        btn_down.pack(side="right")
        tk.Button(bar2, text="取消", font=FONT, width=10,
                  command=dlg.destroy).pack(side="right", padx=(0, 8))

        # ---- 后台加载版本 ----
        def load_worker():
            try:
                if fam.source == "ollama":
                    vs = model_manager.fetch_ollama_variants(
                        fam.repo, with_sizes=False, timeout=20)
                else:
                    vs = model_manager.fetch_hf_variants(
                        fam.repo, timeout=20)
                dlg.after(0, lambda: on_loaded(vs, None))
            except Exception as e:
                dlg.after(0, lambda msg=str(e): on_loaded([], msg))

        def on_loaded(vs: list, err: str | None):
            vstate["loading"] = False
            vstate["variants"] = list(vs)
            if err:
                var_vstatus.set(f"✗ 加载失败：{err}")
                return
            # 更新筛选项
            param_sizes = sorted({v.params for v in vs if v.params},
                                 key=lambda x: float(x.rstrip("Bb"))
                                 if x.rstrip("Bb").replace(".", "").isdigit() else 9999)
            quants = sorted({v.quant for v in vs if v.quant})
            cb_p.config(values=["全部", *param_sizes])
            cb_q.config(values=["全部", *quants])
            var_vstatus.set(f"找到 {len(vs)} 个版本 · 正在后台计算大小…")
            _render_variants()
            # 默认选第一个
            if vs:
                var_pick.set(vs[0].id)

            # 后台逐个异步填充大小（Ollama 每个 tag 查一次 manifest）
            def fill_sizes_worker():
                need_sizes = [v for v in vstate["variants"] if v.size == 0
                              and v.source == "ollama"]
                done = 0
                total = len(need_sizes)
                for v in need_sizes:
                    if not dlg.winfo_exists():
                        return
                    try:
                        s = model_manager._ollama_tag_size(v.repo, v.file, timeout=15)
                        v.size = s
                        done += 1
                        def _update(vid=v.id, sz=s, dn=done, total=total):
                            if not dlg.winfo_exists():
                                return
                            # 更新对应行的大小标签
                            for row in variant_rows:
                                if getattr(row, "_variant_id", None) == vid:
                                    with contextlib.suppress(tk.TclError):
                                        row._size_label.config(  # type: ignore[attr-defined]
                                            text=_fmt_size(sz), fg="#2563eb")
                                    break
                            var_vstatus.set(
                                f"找到 {len(vstate['variants'])} 个版本 "
                                f"· 大小计算中 {dn}/{total}")
                        dlg.after(0, _update)
                    except Exception:
                        pass
                # 全部完成
                def _final():
                    if dlg.winfo_exists():
                        var_vstatus.set(
                            f"找到 {len(vstate['variants'])} 个版本 · 大小已更新")
                if dlg.winfo_exists():
                    dlg.after(0, _final)

            if vs and vs[0].source == "ollama":
                threading.Thread(target=fill_sizes_worker, daemon=True).start()

        threading.Thread(target=load_worker, daemon=True).start()

    # ============================================================
    # 下载逻辑
    # ============================================================
    def start_download(variant: model_manager.ModelVariant):
        """开始下载一个 variant。"""
        if state["running"]:
            return
        state["running"] = True
        state["cancel"] = False
        prog["value"] = 0
        _set_buttons(True)
        var_prog.set(f"正在连接 {variant.label} …")

        def work():
            item = {
                "id": variant.id,
                "source": variant.source,
                "repo": variant.repo,
                "file": variant.file,
                "size": variant.size,
                "label": variant.label,
            }
            try:
                path = model_manager.download_model(
                    item, dest_dir=dest_dir, progress=on_progress,
                    should_cancel=lambda: state["cancel"])
                state["path"] = str(path)
                on_finish(True, f"下载完成：{path.name}\n{path}")
            except model_manager.DownloadCancelledError:
                on_finish(False, "已取消（已下载部分保留，可继续续传）")
            except Exception as e:
                on_finish(False, str(e))

        def on_progress(done: int, total: int):
            def ui():
                if total > 0:
                    prog["value"] = 1000.0 * done / total
                    var_prog.set(
                        f"{_fmt_size(done)} / {_fmt_size(total)}"
                        f"（{100.0 * done / total:.1f}%）")
                else:
                    var_prog.set(f"已下载 {_fmt_size(done)}")
            with contextlib.suppress(tk.TclError):
                win.after(0, ui)

        def on_finish(ok: bool, msg: str):
            def ui():
                state["running"] = False
                _set_buttons(False)
                if ok:
                    var_prog.set(f"✓ 完成：{msg}")
                    messagebox.showinfo("下载完成", msg, parent=win)
                    if on_done is not None:
                        on_done(state["path"])
                else:
                    var_prog.set(f"✗ {msg}")
            with contextlib.suppress(tk.TclError):
                win.after(0, ui)

        threading.Thread(target=work, daemon=True).start()

    def cancel_download():
        if not state["running"]:
            return
        state["cancel"] = True
        var_prog.set("正在取消…（下载中止后可续传）")

    def refresh_list():
        """切换来源时刷新列表（自动触发一次搜索）。"""
        var_search.set("")
        state["families"] = []
        state["all_tags"] = []
        state["active_tags"] = set()
        refresh_tag_bar()
        for w in card_widgets:
            w.destroy()
        card_widgets.clear()
        lbl = tk.Label(list_frame,
                       text="点击「🔍 搜索」或「↺ 刷新」加载模型列表",
                       font=FONT, fg="#94a3b8")
        lbl.pack(anchor="w", padx=10, pady=30)
        card_widgets.append(lbl)
        src_name = "Ollama" if state["current_source"] == "ollama" else "HF"
        var_status.set(f"当前来源：{src_name} · 点击搜索按钮加载实时数据")

    # 初始渲染
    refresh_list()

    # 打开后自动加载一次（实时联网，不读缓存）
    var_status.set("⏳ 正在从 Ollama 加载最新模型列表…")
    win.after(400, lambda: do_search(refresh=True))


# 确保 re 模块在函数中可用
import re


# ------------------------------------------------------------ 选择器主窗
def open_model_picker(parent: tk.Misc, root_dir: Path,
                      on_saved=None) -> None:
    """读取本地模型文件：浏览 / 扫描 / 下载，确认后写 .env + profile。"""
    win = tk.Toplevel(parent)
    win.title("本地模型文件")
    win.geometry("720x480")
    win.minsize(640, 420)
    win.transient(parent.winfo_toplevel())

    cur_path, cur_engine = _current_selection(root_dir)

    # 当前状态
    top = ttk.LabelFrame(win, text=" 当前模型 ")
    top.pack(fill="x", padx=14, pady=(12, 6))
    var_cur = tk.StringVar(value=cur_path or "（尚未选择模型文件）")
    tk.Label(top, textvariable=var_cur, font=MONO, wraplength=660,
             justify="left").pack(anchor="w", padx=10, pady=8)

    # 选择区
    mid = ttk.LabelFrame(win, text=" 选择模型文件 ")
    mid.pack(fill="both", expand=True, padx=14, pady=6)

    row = tk.Frame(mid)
    row.pack(fill="x", padx=10, pady=(8, 4))
    var_path = tk.StringVar(value=cur_path)
    tk.Entry(row, textvariable=var_path, font=MONO).pack(
        side="left", fill="x", expand=True)
    tk.Button(row, text="浏览…", font=FONT, padx=10,
              command=lambda: browse()).pack(side="left", padx=(6, 0))
    tk.Button(row, text="扫描本机模型", font=FONT, padx=10,
              command=lambda: scan()).pack(side="left", padx=(6, 0))
    tk.Button(row, text="下载模型…", font=FONT, padx=10,
              command=lambda: open_download_dialog(
                  win, on_done=lambda p: var_path.set(str(p)))
              ).pack(side="left", padx=(6, 0))

    list_box = tk.Frame(mid)
    list_box.pack(fill="both", expand=True, padx=10, pady=(4, 8))
    lb = tk.Listbox(list_box, font=MONO, activestyle="dotbox")
    sb = tk.Scrollbar(list_box, command=lb.yview)
    lb.config(yscrollcommand=sb.set)
    lb.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")

    found: list[dict] = []

    def browse() -> None:
        p = filedialog.askopenfilename(
            parent=win, title="选择 GGUF 模型文件",
            filetypes=[("GGUF 模型文件", "*.gguf"), ("所有文件", "*.*")])
        if p:
            var_path.set(p)

    def scan() -> None:
        lb.delete(0, "end")
        lb.insert("end", "正在扫描本机模型（常见目录 + Ollama 模型库）…")
        var_scan_ev = threading.Event()

        def work() -> None:
            try:
                res = model_manager.discover_local_models()
            except Exception as e:
                res = []
                err = str(e)
            else:
                err = ""

            def apply() -> None:
                lb.delete(0, "end")
                found.clear()
                found.extend(res)
                if err:
                    lb.insert("end", f"扫描失败：{err}")
                    return
                if not res:
                    lb.insert("end", "未发现模型。可点「浏览…」手动选择，"
                                     "或点「下载模型…」获取内置模型。")
                    return
                for m in res:
                    lb.insert("end",
                              f"{m['name']} · {m['size_gb']} GB · "
                              f"{m['source']} — {m['path']}")
            with contextlib.suppress(tk.TclError):
                win.after(0, apply)
            var_scan_ev.set()

        threading.Thread(target=work, daemon=True).start()

    def on_pick(_event=None) -> None:
        sel = lb.curselection()
        if sel and sel[0] < len(found):
            var_path.set(found[sel[0]]["path"])

    lb.bind("<Double-Button-1>", on_pick)

    # 推理方式
    row2 = tk.Frame(mid)
    row2.pack(fill="x", padx=10, pady=(0, 8))
    tk.Label(row2, text="推理方式：", font=FONT).pack(side="left")
    var_engine = tk.StringVar(value=cur_engine)
    ttk.Combobox(row2, textvariable=var_engine, state="readonly",
                 values=[e[0] for e in _ENGINES], width=12).pack(side="left")
    tk.Label(row2, text="　".join(f"{k}＝{v}" for k, v in _ENGINES),
             font=("Microsoft YaHei UI", 8), fg="#7a8090").pack(side="left")

    # 确认区
    bot = tk.Frame(win)
    bot.pack(fill="x", padx=14, pady=(4, 12))
    var_status = tk.StringVar(value="选择模型文件后点「保存」；双击列表项可快速填入。")
    tk.Label(bot, textvariable=var_status, font=("Microsoft YaHei UI", 8),
             fg="#7a8090", anchor="w").pack(side="left", fill="x", expand=True)

    def save() -> None:
        p = var_path.get().strip()
        if not p:
            messagebox.showwarning("未选择模型",
                                   "请浏览、扫描或下载一个模型文件。", parent=win)
            return
        if not Path(p).is_file():
            messagebox.showwarning("文件不存在", f"模型文件不存在：\n{p}",
                                   parent=win)
            return
        try:
            save_local_model(root_dir, p, var_engine.get().strip())
        except OSError as e:
            messagebox.showerror("保存失败", str(e), parent=win)
            return
        var_cur.set(p)
        var_status.set(f"✓ 已保存：{Path(p).name}")
        if on_saved is not None:
            on_saved(f"本地模型已切换为 {Path(p).name}")
        win.destroy()

    tk.Button(bot, text="保存", font=FONT, width=10, bg="#1f7a3d",
              fg="white", command=save).pack(side="right")
    tk.Button(bot, text="取消", font=FONT, width=10,
              command=win.destroy).pack(side="right", padx=(0, 8))

    # 打开即自动扫一次，减少用户操作步数
    scan()
