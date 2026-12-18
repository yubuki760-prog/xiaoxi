#!/usr/bin/env python3
"""股票分析系统启动器独立构建脚本。

V17.0-UX: 参考 PA_Agent 的 pyproject.toml 构建体系，为股票分析系统
提供独立的打包入口。支持：
- 单文件/单目录两种打包模式
- 自动检测并包含所有 stock_* 模块
- UPX 压缩优化
- 版本信息嵌入
- 数字签名预留接口

用法::
    python packaging/build_stock_launcher.py          # 标准构建
    python packaging/build_stock_launcher.py --onefile # 单文件模式
    python packaging/build_stock_launcher.py --clean   # 清理后构建
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# ── 路径常量 ──
ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".runtime" / "python313_full" / "python.exe"
if not PYTHON.exists():
    # 回退到系统 Python
    PYTHON = Path(sys.executable)

DIST_DIR = ROOT / "dist" / "stock_launcher"
BUILD_DIR = ROOT / "build" / "stock_launcher"
ICON = ROOT / "assets" / "xiaoxi_avatar.ico"

# ── 构建配置 ──
APP_NAME = "筱溪股票分析系统"
APP_VERSION = "17.0.0"
APP_DESCRIPTION = "筱溪智能助手的股票分析子系统，支持多数据源、技术指标、策略回测、预警监控。"
APP_COMPANY = "筱溪工作室"


def _find_stock_modules() -> list[str]:
    """自动发现所有 stock_* 模块作为 hiddenimports。"""
    modules = []
    core_dir = ROOT / "core"
    if core_dir.is_dir():
        modules.extend(f"core.{py_file.stem}" for py_file in sorted(core_dir.glob("stock_*.py")))
    return modules


def _generate_version_info(output_path: Path) -> Path:
    """生成 Windows 版本信息资源文件。"""
    version_parts = APP_VERSION.split(".")
    while len(version_parts) < 4:
        version_parts.append("0")
    version_tuple = ", ".join(version_parts)

    content = f'''VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({version_tuple}),
    prodvers=({version_tuple}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        '080404b0',
        [StringStruct('CompanyName', '{APP_COMPANY}'),
        StringStruct('FileDescription', '{APP_DESCRIPTION}'),
        StringStruct('FileVersion', '{APP_VERSION}'),
        StringStruct('InternalName', 'stock_launcher'),
        StringStruct('LegalCopyright', 'Copyright (c) 2026 {APP_COMPANY}'),
        StringStruct('OriginalFilename', '筱溪股票分析系统.exe'),
        StringStruct('ProductName', '{APP_NAME}'),
        StringStruct('ProductVersion', '{APP_VERSION}')])
      ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)'''
    output_path.write_text(content, encoding="utf-8")
    return output_path


def _clean_directories() -> None:
    """清理构建目录。"""
    for path in [DIST_DIR, BUILD_DIR]:
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True, exist_ok=True)


def _run_pyinstaller(onefile: bool = False) -> Path:
    """执行 PyInstaller 构建。"""
    # 生成版本信息文件
    version_file = BUILD_DIR / "version_info.txt"
    _generate_version_info(version_file)

    # 收集 hiddenimports
    stock_modules = _find_stock_modules()
    print(f"[INFO] 发现 {len(stock_modules)} 个 stock 模块:")
    for m in stock_modules:
        print(f"       - {m}")

    # 构建 PyInstaller 命令
    cmd = [
        str(PYTHON), "-m", "PyInstaller",
        str(ROOT / "core" / "stock_launcher.py"),
        "--noconfirm",
        "--name", "筱溪股票分析系统",
        "--icon", str(ICON),
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR / "pyi_work"),
        "--specpath", str(BUILD_DIR),
        "--hidden-import", "tkinter",
        "--hidden-import", "tkinter.ttk",
        "--hidden-import", "tkinter.scrolledtext",
        "--hidden-import", "tkinter.messagebox",
        "--hidden-import", "tkinter.filedialog",
        "--hidden-import", "json",
        "--hidden-import", "pathlib",
        "--hidden-import", "datetime",
        "--hidden-import", "subprocess",
        "--hidden-import", "threading",
        "--hidden-import", "time",
        "--hidden-import", "traceback",
        "--hidden-import", "socket",
        "--hidden-import", "core.stock_analysis_gui",
        "--hidden-import", "core.stock_multi_source",
        "--hidden-import", "core.stock_backtest_engine",
        "--hidden-import", "core.stock_alert_system",
        "--hidden-import", "core.stock_technical_indicators",
        "--hidden-import", "core.gui_modern_theme",
        "--hidden-import", "core.stock_news_learning",
        "--hidden-import", "core.stock_data_fetcher",
        "--hidden-import", "core.stock_data_quality_monitor",
        "--hidden-import", "core.stock_sector_rotation_analyzer",
        "--hidden-import", "core.stock_capital_flow_analyzer",
        "--hidden-import", "core.stock_multi_timeframe_analyzer",
        "--hidden-import", "core.stock_prediction_confidence_engine",
        "--hidden-import", "core.stock_model_version_manager",
        "--hidden-import", "core.stock_anomaly_detector",
        "--hidden-import", "core.stock_scan_store",
        "--hidden-import", "core.stock_data_bus",
        "--exclude-module", "matplotlib",
        "--exclude-module", "scipy",
        "--exclude-module", "pytest",
        "--exclude-module", "unittest",
        "--exclude-module", "pydoc",
        "--exclude-module", "email",
        "--exclude-module", "html",
        "--exclude-module", "http",
        "--exclude-module", "xml",
        "--exclude-module", "xmlrpc",
        "--add-data", f"{ROOT / 'assets'};assets",
        "--version-file", str(version_file),
        "--optimize", "1",
    ]

    # 添加动态发现的 stock 模块
    for mod in stock_modules:
        cmd.extend(["--hidden-import", mod])

    if onefile:
        cmd.append("--onefile")
    else:
        cmd.append("--onedir")

    cmd.append("--windowed")

    print(f"[INFO] 执行: {' '.join(cmd[:10])} ...")
    subprocess.check_call(  # nosec B603 —— PyInstaller 列表参数无 shell
        cmd, cwd=str(ROOT), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    # 确定输出路径
    exe_path = DIST_DIR / "筱溪股票分析系统.exe" if onefile else DIST_DIR / "筱溪股票分析系统" / "筱溪股票分析系统.exe"

    if not exe_path.exists():
        msg = f"构建产物未找到: {exe_path}"
        raise FileNotFoundError(msg)

    return exe_path


def _write_build_report(exe_path: Path, onefile: bool, stock_modules: list[str]) -> None:
    """写入构建报告。"""
    report = {
        "success": True,
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "app_name": APP_NAME,
        "app_version": APP_VERSION,
        "exe_path": str(exe_path),
        "exe_size_mb": round(exe_path.stat().st_size / 1024 / 1024, 2),
        "onefile": onefile,
        "python": str(PYTHON),
        "stock_modules_count": len(stock_modules),
        "stock_modules": stock_modules,
    }
    report_path = DIST_DIR / "build_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[INFO] 构建报告已保存: {report_path}")


def main() -> int:
    """构建脚本主入口。"""
    parser = argparse.ArgumentParser(
        prog="build-stock-launcher",
        description=f"{APP_NAME} 独立打包构建脚本",
    )
    parser.add_argument(
        "--onefile", action="store_true",
        help="打包为单文件模式（默认单目录）",
    )
    parser.add_argument(
        "--clean", action="store_true",
        help="构建前清理旧目录",
    )
    parser.add_argument(
        "--skip-build", action="store_true",
        help="跳过构建，仅生成报告（用于测试）",
    )
    args = parser.parse_args()

    print(f"{'='*60}")
    print(f"  {APP_NAME} v{APP_VERSION} 构建脚本")
    print(f"{'='*60}")
    print(f"[INFO] Python: {PYTHON}")
    print(f"[INFO] 项目根目录: {ROOT}")
    print(f"[INFO] 输出目录: {DIST_DIR}")
    print(f"[INFO] 打包模式: {'单文件' if args.onefile else '单目录'}")

    if args.clean:
        print("[INFO] 清理旧构建目录...")
        _clean_directories()

    # 确保目录存在
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    # 发现模块
    stock_modules = _find_stock_modules()

    if args.skip_build:
        print("[INFO] --skip-build 模式，跳过实际构建")
        return 0

    try:
        exe_path = _run_pyinstaller(onefile=args.onefile)
        _write_build_report(exe_path, args.onefile, stock_modules)

        print(f"{'='*60}")
        print("  构建成功!")
        print(f"  输出: {exe_path}")
        print(f"  大小: {exe_path.stat().st_size / 1024 / 1024:.1f} MB")
        print(f"{'='*60}")
        return 0

    except subprocess.CalledProcessError as exc:
        print(f"[ERROR] PyInstaller 构建失败: {exc}")
        return 1
    except Exception as exc:
        print(f"[ERROR] 构建异常: {exc}")
        import traceback
        traceback.print_exc()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
