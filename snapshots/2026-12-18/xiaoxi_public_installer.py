from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import zipfile
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from launcher.model_manager import (
    MODEL_CATALOG,
    DownloadCancelledError,
    default_models_dir,
    discover_local_models,
    download_model,
    format_size,
)

# 模型发现/下载：launcher.model_manager 是纯标准库模块（零 core 依赖），
# 安装器独立 EXE 也会随包收集（顶层 import，PyInstaller 静态可见）。
from xiaoxi_user_data_guard import (
    UserDataProtectionError,
    backup_user_data,
    ensure_safe_payload_members,
    external_project_roots,
    write_external_report,
)

APP_ID = "XiaoxiAI"
APP_NAME = "筱溪智能助手"
APP_VERSION = "1.0.0"
PUBLISHER = "Xiaoxi Project"
PAYLOAD_NAME = "xiaoxi_public_payload.zip"


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


def default_install_dir() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs"
    return root / "XiaoxiAI"


def powershell(script: str) -> None:
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        # V18-CFW: CREATE_NO_WINDOW 防止 CMD 窗口闪烁
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0,
    )


def create_shortcut(link_path: Path, target: Path, working_dir: Path, description: str = APP_NAME) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    ps = (
        "$WshShell = New-Object -ComObject WScript.Shell; "
        f"$Shortcut = $WshShell.CreateShortcut('{str(link_path)}'); "
        f"$Shortcut.TargetPath = '{str(target)}'; "
        f"$Shortcut.WorkingDirectory = '{str(working_dir)}'; "
        f"$Shortcut.Description = '{description}'; "
        f"$Shortcut.IconLocation = '{str(target)}'; "
        "$Shortcut.Save()"
    )
    powershell(ps)


def register_uninstall(install_dir: Path) -> None:
    app_exe = install_dir / "筱溪_启动程序.exe"
    uninstall_exe = install_dir / "卸载筱溪.exe"
    key = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\XiaoxiAI"
    install_date = datetime.now().strftime("%Y%m%d")
    commands = [
        f"New-Item -Path 'Registry::{key}' -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'DisplayName' -Value '{APP_NAME}' -PropertyType String -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'DisplayVersion' -Value '{APP_VERSION}' -PropertyType String -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'Publisher' -Value '{PUBLISHER}' -PropertyType String -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'InstallLocation' -Value '{install_dir}' -PropertyType String -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'DisplayIcon' -Value '{app_exe}' -PropertyType String -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'UninstallString' -Value '\"{uninstall_exe}\"' -PropertyType String -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'InstallDate' -Value '{install_date}' -PropertyType String -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'NoModify' -Value 1 -PropertyType DWord -Force | Out-Null",
        f"New-ItemProperty -Path 'Registry::{key}' -Name 'NoRepair' -Value 1 -PropertyType DWord -Force | Out-Null",
    ]
    powershell("; ".join(commands))


