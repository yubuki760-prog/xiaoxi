"""shared.gguf_store —— 本机模型发现与 Ollama blob 解析的唯一事实源。

统一收口（2026-10-13）
    历史上本文件的逻辑同时存在于：
      - launcher/model_manager.py（动态候选目录，PyInstaller 启动器使用）
      - core/xiaoxi_engine/pipeline/local_llm_server.py（运行时 + compat_router 使用，
        且硬编码了 C:\ExampleModels）
    两份规则需手工「双改」，漂移后导致 gemma4 的 ggml/llamacpp 双变体被选错
    （wrong number of tensors）。现两处都改为从本模块导入。

能力
    - 候选目录解析（环境变量 XIAOXI_MODELS_DIR / XIAOXI_MODEL_DIRS + 自适应盘符扫描）；
    - Ollama 模型库识别（manifests/ + blobs/）；
    - runner 感知的权重 blob 解析（runner=ggml 私有打包时沿嵌套 manifest 指针
      找 llamacpp 标准变体，找不到就跳过——绝不把不可加载 blob 交给调用方）；
    - GGUF 文件递归扫描；
    - blob digest → Ollama tag 反查（compat_router 显式降级路由用）。

零第三方依赖（仅 os/json/pathlib），launcher 与 core 均可安全导入。

返回条目契约（两侧 UI/运行时共同依赖，键不可改名）：
    {"name": str, "path": str, "size_gb": float, "source": "Ollama" | "用户目录"}
"""
from __future__ import annotations

import json
import os
from collections.abc import Iterable
from pathlib import Path

# registry.ollama.ai 是官方库前缀；私有/第三方仓库目录结构相同，后续需要时在此扩展
_MANIFEST_LIB_REL = Path("manifests") / "registry.ollama.ai" / "library"


# ======================================================================
# 候选目录
# ======================================================================
def default_models_dir() -> Path:
    """默认模型目录：LOCALAPPDATA/XiaoxiAI/models（无需管理员权限，分发友好）。"""
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return base / "XiaoxiAI" / "models"


def candidate_dirs(include_home: bool = True) -> list[Path]:
    """常见模型目录候选（去重、保持顺序）。不硬编码用户名，适配任意机器。

    环境变量可扩展：
      XIAOXI_MODELS_DIR       单个目录
      XIAOXI_MODEL_DIRS       分号/换行分隔的多个目录
    """
    out: list[Path] = []
    seen: set[str] = set()

    def add(p) -> None:
        try:
            rp = Path(p).expanduser()
            key = str(rp).rstrip("\\/").lower()
        except Exception:
            return
        if key and key not in seen:
            seen.add(key)
            out.append(rp)

    for raw in (os.environ.get("XIAOXI_MODELS_DIR", ""),
                os.environ.get("XIAOXI_MODEL_DIRS", "")):
        for part in raw.replace("\n", ";").split(";"):
            if part.strip():
                add(part.strip())

    add(default_models_dir())
    home = Path.home()
    add(home / "XiaoxiModels")
    add(home / "xiaoxi_models")
    add(home / "models")
    add(home / "Downloads")
    add(home / "llm_models")
    add(Path(os.environ.get("USERPROFILE", str(home))) / "Desktop")
    if include_home:
        for drive in "CDEFGH":
            root = Path(f"{drive}:/")
            if root.exists():
                for name in ("llm_models", "models", "XiaoxiModels", "xiaoxi_models"):
                    add(root / name)
                add(root / "ExampleModels" / "llm_models")
    return out


def ollama_store_dirs(extra_dirs: Iterable[str | os.PathLike[str]] | None = None) -> list[Path]:
    """候选目录中所有结构合法的 Ollama 模型库（manifests/ + blobs/ 同时存在）。"""
    dirs: list[Path] = []
    if extra_dirs:
        dirs.extend(Path(d) for d in extra_dirs)
    dirs.extend(candidate_dirs())
    stores: list[Path] = []
    seen: set[str] = set()
    for d in dirs:
        try:
            if d.is_dir() and _is_ollama_store(d):
                key = str(d).rstrip("\\/").lower()
                if key not in seen:
                    seen.add(key)
                    stores.append(d)
        except OSError:
            continue
    return stores


# ======================================================================
# Ollama manifest / blob 解析（runner 感知）
# ======================================================================
def _is_ollama_store(d: Path) -> bool:
    return (d / "manifests").is_dir() and (d / "blobs").is_dir()


