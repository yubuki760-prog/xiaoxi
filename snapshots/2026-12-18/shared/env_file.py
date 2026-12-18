"""shared.env_file —— .env 行级读写唯一实现（launcher 与 core 共用）。

为什么放 shared：
    launcher 受 PyInstaller 体积红线约束「严禁 import core.*」（xiaoxi_launcher.spec
    显式 excludes core），core 也不应反向依赖应用层 launcher；而 shared 同时被两个
    打包配置收录。因此「.env 契约」必须落在 shared 这一层。

治理的问题：
    历史上 core/model_connection_dialog.py 与 launcher/store.py 各写一份 .env 解析与
    行级 upsert（含注释保留、重复键收敛、None 删键、原子写），规则漂移会导致启动器
    写入的键与主程序读到的键不一致。本模块是两边唯一事实源。

约束：只依赖标准库，禁止 import core / launcher / 第三方库。
"""

from __future__ import annotations

import contextlib
import os
import re
import tempfile
from collections.abc import Mapping
from pathlib import Path

# .env 键规则：全大写标识符（与 core/config 的 provider 校验族一致）
ENV_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def env_path(root: str | Path) -> Path:
    """root 目录下的 .env 路径。"""
    return Path(root) / ".env"


def read_env(root: str | Path) -> dict[str, str]:
    """解析 .env 为键值字典（忽略注释/空行/非法键）。"""
    out: dict[str, str] = {}
    p = env_path(root)
    if not p.is_file():
        return out
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except Exception:
        return out
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, val = s.partition("=")
        key = key.strip()
        if ENV_KEY_RE.match(key):
            out[key] = val.strip()
    return out


def rewrite_env_lines(
    lines: list[str], wanted: dict[str, str | None]
) -> tuple[list[str], set[str]]:
    """逐行重写：命中 wanted 的键替换值（None 删除），重复命中只保留首个。

    Returns:
        (输出行列表, 已见键集合)
    """
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        s = line.strip()
        hit = None
        if s and not s.startswith("#") and "=" in s:
            cand = s.partition("=")[0].strip()
            if cand in wanted:
                hit = cand
        if hit is None:
            out.append(line)
            continue
        if hit in seen:
            continue
        seen.add(hit)
        val = wanted[hit]
        if val is not None:
            out.append(f"{hit}={val}")
    return out, seen


def write_env_lines(p: Path, out: list[str]) -> None:
    """原子写 .env（同目录临时文件 + os.replace，失败清理临时文件）。"""
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".env_", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
        os.replace(tmp, p)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _validate_updates(updates: Mapping[str, str | None]) -> None:
    for key, value in updates.items():
        if value is None:
            continue
        if not isinstance(value, str):
            message = f".env 值必须是字符串: {key}"
            raise TypeError(message)
        if "\n" in value or "\r" in value:
            message = f".env 值禁止包含换行: {key}"
            raise ValueError(message)


def _read_existing_lines(p: Path) -> list[str]:
    if not p.is_file():
        return []
    try:
        return p.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError as exc:
        message = f".env 不是有效 UTF-8，拒绝覆盖: {p}"
        raise OSError(message) from exc


def upsert_env(root: str | Path, updates: Mapping[str, str | None]) -> dict[str, str]:
    """行级 upsert：保留注释与未知行顺序，替换/追加指定键；值为 None 则删除该键。

    Returns:
        实际写入的非 None 键值子集（供写后回读校验）。
    """
    _validate_updates(updates)
    p = env_path(root)
    lines = _read_existing_lines(p)
    wanted = {k: v for k, v in updates.items() if v is None or ENV_KEY_RE.match(k)}
    out, seen = rewrite_env_lines(lines, wanted)
    for key, val in wanted.items():
        if key in seen or val is None:
            continue
        out.append(f"{key}={val}")
    write_env_lines(p, out)
    return {k: v for k, v in wanted.items() if v is not None}
