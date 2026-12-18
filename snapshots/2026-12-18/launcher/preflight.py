"""预检 / 启动 / 停止 / 运行检测 —— 筱溪启动器 v2（零 core 依赖）。

只做四件事：
  1. 发现可用 Python 与依赖（requests / tkinter）
  2. 预检 Ollama / API 服务可达性
  3. 以干净环境拉起 main.py（detached + stdin=DEVNULL + 日志落盘）
  4. 三层检测运行状态（窗口标题 / 健康标记 / 进程）

设计依据：《筱溪「API 模型接入 + 二级设置界面 + 全新轻量启动器」设计方案》§4/§6。
本模块严禁 import core.*（PyInstaller 体积红线）。
"""
from __future__ import annotations

import contextlib
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import subprocess
import time
import urllib.request
from pathlib import Path

__all__ = [
    "GUI_OK_MARK",
    "WINDOW_MARK",
    "PIDLock",
    "discover_python",
    "find_project_root",
    "health_rows",
    "probe_python",
    "start_gui",
    "status",
    "stop_gui",
    "tail_log",
]

# ---------------------------------------------------------------- 常量
WINDOW_MARK = "筱溪 - 智能助手"          # core/gui.py L76 窗口标题子串
GUI_OK_MARK = "GUI 已启动"                # main.py L519/L537 成功标记
GUI_FAIL_MARKS = ("启动失败", "错误:", "Traceback")
GUI_WAIT_SECONDS = 45                    # 等待 GUI 就绪上限
HEALTH_FRESH_SEC = 60                    # gui_health.json 新鲜窗口

# PyInstaller 在自身环境注入、必须剥离的变量（老启动器同款修复）
_MEIPASS_KEYS = ("_MEIPASS2", "_PYI_APPLICATION_DIR", "_PYI_SPEC_DIR",
                 "_PYISplashWindowRemoved", "PYINSTALLER_RESET_ENVIRONMENT")
_CONSOLE_KEYS = ("TCL_LIBRARY", "TK_LIBRARY")   # 指向 _internal 的破损 Tcl 路径

_lock = None  # 全局单实例锁（PIDLock）


# ---------------------------------------------------------------- 工具
def find_project_root(start: Path | None = None) -> Path:
    """向上找 main.py，最多 4 级。找不到返回 start 附近（后续预检会报错）。

    start 可以是目录或文件（文件取其所在目录）。
    """
    p = Path(start or Path(__file__)).resolve()
    if p.is_file():
        p = p.parent
    for _ in range(5):
        if (p / "main.py").is_file():
            return p
        if p.parent == p:
            break
        p = p.parent
    return p


def pid_alive(pid: int) -> bool:
    """进程是否真正存活。

    仅凭 OpenProcess 成功会误判：进程终止后，只要还有句柄未关闭
    （如 subprocess.Popen 持有的 hProcess），进程对象就保留，
    OpenProcess 依旧成功。故叠加 GetExitCodeProcess——退出码等于
    STILL_ACTIVE(259) 才算活；已终止的进程会返回真实退出码。
    """
    if not pid or pid <= 0:
        return False
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, int(pid))   # QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = ctypes.c_ulong(0)
        if not k32.GetExitCodeProcess(h, ctypes.byref(code)):
            return False
        return code.value == 259                    # STILL_ACTIVE
    finally:
        k32.CloseHandle(h)


def _process_create_ts(pid: int) -> float:
    """进程创建时间（unix 秒）；查不到返回 0。

    用于锁的「验明正身」：Windows 会复用 pid，杀掉 GUI 后同名 pid 可能
    被无关进程顶替，单凭 pid_alive 会误判运行中。创建时间与锁写入时
    记录一致才认定还是当初那个 GUI 进程。
    """
    if not pid or pid <= 0:
        return 0.0
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, int(pid))
    if not h:
        return 0.0
    try:
        creation, exiting, kernel, user = (wt.FILETIME(), wt.FILETIME(),
                                           wt.FILETIME(), wt.FILETIME())
        ok = k32.GetProcessTimes(h, ctypes.byref(creation), ctypes.byref(exiting),
                                 ctypes.byref(kernel), ctypes.byref(user))
        if not ok:
            return 0.0
        ft = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
        if ft <= 0:
            return 0.0
        return ft / 10_000_000 - 11_644_473_600   # FILETIME → unix 秒
    finally:
        k32.CloseHandle(h)


