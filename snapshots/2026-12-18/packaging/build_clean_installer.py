from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 打包解释器优先级：python311_full（当前实装，含 llama-cpp-python/PyInstaller）
# → python313_full（历史布局）→ 调用方解释器。
PYTHON = next(
    (p for p in (ROOT / ".runtime" / "python311_full" / "python.exe",
                 ROOT / ".runtime" / "python313_full" / "python.exe")
     if p.exists()),
    Path(sys.executable),
)
if not (ROOT / ".runtime" / "python311_full" / "python.exe").exists() \
        and not (ROOT / ".runtime" / "python313_full" / "python.exe").exists():
    print(f"[WARN] 未找到 .runtime Python，回退到系统 Python: {PYTHON}")
RELEASE = ROOT / "release"
WORK = ROOT / "build_clean_installer"
PAYLOAD = WORK / "xiaoxi_public_payload.zip"
APP_DIST = WORK / "app_dist"
LAUNCHER_DIST = WORK / "launcher_dist"
UNINSTALL_DIST = WORK / "uninstall_dist"
STOCK_LAUNCHER_DIST = WORK / "stock_launcher_dist"
INSTALLER_DIST = WORK / "installer_dist"
FINAL_EXE = RELEASE / "筱溪智能助手_纯净安装包.exe"
FINAL_ZIP = RELEASE / "筱溪智能助手_纯净安装包_可发送.zip"

FORBIDDEN_MARKERS = [
    "tests/",
    "docs/superpowers/",
    "logs/",
    "build/",
    "build_full/",
    "build_clean_installer/",
    ".runtime/",
    ".venv/",
    ".pytest_cache/",
    ".uploads/",
    "__pycache__/",
    "reasoning_logs/",
    "code_fix_report/",
    "backups/",
]


def run(cmd: list[str | Path], cwd: Path = ROOT) -> None:
    print("执行：", " ".join(map(str, cmd)))
    subprocess.check_call(  # nosec B603 —— 打包命令列表参数无 shell
        [str(x) for x in cmd], cwd=str(cwd),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def reset_dirs() -> None:
    for path in [WORK, RELEASE]:
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True, exist_ok=True)


def build_main_exe() -> Path:
    spec_path = ROOT / "xiaoxi.spec"
    if spec_path.exists():
        run([
            PYTHON,
            "-m",
            "PyInstaller",
            str(spec_path),
            "--noconfirm",
            "--clean",
            "--distpath",
            APP_DIST,
            "--workpath",
            WORK / "pyinstaller_app",
        ])
    else:
        print(f"[WARN] 未找到 {spec_path}，回退使用 main.py 入口")
        run([
            PYTHON,
            "-m",
            "PyInstaller",
            "main.py",
            "--onefile",
            "--windowed",
            "--noconfirm",
            "--clean",
            "--name",
            "筱溪_智能助手",
            # 本地模型（local_gguf 引擎）在 core/xiaoxi_engine/providers/
            # local_gguf_provider.py 里函数内延迟 import llama_cpp，
            # PyInstaller 静态分析抓不到 → 必须显式收集（含 _lib DLL/.pyd），
            # 否则分发给别人的机器上「本地模型」引擎直接不可用。
            "--collect-all",
            "llama_cpp",
            "--distpath",
            APP_DIST,
            "--workpath",
            WORK / "pyinstaller_app",
        ])
    exe = APP_DIST / "筱溪_智能助手.exe"
    if not exe.exists():
        raise FileNotFoundError(exe)
    return exe


def build_launcher_exe() -> Path:
    run([
        PYTHON,
        "-m",
        "PyInstaller",
        "xiaoxi_launcher.spec",
        "--noconfirm",
        "--clean",
        "--distpath",
        LAUNCHER_DIST,
        "--workpath",
        WORK / "pyinstaller_launcher",
    ])
    exe = LAUNCHER_DIST / "筱溪_启动程序.exe"
    if not exe.exists():
        raise FileNotFoundError(exe)
    return exe


def build_stock_launcher_exe() -> Path:
    """V17.0-UX: 构建股票分析系统独立启动器。

    优先使用 stock_launcher.spec；spec 缺失时回退命令行参数构建，
    打包口径与 packaging/build_stock_launcher.py 保持一致
    （core/stock_*.py 动态发现为 hiddenimports，单文件窗口程序）。
    """
    spec_path = ROOT / "stock_launcher.spec"
    if spec_path.exists():
        run([
            PYTHON,
            "-m",
            "PyInstaller",
            "stock_launcher.spec",
            "--noconfirm",
            "--clean",
            "--distpath",
            STOCK_LAUNCHER_DIST,
            "--workpath",
            WORK / "pyinstaller_stock_launcher",
        ])
    else:
        print(f"[WARN] 未找到 {spec_path}，回退使用 core/stock_launcher.py 入口")
        cmd = [
            PYTHON,
            "-m",
            "PyInstaller",
            "core/stock_launcher.py",
            "--onefile",
            "--windowed",
            "--noconfirm",
            "--clean",
            "--name",
            "筱溪股票分析系统",
            "--icon",
            "assets/xiaoxi_avatar.ico",
            "--add-data",
            f"{ROOT / 'assets'};assets",
            "--exclude-module",
            "matplotlib",
            "--exclude-module",
            "scipy",
            "--distpath",
            STOCK_LAUNCHER_DIST,
            "--workpath",
            WORK / "pyinstaller_stock_launcher",
        ]
        for mod in (
            "tkinter",
            "tkinter.ttk",
            "tkinter.scrolledtext",
            "tkinter.messagebox",
            "tkinter.filedialog",
            "core.gui_modern_theme",
        ):
            cmd += ["--hidden-import", mod]
        # 股票子系统模块多为函数内动态 import，静态分析抓不到 → 全量显式收集
        for py_file in sorted((ROOT / "core").glob("stock_*.py")):
            cmd += ["--hidden-import", f"core.{py_file.stem}"]
        run(cmd)
    exe = STOCK_LAUNCHER_DIST / "筱溪股票分析系统.exe"
    if not exe.exists():
        raise FileNotFoundError(exe)
    return exe


