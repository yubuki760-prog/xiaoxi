"""本地模型管理：发现 / 下载 / 目录约定 / 在线搜索（零 core 依赖，纯标准库）。

供安装器（xiaoxi_public_installer）与启动器（launcher.*）共用。

两级模型表示（Family / Variant）：
  Family = 一个模型家族（如 qwen2.5），含 name / description / pulls / 标签
  Variant = 家族里的一个具体可下载版本（如 qwen2.5:3b / qwen2.5:7b-q4_K_M 等）

下载来源：
  A. Ollama 官方库（https://ollama.com/library） — 浏览器式爬取，国内可访问
     - 搜索：GET ollama.com/search?q=xxx，解析 HTML
     - 详情：GET ollama.com/library/<model>/tags，解析所有 tag + 大小
     - 下载： ollama pull 协议（通过 ollama 客户端）或 registry.ollama.ai 的 blob
  B. Hugging Face（hf-mirror.com 国内镜像） — REST API
     - 搜索：api/models?search=xxx&filter=gguf
     - 详情：api/models/<repo> 拿所有 gguf siblings
     - 下载：hf-mirror.com/<repo>/resolve/main/<file> 直链下载

命名与 core 侧保持一致：
- Ollama 模型库目录含 manifests/registry.ollama.ai 与 blobs/ 两层
- manifests/{namespace}/{model}/{tag} 是 JSON，layers[].digest "sha256:xxx"
  对应 blobs/sha256-xxx 文件（该文件本身就是 GGUF，可直接加载）
"""
from __future__ import annotations

import contextlib
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

__all__ = [
    "MIRROR_BASE",
    "MODEL_CATALOG",
    "OLLAMA_BASE",
    "DownloadCancelledError",
    "ModelFamily",
    "ModelVariant",
    "SearchError",
    "candidate_dirs",
    "default_models_dir",
    "discover_in_dir",
    "discover_local_models",
    "download_model",
    "download_url",
    "fetch_hf_variants",
    "fetch_ollama_variants",
    "format_size",
    "model_item",
    "search_hf_families",
    "search_hf_models",
    "search_ollama_families",
]

# ---------------------------------------------------------------- 基础配置
MIRROR_BASE = "https://hf-mirror.com"   # huggingface.co 国内直连失败，镜像实测可用
HF_API_BASE = f"{MIRROR_BASE}/api"      # Hugging Face REST API 镜像
OLLAMA_BASE = "https://ollama.com"      # Ollama 官方库（可访问，含 245+ 模型）

# 各来源统一 User-Agent（便于服务端识别与限流排查）
_UA_SEARCH = "XiaoxiModelSearch/2.0"
_UA_OLLAMA = "XiaoxiOllamaFetcher/1.0"
_UA_INSTALLER = "XiaoxiInstaller/1.0"


# ======================================================================
# 数据结构：两级模型（家族 + 版本）
# ======================================================================
@dataclass
class ModelVariant:
    """家族里的一个具体可下载版本（某参数规模 / 某量化档 / 某文件）。"""
    id: str                   # 唯一标识，如 "ollama:qwen2.5:3b" 或 "hf:bartowski/Qwen2.5-3B:Q4_K_M"
    label: str                # 展示名，如 "Qwen2.5 3B · Q4_K_M · 1.9 GB"
    size: int                 # 字节数
    quant: str = ""           # 量化档，如 "Q4_K_M"，没有则空串
    params: str = ""          # 参数规模，如 "3B"，没有则空串
    source: str = "hf"        # "hf" 或 "ollama"
    repo: str = ""            # HF repo_id 或 ollama model_name
    file: str = ""            # HF 文件名 或 ollama tag
    family_id: str = ""       # 所属家族 id（反查用）
    extra: dict = field(default_factory=dict)

    @property
    def size_gb(self) -> float:
        return self.size / (1 << 30)

    @property
    def size_mb(self) -> float:
        return self.size / (1 << 20)


@dataclass
class ModelFamily:
    """一个模型家族（比如 qwen2.5 或 Qwen2.5-3B-Instruct-GGUF）。"""
    id: str                   # 唯一标识，如 "ollama:qwen2.5" 或 "hf:bartowski/Qwen2.5-3B-Instruct-GGUF"
    name: str                 # 模型名，如 "qwen2.5" 或 "Qwen2.5-3B-Instruct"
    description: str = ""     # 一句话简介
    source: str = "hf"        # "hf" 或 "ollama"
    pulls: int = 0            # 下载量 / 热度（用于排序）
    updated_at: str = ""      # 更新时间，ISO 或可读字符串
    tags: list[str] = field(default_factory=list)  # 功能标签，如 ["text", "vision", "tools"]
    variants: list[ModelVariant] = field(default_factory=list)  # 懒加载的版本列表
    repo: str = ""            # HF repo_id 或 ollama model_name（用于 fetch_variants）
    extra: dict = field(default_factory=dict)