def _lock_pid(data) -> int:
    """兼容锁的两种历史格式：裸 int（老启动器遗留）与 {"pid": ...} dict。"""
    try:
        if isinstance(data, bool):
            return 0
        if isinstance(data, int):
            return int(data)
        if isinstance(data, dict):
            return int(data.get("pid") or 0)
    except Exception:  # noqa: BLE001
        return 0
    return 0


def _read_text(path: Path, limit: int = 1_500_000) -> str:
    try:
        data = path.read_bytes()
        if len(data) > limit:
            data = data[-limit:]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


# ---------------------------------------------------------------- Python 发现
_PROBE_CACHE: dict[str, dict] = {}


def probe_python(exe: Path, timeout: float = 25.0) -> dict:
    """探测解释器：版本、tkinter、requests。结果进程内缓存。"""
    key = str(exe)
    if key in _PROBE_CACHE:
        return _PROBE_CACHE[key]
    info = {"exe": str(exe), "ok": False, "version": "", "tk": False,
            "requests": False, "error": ""}
    if not exe.is_file():
        info["error"] = "解释器不存在"
        _PROBE_CACHE[key] = info
        return info
    try:
        r = subprocess.run(  # nosec B603 —— 列表参数无 shell，解释器为绝对路径探测
            [str(exe), "-c",
             "import sys,importlib.util as u;"
             "print('%d.%d.%d' % sys.version_info[:3]);"
             "print('tk=1' if u.find_spec('tkinter') else 'tk=0');"
             "print('rq=1' if u.find_spec('requests') else 'rq=0')"],
            capture_output=True, timeout=timeout, creationflags=0x08000000)
        out = (r.stdout or b"").decode("utf-8", "replace").strip().splitlines()
        info["version"] = out[0] if out else ""
        info["tk"] = any(line.startswith("tk=1") for line in out)
        info["requests"] = any(line.startswith("rq=1") for line in out)
        info["ok"] = bool(info["version"])
        if not info["tk"]:
            info["error"] = "缺少 tkinter"
        elif not info["requests"]:
            info["error"] = "缺少 requests"
    except subprocess.TimeoutExpired:
        info["error"] = "探测超时"
    except OSError as e:
        info["error"] = f"无法执行：{e}"
    _PROBE_CACHE[key] = info
    return info


def discover_python(root: Path) -> dict | None:
    """按方案 §4 顺序发现：XIAOXI_PYTHON_EXE → .runtime → PATH。"""
    cand: list[Path] = []
    env_exe = os.environ.get("XIAOXI_PYTHON_EXE", "").strip()
    if env_exe:
        cand.append(Path(env_exe))

    runtime = root / ".runtime"
    if runtime.is_dir():
        dirs = [d for d in runtime.iterdir()
                if d.is_dir() and d.name.lower().startswith("python")]
        # 版本降序（python313 > python312 > python311 …），_full 同版本优先
        def _key(d: Path):
            m = re.search(r"(\d)(\d\d)", d.name)
            ver = int(m.group(1) + m.group(2)) if m else 0
            return (ver, 1 if "full" in d.name.lower() else 0)
        for d in sorted(dirs, key=_key, reverse=True):
            for exe_name in ("pythonw.exe", "python.exe"):
                exe = d / exe_name
                if exe.is_file():
                    cand.append(exe)
                    break

    for name in ("pythonw.exe", "python.exe"):
        p = shutil_which(name)
        if p:
            cand.append(Path(p))

    seen: set[str] = set()
    for exe in cand:
        k = str(exe).lower()
        if k in seen:
            continue
        seen.add(k)
        info = probe_python(exe)
        if info["ok"] and info["tk"] and info["requests"]:
            return info
    return None


def shutil_which(cmd: str) -> str | None:
    exts = os.environ.get("PATHEXT", ".EXE;.BAT;.CMD").split(";")
    paths = os.environ.get("PATH", "").split(os.pathsep)
    for d in paths:
        base = Path(d)
        if not d:
            continue
        if base.suffix.lower() == Path(cmd).suffix.lower() and (base / cmd).is_file():
            return str(base / cmd)
        for e in exts:
            p = base / (cmd + e.lower())
            if p.is_file():
                return str(p)
    return None


