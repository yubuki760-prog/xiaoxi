"""配置存储层：profile 与 .env 的原子读写（零 core 依赖，纯标准库）。

契约（实现依据 core/config.py 的 .env 契约，只依赖事实不依赖代码）：
- .env 键必须是全大写标识符，按 KEY=VALUE 朴素书写；
  core 启动时把这些键覆盖进 config 模块全局，因此先写 .env 再启动即可生效。
- profile 存 data/config/launcher_profile.json，是启动器 UI 的持久化载体；
  读取时与默认值合并、未知键原样保留（兼容旧 39 键文件），原子写回。
"""
from __future__ import annotations

import contextlib
import json
import os
import tempfile
from pathlib import Path

# .env 行级读写：与 core/model_connection_dialog 共用 shared.env_file 唯一实现
# （launcher 不得 import core.*，shared 两边都进包，故契约落在此层）
from shared.env_file import env_path, read_env, upsert_env

__all__ = [
    "DEFAULT_PROFILE",
    "PROVIDERS",
    "env_path",
    "find_project_root",
    "load_profile",
    "profile_path",
    "read_env",
    "reconcile_profile_provider",
    "resolve_provider",
    "save_profile",
    "upsert_env",
    "verify_env",
]

# 新启动器关心的键（旧 profile 中已存在的键沿用其原名，保证双向兼容）
DEFAULT_PROFILE = {
    "llm_provider": "ollama",
    "model_name": "",
    "model_source": "ollama",
    "local_model_path": "",
    "startup_choice": "5",   # 1=5min 2=15min 3=30min 4=60min 5=跳过学习 6=自检修复
    "api_base": "",
    "api_key": "",
}

# 服务商取值（值用于 .env/profile，标签用于 UI）
# local_gguf：直接读取本地 GGUF 模型文件（Ollama blobs 也是 GGUF），完全离线
PROVIDERS = (
    ("local_gguf", "本地模型文件（读取 GGUF，完全离线）"),
    ("ollama", "本地 Ollama（完全离线）"),
    ("xiaoxi_api", "筱溪 API 接口（内测）"),
    ("deepseek", "DeepSeek"),
    ("dashscope", "阿里云百炼"),
    ("volcengine", "火山方舟"),
)

def find_project_root(hint: Path | None = None) -> Path:
    """项目根判定：main.py 与 core/gui.py 同时存在（自 hint 逐级向上，至多 4 级）。"""
    candidates: list[Path] = []
    if hint is not None:
        candidates.append(Path(hint))
    candidates.append(Path.cwd())
    seen: set[str] = set()
    for base in candidates:
        base = base.resolve()
        for p in [base, *base.parents[:4]]:
            key = str(p)
            if key in seen:
                continue
            seen.add(key)
            if (p / "main.py").is_file() and (p / "core" / "gui.py").is_file():
                return p
    msg = "未找到项目根（需要 main.py 与 core/gui.py 同时存在）"
    raise RuntimeError(msg)


def profile_path(root: Path) -> Path:
    return Path(root, "data", "config", "launcher_profile.json")


def load_profile(root: Path) -> dict:
    """读 profile：旧键集兼容（未知键保留、缺失键补默认）。"""
    data = {}
    p = profile_path(root)
    if p.is_file():
        try:
            loaded = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    merged = dict(DEFAULT_PROFILE)
    merged.update({k: data[k] for k in data})   # 旧文件的值优先（含未知键）
    for k, v in DEFAULT_PROFILE.items():
        merged.setdefault(k, v)
    return merged


def save_profile(root: Path, data: dict) -> tuple[dict, int]:
    """原子写 profile：同目录临时文件 + os.replace。

    返回 (写入后的完整 profile, 本次写入键数)，供调用方回显。
    """
    p = profile_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    fd, tmp = tempfile.mkstemp(prefix=".profile_", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        os.replace(tmp, p)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
    return dict(data), len(data)


# .env 的 LLM_PROVIDER → UI provider 归一（引擎子选项 local_llm 归并为「本地模型文件」；
# core 侧云端注册名 openai_compat/openai_compatible 归并到 UI 的 xiaoxi_api 展示）。
_UI_PROVIDER_MAP = {p[0]: p[0] for p in PROVIDERS}
_UI_PROVIDER_MAP.update({
    "local_llm": "local_gguf",
    "openai_compat": "xiaoxi_api",
    "openai_compatible": "xiaoxi_api",
})


def resolve_provider(root: Path) -> str:
    """解析「生效的推理后端」（UI provider 值），与 core 的 .env 契约同源。

    单一事实源 = .env：core 启动时按 .env 覆盖 config.LLM_PROVIDER，故 .env 才是
    运行期真相；profile 只是 UI 持久化载体，可能与 .env 漂移（例如 .env 被还原而
    profile 未同步）。若直接用 profile.llm_provider，会出现「runtime 实为 ollama(GPU)、
    界面却显示 local_gguf(CPU)」的误导与误门禁。故一律以 .env 为准，缺键回落 core 默认 ollama。
    """
    env = read_env(root)
    raw = (env.get("LLM_PROVIDER") or "").strip().lower()
    return _UI_PROVIDER_MAP.get(raw, "ollama")


def reconcile_profile_provider(root: Path) -> dict:
    """载入 profile，并把 llm_provider 校准到 .env 生效值（单一事实源），不一致则回写。"""
    prof = load_profile(root)
    effective = resolve_provider(root)
    if str(prof.get("llm_provider") or "").strip().lower() != effective:
        prof["llm_provider"] = effective
        save_profile(root, prof)
    return prof


def verify_env(root: Path, expected: dict) -> tuple[bool, list[str]]:
    """写后回读校验：返回 (是否全部一致, 不一致键列表)。"""
    current = read_env(root)
    bad = [k for k, v in expected.items() if current.get(k) != str(v)]
    return (not bad, bad)