# ======================================================================
# 内置推荐清单（保留向后兼容，与旧 MODEL_CATALOG 结构一致）
# ======================================================================
MODEL_CATALOG: tuple[dict, ...] = (
    {
        "id": "qwen2.5-3b-instruct-q4km",
        "label": "Qwen2.5-3B-Instruct · Q4_K_M（推荐，约 1.9 GB）",
        "repo": "bartowski/Qwen2.5-3B-Instruct-GGUF",
        "file": "Qwen2.5-3B-Instruct-Q4_K_M.gguf",
        "size": 1_929_903_264,
        "note": "中文对话均衡，建议 8GB 内存及以上",
    },
    {
        "id": "qwen2.5-1.5b-instruct-q4km",
        "label": "Qwen2.5-1.5B-Instruct · Q4_K_M（轻量，约 0.95 GB）",
        "repo": "bartowski/Qwen2.5-1.5B-Instruct-GGUF",
        "file": "Qwen2.5-1.5B-Instruct-Q4_K_M.gguf",
        "size": 986_048_768,
        "note": "低配机器 / 快速体验",
    },
    {
        "id": "llama3.2-1b-instruct-q4km",
        "label": "Llama-3.2-1B-Instruct · Q4_K_M（最小，约 0.78 GB）",
        "repo": "bartowski/Llama-3.2-1B-Instruct-GGUF",
        "file": "Llama-3.2-1B-Instruct-Q4_K_M.gguf",
        "size": 807_694_464,
        "note": "体积最小，英文为主，兼容性最好",
    },
)


def model_item(item_id: str) -> dict:
    for it in MODEL_CATALOG:
        if it["id"] == item_id:
            return it
    msg = f"未知模型 id: {item_id}"
    raise KeyError(msg)


def download_url(item: dict) -> str:
    """生成 HF 直链下载地址。若 item 含 source=ollama 则返回 registry 直链。"""
    if item.get("source") == "ollama":
        # ollama 也能从 registry 直接下 blob，但需要先拿 manifest → 找 gguf layer → 再下
        # 简化：此处返回一个说明性 URL，真实下载走 download_ollama_model
        return f"{OLLAMA_BASE}/library/{item.get('repo', '')}"
    return f"{MIRROR_BASE}/{item['repo']}/resolve/main/{item['file']}"


# ======================================================================
# 目录约定 & 本机模型发现（接口统一收口）
# ----------------------------------------------------------------------
# 历史：候选目录解析、Ollama manifest runner 感知解析、GGUF 递归扫描在本文件
# 各有一份实现，core/xiaoxi_engine/pipeline/local_llm_server.py 又复制了一份，
# 两处规则漂移曾导致 gemma4 双变体选错 blob。现统一移到纯标准库共享层
# shared.gguf_store（launcher 零 core 依赖红线不变），本模块只做再导出。
# 禁止在此重新实现 manifest/blob 解析——改规则只改 shared/gguf_store.py。
# ======================================================================
from shared.gguf_store import (  # noqa: F401  # 再导出：保持 model_manager 公共接口稳定
    candidate_dirs,
    default_models_dir,
    discover_gguf_files,
    discover_in_dir,
    discover_local_models,
    discover_ollama_store,
    ollama_store_dirs,
    scan_manifest_tags,
)


# ======================================================================
# 工具：尺寸格式化 / 参数规模 / 量化档识别
# ======================================================================
def format_size(num_bytes: float) -> str:
    # 用 1000 进制，与 Ollama / Hugging Face 官方页面口径一致
    if num_bytes >= 1000 ** 3:
        return f"{num_bytes / (1000 ** 3):.2f} GB"
    if num_bytes >= 1000 ** 2:
        return f"{num_bytes / (1000 ** 2):.0f} MB"
    return f"{max(int(num_bytes), 0)} B"


_QUANT_RE = re.compile(
    r'(IQ[1234]_\w+|Q\w+_\w+|Q\d+_\d+|FP\d+|BF\d+|q\w+_\w+|q\d+_\d+|fp\d+|bf\d+)',
)
_PARAMS_RE = re.compile(r'(\d+(?:\.\d+)?)\s*[Bb]\b')


def _detect_quant(name: str) -> str:
    m = _QUANT_RE.search(name)
    return m.group(1).upper() if m else ""


def _detect_params(name: str) -> str:
    m = _PARAMS_RE.search(name)
    if not m:
        return ""
    val = float(m.group(1))
    return f"{val:g}B"