def _load_manifest_file(path: Path) -> dict | None:
    """读取并解析 Ollama manifest JSON（失败返回 None）。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _manifest_layers(manifest: dict) -> list:
    """返回可迭代的层列表；损坏清单的非列表 layers 按空列表处理。"""
    layers = manifest.get("layers")
    return layers if isinstance(layers, list) else []


def _layer_size(layer: dict) -> int:
    """读取单层声明大小；坏值回退为 0，由调用方改用实际文件大小。"""
    try:
        return max(0, int(layer.get("size") or 0))
    except (TypeError, ValueError, OverflowError):
        return 0


def _best_ollama_blob(store_dir: Path, manifest: dict) -> tuple[Path, int] | None:
    """在 manifest 的 layers 里找最大 sha256 层，返回 (blob 路径, 字节数)。"""
    best_digest, best_size = None, -1
    for layer in _manifest_layers(manifest):
        if not isinstance(layer, dict):
            continue
        digest = str(layer.get("digest") or "")
        size = _layer_size(layer)
        if digest.startswith("sha256:") and size > best_size:
            best_digest, best_size = digest, size
    if not best_digest:
        return None
    blob = store_dir / "blobs" / best_digest.replace(":", "-")
    if not blob.is_file():
        return None
    return blob, best_size


def _blob_size_gb(blob: Path, best_size: int) -> float:
    """优先返回实测 GB；无法 stat 时才使用有溢出保护的 manifest 声明值。"""
    try:
        actual_size: int | None = blob.stat().st_size
    except OSError:
        actual_size = None
    size = actual_size if actual_size is not None else max(0, best_size)
    try:
        return round(size / (1 << 30), 2)
    except OverflowError:
        # 仅可能来自无法转成 float 的异常声明值；实测值通常已在上面覆盖。
        return 0.0


def _find_nested_manifest(lib_dir: Path, digest: str) -> dict | None:
    """按嵌套 manifest 指针的 digest 定位嵌套 manifest（library/*/<hex>）。"""
    hexd = digest.split(":", 1)[-1]
    if not lib_dir.is_dir():
        return None
    try:
        lib_root = lib_dir.resolve()
        for model_dir in lib_dir.iterdir():
            try:
                cand = (model_dir / hexd).resolve()
            except (OSError, RuntimeError):
                continue
            if not cand.is_relative_to(lib_root) or not cand.is_file():
                continue
            manifest = _load_manifest_file(cand)
            if manifest is not None:
                return manifest
    except (OSError, RuntimeError):
        return None
    return None


def _is_llamacpp_manifest(manifest: dict) -> bool:
    runner = str(manifest.get("runner") or "").strip().lower()
    return runner in ("", "llamacpp")


def _nested_llamacpp_blob(store_dir: Path, manifest: dict) -> tuple[Path, int] | None:
    lib = store_dir / _MANIFEST_LIB_REL
    for layer in _manifest_layers(manifest):
        if not isinstance(layer, dict):
            continue
        media_type = str(layer.get("mediaType") or "")
        digest = str(layer.get("digest") or "")
        if "manifest" not in media_type or not digest.startswith("sha256:"):
            continue
        nested = _find_nested_manifest(lib, digest)
        if nested is None or not _is_llamacpp_manifest(nested):
            continue
        found = _best_ollama_blob(store_dir, nested)
        if found is not None:
            return found
    return None


def _resolve_inproc_blob(store_dir: Path, manifest: dict) -> tuple[Path, int] | None:
    """解析进程内 llama.cpp 可加载的权重 blob（compat_20261012 根因修复）。

    Ollama 同一模型可存在两种打包共存：
    - runner=llamacpp（或无 runner）：标准 GGUF 布局，进程内可直接加载；
    - runner=ggml 等 Ollama 私有打包：进程内 llama.cpp 无法加载
      （实测报错 wrong number of tensors），须沿 layers 中的嵌套 manifest
      指针（mediaType 含 manifest）解析 llamacpp 变体的权重 blob。

    这是 launcher 与 core 唯一事实源——禁止再在别处复制本逻辑。
    解析不出返回 None（调用方跳过该 tag，绝不把不可加载 blob 交给用户/配置）。
    """
    if _is_llamacpp_manifest(manifest):
        return _best_ollama_blob(store_dir, manifest)
    return _nested_llamacpp_blob(store_dir, manifest)


def _ollama_entry_from_tag(store_dir: Path, model_dir: Path, tf: Path,
                           seen: set[str]) -> dict | None:
    """把一个 manifest tag 文件转成本地模型条目（无效/重复返回 None）。"""
    manifest = _load_manifest_file(tf)
    if manifest is None:
        return None
    found = _resolve_inproc_blob(store_dir, manifest)
    if found is None:
        return None
    blob, best_size = found
    key = str(blob)
    if key in seen:
        return None
    seen.add(key)
    return {
        "name": f"{model_dir.name}:{tf.name}",
        "path": key,
        "size_gb": _blob_size_gb(blob, best_size),
        "source": "Ollama",
    }


def _manifest_model_dirs(lib: Path) -> list[Path]:
    try:
        # llamacpp 哈希目录排最后，让人类可读 tag 优先占用同一 blob。
        return sorted(lib.iterdir(), key=lambda d: (d.name == "llamacpp", d.name))
    except OSError:
        return []


def _manifest_tag_files(model_dir: Path) -> list[Path]:
    try:
        return sorted(p for p in model_dir.iterdir() if p.is_file())
    except OSError:
        return []


def discover_ollama_store(store_dir: Path, seen: set[str] | None = None) -> list[dict]:
    """扫描单个 Ollama 模型库目录，返回模型条目列表。"""
    out: list[dict] = []
    lib = Path(store_dir) / _MANIFEST_LIB_REL
    if not lib.is_dir():
        return out
    if seen is None:
        seen = set()
    for model_dir in _manifest_model_dirs(lib):
        if not model_dir.is_dir():
            continue
        for tag_file in _manifest_tag_files(model_dir):
            entry = _ollama_entry_from_tag(Path(store_dir), model_dir, tag_file, seen)
            if entry is not None:
                out.append(entry)
    return out


# ======================================================================
# GGUF 递归扫描
# ======================================================================
def discover_gguf_files(directory: Path, source: str = "用户目录",
                        seen: set[str] | None = None,
                        max_depth: int = 4) -> list[dict]:
    """递归发现目录中的 .gguf 文件（默认最多 4 层，避开过深的系统目录）。"""
    out: list[dict] = []
    if seen is None:
        seen = set()

    def walk(d: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            entries = list(d.iterdir())
        except OSError:
            return
        for p in entries:
            try:
                if p.is_file() and p.suffix.lower() == ".gguf":
                    key = str(p)
                    if key not in seen:
                        seen.add(key)
                        out.append({
                            "name": p.name,
                            "path": key,
                            "size_gb": round(p.stat().st_size / (1 << 30), 2),
                            "source": source,
                        })
                elif p.is_dir() and not p.name.startswith("."):
                    walk(p, depth + 1)
            except OSError:
                continue

    walk(Path(directory), 0)
    return out


def discover_in_dir(directory: Path) -> list[dict]:
    """扫描单个目录：Ollama 库或 GGUF 文件（含递归）。"""
    d = Path(directory).expanduser()
    if not d.is_dir():
        return []
    seen: set[str] = set()
    if _is_ollama_store(d):
        return discover_ollama_store(d, seen)
    return discover_gguf_files(d, "用户目录", seen)


def discover_local_models(extra_dirs: Iterable[Path] | None = None) -> list[dict]:
    """扫描本机模型：Ollama 模型库 + 各候选目录下的 GGUF 文件（统一入口）。"""
    models: list[dict] = []
    seen: set[str] = set()
    dirs: list[Path] = []
    if extra_dirs:
        dirs.extend(Path(d) for d in extra_dirs)
    dirs.extend(candidate_dirs())

    for d in dirs:
        if not d.is_dir():
            continue
        if _is_ollama_store(d):
            models.extend(discover_ollama_store(d, seen))
        else:
            models.extend(discover_gguf_files(d, "用户目录", seen))
    return models


# ======================================================================
# blob → tag 反查（compat_router 显式降级路由用）
# ======================================================================
def _is_nested_manifest_layer(layer: dict, digest: str) -> bool:
    media_type = str(layer.get("mediaType") or "")
    return "manifest" in media_type and digest.startswith("sha256:")


def _nested_contains_digest(store_dir: Path, digest: str, target: str,
                            visited: set[str]) -> bool:
    if digest in visited:
        return False
    visited.add(digest)
    nested = _find_nested_manifest(store_dir / _MANIFEST_LIB_REL, digest)
    return nested is not None and _manifest_contains_digest(
        nested, target, store_dir, visited)


def _manifest_contains_digest(manifest: dict, target: str, store_dir: Path,
                              visited: set[str] | None = None) -> bool:
    """manifest 任一层 digest 命中；嵌套 manifest 指针也沿链检查。"""
    if visited is None:
        visited = set()
    for layer in _manifest_layers(manifest):
        if not isinstance(layer, dict):
            continue
        digest = str(layer.get("digest") or "")
        if digest == target:
            return True
        if _is_nested_manifest_layer(layer, digest) and _nested_contains_digest(
                store_dir, digest, target, visited):
            return True
    return False


def scan_manifest_tags(blob_hex: str,
                       extra_dirs: Iterable[Path] | None = None) -> str | None:
    """按 blob digest 十六进制反查所属 Ollama tag（"model:tag"）。

    供 compat_router 使用：配置指向 Ollama 私有打包 blob 时，该 blob 不在
    discovery 列表（不可加载），但其 digest 必出现在所属 tag 的 manifest 层里
    （含嵌套 manifest）。llamacpp 哈希 tag 目录排最后，优先返回人类可读 tag。
    所有候选 Ollama 库都会被扫描（适配非默认模型目录）。
    """
    target = f"sha256:{blob_hex}"
    for store_dir in ollama_store_dirs(extra_dirs):
        lib = store_dir / _MANIFEST_LIB_REL
        if not lib.is_dir():
            continue
        for model_dir in _manifest_model_dirs(lib):
            if not model_dir.is_dir():
                continue
            for tag_file in _manifest_tag_files(model_dir):
                manifest = _load_manifest_file(tag_file)
                if manifest is not None and _manifest_contains_digest(
                        manifest, target, store_dir):
                    return f"{model_dir.name}:{tag_file.name}"
    return None
