#!/usr/bin/env python3
"""环境/LLM 一页诊断医生（compat_toolset_20261012 · 工具2）。

目的：把「模型跑不起来」整类故障的取证压缩到一条命令。输出 PASS/WARN/FAIL
逐项判定 + 顶层结论；与 Skill llm-model-load-diagnosis 互补：本工具是自动化
第一页，Skill 是人工深挖流程。冲突时以本会话实测复现为准（AGENTS.md 强约束）。

检查项（全部秒级，不真加载模型）：env 一致性 / defaults 同步 / blob 头 /
discovery 可加载性 / llama_cpp 版本 / Ollama 驻留 / 内存余量 / 兼容开关。

用法：python tools/llm_doctor.py   （exit: 0=PASS 1=WARN 2=FAIL）
"""
from __future__ import annotations

import json
import os
import struct
import sys
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# u8 i8 u16 i16 u32 i32 f32 bool u64 i64 f64
GGUF_SCALAR_FMT = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i",
                   6: "<f", 7: "<B", 10: "<Q", 11: "<q", 12: "<d"}
MIN_FREE_MB_FOR_MODEL = 2048
OLLAMA_PS_URL = "http://127.0.0.1:11434/api/ps"  # 固定本地诊断端点


def _read_env() -> dict:
    env = {}
    p = PROJECT_ROOT / ".env"
    if p.is_file():
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in ln and not ln.strip().startswith("#"):
                k, _, v = ln.partition("=")
                env[k.strip()] = v.strip()
    return env


def _skip_gguf_array(f) -> bool:
    et = struct.unpack("<I", f.read(4))[0]
    cnt = struct.unpack("<Q", f.read(8))[0]
    if et == 8:
        for _ in range(cnt):
            sl = struct.unpack("<Q", f.read(8))[0]
            f.read(sl)
    elif et in GGUF_SCALAR_FMT:
        f.read(cnt * struct.calcsize(GGUF_SCALAR_FMT[et]))
    else:
        return False
    return True


def _gguf_header(path: Path) -> dict:
    """只读头部 KV，取魔数/版本/architecture（读到目标键即停，不碰权重）。"""
    out = {"magic": "", "version": None, "arch": ""}
    with open(path, "rb") as f:
        magic = f.read(4)
        out["magic"] = magic.decode("latin-1")
        if magic != b"GGUF":
            return out
        out["version"] = struct.unpack("<I", f.read(4))[0]
        struct.unpack("<q", f.read(8))[0]
        n_kv = struct.unpack("<q", f.read(8))[0]
        for _ in range(min(n_kv, 4096)):
            kl = struct.unpack("<Q", f.read(8))[0]
            key = f.read(kl).decode("utf-8", errors="replace")
            vt = struct.unpack("<I", f.read(4))[0]
            if vt == 8:
                vl = struct.unpack("<Q", f.read(8))[0]
                val = f.read(vl).decode("utf-8", errors="replace")
            elif vt == 9:
                if not _skip_gguf_array(f):
                    return out
                continue
            elif vt in GGUF_SCALAR_FMT:
                fmt = GGUF_SCALAR_FMT[vt]
                val = struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]
            else:
                return out
            if key == "general.architecture":
                out["arch"] = str(val)
                return out
    return out


def check_env(env: dict) -> tuple[int, str, str]:
    provider = env.get("LLM_PROVIDER", "")
    model_path = env.get("LOCAL_GGUF_MODEL_PATH", "")
    if provider == "local_gguf" and not model_path:
        return 2, "env", "LLM_PROVIDER=local_gguf 但 LOCAL_GGUF_MODEL_PATH 为空"
    if model_path and not Path(model_path).is_file():
        return 2, "env", f"LOCAL_GGUF_MODEL_PATH 文件不存在: {model_path}"
    return 0, "env", f"provider={provider or '(未设)'} path={'已配置' if model_path else '(无)'}"


def check_defaults() -> tuple[int, str, str]:
    cfg_src = (PROJECT_ROOT / "core" / "config.py").read_text(encoding="utf-8")
    defaults_raw = (PROJECT_ROOT / "core" / "config_defaults.json").read_text(encoding="utf-8")
    missing = [k for k in ("LOCAL_GGUF_COMPAT_ROUTE", "OLLAMA_DISABLE_THINKING")
               if f"{k} =" in cfg_src and f'"{k}"' not in defaults_raw]
    if missing:
        return 2, "defaults-sync", f"config.py 有而 config_defaults.json 缺: {missing}"
    return 0, "defaults-sync", "compat 开关均已登记 config_defaults.json"