def build_uninstaller() -> Path:
    run([
        PYTHON,
        "-m",
        "PyInstaller",
        "packaging/xiaoxi_uninstaller.py",
        "--onefile",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--name",
        "卸载筱溪",
        "--icon",
        "assets/xiaoxi_avatar.ico",
        "--distpath",
        UNINSTALL_DIST,
        "--workpath",
        WORK / "pyinstaller_uninstaller",
    ])
    exe = UNINSTALL_DIST / "卸载筱溪.exe"
    if not exe.exists():
        raise FileNotFoundError(exe)
    return exe


def make_payload(app_exe: Path, launcher_exe: Path, stock_launcher_exe: Path, uninstaller_exe: Path) -> None:
    with zipfile.ZipFile(PAYLOAD, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(app_exe, "筱溪_智能助手.exe")
        zf.write(launcher_exe, "筱溪_启动程序.exe")
        zf.write(stock_launcher_exe, "筱溪股票分析系统.exe")
        zf.write(uninstaller_exe, "卸载筱溪.exe")
        for asset in (ROOT / "assets").glob("*"):
            if asset.is_file():
                zf.write(asset, f"assets/{asset.name}")
        zf.writestr(
            "纯净版说明.txt",
            "这是筱溪智能助手纯净安装载荷，只包含运行所需启动程序、主程序、卸载程序和基础资源。\n"
            "不包含 tests、docs/superpowers、logs、build、.runtime、.venv、上传文件和开发报告。\n"
            "V17.0-UX 新增：筱溪股票分析系统.exe 为独立股票分析启动器。\n",
        )
    verify_payload()


def verify_payload() -> list[str]:
    with zipfile.ZipFile(PAYLOAD, "r") as zf:
        names = zf.namelist()
    offenders = [name for name in names if any(marker in name.replace("\\", "/") for marker in FORBIDDEN_MARKERS)]
    if offenders:
        raise RuntimeError("纯净载荷包含禁止项：" + json.dumps(offenders[:30], ensure_ascii=False))
    required = {"筱溪_智能助手.exe", "筱溪_启动程序.exe", "筱溪股票分析系统.exe", "卸载筱溪.exe", "纯净版说明.txt"}
    missing = required - set(names)
    if missing:
        raise RuntimeError("纯净载荷缺少：" + ", ".join(sorted(missing)))
    return names


def build_installer() -> Path | None:
    installer_src = ROOT / "xiaoxi_public_installer.py"
    if not installer_src.exists():
        print(f"[WARN] 安装器源文件不存在: {installer_src}，跳过安装器构建")
        return None
    run([
        PYTHON,
        "-m",
        "PyInstaller",
        str(installer_src),
        "--onefile",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--name",
        "筱溪智能助手_纯净安装包",
        "--icon",
        "assets/xiaoxi_avatar.ico",
        "--add-data",
        f"{PAYLOAD};.",
        "--distpath",
        INSTALLER_DIST,
        "--workpath",
        WORK / "pyinstaller_installer",
    ])
    exe = INSTALLER_DIST / "筱溪智能助手_纯净安装包.exe"
    if not exe.exists():
        raise FileNotFoundError(exe)
    shutil.copy2(exe, FINAL_EXE)
    return FINAL_EXE


def make_sendable_zip() -> None:
    with zipfile.ZipFile(FINAL_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(FINAL_EXE, FINAL_EXE.name)
        zf.writestr(
            "发送说明.txt",
            "将“筱溪智能助手_纯净安装包.exe”发送给对方即可。\n"
            "双击后按安装向导完成安装；可在 Windows 应用列表或安装目录运行卸载程序。\n",
        )


def write_report(names: list[str]) -> None:
    report = {
        "success": True,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "installer": str(FINAL_EXE),
        "sendable_zip": str(FINAL_ZIP),
        "payload_file_count": len(names),
        "payload_size_mb": round(PAYLOAD.stat().st_size / 1024 / 1024, 2),
        "installer_size_mb": round(FINAL_EXE.stat().st_size / 1024 / 1024, 2),
        "purity_exclusions": FORBIDDEN_MARKERS,
        "required_features": [
            "图形化安装向导",
            "自定义安装目录",
            "桌面快捷方式",
            "开始菜单快捷方式",
            "新版启动控制台",
            "本地模型文件管理",
            "股票分析系统独立启动器",
            "卸载程序",
            "Windows 应用和功能卸载注册项",
            "安装说明",
        ],
    }
    (RELEASE / "纯净安装包构建报告.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    reset_dirs()
    app_exe = build_main_exe()
    launcher_exe = build_launcher_exe()
    stock_launcher_exe = build_stock_launcher_exe()
    uninstaller = build_uninstaller()
    make_payload(app_exe, launcher_exe, stock_launcher_exe, uninstaller)
    names = verify_payload()
    installer = build_installer()
    if installer is not None:
        make_sendable_zip()
        write_report(names)
        print(json.dumps({"installer": str(FINAL_EXE), "zip": str(FINAL_ZIP), "payload_files": len(names)}, ensure_ascii=False, indent=2))
    else:
        print("[WARN] 安装器构建被跳过，未生成最终安装包和可发送 zip")
        print(json.dumps({"installer": None, "zip": None, "payload_files": len(names)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
