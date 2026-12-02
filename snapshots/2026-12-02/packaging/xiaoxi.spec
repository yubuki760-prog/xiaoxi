# -*- mode: python ; coding: utf-8 -*-
"""筱溪智能助手 PyInstaller spec —— 打包输入源 = build_release/（Cython 编译产物）。

⚠️ 经验教训（2009284）：pathex 必须指向 build_release/，绝不能指向源码目录，
   否则 PyInstaller 会从源码 core/ 打包，编译产物全部白做。

⚠️ 漏包根因（2026-10-14，No module named 'core.log_compat'）：
   hiddenimports 模块名推导 `rel.rsplit(".", 1)[0]` 对 `log_compat.cp311-win_amd64.pyd`
   这类多点文件名会残留 ABI 后缀，得到 `core.log_compat.cp311-win_amd64`，modulegraph
   找不到文件 → 该 .pyd 及其整棵被 .pyd 静默 import 的子树全部漏包（log_compat、
   xiaoxi_engine.pipeline/providers 皆因此丢失）。
   修法：mod_name() 剥离 `\.(cp|cpython|pypy)\d+[-\w]*$` ABI 后缀，得到干净 dotted 名；
   modulegraph 据干净名解析到 ABI-tagged .pyd（含 `__init__` 子包）已被 PKG-00.toc 证实。
   再加父包展开 + 第三方清单补 .pyd 内部隐式 import（PyInstaller 静态分析对 .pyd 不可见）。
"""
import re
from pathlib import Path

# SPECPATH 在 PyInstaller 中是 spec 所在目录；防御性兼容"传入 spec 文件路径"的情况
_spec = Path(SPECPATH)
SPEC_DIR = _spec if _spec.is_dir() else _spec.parent
PROJECT_DIR = SPEC_DIR.parent
BUILD_DIR = PROJECT_DIR / "build_release"
ENTRY = SPEC_DIR / "xiaoxi_entry.py"


def mod_name(rel: str) -> str:
    """把 build_release 内相对路径转成干净 dotted 模块名。

    core/log_compat.cp311-win_amd64.pyd -> core.log_compat
    core/xiaoxi_engine/__init__.cp311-win_amd64.pyd -> core.xiaoxi_engine
    core/config.py -> core.config
    """
    p = rel.replace("\\", "/")
    p = re.sub(r"\.(py|pyd)$", "", p)                  # 去扩展名
    p = re.sub(r"\.(cp|cpython|pypy)\d+[-\w]*$", "", p)  # 剥 ABI 后缀（关键修复）
    if p.endswith("/__init__"):
        p = p[: -len("/__init__")]
    elif p == "__init__":
        p = ""
    return p.replace("/", ".")


def expand_parents(names):
    """补全父包名：a.b.c -> a / a.b / a.b.c，确保子包 __init__ 也被 modulegraph 解析。"""
    out = set(names)
    for n in names:
        parts = [x for x in n.split(".") if x]
        for i in range(1, len(parts)):
            out.add(".".join(parts[:i]))
    return out


# ---- 1. 自动发现编译产物模块（.pyd）与保留的 .py（config/paths 等）----
hiddenimports = []
datas = []
for pkg in ("core", "shared", "plugins"):
    pkg_dir = BUILD_DIR / pkg
    if not pkg_dir.exists():
        continue
    for f in pkg_dir.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(BUILD_DIR).as_posix()
        if f.suffix in (".pyd", ".py"):
            name = mod_name(rel)
            if name:
                hiddenimports.append(name)
        elif f.suffix not in (".c", ".obj", ".exp", ".lib", ".pyc", ".log", ".txt"):
            datas.append((str(f), str(Path(pkg) / f.relative_to(pkg_dir).parent)))

# ---- 2. 第三方隐藏依赖（.pyd 内部隐式 import，PyInstaller 静态分析不可见）----
# 源码 AST 扫描实测第三方清单（.runtime\python311_full 已装者全收；akshare/baostock/
# tushare/playwright 为可选懒加载未装故不收；pytest 测试用故 excludes）。
hiddenimports += [
    # GUI / tk
    "tkinter", "tkinter.messagebox", "tkinter.ttk", "tkinter.filedialog",
    "tkinter.scrolledtext", "tkinter.font", "tkinter.simpledialog", "tkinter.constants",
    # 网络 / 解析
    "requests", "urllib3", "bs4", "chardet", "certifi", "idna",
    # 数据 / 科学
    "numpy", "openpyxl", "tomli", "yaml", "json_repair", "jsonschema", "psutil",
    # LLM
    "llama_cpp",
    # 图像
    "PIL", "PIL.Image", "PIL.ImageTk", "PIL.ImageOps", "PIL.ImageDraw",
    "PIL.ImageFilter", "PIL.ImageFont", "PIL.ImageEnhance", "PIL.ImageGrab",
    # 输入 / 自动化
    "keyboard", "pyautogui", "pynput", "pynput.keyboard", "pynput.mouse",
    # pywin32
    "win32com", "win32com.client", "win32com.client.gencache", "win32com.shell",
    "win32gui", "win32process", "win32api", "win32con", "win32clipboard",
    "pythoncom", "pywintypes",
]

# ---- 3. 父包展开 + 去重 ----
hiddenimports = sorted({n for n in expand_parents(hiddenimports) if n})

a = Analysis(
    [str(ENTRY)],
    pathex=[str(BUILD_DIR)],          # 打包输入源 = 编译产物目录（关键）
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter.test", "unittest", "pytest", "test", "tests", "mypy"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="筱溪智能助手",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # GUI 无控制台
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