def _parse_size_str(s: str) -> int:
    """把 '1.9 GB' / '398 MB' / '47GB' 这样的字符串解析成字节数。"""
    s = s.strip().replace(",", "")
    m = re.match(r'([\d.]+)\s*(GB|MB|KB|B|G|M|K)', s, re.I)
    if not m:
        return 0
    val = float(m.group(1))
    unit = m.group(2).upper()
    if unit in ("GB", "G"):
        return int(val * (1 << 30))
    if unit in ("MB", "M"):
        return int(val * (1 << 20))
    if unit in ("KB", "K"):
        return int(val * (1 << 10))
    return int(val)


def _strip_tags(html_text: str) -> str:
    return re.sub(r'<[^>]+>', '', html_text).strip()


# ======================================================================
# 在线搜索 —— Ollama 官方库（HTML 爬取，国内可访问）
# ======================================================================
class SearchError(Exception):
    """搜索失败（网络/解析等）。"""


def _open_http(req: urllib.request.Request, *, timeout: int):
    """打开 HTTP 连接（全模块唯一的 urlopen 入口，便于统一审计与超时）。"""
    return urllib.request.urlopen(req, timeout=timeout)  # nosec B310 —— 全模块唯一 urlopen 审计入口（见 docstring），URL 仅内部构造


def _http_get(url: str, *, timeout: int = 15,
              headers: dict | None = None) -> str:
    """统一 HTTP GET，返回文本。失败抛 SearchError。"""
    hdrs = {
        "User-Agent": _UA_SEARCH,
        "Accept": "text/html,application/json,*/*",
    }
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with _open_http(req, timeout=timeout) as resp:
            raw = resp.read()
            # 检测编码
            ct = resp.headers.get("Content-Type", "")
            charset = "utf-8"
            cm = re.search(r'charset=([\w-]+)', ct, re.I)
            if cm:
                charset = cm.group(1)
            return raw.decode(charset, errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        msg = f"HTTP 请求失败 {url}: {e}"
        raise SearchError(msg) from e


def _http_get_json(url: str, *, timeout: int = 15, headers: dict | None = None,
                   err_prefix: str = "请求") -> Any:
    """GET 并解析 JSON；网络失败或返回非 JSON 均抛 SearchError。"""
    text = _http_get(url, timeout=timeout, headers=headers)
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError) as e:
        msg = f"{err_prefix}返回非 JSON：{e}"
        raise SearchError(msg) from e


def _http_head_size(url: str, *, timeout: int = 10) -> int:
    """HEAD 请求取 Content-Length（拿不到返回 0）。"""
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": _UA_SEARCH})
    try:
        with _open_http(req, timeout=timeout) as resp:
            cl = resp.headers.get("Content-Length")
            return int(cl) if cl and cl.isdigit() else 0
    except Exception:
        return 0


def _parse_ollama_card(model_name: str, block: str) -> ModelFamily:
    """从搜索结果卡片 HTML 解析一个 ModelFamily（简介/下载量/标签/参数量）。"""
    desc = ""
    pm = re.search(r'<p[^>]*>(.*?)</p>', block, re.S)
    if pm:
        desc = _strip_tags(html.unescape(pm.group(1)))

    # 下载量：形如 41.9M / 7M / 675.9K
    pulls = 0
    pulls_m = re.search(r'([\d.]+)\s*([MKB])\b', block, re.I)
    if pulls_m:
        val = float(pulls_m.group(1))
        unit = pulls_m.group(2).upper()
        if unit == "M":
            pulls = int(val * 1_000_000)
        elif unit == "K":
            pulls = int(val * 1_000)
        else:
            pulls = int(val)

    # 功能标签：vision / tools / thinking / text / embedding 等
    tags: list[str] = [
        tag for tag in ("vision", "tools", "thinking", "text", "embedding",
                        "audio", "code", "decision")
        if re.search(rf'\b{tag}\b', block, re.I)]

    # 参数规模标签（从 0.5b 1.5b 3b 7b 等里提取）
    param_sizes: list[str] = []
    for pm2 in re.finditer(r'\b(\d+(?:\.\d+)?)\s*b\b', block, re.I):
        p = f"{float(pm2.group(1)):g}B"
        if p not in param_sizes:
            param_sizes.append(p)
    if param_sizes:
        tags.append(f"{len(param_sizes)} 种参数量")

    return ModelFamily(
        id=f"ollama:{model_name}",
        name=model_name,
        description=desc,
        source="ollama",
        pulls=pulls,
        tags=tags,
        repo=model_name,
        extra={"param_sizes": param_sizes},
    )