def _upsert_env_keys(env_path: Path, updates: dict[str, str | None]) -> None:
    """键级更新 .env：值为 None 则删除该键，其余行保持不动（与 launcher/store.upsert_env 同契约）。"""
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    seen: set[str] = set()
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line else ""
        if key in updates:
            seen.add(key)
            if updates[key] is not None:
                out.append(f"{key}={updates[key]}")
            continue
        out.append(line)
    for key, value in updates.items():
        if key not in seen and value is not None:
            out.append(f"{key}={value}")
    env_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def write_runtime_files(install_dir: Path, model_path: str = "") -> None:
    (install_dir / "data" / "config").mkdir(parents=True, exist_ok=True)
    (install_dir / "logs").mkdir(parents=True, exist_ok=True)
    env_path = install_dir / ".env"
    if model_path and Path(model_path).is_file():
        # 用户选了模型（下载或本地路径）→ 直接走 local_gguf，跳过 Ollama
        _upsert_env_keys(
            env_path,
            {
                "LLM_PROVIDER": "local_gguf",
                "LOCAL_GGUF_MODEL_PATH": model_path,
                "LOCAL_LLM_MODEL": None,
                "MODEL_NAME": None,
                "OPENAI_BASE_URL": None,
                "OPENAI_API_KEY": None,
                "OPENAI_COMPATIBLE_MODEL": None,
            },
        )
    elif not env_path.exists():
        env_path.write_text(
            "\n".join(
                [
                    "LLM_PROVIDER=offline",
                    "MODEL_NAME=qwen2.5:3b",
                    "QUALITY_PROFILE=balanced",
                    "PYTHONUTF8=1",
                    "PYTHONIOENCODING=utf-8",
                    "",
                ]
            ),
            encoding="utf-8",
        )
    # PYTHONUTF8 等基础键无论哪种来源都保证存在
    _upsert_env_keys(
        env_path,
        {
            "QUALITY_PROFILE": "balanced",
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
        },
    )
    (install_dir / "启动筱溪.bat").write_text(
        f'@echo off\r\ncd /d "{install_dir}"\r\nstart "" "{install_dir / "筱溪_启动程序.exe"}"\r\n',
        encoding="utf-8",
    )
    (install_dir / "安装信息.json").write_text(
        json.dumps(
            {
                "app": APP_NAME,
                "version": APP_VERSION,
                "installed_at": datetime.now().isoformat(timespec="seconds"),
                "install_dir": str(install_dir),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (install_dir / "使用说明.txt").write_text(
        f"""欢迎使用 {APP_NAME}

启动方式：
1. 双击桌面快捷方式“筱溪智能助手”
2. 或打开安装目录，运行“筱溪_启动程序.exe”

卸载方式：
1. Windows 设置 → 应用 → 已安装的应用 → {APP_NAME} → 卸载
2. 或打开安装目录，运行“卸载筱溪.exe”

说明：
本安装包为纯净分发版，不包含开发测试文件、临时日志、构建缓存和上传文件。
""",
        encoding="utf-8",
    )


class InstallerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_NAME} 安装程序")
        self.root.geometry("760x520")
        self.root.resizable(False, False)
        self.install_dir = tk.StringVar(value=str(default_install_dir()))
        self.create_desktop = tk.BooleanVar(value=True)
        self.create_start_menu = tk.BooleanVar(value=True)
        self.launch_after = tk.BooleanVar(value=True)
        # —— 模型来源页状态 ——
        self.model_mode = tk.StringVar(value="download")   # download / local / later
        self.model_download_target = tk.StringVar(value=str(default_models_dir()))
        self.model_local_path = tk.StringVar(value="")
        self.downloaded_model_path = ""                    # 下载完成后记录
        self._model_cancel = False                         # 下载取消标志
        self._model_downloading = False
        self._install_model_path = ""                      # 安装线程读取的快照（避免跨线程读 Tk 变量）
        self.step = 0
        self.pages: list[tk.Frame] = []
        self._build_shell()
        self._build_pages()
        self.show_page(0)

    def _build_shell(self) -> None:
        self.root.configure(bg="#f6f8fb")
        self.header = tk.Frame(self.root, bg="#1f6feb", height=86)
        self.header.pack(fill=tk.X)
        tk.Label(
            self.header,
            text=f"{APP_NAME} 安装向导",
            fg="white",
            bg="#1f6feb",
            font=("Microsoft YaHei", 20, "bold"),
        ).pack(anchor="w", padx=28, pady=(16, 2))
        tk.Label(
            self.header,
            text="纯净分发版 · 自动安装 · 支持卸载",
            fg="#dbeafe",
            bg="#1f6feb",
            font=("Microsoft YaHei", 10),
        ).pack(anchor="w", padx=30)
        self.body = tk.Frame(self.root, bg="#f6f8fb")
        self.body.pack(fill=tk.BOTH, expand=True)
        self.footer = tk.Frame(self.root, bg="#eef2f7", height=58)
        self.footer.pack(fill=tk.X)
        self.back_btn = ttk.Button(self.footer, text="上一步", command=self.back)
        self.next_btn = ttk.Button(self.footer, text="下一步", command=self.next)
        self.cancel_btn = ttk.Button(self.footer, text="取消", command=self.cancel)
        self.cancel_btn.pack(side=tk.RIGHT, padx=(6, 18), pady=14)
        self.next_btn.pack(side=tk.RIGHT, padx=6, pady=14)
        self.back_btn.pack(side=tk.RIGHT, padx=6, pady=14)

    def _page(self) -> tk.Frame:
        frame = tk.Frame(self.body, bg="#f6f8fb")
        self.pages.append(frame)
        return frame

    def _build_pages(self) -> None:
        welcome = self._page()
        tk.Label(welcome, text="欢迎安装筱溪智能助手", bg="#f6f8fb", font=("Microsoft YaHei", 18, "bold")).pack(anchor="w", padx=34, pady=(32, 12))
        tk.Label(
            welcome,
            text="安装程序将把纯净版筱溪安装到你的电脑，并创建启动入口和卸载程序。\n"
            "此安装包不会包含开发测试文件、临时构建缓存、调试日志、上传文件或历史报告。",
            bg="#f6f8fb",
            justify="left",
            font=("Microsoft YaHei", 11),
        ).pack(anchor="w", padx=36)

        location = self._page()
        tk.Label(location, text="选择安装位置", bg="#f6f8fb", font=("Microsoft YaHei", 16, "bold")).pack(anchor="w", padx=34, pady=(32, 12))
        row = tk.Frame(location, bg="#f6f8fb")
        row.pack(fill=tk.X, padx=36)
        ttk.Entry(row, textvariable=self.install_dir, width=72).pack(side=tk.LEFT, ipady=4)
        ttk.Button(row, text="浏览...", command=self.browse).pack(side=tk.LEFT, padx=8)
        tk.Label(location, text="建议使用默认目录；无需管理员权限。", bg="#f6f8fb", fg="#56606b").pack(anchor="w", padx=36, pady=10)

        options = self._page()
        tk.Label(options, text="安装选项", bg="#f6f8fb", font=("Microsoft YaHei", 16, "bold")).pack(anchor="w", padx=34, pady=(32, 12))
        ttk.Checkbutton(options, text="创建桌面快捷方式", variable=self.create_desktop).pack(anchor="w", padx=42, pady=8)
        ttk.Checkbutton(options, text="创建开始菜单快捷方式", variable=self.create_start_menu).pack(anchor="w", padx=42, pady=8)
        ttk.Checkbutton(options, text="安装完成后启动筱溪", variable=self.launch_after).pack(anchor="w", padx=42, pady=8)

        self._build_model_page(self._page())

        progress = self._page()
        tk.Label(progress, text="正在安装", bg="#f6f8fb", font=("Microsoft YaHei", 16, "bold")).pack(anchor="w", padx=34, pady=(32, 12))
        self.status = tk.StringVar(value="准备安装...")
        tk.Label(progress, textvariable=self.status, bg="#f6f8fb", font=("Microsoft YaHei", 10)).pack(anchor="w", padx=36, pady=8)
        self.progress = ttk.Progressbar(progress, length=660, mode="determinate", maximum=100)
        self.progress.pack(anchor="w", padx=36, pady=12)
        self.log = tk.Text(progress, height=10, width=84, relief=tk.FLAT, bg="#ffffff")
        self.log.pack(anchor="w", padx=36, pady=8)

        finish = self._page()
        tk.Label(finish, text="安装完成", bg="#f6f8fb", font=("Microsoft YaHei", 18, "bold")).pack(anchor="w", padx=34, pady=(32, 12))
        tk.Label(
            finish,
            text="筱溪智能助手已安装完成。你可以通过桌面、开始菜单或安装目录启动。\n卸载程序和 Windows 应用卸载项已写入。",
            bg="#f6f8fb",
            justify="left",
            font=("Microsoft YaHei", 11),
        ).pack(anchor="w", padx=36)

    # ========== 模型来源页 ==========
    def _build_model_page(self, page: tk.Frame) -> None:
        tk.Label(page, text="选择 AI 模型来源", bg="#f6f8fb", font=("Microsoft YaHei", 16, "bold")).pack(anchor="w", padx=34, pady=(20, 2))
        tk.Label(
            page,
            text="筱溪需要一个本地 AI 模型才能与你对话（纯本地运行，无需 Ollama、无需联网）。可现在下载，或使用本机已有模型文件。",
            bg="#f6f8fb", fg="#56606b", font=("Microsoft YaHei", 9),
        ).pack(anchor="w", padx=36)

        self._catalog_var = tk.StringVar(value=MODEL_CATALOG[0]["id"])
        modes = tk.Frame(page, bg="#f6f8fb")
        modes.pack(fill=tk.X, padx=36, pady=(8, 0))
        tk.Radiobutton(modes, text="安装时下载模型（推荐）", variable=self.model_mode, value="download",
                       bg="#f6f8fb", font=("Microsoft YaHei", 10), command=self._toggle_model_mode).pack(anchor="w")
        tk.Radiobutton(modes, text="使用本机已有的模型文件（.gguf / Ollama 模型）", variable=self.model_mode, value="local",
                       bg="#f6f8fb", font=("Microsoft YaHei", 10), command=self._toggle_model_mode).pack(anchor="w")
        tk.Radiobutton(modes, text="稍后再选（先完成安装，之后在启动器里选择）", variable=self.model_mode, value="later",
                       bg="#f6f8fb", font=("Microsoft YaHei", 10), command=self._toggle_model_mode).pack(anchor="w")

        # —— 下载面板 ——
        dl = tk.Frame(page, bg="#f6f8fb")
        self._model_download_frame = dl
        for item in MODEL_CATALOG:
            tk.Radiobutton(
                dl, text=f"{item['label']} —— {item['note']}", value=item["id"],
                variable=self._catalog_var, bg="#f6f8fb", font=("Microsoft YaHei", 8), anchor="w",
            ).pack(anchor="w", padx=56)
        row = tk.Frame(dl, bg="#f6f8fb")
        row.pack(fill=tk.X, padx=56, pady=(2, 2))
        tk.Label(row, text="下载到：", bg="#f6f8fb", font=("Microsoft YaHei", 9)).pack(side=tk.LEFT)
        ttk.Entry(row, textvariable=self.model_download_target).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=2)
        ttk.Button(row, text="浏览", width=6, command=self._browse_model_dir).pack(side=tk.LEFT, padx=6)
        row2 = tk.Frame(dl, bg="#f6f8fb")
        row2.pack(fill=tk.X, padx=56, pady=(2, 2))
        self._model_dl_btn = ttk.Button(row2, text="下载模型", width=10, command=self._toggle_model_download)
        self._model_dl_btn.pack(side=tk.LEFT)
        self._model_dl_bar = ttk.Progressbar(row2, length=360, mode="determinate", maximum=1000)
        self._model_dl_bar.pack(side=tk.LEFT, padx=10)
        self._model_dl_status = tk.StringVar(value="尚未下载（也可跳过，安装后在启动器里再下载）")
        tk.Label(row2, textvariable=self._model_dl_status, bg="#f6f8fb", fg="#56606b",
                 font=("Microsoft YaHei", 8)).pack(side=tk.LEFT)

        # —— 本地面板 ——
        lc = tk.Frame(page, bg="#f6f8fb")
        self._model_local_frame = lc
        row3 = tk.Frame(lc, bg="#f6f8fb")
        row3.pack(fill=tk.X, padx=56, pady=(2, 2))
        ttk.Entry(row3, textvariable=self.model_local_path).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=2)
        ttk.Button(row3, text="浏览文件...", command=self._browse_model_file).pack(side=tk.LEFT, padx=6)
        ttk.Button(row3, text="扫描本机", command=self._scan_models).pack(side=tk.LEFT)
        self._model_scan_list = tk.Listbox(lc, height=5, font=("Microsoft YaHei", 8))
        self._model_scan_list.pack(fill=tk.X, padx=56, pady=(2, 0))
        self._model_scan_list.bind("<Double-Button-1>", lambda _e: self._pick_scan_item())

        self._toggle_model_mode()

    def _toggle_model_mode(self) -> None:
        mode = self.model_mode.get()
        if mode == "download":
            self._model_download_frame.pack(fill=tk.X, pady=(2, 0))
        else:
            self._model_download_frame.pack_forget()
        if mode == "local":
            self._model_local_frame.pack(fill=tk.X, pady=(2, 0))
        else:
            self._model_local_frame.pack_forget()

    def _browse_model_dir(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.model_download_target.get())
        if chosen:
            self.model_download_target.set(chosen)

    def _browse_model_file(self) -> None:
        chosen = filedialog.askopenfilename(
            title="选择 GGUF 模型文件",
            filetypes=[("GGUF 模型", "*.gguf"), ("所有文件", "*.*")],
        )
        if chosen:
            self.model_local_path.set(chosen)

    def _scan_models(self) -> None:
        self._model_scan_list.delete(0, tk.END)
        try:
            found = discover_local_models()
        except Exception as exc:
            self._model_scan_list.insert(tk.END, f"扫描失败：{exc}")
            return
        if not found:
            self._model_scan_list.insert(tk.END, "未发现本机模型文件")
            return
        self._scan_results = found
        for m in found:
            self._model_scan_list.insert(tk.END, f"{m['name']} · {m['size_gb']} GB · {m['source']} — {m['path']}")

    def _pick_scan_item(self) -> None:
        sel = self._model_scan_list.curselection()
        if not sel or not getattr(self, "_scan_results", None):
            return
        self.model_local_path.set(self._scan_results[sel[0]]["path"])

    def _toggle_model_download(self) -> None:
        if self._model_downloading:
            self._model_cancel = True
            return
        item = next((it for it in MODEL_CATALOG if it["id"] == self._catalog_var.get()), None)
        if item is None:
            return
        dest_dir = Path(self.model_download_target.get()).expanduser()
        self._model_cancel = False
        self._model_downloading = True
        self._model_dl_btn.config(text="取消下载")
        self._model_dl_status.set("准备下载...")
        self._model_dl_bar["value"] = 0

        def progress(done: int, total: int) -> None:
            if total > 0:
                self._model_dl_bar["value"] = min(1000, int(done * 1000 / total))
            self._model_dl_status.set(f"已下载 {format_size(done)} / {format_size(total)}")

        def work() -> None:
            try:
                path = download_model(item, dest_dir, progress=progress,
                                      should_cancel=lambda: self._model_cancel)
                self.downloaded_model_path = str(path)
                self.model_download_target.set(str(path.parent))
                self._model_dl_status.set(f"下载完成：{path.name}")
                self._model_dl_bar["value"] = 1000
            except DownloadCancelledError:
                self._model_dl_status.set("已取消（已下载部分保留，可继续下载）")
            except Exception as exc:
                self._model_dl_status.set(f"下载失败：{exc}")
            finally:
                self._model_downloading = False
                self._model_dl_btn.config(text="下载模型")

        threading.Thread(target=work, daemon=True).start()

    def _final_model_path(self) -> str:
        """安装时写入 .env 的模型路径；空字符串表示稍后再选。"""
        mode = self.model_mode.get()
        if mode == "download":
            return self.downloaded_model_path
        if mode == "local":
            p = self.model_local_path.get().strip()
            return p if p and Path(p).is_file() else ""
        return ""

    def show_page(self, index: int) -> None:
        for page in self.pages:
            page.pack_forget()
        self.step = index
        self.pages[index].pack(fill=tk.BOTH, expand=True)
        self.back_btn.config(state=tk.NORMAL if 0 < index < 4 else tk.DISABLED)
        self.cancel_btn.config(state=tk.NORMAL if index < 4 else tk.DISABLED)
        self.next_btn.config(text="安装" if index == 3 else ("完成" if index == 5 else "下一步"))

    def browse(self) -> None:
        chosen = filedialog.askdirectory(initialdir=str(Path(self.install_dir.get()).parent))
        if chosen:
            self.install_dir.set(str(Path(chosen) / "XiaoxiAI"))

    def back(self) -> None:
        if self.step > 0:
            self.show_page(self.step - 1)

    def next(self) -> None:
        if self.step < 3:
            self.show_page(self.step + 1)
            return
        if self.step == 3:
            # 模型来源页 → 开始安装：先在主线程快照 Tk 变量，再进安装线程
            if self._model_downloading:
                if not messagebox.askyesno("模型仍在下载", "模型尚未下载完成，现在安装将稍后再选模型。\n可以等下载完成后再点「安装」。\n\n仍要现在安装吗？"):
                    return
                self._model_cancel = True
            self._install_model_path = self._final_model_path()
            if self.model_mode.get() == "local" and not self._install_model_path:
                messagebox.showwarning("模型路径无效", "未选择有效的模型文件，将按「稍后再选」处理。\n安装后可在启动器「📁 本地模型文件」里选择。")
            self.show_page(4)
            threading.Thread(target=self.install, daemon=True).start()
            return
        if self.step == 5:
            if self.launch_after.get():
                app = Path(self.install_dir.get()) / "筱溪_启动程序.exe"
                if app.exists():
                    subprocess.Popen([str(app)], cwd=str(app.parent),
                                    # V18-CFW: CREATE_NO_WINDOW 防止 CMD 窗口闪烁
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0)
            self.root.destroy()

    def cancel(self) -> None:
        if messagebox.askyesno("取消安装", "确定要取消安装吗？"):
            self.root.destroy()

    def add_log(self, message: str) -> None:
        self.log.insert(tk.END, message + "\n")
        self.log.see(tk.END)
        self.root.update_idletasks()

    def set_progress(self, value: int, message: str) -> None:
        self.progress["value"] = value
        self.status.set(message)
        self.add_log(message)

    def install(self) -> None:
        try:
            install_dir = Path(self.install_dir.get()).expanduser().resolve()
            payload = resource_path(PAYLOAD_NAME)
            if not payload.exists():
                raise FileNotFoundError(f"安装载荷缺失：{payload}")
            self.set_progress(8, "正在校验安装包与备份用户数据...")
            ensure_safe_payload_members(payload)
            install_dir.mkdir(parents=True, exist_ok=True)
            backup = backup_user_data(
                install_dir, reason="upgrade", extra_roots=external_project_roots(install_dir),
            )
            if backup.get("backup_dir"):
                report = install_dir.parent / f"XiaoxiAI_upgrade_backup_{datetime.now():%Y%m%d_%H%M%S}.json"
                write_external_report(backup, report)
                self.add_log(f"用户数据已备份：{backup['backup_dir']}")
            self.set_progress(22, "正在解压纯净应用文件...")
            with zipfile.ZipFile(payload, "r") as zf:
                zf.extractall(install_dir)
            self.set_progress(50, "正在写入运行配置和说明...")
            model_path = self._install_model_path
            write_runtime_files(install_dir, model_path)
            if model_path:
                self.set_progress(55, f"模型已配置：{Path(model_path).name}")
            else:
                self.set_progress(55, "未配置模型（可在启动器「📁 本地模型文件」中随时选择/下载）")
            app_exe = install_dir / "筱溪_智能助手.exe"
            launcher_exe = install_dir / "筱溪_启动程序.exe"
            if not app_exe.exists():
                raise FileNotFoundError("安装包缺少主程序：筱溪_智能助手.exe")
            if not launcher_exe.exists():
                raise FileNotFoundError("安装包缺少启动程序：筱溪_启动程序.exe")
            self.set_progress(65, "正在创建快捷方式...")
            if self.create_desktop.get():
                desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
                create_shortcut(desktop / "筱溪智能助手.lnk", launcher_exe, install_dir)
            if self.create_start_menu.get():
                menu = Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
                create_shortcut(menu / "筱溪智能助手.lnk", launcher_exe, install_dir)
                create_shortcut(menu / "卸载筱溪.lnk", install_dir / "卸载筱溪.exe", install_dir, "卸载筱溪智能助手")
            self.set_progress(82, "正在注册卸载信息...")
            register_uninstall(install_dir)
            self.set_progress(100, "安装完成。")
            self.show_page(5)
        except Exception as exc:
            messagebox.showerror("安装失败", str(exc))
            self.root.destroy()


def main() -> int:
    root = tk.Tk()
    InstallerApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