# ---------------------------------------------------------------- 服务预检
def probe_openai_base(base: str, api_key: str, timeout: float = 5.0) -> dict:
    """OpenAI 兼容 Base URL 探测：GET {base}/models。"""
    base = (base or "").rstrip("/")
    if not base:
        return {"ok": False, "detail": "未填写 Base URL"}
    url = base + ("/models" if not base.endswith("/models") else "")
    req = urllib.request.Request(url, headers={"User-Agent": "xiaoxi-launcher/2.0"})
    if api_key:
        req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # nosec B310 —— URL 由上方 base 参数内部构造
            payload = r.read(65536).decode("utf-8", "replace")
        try:
            n = len(json.loads(payload).get("data", []))
            return {"ok": True, "detail": f"在线，{n} 个模型"}
        except Exception:  # noqa: BLE001
            return {"ok": True, "detail": "在线"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "detail": f"不可达（{getattr(e, 'reason', e)}）"}


# ---------------------------------------------------------------- 运行检测
def _window_pid_and_titles() -> tuple[int | None, list[str]]:
    """EnumWindows 找标题含 WINDOW_MARK 的窗口，返回 (pid, titles)。"""
    user32 = ctypes.windll.user32
    found_pid: list[int] = []
    titles: list[str] = []
    wnd_enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def cb(hwnd, _lparam):
        try:
            n = user32.GetWindowTextLengthW(hwnd)
            if n <= 0:
                return True
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            t = buf.value
        except Exception:  # noqa: BLE001
            return True
        if WINDOW_MARK in t:
            titles.append(t)
            pid = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value:
                found_pid.append(int(pid.value))
        return True

    with contextlib.suppress(Exception):
        user32.EnumWindows(wnd_enum_proc(cb), 0)
    return (found_pid[0] if found_pid else None), titles


def _health_record(root: Path) -> dict:
    """读 data/runtime/gui_health.json；不新鲜或进程已死视为空。"""
    path = root / "data" / "runtime" / "gui_health.json"
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    ts = rec.get("timestamp_unix") or rec.get("timestamp") or 0
    try:
        ts = float(ts)
    except (TypeError, ValueError):
        ts = 0.0
    if time.time() - ts > HEALTH_FRESH_SEC:
        return {}          # 过期（陈旧 pid 不作数）
    if not pid_alive(int(rec.get("pid") or 0)):
        return {}
    return rec


def status(root: Path) -> dict:
    """三层判定：窗口标题 → 健康标记 → app.lock pid。

    只看 GUI 进程（app.lock），不看 launcher.lock —— 后者是启动器自身的
    单实例锁，若计入会造成「启动器一开就显示运行中」的误判。
    """
    win_pid, titles = _window_pid_and_titles()
    if win_pid and pid_alive(win_pid):
        return {"running": True, "pid": win_pid, "source": "window",
                "label": "运行中（窗口）", "title": titles[0] if titles else ""}
    rec = _health_record(root)
    if rec:
        return {"running": True, "pid": int(rec.get("pid") or 0),
                "source": "health", "label": "运行中（已标记）", "title": ""}
    with contextlib.suppress(Exception):
        data = json.loads((root / "data" / "config" / "xiaoxi_app.lock")
                          .read_text(encoding="utf-8"))
        pid = _lock_pid(data)
        created = float(data.get("created") or 0) if isinstance(data, dict) else 0.0
        # 验明正身：pid 存活且进程创建时间与锁记录一致（防 pid 复用误判）
        if pid and pid_alive(pid) and created > 0:
            cur = _process_create_ts(pid)
            if cur > 0 and abs(cur - created) <= 3.0:
                return {"running": True, "pid": pid,
                        "source": "lock", "label": "运行中（进程）", "title": ""}
    return {"running": False, "pid": 0, "source": "", "label": "未运行", "title": ""}


# ---------------------------------------------------------------- 单实例锁
class PIDLock:
    """单 PID 文件锁：写入者 pid + 启动时间；检测到陈旧（pid 死）自动清除。"""

    def __init__(self, path: Path, tag: str = "launcher"):
        self.path = Path(path)
        self.tag = tag
        self.held = False

    def _payload(self) -> dict:
        return {"pid": os.getpid(), "tag": self.tag,
                "time": time.strftime("%Y-%m-%d %H:%M:%S")}

    def acquire(self) -> tuple[bool, str]:
        """返回 (是否获得锁, 提示)。他人存活 → False；陈旧 → 自清后重试。"""
        for attempt in (1, 2):
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                data = {}
            pid = _lock_pid(data)
            if pid == os.getpid():
                self.held = True
                return True, ""
            if pid and pid_alive(pid) and pid != os.getpid():
                if attempt == 1:
                    time.sleep(0.4)
                    continue
                return False, f"启动器已在运行（PID {pid}）"
            # 陈旧锁：pid 已死
            with contextlib.suppress(OSError):
                self.path.unlink()
            break
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self._payload(), ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            self.held = True
            return True, ""
        except OSError as e:
            return False, f"锁写入失败：{e}"

    def release(self) -> None:
        if not self.held:
            return
        with contextlib.suppress(Exception):
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if _lock_pid(data) == os.getpid():
                self.path.unlink()
        self.held = False

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()