def search_ollama_families(
    query: str = "",
    *,
    limit: int = 30,
    timeout: int = 15,
) -> list[ModelFamily]:
    """从 ollama.com/search 搜索「可本地下载」的模型家族。

    带 c=local 过滤，只返回本地可下载的模型（排除云端专属模型）。
    解析搜索结果页 HTML，提取：模型名、简介、下载量、功能标签、参数规模标签。
    不返回 variants（懒加载，用 fetch_ollama_variants 单独拉）。
    """
    per_page = 20
    max_pages = max(1, min(6, (limit + per_page - 1) // per_page))

    families: list[ModelFamily] = []
    seen: set[str] = set()

    # 匹配 /library/<model_name> 的链接卡片
    pattern = re.compile(
        r'<a[^>]+href="/library/([^"?#]+)"[^>]*>(.*?)</a>',
        re.S,
    )

    for page in range(1, max_pages + 1):
        # c=local 只返回「可本地下载」的模型，过滤掉云端专属模型
        # （云端模型无本地权重，下载后会失败）
        params = {"c": "local", "page": page}
        if query:
            params["q"] = query
        url = f"{OLLAMA_BASE}/search?{urllib.parse.urlencode(params)}"
        # HX-Request 走 htmx 分页通道，服务端才会按 page 返回不同结果
        html_text = _http_get(url, timeout=timeout,
                              headers={"HX-Request": "true"})

        before = len(families)
        for m in pattern.finditer(html_text):
            model_name = html.unescape(m.group(1)).strip()
            # 跳过空名 / 重复 / 带 namespace 的（library 页都是扁平名）
            if not model_name or model_name in seen or "/" in model_name:
                continue
            seen.add(model_name)
            families.append(_parse_ollama_card(model_name, m.group(2)))
            if len(families) >= limit:
                break

        if len(families) >= limit or len(families) == before:
            break  # 达到上限 或 本页无新结果（已到末页）

    return families[:limit]


def _parse_ollama_tags(text: str, model_name: str) -> list[str]:
    """解析 tags 页：优先 JSON 的 tags 字段，否则退回 HTML 链接解析。"""
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        data = None
    if isinstance(data, dict) and isinstance(data.get("tags"), list):
        return [str(t) for t in data["tags"] if t]

    # 若不是 JSON，退回 HTML 解析
    pattern = re.compile(
        r'href=["\']/library/' + re.escape(model_name) + r':([^"\'?#]+)["\']',
        re.I,
    )
    tags: list[str] = []
    seen: set[str] = set()
    for m in pattern.finditer(text):
        t = m.group(1).strip()
        if t and t not in seen:
            seen.add(t)
            tags.append(t)
    return tags


# 量化档排序：IQ2 < Q2 < Q3 < Q4 < Q5 < Q6 < Q8 < FP16
_OLLAMA_QUANT_ORDER = {
    "IQ": 0, "Q2": 1, "Q3": 2, "Q4": 3,
    "Q5": 4, "Q6": 5, "Q8": 6,
    "FP": 7, "BF": 8,
}


def _ollama_variant_sort_key(v: ModelVariant):
    """排序键：参数规模（未知放最后）→ 量化档 → 文件名。"""
    try:
        p = float(re.sub(r'[Bb]', '', v.params)) if v.params else 9999
    except ValueError:
        p = 9999
    q = 99
    for prefix, idx in _OLLAMA_QUANT_ORDER.items():
        if v.quant.startswith(prefix):
            q = idx
            break
    return (p, q, v.file)


def _fill_ollama_variant_size(v: ModelVariant, model_name: str, timeout: int) -> None:
    """补上 variant 的精确大小与展示名（取不到则标"大小未知"）。"""
    try:
        v.size = _ollama_tag_size(model_name, v.file, timeout=timeout)
        v.label = f"{v.file} · {format_size(v.size)}"
    except Exception:
        v.label = v.file + " · 大小未知"


def fetch_ollama_variants(
    model_name: str,
    *,
    with_sizes: bool = False,
    timeout: int = 15,
) -> list[ModelVariant]:
    """获取 Ollama 某个模型家族的所有 tag（版本/量化档）。

    - 先从 ollama.com/library/<model>/tags 拿 JSON 格式的 tag 列表
      （这个接口是纯数据，不依赖前端渲染，速度很快）
    - with_sizes=True 时，额外请求每个 tag 的 manifest 拿精确大小
      （慢，仅在用户需要下载时再单独取）
    """
    url = f"{OLLAMA_BASE}/library/{urllib.parse.quote(model_name)}/tags"
    text = _http_get(url, timeout=timeout)

    tags = _parse_ollama_tags(text, model_name)
    if not tags:
        return []

    variants: list[ModelVariant] = []
    for tag in tags:
        # 跳过云端专属 tag（无本地权重，不可下载）
        if "cloud" in tag.lower():
            continue
        variants.append(ModelVariant(
            id=f"ollama:{model_name}:{tag}",
            label=tag,   # 大小后面补
            size=0,      # 大小未知，下载时再拿
            quant=_detect_quant(tag),
            params=_detect_params(tag),
            source="ollama",
            repo=model_name,
            file=tag,
            family_id=f"ollama:{model_name}",
        ))

    if with_sizes:
        # 逐个拿 manifest 取大小（慢，慎用）
        for v in variants:
            _fill_ollama_variant_size(v, model_name, timeout)

    variants.sort(key=_ollama_variant_sort_key)
    return variants


def _ollama_tag_size(model_name: str, tag: str, *, timeout: int = 10) -> int:
    """通过 Ollama registry manifest 拿到某个 tag 的模型层总大小。"""
    manifest_url = (
        f"https://registry.ollama.ai/v2/library/"
        f"{urllib.parse.quote(model_name)}/manifests/{urllib.parse.quote(tag)}"
    )
    headers = {
        "User-Agent": _UA_OLLAMA,
        "Accept": "application/vnd.docker.distribution.manifest.v2+json,"
                  "application/vnd.oci.image.manifest.v1+json",
    }
    manifest = _http_get_json(manifest_url, timeout=timeout, headers=headers,
                              err_prefix="获取 Ollama manifest 失败")
    layers = manifest.get("layers") or []
    total = 0
    for layer in layers:
        if not isinstance(layer, dict):
            continue
        # Ollama manifest 的 layers 基本都是模型张量层，排除 config 层
        # （config 通常在 manifest.config 里，不在 layers）
        if "config" in str(layer.get("mediaType") or "").lower():
            continue
        total += int(layer.get("size") or 0)
    return total


# ======================================================================
# 在线搜索 —— Hugging Face（hf-mirror 国内镜像）
# ======================================================================
def _pick_recommended_variant(variants: list[ModelVariant], min_size_mb: float,
                              max_size_mb: float) -> ModelVariant | None:
    """选推荐档：优先 Q4_K_M，其次大小在范围内的最小档，最后取第一个。"""
    for v in variants:
        if "Q4_K_M" in v.quant.upper():
            return v
    for v in variants:
        if min_size_mb <= v.size_mb <= max_size_mb:
            return v
    return variants[0] if variants else None


def search_hf_models(
    query: str = "",
    *,
    min_size_mb: float = 100,
    max_size_mb: float = 8_000,
    limit: int = 20,
    timeout: int = 15,
) -> list[dict]:
    """【保留旧接口】从 Hugging Face 实时搜索可下载的 GGUF 模型。

    返回 list[dict]，每项与 MODEL_CATALOG 结构一致，可直接传给 download_model。
    注意：旧接口每个仓库只返回一个"推荐"版本（Q4_K_M）。
    """
    families = search_hf_families(query, limit=limit, timeout=timeout)
    results: list[dict] = []
    for fam in families:
        # 懒加载一个推荐版本
        try:
            variants = fetch_hf_variants(fam.repo, timeout=timeout)
        except SearchError:
            variants = []

        pick = _pick_recommended_variant(variants, min_size_mb, max_size_mb)
        if pick is None:
            continue
        # 推荐档若落在体积范围外则跳过（Q4_K_M 优先但可能过大/过小）
        if not min_size_mb <= pick.size_mb <= max_size_mb:
            continue

        results.append({
            "id": pick.id,
            "label": pick.label,
            "repo": pick.repo,
            "file": pick.file,
            "size": pick.size,
            "note": f"{fam.description or fam.name} · 来源：{pick.repo}",
            "source": "hf",
        })
        if len(results) >= limit:
            break
    return results


def _hf_family_from_repo(repo_info: dict, trusted_prefixes: tuple[str, ...]) -> ModelFamily:
    """把一个 HF API 仓库条目转成 ModelFamily。"""
    repo_id = repo_info.get("id", "")
    is_trusted = any(repo_id.startswith(p) for p in trusted_prefixes)
    pulls = int(repo_info.get("downloads", 0) or 0)
    tags = [str(t) for t in (repo_info.get("tags") or []) if isinstance(t, str)]

    # 展示名：去掉 -GGUF 后缀，更干净
    display_name = repo_id.split("/")[-1]
    display_name = re.sub(r'[-_]?GGUF$', '', display_name, flags=re.I)

    return ModelFamily(
        id=f"hf:{repo_id}",
        name=display_name,
        description=f"{'可信量化源' if is_trusted else '社区量化'} · {repo_id}",
        source="hf",
        pulls=pulls,
        tags=[t for t in tags if t and len(t) < 20][:6],
        repo=repo_id,
        extra={"is_trusted": is_trusted},
    )


def search_hf_families(
    query: str = "",
    *,
    limit: int = 30,
    timeout: int = 15,
) -> list[ModelFamily]:
    """从 Hugging Face 搜索 GGUF 模型家族（按下载量排序）。"""
    params = {
        "search": query or "gguf instruct",
        "filter": "gguf",
        "sort": "downloads",
        "direction": "-1",
        "limit": str(limit * 2),
    }
    url = f"{HF_API_BASE}/models?{urllib.parse.urlencode(params)}"
    data = _http_get_json(url, timeout=timeout, headers={"Accept": "application/json"},
                          err_prefix="HF 模型搜索失败")

    if not isinstance(data, list):
        msg = f"搜索返回格式异常：{type(data).__name__}"
        raise SearchError(msg)

    families: list[ModelFamily] = []
    trusted_prefixes = ("bartowski/", "QuantFactory/", "lmstudio-community/",
                        "Qwen/", "microsoft/", "meta-llama/",
                        "second-state/", "TheBloke/", "mradermacher/",
                        "SanctumAI/", "NousResearch/")

    for repo_info in data:
        if not repo_info.get("id", ""):
            continue
        families.append(_hf_family_from_repo(repo_info, trusted_prefixes))
        if len(families) >= limit:
            break

    return families


def _hf_variant_from_sibling(repo_id: str, fname: str, size: int) -> ModelVariant:
    """把一个 HF sibling 文件名转成 ModelVariant。"""
    quant = _detect_quant(fname)
    params = _detect_params(fname)

    label_parts = [Path(fname).stem]
    if size:
        label_parts.append(format_size(size))

    return ModelVariant(
        id=f"hf:{repo_id}:{fname}",
        label=" · ".join(label_parts),
        size=size,
        quant=quant,
        params=params,
        source="hf",
        repo=repo_id,
        file=fname,
        family_id=f"hf:{repo_id}",
    )


def fetch_hf_variants(
    repo_id: str,
    *,
    timeout: int = 15,
) -> list[ModelVariant]:
    """获取 HF 仓库里所有 GGUF 文件（返回所有量化档）。"""
    url = f"{HF_API_BASE}/models/{repo_id}"
    data = _http_get_json(url, timeout=timeout, headers={"Accept": "application/json"},
                          err_prefix=f"获取 HF 仓库文件列表失败 {repo_id}")

    siblings = data.get("siblings", []) if isinstance(data, dict) else []
    if not isinstance(siblings, list):
        return []

    variants: list[ModelVariant] = []
    for s in siblings:
        if not isinstance(s, dict):
            continue
        fname = s.get("rfilename", "")
        if not fname or not fname.lower().endswith(".gguf"):
            continue
        size = int(s.get("size") or 0)
        # 若 API 没给 size，用 HEAD 拿 Content-Length
        if size <= 0:
            furl = f"{MIRROR_BASE}/{repo_id}/resolve/main/{urllib.parse.quote(fname)}"
            size = _http_head_size(furl, timeout=min(timeout, 10))
        variants.append(_hf_variant_from_sibling(repo_id, fname, size))

    # 按大小排序
    variants.sort(key=lambda v: v.size if v.size > 0 else 10**15)
    return variants


# ======================================================================
# 本地模型发现（接口统一收口，2026-10-13）
# ----------------------------------------------------------------------
# 本区间原有的 _is_ollama_store / _load_manifest_file / _best_ollama_blob /
# _resolve_inproc_blob（runner 感知）/ _discover_ollama_models /
# _discover_gguf_files / discover_in_dir / discover_local_models 等实现
# 已全部移到 shared.gguf_store 单一事实源，并在文件顶部再导出。
# 禁止在此重新实现；公共名（discover_local_models/discover_in_dir 等）保持可用。
# ======================================================================



# ======================================================================
# 下载
# ======================================================================
class DownloadCancelledError(Exception):
    """用户取消下载。"""


def _resolve_total(resp, have: int, expected: int) -> int:
    """解析本次响应应写入的总字节数（含已续传部分）。"""
    try:
        total = int(resp.headers.get("Content-Length") or 0)
    except (TypeError, ValueError):
        total = 0
    if have > 0 and total > 0:
        return total + have
    if expected > 0 and total == 0:
        return expected
    return total


def _pump_stream(
    resp,
    part: Path,
    have: int,
    total: int,
    progress: Callable[[int, int], None] | None,
    should_cancel: Callable[[], bool] | None,
    err_prefix: str,
) -> int:
    """把响应体流式写入 part，返回累计字节数（支持取消与进度回调）。"""
    mode = "ab" if have > 0 else "wb"
    done = have
    try:
        with open(part, mode) as f:
            while True:
                if should_cancel and should_cancel():
                    raise DownloadCancelledError
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except DownloadCancelledError:
        raise
    except Exception as e:
        msg = f"{err_prefix}中断：{e}"
        raise RuntimeError(msg) from e
    finally:
        with contextlib.suppress(Exception):
            resp.close()
    return done


def _build_download_request(url: str, have: int,
                            headers: dict | None) -> urllib.request.Request:
    """构造下载请求（统一 UA；断点续传时带 Range 头）。"""
    hdrs = {"User-Agent": _UA_INSTALLER}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    if have > 0:
        req.add_header("Range", f"bytes={have}-")
    return req


def _open_for_download(req, *, timeout: int, err_prefix: str, url: str,
                       resume: bool):
    """打开下载连接；416 且为续传时返回 None（已下完），其余错误抛错。"""
    try:
        return _open_http(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 416 and resume:
            return None
        msg = f"{err_prefix}失败（HTTP {e.code}）：{url}"
        raise RuntimeError(msg) from e
    except urllib.error.URLError as e:
        msg = f"网络连接失败：{e.reason}"
        raise RuntimeError(msg) from e


def _already_complete(dest: Path, expected: int,
                      progress: Callable[[int, int], None] | None) -> bool:
    """目标文件已存在且大小达标时回调进度并返回 True。"""
    if not dest.is_file():
        return False
    have = dest.stat().st_size
    if expected > 0 and have != expected:
        return False
    if progress:
        progress(have, have or expected)
    return True


def _response_total(resp, expected: int) -> int:
    """全量 200 响应的总大小；缺失响应头时使用已知模型大小。"""
    try:
        total = int(resp.headers.get("Content-Length") or 0)
    except (TypeError, ValueError):
        total = 0
    return total or expected


def _finish_range_rejected(
    part: Path, dest: Path, have: int, expected: int,
    progress: Callable[[int, int], None] | None,
) -> Path:
    """416 仅在本地分片已达到已知大小时允许原子收尾。"""
    if expected > 0 and have != expected:
        msg = f"服务器拒绝续传范围，且本地分片长度 {have} != 预期 {expected}"
        raise RuntimeError(msg)
    os.replace(part, dest)
    if progress:
        progress(have, expected or have)
    return dest


def _verify_downloaded_size(done: int, total: int, expected: int) -> None:
    """最终字节数必须达到已知大小或响应长度，拒绝截断载荷。"""
    required = expected or total
    if required > 0 and done != required:
        msg = (
            f"下载不完整（{format_size(done)} / {format_size(required)}），"
            f"重新运行可从断点继续"
        )
        raise RuntimeError(msg)


def _stream_download(
    url: str,
    dest: Path,
    *,
    expected: int = 0,
    progress: Callable[[int, int], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
    timeout: int = 30,
    err_prefix: str = "下载",
    headers: dict | None = None,
) -> Path:
    """流式下载 url 到 dest：断点续传 + 进度回调 + 原子改名。

    - 已存在且大小达标 → 直接返回，不重复下载
    - .part 断点续传（带 Range 头）
    - should_cancel() 为真时抛 DownloadCancelledError
    """
    if _already_complete(dest, expected, progress):
        return dest

    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.is_file() else 0
    req = _build_download_request(url, have, headers)

    resp = _open_for_download(req, timeout=timeout, err_prefix=err_prefix,
                              url=url, resume=have > 0)
    if resp is None:
        return _finish_range_rejected(part, dest, have, expected, progress)

    status = int(getattr(resp, "status", getattr(resp, "code", 200)) or 200)
    resumed = have > 0 and status == 206
    if have > 0 and not resumed:
        # 服务器忽略 Range 返回 200：必须重写，不能把完整响应追加到旧前缀后。
        have = 0
    total = _resolve_total(resp, have, expected) if resumed else _response_total(resp, expected)
    done = _pump_stream(
        resp, part, have, total, progress, should_cancel, err_prefix,
    )

    _verify_downloaded_size(done, total, expected)

    os.replace(part, dest)
    if progress:
        progress(done, done)
    return dest


def _is_model_layer(layer: dict) -> bool:
    media_type = str(layer.get("mediaType") or "").lower()
    return ("model" in media_type or "gguf" in media_type
            or "image.layer" in media_type)


def _layer_digest_size(layer: object) -> tuple[str, int] | None:
    """取 layer 的 (digest, size)；非 sha256 层或非 dict 返回 None。"""
    if not isinstance(layer, dict):
        return None
    digest = str(layer.get("digest") or "")
    if not digest.startswith("sha256:"):
        return None
    return digest, int(layer.get("size") or 0)


def _pick_ollama_model_layer(layers: list) -> dict | None:
    """从 manifest layers 里选最大的模型层（优先 model/gguf/image.layer）。"""
    best_layer, best_size = None, -1
    for layer in layers:
        info = _layer_digest_size(layer)
        if info is None or not _is_model_layer(layer):
            continue
        if info[1] > best_size:
            best_layer, best_size = layer, info[1]
    if best_layer is not None:
        return best_layer

    # 退而求其次：最大的 sha256 层
    for layer in layers:
        info = _layer_digest_size(layer)
        if info is not None and info[1] > best_size:
            best_layer, best_size = layer, info[1]
    return best_layer


def _fetch_ollama_manifest_layer(model_name: str, tag: str, timeout: int) -> dict | None:
    """GET Ollama manifest 并返回最大的模型层（无则 None）。"""
    manifest_url = (
        f"https://registry.ollama.ai/v2/library/"
        f"{urllib.parse.quote(model_name)}/manifests/{urllib.parse.quote(tag)}"
    )
    headers = {
        "Accept": "application/vnd.docker.distribution.manifest.v2+json,"
                  "application/vnd.oci.image.manifest.v1+json",
    }
    try:
        manifest = _http_get_json(manifest_url, timeout=timeout, headers=headers,
                                  err_prefix="获取 Ollama manifest 失败")
    except SearchError as e:
        msg = f"获取 Ollama manifest 失败：{e}"
        raise RuntimeError(msg) from e
    return _pick_ollama_model_layer(manifest.get("layers") or [])


def _safe_download_dest(dest_dir: Path, filename: object) -> Path:
    """远端清单文件名只能作为目标目录内的单级文件名。"""
    name = str(filename or "")
    if not name or name in {".", ".."} or "/" in name or "\\" in name or "\x00" in name:
        msg = f"非法模型文件名: {name!r}"
        raise RuntimeError(msg)
    dest = (dest_dir / name).resolve()
    root = dest_dir.resolve()
    if dest.parent != root:
        msg = f"非法模型文件名: {name!r}"
        raise RuntimeError(msg)
    return dest


def download_model(
    item: dict,
    dest_dir: Path | None = None,
    progress: Callable[[int, int], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
    timeout: int = 30,
) -> Path:
    """下载模型到 dest_dir（默认 default_models_dir()），返回最终文件路径。

    - 流式写入 .part 临时文件，完成后 os.replace 原子改名
    - 支持断点续传：已存在的 .part 会带 Range 头继续
    - progress(已下载字节, 总字节) 逐步回调
    - should_cancel() 返回 True 时抛 DownloadCancelledError
    - 已存在完整文件直接返回，不重复下载
    """
    dest_dir = Path(dest_dir) if dest_dir else default_models_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)

    # 根据 source 选择下载方式
    if item.get("source", "hf") == "ollama":
        # Ollama 模型：从 registry.ollama.ai 下载最大的 GGUF layer blob
        return _download_ollama_model(item, dest_dir, progress, should_cancel, timeout)

    # HF 直链下载
    return _stream_download(
        download_url(item),
        _safe_download_dest(dest_dir, item.get("file")),
        expected=int(item.get("size") or 0),
        progress=progress,
        should_cancel=should_cancel,
        timeout=timeout,
        err_prefix="下载",
    )


def _download_ollama_model(
    item: dict,
    dest_dir: Path,
    progress: Callable[[int, int], None] | None,
    should_cancel: Callable[[], bool] | None,
    timeout: int,
) -> Path:
    """从 Ollama registry 下载模型（取 manifest 中最大的 GGUF layer）。

    Ollama 模型的 GGUF blob 可以直接从 registry.ollama.ai/v2 下载。
    流程：GET manifest → 找最大的 application/vnd.ollama.image.model layer
         → GET blob（支持 Range 断点续传）。
    """
    model_name = item.get("repo") or item.get("model", "")
    tag = item.get("file") or item.get("tag", "latest")
    if not model_name:
        msg = "Ollama 模型缺少名称"
        raise RuntimeError(msg)

    best_layer = _fetch_ollama_manifest_layer(model_name, tag, timeout)
    if best_layer is None:
        msg = "Ollama manifest 中未找到模型层"
        raise RuntimeError(msg)

    digest = best_layer["digest"]  # sha256:xxx
    blob_url = (
        f"https://registry.ollama.ai/v2/library/"
        f"{urllib.parse.quote(model_name)}/blobs/{urllib.parse.quote(digest)}"
    )

    # 输出文件名：<model>-<tag>.gguf
    safe_tag = tag.replace(":", "_").replace("/", "_")
    dest = dest_dir / f"{model_name.replace('/', '_')}-{safe_tag}.gguf"

    return _stream_download(
        blob_url,
        dest,
        expected=int(best_layer.get("size") or 0),
        progress=progress,
        should_cancel=should_cancel,
        timeout=timeout,
        err_prefix="Ollama 下载",
    )
