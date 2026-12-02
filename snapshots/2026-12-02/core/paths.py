"""路径管理子系统 V2 —— 统一根目录检测、项目路径解析、路径安全验证与磁盘监控。

设计目标：
1. 向后兼容：所有 V1 常量与 ensure_path() 完全保留
2. 项目路径解析：按 project_id 自动定位项目内部标准目录结构
3. 路径安全验证：写入前检查权限、磁盘空间、路径穿越
4. 路径发现：按类型/时间/大小过滤查找文件
5. 磁盘监控：监控数据目录剩余空间，防止写满导致系统崩溃

使用方式：
    # V1 兼容（直接导入常量）
    from core.paths import BASE_DIR, DATA_DIR, ensure_path

    # V2 增强（项目路径解析）
    from core.paths import ProjectPathResolver, PathManager
    resolver = ProjectPathResolver()
    outline_dir = resolver.get_overall_outline_dir("project_123")
    chapter_dir = resolver.get_chapter_dir("project_123", chapter_index=1)
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import threading
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

# =============================================================================
# V1 兼容层 —— 基础目录检测与常量定义（完全保留原始行为）
# =============================================================================


def _detect_base_dir() -> Path:
    """统一运行根目录。

    源码/启动器模式优先使用 XIAOXI_PROJECT_ROOT；PyInstaller 单文件模式使用 exe 所在目录，
    避免数据、日志和一次性状态落到临时解包目录。
    """
    env_root = os.getenv("XIAOXI_PROJECT_ROOT")
    if env_root:
        return Path(env_root).expanduser().resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


BASE_DIR: Path = _detect_base_dir()
NOVEL_PROJECTS_DIR: Path = Path(os.getenv("XIAOXI_NOVEL_PROJECTS_DIR", BASE_DIR / "novel_projects"))
KNOWLEDGE_BASE_DIR: Path = BASE_DIR / "knowledge_base"
DEFAULT_SAVE_DIR: Path = Path(os.getenv("XIAOXI_DEFAULT_SAVE_DIR", Path.home() / "Xiaoxi_Archive"))

DATA_DIR: Path = BASE_DIR / "data"
DATA_ACTIVE_DIR: Path = DATA_DIR / "active"
DATA_ARCHIVE_DIR: Path = DATA_DIR / "archive"
DATA_TEMP_DIR: Path = DATA_DIR / "temp"
DATA_CONFIG_DIR: Path = DATA_DIR / "config"
DB_DIR: Path = DATA_DIR / "db"

NOVEL_WORKS_DIR: Path = DEFAULT_SAVE_DIR / "Novels"
OUTLINES_DIR: Path = DEFAULT_SAVE_DIR / "Outlines"
RESEARCH_DIR: Path = DEFAULT_SAVE_DIR / "Research"
EXPERIENCE_DB_DIR: Path = KNOWLEDGE_BASE_DIR / "experience_db"
TOPIC_STORAGE_DIR: Path = DATA_CONFIG_DIR / "topics"
CURRENT_TOPIC_META: Path = DATA_CONFIG_DIR / "current_topic.txt"

LOGS_DIR: Path = BASE_DIR / "logs"
PLUGINS_DIR: Path = BASE_DIR / "plugins"
TASK_TRACKING_DIR: Path = BASE_DIR / "task_tracking"
DISK_CACHE_DIR: Path = TASK_TRACKING_DIR / "disk_cache"
VECTOR_DB_DIR: Path = KNOWLEDGE_BASE_DIR / "vector_db"
REASONING_LOGS_DIR: Path = BASE_DIR / "reasoning_logs"
WORLD_STATES_DIR: Path = BASE_DIR / "world_states"
CHAPTER_CARDS_DIR: Path = TASK_TRACKING_DIR / "chapter_cards"
PERMANENT_RULES_DB: Path = KNOWLEDGE_BASE_DIR / "permanent_rules.db"

# Prompt 模板目录（2026-10-17 从 config 下沉至此纯 stdlib 叶子，断 config↔prompt_manager 静态环；config re-export 保兼容）
# 🌟 智能探测 prompt_templates 目录，完美兼容放在 core/ 下或根目录下的情况
_base_dir_str = str(BASE_DIR)
_core_prompt_dir = os.path.join(_base_dir_str, "core", "prompt_templates")
_root_prompt_dir = os.path.join(_base_dir_str, "prompt_templates")

# 优先使用 core 下的目录，如果 core 下不存在，再回退到根目录
PROMPT_TEMPLATES_DIR: str = _core_prompt_dir if os.path.isdir(_core_prompt_dir) else _root_prompt_dir

if not os.path.isdir(PROMPT_TEMPLATES_DIR):
    os.makedirs(PROMPT_TEMPLATES_DIR, exist_ok=True)


def ensure_path(p: str | Path) -> Path:
    """确保路径的父目录存在，若创建失败则静默返回路径（不抛异常）。

    在受限制的环境中（如容器、虚拟化沙箱），目录可能已存在但无写权限，
    此时 mkdir 会抛 PermissionError。本函数捕获此类异常，保证模块导入不中断。
    """
    path = Path(p)
    parent = path.parent if path.suffix else path
    try:
        if not parent.exists():
            parent.mkdir(parents=True, exist_ok=True)
    except (PermissionError, OSError) as e:
        print(f"Warning: Exception handled: {e}")
    return path


# =============================================================================
# V1 兼容 —— 路径安全基础工具（唯一权威实现；path_utils re-export，权威路径引擎直用）
# =============================================================================

_ILLEGAL_WIN_CHARS_PATTERN = re.compile(r'[\/\\\:\*\?\"\<\>\|]')
_MULTIPLE_SPACES_PATTERN = re.compile(r'\s+')


def sanitize_path(name: str, *, max_len: int = 200) -> str:
    """将任意字符串转化为安全的文件或目录名称。"""
    if not isinstance(name, str):
        msg = f"name 必须是 str，实际为 {type(name)!r}"
        raise TypeError(msg)
    sanitized = _ILLEGAL_WIN_CHARS_PATTERN.sub('_', name)
    sanitized = _MULTIPLE_SPACES_PATTERN.sub(' ', sanitized).strip()
    if len(sanitized) > max_len:
        sanitized = sanitized[:max_len].rstrip()
    return sanitized or "unnamed"


def safe_join(base: str | os.PathLike, *paths: str) -> str:
    """在 base 下安全地拼接若干子路径，防止路径穿越。"""
    base_path = Path(base).expanduser().resolve()
    if not base_path.is_absolute():
        msg = f"base 必须是绝对路径，实际为 {base!r}"
        raise ValueError(msg)
    safe_components: list[str] = [sanitize_path(p) for p in paths]
    joined_path = base_path.joinpath(*safe_components).resolve()
    try:
        joined_path.relative_to(base_path)
    except Exception:
        msg = f"拼接后路径超出基目录范围！base={base_path}, result={joined_path}"
        raise ValueError(msg) from None
    return str(joined_path)


def ensure_dir(path: str | os.PathLike, *, exist_ok: bool = True) -> str:
    """确保 path 所指向的目录存在（递归创建），并返回其字符串路径。"""
    p = Path(path).expanduser().resolve()
    p.mkdir(parents=True, exist_ok=exist_ok)
    return str(p)


# =============================================================================
# V2 新增 —— 路径验证工具
# =============================================================================


class PathValidator:
    """路径安全验证工具集 —— 写入前检查权限、空间、穿越风险。"""

    @staticmethod
    def is_writable(path: str | Path) -> bool:
        """检查路径所在目录是否可写（文件不存在时检查父目录）。"""
        p = Path(path).resolve()
        check_dir = p.parent if p.suffix else p
        if not check_dir.exists():
            return False
        try:
            test_file = check_dir / ".write_test_tmp"
            test_file.write_text("", encoding="utf-8")
            test_file.unlink()
            return True
        except (PermissionError, OSError):
            return False

    @staticmethod
    def is_readable(path: str | Path) -> bool:
        """检查路径是否可读。"""
        p = Path(path).resolve()
        try:
            if p.is_file():
                with open(p, "rb"):
                    return True
            elif p.is_dir():
                next(iter(p.iterdir()), None)
                return True
            return False
        except (PermissionError, OSError):
            return False

    @staticmethod
    def check_traversal(base: str | Path, target: str | Path) -> bool:
        """检查 target 是否在 base 范围内（防止路径穿越）。"""
        try:
            base_resolved = Path(base).resolve()
            target_resolved = Path(target).resolve()
            target_resolved.relative_to(base_resolved)
            return True
        except (ValueError, RuntimeError):
            return False

    @staticmethod
    def get_disk_usage(path: str | Path) -> dict[str, int | float]:
        """获取路径所在磁盘的用量信息。

        Returns:
            {"total": int, "used": int, "free": int, "percent": float}
        """
        p = Path(path).resolve()
        # 找到存在的目录（如果是文件或不存在，向上查找）
        while not p.exists() and p.parent != p:
            p = p.parent
        if not p.exists():
            p = Path()
        try:
            stat = shutil.disk_usage(str(p))
            return {
                "total": stat.total,
                "used": stat.used,
                "free": stat.free,
                "percent": round(stat.used / stat.total * 100, 2) if stat.total else 0.0,
            }
        except Exception:
            return {"total": -1, "used": -1, "free": -1, "percent": -1.0}

    @staticmethod
    def has_enough_space(path: str | Path, required_bytes: int, min_free_ratio: float = 0.05) -> bool:
        """检查路径所在磁盘是否有足够剩余空间。

        Args:
            required_bytes: 需要的字节数
            min_free_ratio: 最小空闲比例（默认保留 5%）
        """
        usage = PathValidator.get_disk_usage(path)
        if usage["free"] < 0:
            return False
        safe_free = int(usage["free"] * (1 - min_free_ratio))
        return safe_free >= required_bytes


# =============================================================================
# V2 新增 —— 项目路径解析器
# =============================================================================


class ProjectPathResolver:
    """项目路径解析器 —— 按 project_id 定位项目内部的标准目录结构。

    项目内部结构约定：
        novel_projects/<project_id>/
            01_大纲/
                overall/          — 总体大纲
                chapter_01/       — 第1章大纲
                chapter_02/
                ...
            02_正文/
            03_设定/
            04_素材/
            05_日志/
            project_meta.json
    """

    # 标准子目录名（与旧版保持一致）
    OUTLINE_SUBDIR = "01_大纲"
    BODY_SUBDIR = "02_正文"
    SETTING_SUBDIR = "03_设定"
    MATERIAL_SUBDIR = "04_素材"
    LOGS_SUBDIR = "05_日志"

    def __init__(self, novel_projects_dir: str | Path | None = None):
        self.root = Path(novel_projects_dir) if novel_projects_dir else NOVEL_PROJECTS_DIR
        self._lock = threading.Lock()

    def _project_root(self, project_id: str) -> Path:
        """获取项目根目录（不创建）。"""
        if not project_id or not isinstance(project_id, str):
            msg = "project_id 必须为非空字符串"
            raise ValueError(msg)
        return (self.root / project_id).resolve()

    def get_project_dir(self, project_id: str, *, auto_create: bool = True) -> Path:
        """获取项目根目录，可选自动创建。"""
        path = self._project_root(project_id)
        if auto_create:
            with self._lock:
                path.mkdir(parents=True, exist_ok=True)
        return path

    def get_overall_outline_dir(self, project_id: str, *, auto_create: bool = True) -> Path:
        """总体大纲目录。"""
        path = self._project_root(project_id) / self.OUTLINE_SUBDIR / "overall"
        if auto_create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def get_chapter_outline_dir(self, project_id: str, chapter_index: int, *, auto_create: bool = True) -> Path:
        """单章大纲目录（chapter_index 从 1 开始）。"""
        if not isinstance(chapter_index, int) or chapter_index < 1:
            msg = "chapter_index 必须为正整数"
            raise ValueError(msg)
        path = (
            self._project_root(project_id)
            / self.OUTLINE_SUBDIR
            / f"chapter_{chapter_index:02d}"
        )
        if auto_create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def get_body_dir(self, project_id: str, *, auto_create: bool = True) -> Path:
        """正文存储目录。"""
        path = self._project_root(project_id) / self.BODY_SUBDIR
        if auto_create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def get_chapter_body_path(self, project_id: str, chapter_index: int) -> Path:
        """单章正文文件路径（自动定位到正文目录）。"""
        body_dir = self.get_body_dir(project_id, auto_create=True)
        return body_dir / f"chapter_{chapter_index:02d}.md"

    def get_setting_dir(self, project_id: str, *, auto_create: bool = True) -> Path:
        """设定卡存储目录。"""
        path = self._project_root(project_id) / self.SETTING_SUBDIR
        if auto_create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def get_material_dir(self, project_id: str, *, auto_create: bool = True) -> Path:
        """素材存储目录。"""
        path = self._project_root(project_id) / self.MATERIAL_SUBDIR
        if auto_create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def get_project_logs_dir(self, project_id: str, *, auto_create: bool = True) -> Path:
        """项目级日志目录。"""
        path = self._project_root(project_id) / self.LOGS_SUBDIR
        if auto_create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def get_meta_path(self, project_id: str) -> Path:
        """项目元数据文件路径。"""
        return self._project_root(project_id) / "project_meta.json"

    def list_chapters(self, project_id: str) -> list[int]:
        """列出项目中已有大纲的章节索引（按数字排序）。"""
        outline_dir = self._project_root(project_id) / self.OUTLINE_SUBDIR
        if not outline_dir.exists():
            return []
        indices = []
        for subdir in outline_dir.iterdir():
            if subdir.is_dir() and subdir.name.startswith("chapter_"):
                try:
                    idx = int(subdir.name.replace("chapter_", ""))
                    indices.append(idx)
                except ValueError:
                    continue
        return sorted(indices)

    def get_next_chapter_index(self, project_id: str) -> int:
        """获取下一个可用的章节索引。"""
        existing = self.list_chapters(project_id)
        return (existing[-1] + 1) if existing else 1

    def project_exists(self, project_id: str) -> bool:
        """检查项目目录是否存在。"""
        return self._project_root(project_id).exists()

    def list_projects(self) -> list[str]:
        """列出所有项目 ID。"""
        if not self.root.exists():
            return []
        return [p.name for p in self.root.iterdir() if p.is_dir()]

    def delete_project(self, project_id: str, *, confirm: bool = False) -> bool:
        """删除整个项目目录（需要显式确认）。"""
        if not confirm:
            return False
        path = self._project_root(project_id)
        if not path.exists():
            return False
        try:
            shutil.rmtree(path)
            return True
        except Exception:
            return False


# =============================================================================
# V2 新增 —— 文件发现器
# =============================================================================


def is_dir_writable(dir_path: str | Path) -> bool:
    """探测目录是否可写（写入临时文件后立即删除）。"""
    test_file = os.path.join(str(dir_path), "_health_check_test.tmp")
    try:
        with open(test_file, "w") as f:
            f.write("test")
        os.remove(test_file)
        return True
    except Exception:
        return False


def resolve_self_awareness_dir(data_dir: str | Path | None = None) -> Path:
    """解析并确保 self_awareness 数据目录存在（默认 DATA_DIR/self_awareness）。"""
    resolved = Path(data_dir) if data_dir is not None else DATA_DIR / "self_awareness"
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def write_current_topic(topic: str) -> bool:
    """原子写入当前活跃话题文件（空话题返回 False）。"""
    if not topic:
        return False
    tmp_path = str(CURRENT_TOPIC_META) + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(topic.strip())
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, str(CURRENT_TOPIC_META))
    return True


def iter_matching_files(
    root: Path,
    *,
    pattern: str = "*",
    extensions: list[str] | None = None,
    min_size: int | None = None,
    max_size: int | None = None,
    modified_after: datetime | None = None,
    modified_before: datetime | None = None,
    recursive: bool = True,
) -> Iterator[Path]:
    """遍历 root 下符合过滤条件的文件（extensions/大小/修改时间）。"""
    search_root = root / "**" if recursive else root
    for path in search_root.glob(pattern):
        if not path.is_file():
            continue
        if extensions and path.suffix.lower() not in [e.lower() for e in extensions]:
            continue
        try:
            stat = path.stat()
            if min_size is not None and stat.st_size < min_size:
                continue
            if max_size is not None and stat.st_size > max_size:
                continue
            mtime = datetime.fromtimestamp(stat.st_mtime)
            if modified_after is not None and mtime < modified_after:
                continue
            if modified_before is not None and mtime > modified_before:
                continue
        except (OSError, ValueError):
            continue
        yield path


class FileFinder:
    """文件发现器 —— 按类型/时间/大小/名称模式过滤查找文件。"""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def find(
        self,
        *,
        pattern: str = "*",
        extensions: list[str] | None = None,
        min_size: int | None = None,
        max_size: int | None = None,
        modified_after: datetime | None = None,
        modified_before: datetime | None = None,
        recursive: bool = True,
    ) -> Iterator[Path]:
        """查找符合条件的文件。

        Args:
            pattern: glob 模式（如 "*.json"）
            extensions: 扩展名过滤（如 [".json", ".md"]）
            min_size: 最小文件大小（字节）
            max_size: 最大文件大小（字节）
            modified_after: 只返回在此时间之后修改的文件
            modified_before: 只返回在此时间之前修改的文件
            recursive: 是否递归子目录
        """
        yield from iter_matching_files(
            self.root,
            pattern=pattern,
            extensions=extensions,
            min_size=min_size,
            max_size=max_size,
            modified_after=modified_after,
            modified_before=modified_before,
            recursive=recursive,
        )

    def find_latest(
        self,
        *,
        pattern: str = "*",
        extensions: list[str] | None = None,
        recursive: bool = True,
    ) -> Path | None:
        """查找最新修改的文件。"""
        latest: Path | None = None
        latest_mtime = 0.0
        for path in self.find(
            pattern=pattern, extensions=extensions, recursive=recursive
        ):
            try:
                mtime = path.stat().st_mtime
                if mtime > latest_mtime:
                    latest_mtime = mtime
                    latest = path
            except OSError:
                continue
        return latest

    def find_older_than(
        self,
        days: int,
        *,
        pattern: str = "*",
        recursive: bool = True,
    ) -> list[Path]:
        """查找修改时间超过指定天数的文件。"""
        cutoff = datetime.now() - timedelta(days=days)
        return list(self.find(pattern=pattern, modified_before=cutoff, recursive=recursive))


# =============================================================================
# V2 新增 —— 路径管理器（统一入口）
# =============================================================================


class PathManager:
    """路径管理器 —— 统一入口，聚合路径解析、验证、发现能力。

    典型使用方式：
        pm = PathManager()
        pm.validator.is_writable("some/path")
        pm.resolver.get_project_dir("my_project")
        pm.finder.find(extensions=[".json"])
        pm.check_space(DATA_DIR, required_mb=100)
    """

    def __init__(self, novel_projects_dir: str | Path | None = None):
        self.resolver = ProjectPathResolver(novel_projects_dir)
        self.validator = PathValidator()
        self.finder = FileFinder(BASE_DIR)

    # -- 便捷方法 --------------------------------------------------------------

    def check_space(self, path: str | Path, required_mb: float) -> tuple[bool, str]:
        """检查路径是否有足够空间。

        Returns:
            (是否足够, 信息描述)
        """
        required_bytes = int(required_mb * 1024 * 1024)
        usage = self.validator.get_disk_usage(path)
        if usage["free"] < 0:
            return False, "无法获取磁盘用量信息"
        has_space = self.validator.has_enough_space(path, required_bytes)
        free_mb = usage["free"] / (1024 * 1024)
        msg = f"磁盘剩余 {free_mb:.1f} MB，需要 {required_mb:.1f} MB"
        return has_space, msg

    def ensure_all_standard_dirs(self) -> list[Path]:
        """确保所有标准系统目录存在。返回创建/确认的目录列表。"""
        dirs = [
            DATA_DIR, DATA_ACTIVE_DIR, DATA_ARCHIVE_DIR, DATA_TEMP_DIR,
            DATA_CONFIG_DIR, DB_DIR, LOGS_DIR, PLUGINS_DIR, TASK_TRACKING_DIR,
            DISK_CACHE_DIR, KNOWLEDGE_BASE_DIR, EXPERIENCE_DB_DIR, VECTOR_DB_DIR,
            REASONING_LOGS_DIR, WORLD_STATES_DIR, CHAPTER_CARDS_DIR,
        ]
        ensured = []
        for d in dirs:
            try:
                d.mkdir(parents=True, exist_ok=True)
                ensured.append(d)
            except (PermissionError, OSError) as e:
                print(f"Warning: Exception handled: {e}")
        return ensured

    def get_dir_size(self, path: str | Path) -> int:
        """递归计算目录总大小（字节）。"""
        total = 0
        p = Path(path)
        if p.is_file():
            try:
                return p.stat().st_size
            except OSError:
                return 0
        if not p.is_dir():
            return 0
        try:
            for entry in p.rglob("*"):
                if entry.is_file():
                    try:
                        total += entry.stat().st_size
                    except OSError:
                        continue
        except (PermissionError, OSError) as e:
            print(f"Warning: Exception handled: {e}")
        return total

    def cleanup_temp(self, max_age_days: int = 7) -> dict[str, int | list[str]]:
        """清理超过指定天数的临时文件。

        Returns:
            {"deleted_count": int, "deleted_files": List[str], "freed_bytes": int}
        """
        if not DATA_TEMP_DIR.exists():
            return {"deleted_count": 0, "deleted_files": [], "freed_bytes": 0}

        cutoff = datetime.now() - timedelta(days=max_age_days)
        deleted_count = 0
        deleted_files: list[str] = []
        freed_bytes = 0

        for path in FileFinder(DATA_TEMP_DIR).find(modified_before=cutoff):
            try:
                size = path.stat().st_size
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    shutil.rmtree(path)
                deleted_count += 1
                deleted_files.append(str(path))
                freed_bytes += size
            except (PermissionError, OSError):
                continue

        return {
            "deleted_count": deleted_count,
            "deleted_files": deleted_files,
            "freed_bytes": freed_bytes,
        }


# =============================================================================
# 向后兼容导出
# =============================================================================

__all__ = [
    # V1 常量
    "BASE_DIR",
    "CHAPTER_CARDS_DIR",
    "CURRENT_TOPIC_META",
    "DATA_ACTIVE_DIR",
    "DATA_ARCHIVE_DIR",
    "DATA_CONFIG_DIR",
    "DATA_DIR",
    "DATA_TEMP_DIR",
    "DB_DIR",
    "DEFAULT_SAVE_DIR",
    "DISK_CACHE_DIR",
    "EXPERIENCE_DB_DIR",
    "KNOWLEDGE_BASE_DIR",
    "LOGS_DIR",
    "NOVEL_PROJECTS_DIR",
    "NOVEL_WORKS_DIR",
    "OUTLINES_DIR",
    "PERMANENT_RULES_DB",
    "PLUGINS_DIR",
    "PROMPT_TEMPLATES_DIR",
    "REASONING_LOGS_DIR",
    "RESEARCH_DIR",
    "TASK_TRACKING_DIR",
    "TOPIC_STORAGE_DIR",
    "VECTOR_DB_DIR",
    "WORLD_STATES_DIR",
    "FileFinder",
    "PathManager",
    # V2 新增
    "PathValidator",
    "ProjectPathResolver",
    "ensure_dir",
    "ensure_path",
    "safe_join",
    "sanitize_path",
]