# ---------------------------------------------------------------- 启动
def _clean_env(root: Path) -> dict:
    """构建子进程环境：剥 PyInstaller 注入、PYTHONPATH 前插项目根。"""
    env = dict(os.environ)
    for k in list(env):
        if k.startswith("_PYI") or k in _MEIPASS_KEYS or k in _CONSOLE_KEYS:
            env.pop(k, None)
    pp = env.get("PYTHONPATH", "")
    parts = [p for p in pp.split(os.pathsep) if p.strip()]
    root_s = str(root)
    if root_s not in parts:
        env["PYTHONPATH"] = os.pathsep.join([root_s, *parts])
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _append_log(path: Path, text: str) -> None:
    with contextlib.suppress(OSError):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", errors="replace") as f:
            f.write(text.rstrip("\n") + "\n")


def _tail_new(log_path: Path, offset: int) -> str:
    try:
        with log_path.open("rb") as f:
            f.seek(offset)
            return f.read(400_000).decode("utf-8", "replace")
    except OSError:
        return ""


def startup_cli_args(profile: dict | None) -> list[str]:
    """按当前 GUI 可见菜单兑现启动选择；未知值安全跳过自动学习。"""
    choice = str((profile or {}).get("startup_choice", "5") or "5").strip()
    if choice == "1":
        return ["--learning-minutes", "3"]
    if choice == "3":
        return ["--learning-minutes", "15"]
    if choice == "6":
        return ["--manual-learning"]
    return ["--no-learning"]


def _exit_log_tail(boot_log: Path, offset: int, limit: int = 12_000) -> str:
    """只读本次尝试日志的末尾；长 traceback 不被 400KB 读取上限挤掉。"""
    try:
        end = boot_log.stat().st_size
        start = max(offset, end - limit)
        with boot_log.open("rb") as f:
            f.seek(start)
            return f.read(max(0, end - start)).decode("utf-8", "replace")
    except OSError:
        return ""


def _exit_diagnostic(boot_log: Path, offset: int, returncode: int | None) -> str:
    """保留本次尝试的真实退出码与日志尾部，避免只报“提前退出”。"""
    tail = _exit_log_tail(boot_log, offset).strip()
    if len(tail) > 1600:
        tail = "…（仅显示末尾 1600 字符）\n" + tail[-1600:]
    message = f"子进程提前退出（退出码 {returncode}）"
    if tail:
        return f"{message}\n启动日志尾部：\n{tail}"
    return f"{message}；日志无输出：{boot_log}"


def _launched_here(st2: dict, pid: int) -> bool:
    """本次拉起的进程是否真的在运行：窗口层只认同一 pid，防他人窗口冒充。"""
    if not st2["running"]:
        return False
    return st2["pid"] == pid or st2["source"] in {"health", "lock"}


