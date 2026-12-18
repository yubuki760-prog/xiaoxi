from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from xiaoxi_user_data_guard import backup_user_data, external_project_roots, write_external_report

APP_NAME = "筱溪智能助手"
APP_ID = "XiaoxiAI"


def install_dir() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()


def powershell(script: str) -> None:
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],  # nosec B603, B607 —— 固定 powershell 参数，script 为内部构造
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        check=False,
    )


def remove_shortcuts() -> None:
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / "筱溪智能助手.lnk"
    start_menu = Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
    for item in [desktop]:
        with contextlib.suppress(Exception):
            if item.exists():
                item.unlink()
    with contextlib.suppress(Exception):
        if start_menu.exists():
            shutil.rmtree(start_menu, ignore_errors=True)


def unregister() -> None:
    key = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\XiaoxiAI"
    powershell(f"Remove-Item -Path 'Registry::{key}' -Recurse -Force -ErrorAction SilentlyContinue")


def schedule_self_delete(target_dir: Path) -> None:
    script = Path(tempfile.gettempdir()) / "xiaoxi_uninstall_cleanup.bat"
    script.write_text(
        f"""@echo off
timeout /t 2 /nobreak >nul
rmdir /s /q "{target_dir}"
del "%~f0"
""",
        encoding="gbk",
    )
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # nosec B603, B607 —— cmd 执行自写清理脚本（路径 tempfile 内部生成）


class UninstallerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"卸载 {APP_NAME}")
        self.root.geometry("520x300")
        self.root.resizable(False, False)
        self.dir = install_dir()
        tk.Label(root, text=f"卸载 {APP_NAME}", font=("Microsoft YaHei", 17, "bold")).pack(anchor="w", padx=24, pady=(24, 8))
        tk.Label(
            root,
            text=f"将从此电脑移除筱溪程序文件、快捷方式和卸载注册项。\n安装目录：{self.dir}",
            justify="left",
            wraplength=460,
            font=("Microsoft YaHei", 10),
        ).pack(anchor="w", padx=26, pady=6)
        self.keep_data = tk.BooleanVar(value=True)
        ttk.Checkbutton(root, text="备份书稿、data、知识库、.env、导出和报告（推荐）", variable=self.keep_data).pack(anchor="w", padx=26, pady=12)
        self.progress = ttk.Progressbar(root, length=460, mode="determinate", maximum=100)
        self.progress.pack(anchor="w", padx=26, pady=10)
        row = tk.Frame(root)
        row.pack(side=tk.BOTTOM, fill=tk.X, pady=18)
        ttk.Button(row, text="取消", command=root.destroy).pack(side=tk.RIGHT, padx=10)
        ttk.Button(row, text="确认卸载", command=self.uninstall).pack(side=tk.RIGHT, padx=10)

    def uninstall(self) -> None:
        if not messagebox.askyesno("确认卸载", f"确定要卸载 {APP_NAME} 吗？"):
            return
        try:
            if self.keep_data.get():
                self.progress["value"] = 20
                manifest = backup_user_data(
                    self.dir, reason="uninstall", extra_roots=external_project_roots(self.dir),
                )
                if manifest.get("backup_dir"):
                    report = Path(manifest["backup_dir"]).parent / "last_uninstall_backup.json"
                    write_external_report(manifest, report)
                    messagebox.showinfo("用户数据已备份", f"备份位置：{manifest['backup_dir']}")
        except Exception as exc:
            messagebox.showerror("已取消卸载：用户数据备份失败", f"{exc}\n程序文件尚未删除，请检查磁盘空间和权限后重试。")
            return
        self.progress["value"] = 45
        remove_shortcuts()
        self.progress["value"] = 65
        unregister()
        self.progress["value"] = 90
        schedule_self_delete(self.dir)
        self.progress["value"] = 100
        messagebox.showinfo("卸载完成", "卸载已开始清理。若目录仍暂时存在，请稍等几秒后刷新。")
        self.root.destroy()


def main() -> int:
    root = tk.Tk()
    UninstallerApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