def check_blob(model_path: str) -> tuple[int, str, str, float]:
    if not model_path or not Path(model_path).is_file():
        return 0, "blob", "（无配置路径，跳过）", 0.0
    hdr = _gguf_header(Path(model_path))
    size_gb = Path(model_path).stat().st_size / 2 ** 30
    if hdr["magic"] != "GGUF":
        return 2, "blob", f"魔数非 GGUF: {hdr['magic']!r}", size_gb
    return 0, "blob", f"GGUF v{hdr['version']} arch={hdr['arch'] or '?'} {size_gb:.1f}GB", size_gb


def check_discovery(model_path: str) -> tuple[int, str, str]:
    if not model_path:
        return 0, "discovery", "（无配置路径，跳过）"
    from core.xiaoxi_engine.pipeline.local_llm_server import discover_local_models
    paths = {os.path.normcase(e["path"]) for e in discover_local_models()}
    if os.path.normcase(model_path) not in paths:
        return 2, "discovery", ("配置路径不在 runner 感知 discovery 列表 = 指向 Ollama 私有打包变体，"
                                "进程内必失败；重跑启动器选模型或修 .env 为列表内路径")
    return 0, "discovery", "配置路径为可加载变体"


def _free_mb() -> int:
    import ctypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    st = MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(st)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
    return st.ullAvailPhys // 2 ** 20


def _ollama_ps_line() -> tuple[int, str, str, int]:
    with urllib.request.urlopen(OLLAMA_PS_URL, timeout=3) as r:  # nosec B310 固定本地端点
        ps = json.load(r).get("models", [])
    resident_gb = sum(m.get("size", 0) for m in ps) / 2 ** 30
    return (0, "ollama", f"在线，驻留 {len(ps)} 个模型共 {resident_gb:.1f}GB: "
                         f"{[m['name'] for m in ps]}", len(ps))


def _memory_lines(free_mb: int, size_gb: float, resident_count: int) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    if resident_count > 1 and free_mb < MIN_FREE_MB_FOR_MODEL:
        out.append((1, "memory", f"空闲 {free_mb}MB 且多模型驻留 → 互饿风险（content 恒空假成功）；"
                                 f"ollama stop 掉非当前模型"))
    if size_gb and free_mb and free_mb < MIN_FREE_MB_FOR_MODEL:
        out.append((1, "memory", f"空闲 {free_mb}MB，配置模型 {size_gb:.1f}GB → 内存紧张"))
    elif free_mb:
        out.append((0, "memory", f"空闲 {free_mb}MB"))
    return out


def check_ollama_memory(size_gb: float) -> list[tuple[int, str, str]]:
    free_mb = 0
    try:
        free_mb = _free_mb()
    except Exception as exc:  # 豁免：内存查询失败不阻断诊断，按 0 处理后续跳过内存判定
        print(f"[WARN] memory: 查询空闲内存失败: {exc}")
    try:
        lvl, name, detail, resident = _ollama_ps_line()
    except Exception:
        out = [(1, "ollama", "服务不在线（进程内路径不受影响；兼容路由将不可用）")]
        out.extend(_memory_lines(free_mb, size_gb, 0))
        return out
    out = [(lvl, name, detail)]
    out.extend(_memory_lines(free_mb, size_gb, resident))
    return out


def check_versions_switches() -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    try:
        import llama_cpp
        out.append((0, "llama_cpp", llama_cpp.__version__))
    except Exception as exc:
        out.append((2, "llama_cpp", f"导入失败: {exc}"))
    try:
        from core import config
        out.append((0, "switches",
                    f"COMPAT_ROUTE={getattr(config, 'LOCAL_GGUF_COMPAT_ROUTE', '?')} "
                    f"DISABLE_THINKING={getattr(config, 'OLLAMA_DISABLE_THINKING', '?')}"))
    except Exception as exc:
        out.append((1, "switches", f"config 导入失败: {exc}"))
    return out


def main() -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            _s.reconfigure(errors="replace")
    env = _read_env()
    model_path = env.get("LOCAL_GGUF_MODEL_PATH", "")
    results: list[tuple[int, str, str]] = [check_env(env)]
    try:
        results.append(check_defaults())
    except Exception as exc:
        results.append((1, "defaults-sync", f"检查失败: {exc}"))
    lvl, name, detail, size_gb = check_blob(model_path)
    results.append((lvl, name, detail))
    try:
        results.append(check_discovery(model_path))
    except Exception as exc:
        results.append((1, "discovery", f"discovery 检查失败: {exc}"))
    results.extend(check_ollama_memory(size_gb))
    results.extend(check_versions_switches())

    worst = 0
    for lvl, name, detail in results:
        print(f"[{('PASS', 'WARN', 'FAIL')[lvl]}] {name}: {detail}")
        worst = max(worst, lvl)
    print({0: "LLM-DOCTOR-OK", 1: "LLM-DOCTOR-WARN", 2: "LLM-DOCTOR-FAIL"}[worst])
    return worst


if __name__ == "__main__":
    raise SystemExit(main())