def start_gui(root: Path, pyinfo: dict, on_step=None,
              extra_args: list[str] | None = None) -> dict:
    """启动 GUI 本体。返回 {ok, message, pid, retries}。

    步骤回调 on_step(str) 用于主窗口状态栏。
    extra_args 原样追加到 main.py 后，不修改调用方列表。
    失败自动重试 1 次（方案 §13 F3）。
    """
    def step(msg):
        if on_step:
            with contextlib.suppress(Exception):
                on_step(msg)

    exe = pyinfo.get("exe")
    if not exe:
        return {"ok": False, "message": "未找到可用 Python", "pid": 0, "retries": 0}

    st = status(root)
    if st["running"]:
        return {"ok": False, "message": f"筱溪已在运行（{st['label']}，PID {st['pid']}）",
                "pid": st["pid"], "retries": 0}

    boot_log = root / "logs" / "pythonw_startup.log"
    boot_log.parent.mkdir(parents=True, exist_ok=True)

    # pythonw 无 stderr → 句柄必须接日志；python.exe 同样统一接日志
    attempts = 0
    last_msg = ""
    launch_args = [str(arg) for arg in (extra_args or [])]
    for attempt in (1, 2):
        attempts = attempt
        last_msg = ""
        step(f"正在启动（第 {attempt} 次尝试）…")
        try:
            offset = boot_log.stat().st_size if boot_log.exists() else 0
        except OSError:
            offset = 0
        _append_log(boot_log, f"\n===== launcher 启动 {time.strftime('%Y-%m-%d %H:%M:%S')} "
                              f"attempt={attempt} python={exe} =====")

        try:
            log_f = boot_log.open("ab", buffering=0)
        except OSError as e:
            return {"ok": False, "message": f"无法打开启动日志：{e}", "pid": 0, "retries": attempt}

        try:
            proc = subprocess.Popen(  # nosec B603 —— 列表参数无 shell，解释器绝对路径
                [str(exe), "main.py", *launch_args],
                cwd=str(root),
                env=_clean_env(root),
                stdin=subprocess.DEVNULL,       # 关键：main.py 的 input() 全部走 EOF 降级
                stdout=log_f,
                stderr=subprocess.STDOUT,
                creationflags=0x00000008 | 0x00000200,   # DETACHED | NEW_PROCESS_GROUP
                close_fds=True,
            )
        except OSError as e:
            log_f.close()
            last_msg = f"拉起进程失败：{e}"
            continue
        finally:
            with contextlib.suppress(OSError):
                log_f.close()

        pid = proc.pid
        # 写 app.lock 供其他入口识别 GUI 进程（覆盖写，不累积）
        # created = GUI 进程创建时间，供 status 验明正身（防 pid 复用）
        with contextlib.suppress(OSError):
            lock_path = root / "data" / "config" / "xiaoxi_app.lock"
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            lock_path.write_text(
                json.dumps({"pid": pid, "tag": "gui",
                            "created": _process_create_ts(pid),
                            "time": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False),
                encoding="utf-8")

        # 等待就绪：窗口出现 / 成功标记 / 进程退出
        step("等待 GUI 就绪…")
        deadline = time.time() + GUI_WAIT_SECONDS
        ok = False
        while time.time() < deadline:
            returncode = proc.poll()
            if returncode is not None:
                last_msg = _exit_diagnostic(boot_log, offset, returncode)
                break
            win_pid, _titles = _window_pid_and_titles()
            if win_pid == pid:
                # 只认本次拉起的进程窗口：机器上其它筱溪窗口/并行测试残留窗口
                # 不能把已崩溃的子进程伪装成“已启动”（GI-20261217-202606-568b1e）。
                ok = True
                break
            chunk = _tail_new(boot_log, offset)
            if GUI_OK_MARK in chunk:
                # 标记已打 → 窗口 1 秒内应出现，再等一下窗口
                t2 = time.time() + 8
                while time.time() < t2:
                    win_pid, _ = _window_pid_and_titles()
                    if win_pid == pid:
                        ok = True
                        break
                    returncode = proc.poll()
                    if returncode is not None:
                        last_msg = _exit_diagnostic(boot_log, offset, returncode)
                        break
                    time.sleep(0.3)
                if ok or last_msg:
                    break
            returncode = proc.poll()
            if any(m in chunk for m in GUI_FAIL_MARKS) and returncode is not None:
                last_msg = _exit_diagnostic(boot_log, offset, returncode)
                break
            time.sleep(0.4)

        st2 = status(root)
        if ok or _launched_here(st2, pid):
            return {"ok": True,
                    "message": f"已启动（PID {st2['pid'] or pid}）",
                    "pid": st2["pid"] or pid, "retries": attempt}
        if not last_msg:
            last_msg = f"等待就绪超时（{GUI_WAIT_SECONDS}s）"
        if attempt == 1:
            step("首次尝试未就绪，自动重试…")
            _stop_pids(root, [pid])
            time.sleep(1.0)
            continue
        break

    return {"ok": False, "message": last_msg or "启动失败", "pid": 0, "retries": attempts}


# ---------------------------------------------------------------- 停止
def _stop_pids(root: Path, pids: list[int]) -> int:
    """taskkill /T /F 结束进程树，返回成功数。"""
    killed = 0
    for pid in {p for p in pids if p and p > 0}:
        if not pid_alive(pid):
            continue
        try:
            t0 = time.time()
            r = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],  # nosec B603, B607 —— 固定系统命令列表参数，PID 为 int
                               capture_output=True, timeout=12,
                               creationflags=0x08000000)
            cost = "%.2fs" % (time.time() - t0)
            out = (r.stdout or b"").decode("gbk", errors="replace").strip()
            _append_log(root / "logs" / "launcher.log",
                        f"stop: taskkill {pid} rc={r.returncode} "
                        f"({cost}) alive={pid_alive(pid)}: {out}")
            if r.returncode == 0 or not pid_alive(pid):
                killed += 1
        except Exception as e:  # noqa: BLE001
            _append_log(root / "logs" / "launcher.log",
                        f"stop: taskkill {pid} 异常({type(e).__name__}): {e} "
                        f"alive={pid_alive(pid)}")
            if not pid_alive(pid):
                killed += 1
    # 清陈旧锁（只删「可读且 pid 已死」的；解析失败保守不删）
    for name in ("xiaoxi_app.lock", "xiaoxi_launcher.lock"):
        p = root / "data" / "config" / name
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not pid_alive(_lock_pid(data)):
            with contextlib.suppress(OSError):
                p.unlink()
    return killed


def stop_gui(root: Path) -> dict:
    """停止 GUI：窗口 pid + app.lock pid → 杀进程树。

    刻意不读 launcher.lock —— 那是启动器自身的锁，读它会把启动器杀掉。
    """
    pids: list[int] = []
    win_pid, _ = _window_pid_and_titles()
    if win_pid:
        pids.append(win_pid)
    with contextlib.suppress(Exception):
        data = json.loads((root / "data" / "config" / "xiaoxi_app.lock")
                          .read_text(encoding="utf-8"))
        if _lock_pid(data):
            pids.append(_lock_pid(data))
    if not pids:
        return {"ok": False, "message": "未检测到运行中的筱溪"}
    n = _stop_pids(root, pids)
    # 进程死后窗口/健康记录可能短暂残留 → 轮询复查（至多 5s）
    still = {"running": True, "pid": 0}
    for _ in range(10):
        time.sleep(0.5)
        still = status(root)
        if not still["running"]:
            break
    if still["running"]:
        diag = f"，来源 {still.get('source')} 标题={still.get('title')!r}" \
            if still.get("source") else ""
        return {"ok": False, "message": f"仍有残留（PID {still['pid']}{diag}），请重试"}
    # GUI 已确认停止 → 无条件清 app.lock，杜绝陈旧锁残留误判
    with contextlib.suppress(OSError):
        (root / "data" / "config" / "xiaoxi_app.lock").unlink()
    return {"ok": True, "message": f"已停止 {n} 个进程" if n else "已停止"}


# ---------------------------------------------------------------- 展示辅助
def health_rows(root: Path, provider: str = "ollama") -> list[tuple[str, str, bool]]:
    """状态区三行：Python / 依赖 / 服务。返回 [(标签, 值, 是否正常)]。"""
    py = discover_python(root)
    if py:
        py_txt = f"✓ {py['version']}（{'pythonw' if py['exe'].lower().endswith('pythonw.exe') else 'python'}）"
        py_ok = True
    else:
        py_txt, py_ok = "✗ 未找到可用解释器", False

    if py and py["tk"] and py["requests"]:
        dep_txt, dep_ok = "✓ tkinter + requests", True
    elif py:
        miss = [n for n, has in (("tkinter", py["tk"]), ("requests", py["requests"])) if not has]
        dep_txt, dep_ok = "✗ 缺少 " + "、".join(miss), False
    else:
        dep_txt, dep_ok = "✗ 无法探测", False

    if provider == "ollama":
        srv_txt = "○ 不支持 Ollama 推理，请改用本地 GGUF 或 API"
        srv_ok = False
    else:
        srv_txt = "○ API 模式（core 后端接入前使用本地模型）"
        srv_ok = True
    return [("Python", py_txt, py_ok), ("依赖", dep_txt, dep_ok),
            ("服务", srv_txt, srv_ok)]


def tail_log(root: Path, name: str = "logs/xiaoxi_main_runtime.log", lines: int = 6) -> list[str]:
    """取日志最后 N 行（UTF-8 解码）。"""
    path = root / name
    text = _read_text(path, limit=60_000)
    if not text:
        return ["（暂无日志）"]
    out = [line for line in text.splitlines() if line.strip()]
    return out[-lines:] or ["（暂无日志）"]
