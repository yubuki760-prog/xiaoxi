#!/usr/bin/env python3
"""会话协调状态机与持久化（stdlib，无后台进程、无 LLM、无网络）。

普通会话只用 start/finish；并行、接管、共享资产或文档权威冲突时才使用
claim/reconcile/override/decide。所有状态位于 test_output/session_control，
也可用 XIAOXI_SESSION_CONTROL_HOME 隔离测试。
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import random
import re
import string
import sys
import threading
import time
from collections.abc import Generator
from contextlib import AbstractContextManager, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

SCHEMA = "session/1.0"
EXIT_OK = 0
EXIT_BAD_ARGUMENT = 2
EXIT_CLAIM_CONFLICT = 3
EXIT_SESSION_NOT_FOUND = 4
EXIT_BASELINE_MISSING = 5
EXIT_REVISION_CONFLICT = 6
EXIT_STORAGE = 7
EXIT_AUTHORITY_CONFLICT = 8
TERMINAL_STATUSES = {"done", "stopped", "merged", "recovered"}
SHARED_ASSETS = (
    "tools/run_regression_gate.py",
    "tests/.regression_asset_fingerprint_baseline.json",
    "tests/regression_manifests",
    "tests/regression_fingerprints",
    "code_fix_report/code_quality_baseline.json",
    "code_fix_report/code_quality_baseline.d",
    "code_fix_report/file_size_baseline.json",
    "code_fix_report/file_size_baseline.d",
    "core/config_defaults.json",
    "backup_files/core_fortress/integrity_baseline.json",
    "backup_files/core_fortress/protection_history.json",
    "docs/module_cards",
)
_THREAD_LOCKS: dict[str, threading.RLock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()
_LOCK_STATE = threading.local()

SECRET_PATTERNS = (
    re.compile(r"authorization\s*:\s*bearer\s+\S+", re.I),
    re.compile(r"(?:api[_-]?key|access[_-]?token|secret|password)\s*[=:]\s*\S+", re.I),
    re.compile(r"sk-[A-Za-z0-9_-]{12,}"),
    re.compile(r"cookie\s*:\s*\S+", re.I),
)


class ControlError(RuntimeError):
    def __init__(self, message: str, code: int = EXIT_BAD_ARGUMENT,
                 details: dict[str, Any] | None = None, next_action: str | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or {}
        self.next_action = next_action or "先读 CURRENT.md、相关 session 与本命令错误详情；重读后再继续。"


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _id(prefix: str) -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    safe_prefix = re.sub(r"[^A-Za-z0-9_.-]+", "-", prefix).strip(".-_")[:32] or "task"
    return f"{safe_prefix}-{stamp}-{suffix}"


def _safe_text(value: str | None, field: str = "text", limit: int = 1000) -> str:
    text = (value or "").strip()
    if len(text) > limit:
        msg = f"{field} 超过 {limit} 字；台账只存简短下一步/原因，不存聊天全文或正文"
        raise ControlError(msg)
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            msg = f"{field} 疑似包含密钥/认证信息；禁止写入会话台账"
            raise ControlError(msg)
    if any(ord(char) < 32 and char not in "\t" for char in text):
        msg = f"{field} 含非法控制字符"
        raise ControlError(msg)
    return text


def _session_id(raw: str | None) -> str:
    value = (raw or os.environ.get("XIAOXI_SESSION_ID") or "").strip()
    if not value:
        return ""
    if len(value) > 120 or value in {".", ".."} or "/" in value or "\\" in value \
            or any(ord(char) < 32 for char in value):
        msg = "session_id 非法：只能是文件名安全的 1–120 字标识"
        raise ControlError(msg)
    return value


def _load_ledger():
    path = Path(__file__).resolve().parent / "change_ledger.py"
    spec = importlib.util.spec_from_file_location("_sessionctl_change_ledger", path)
    if spec is None or spec.loader is None:
        msg = "change_ledger 不可用；请人工记录 base_snapshot，恢复后补录"
        raise ControlError(msg, EXIT_STORAGE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ControlStore:
    def __init__(self, home: Path | str | None = None, project_root: Path | str | None = None,
                 stale_seconds: int = 1800):
        self.root = Path(project_root or Path(__file__).resolve().parent.parent).resolve()
        if not self.root.is_dir():
            msg = f"项目根不存在或不是目录: {self.root}"
            raise ControlError(msg)
        self.home = Path(home or os.environ.get("XIAOXI_SESSION_CONTROL_HOME")
                         or self.root / "test_output" / "session_control")
        self.sessions_dir = self.home / "sessions"
        self.claims_dir = self.home / "claims" / "files"
        self.locks_dir = self.home / "claims" / "lock"
        self.reconciliation_dir = self.home / "reconciliation"
        self.metrics_path = self.home / "metrics.jsonl"
        for directory in (self.sessions_dir, self.claims_dir, self.locks_dir,
                          self.reconciliation_dir, self.home / "archive"):
            directory.mkdir(parents=True, exist_ok=True)
        self.stale_seconds = stale_seconds
        self.documents_path = self.home / "documents.json"
        self.decisions_path = self.home / "decisions.jsonl"
        self.overrides_path = self.home / "overrides.jsonl"
        self.events_path = self.home / "claim_events.jsonl"
        try:
            self.documents = self._read_documents()
        except ControlError:
            self.documents = {}

    # ---------- 基础存储与路径 ----------
    def normalize_path(self, raw: str) -> str:
        text = (raw or "").strip()
        if not text or "\x00" in text:
            msg = "路径为空或含 NUL"
            raise ControlError(msg)
        candidate = Path(text.replace("\\", "/"))
        if candidate.is_absolute():
            msg = f"拒绝绝对路径: {raw}；请使用项目根内相对路径"
            raise ControlError(msg)
        resolved = (self.root / candidate).resolve()
        try:
            resolved.relative_to(self.root)
        except ValueError as exc:
            msg = f"路径越出项目根或链接指向外部: {raw}"
            raise ControlError(msg) from exc
        return str(resolved.relative_to(self.root)).replace("\\", "/")

    @staticmethod
    def _key(path: str) -> str:
        return hashlib.sha256(path.casefold().encode("utf-8")).hexdigest()[:24]

    @staticmethod
    def _claim_key(path: str, section: str = "") -> str:
        raw = path.casefold() + ("\0" + section.casefold() if section else "")
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def _claim_path(self, path: str, section: str = "") -> Path:
        return self.claims_dir / f"{self._claim_key(path, section)}.json"

    def _session_path(self, session_id: str) -> Path:
        return self.sessions_dir / f"{_session_id(session_id)}.json"

    def _home_relative(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.home)).replace("\\", "/")
        except ValueError:
            return path.name

    @contextmanager
    def _lock(self, name: str) -> Generator[None, None, None]:
        key = str(self.home.resolve()).casefold() + ":" + name
        with _THREAD_LOCKS_GUARD:
            thread_lock = _THREAD_LOCKS.setdefault(key, threading.RLock())
        thread_lock.acquire()
        depths = getattr(_LOCK_STATE, "depths", None)
        if depths is None:
            depths = {}
            _LOCK_STATE.depths = depths
        depth = depths.get(key, 0)
        if depth:
            depths[key] = depth + 1
            try:
                yield
            finally:
                depths[key] -= 1
                thread_lock.release()
            return
        depths[key] = 1
        path = self.locks_dir / f"{name}.lock"
        try:
            with open(path, "a+b") as handle:
                handle.seek(0, os.SEEK_END)
                if handle.tell() == 0:
                    handle.write(b"\0")
                    handle.flush()
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    for _ in range(40):
                        try:
                            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                            break
                        except OSError:
                            time.sleep(0.05)
                    else:
                        msg = "协调锁繁忙，请稍后重试；未自动抢占"
                        raise ControlError(msg, EXIT_STORAGE)
                    try:
                        yield
                    finally:
                        handle.seek(0)
                        with contextlib.suppress(OSError):
                            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                    try:
                        yield
                    finally:
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except ControlError:
            raise
        except OSError as exc:
            msg = f"协调锁不可用: {exc}"
            raise ControlError(msg, EXIT_STORAGE) from exc
        finally:
            depths[key] = 0
            thread_lock.release()

    def _global_lock(self) -> AbstractContextManager[None]:
        return self._lock("global")

    def _path_lock(self, path: str) -> AbstractContextManager[None]:
        return self._lock(self._key(path))

    @staticmethod
    def _atomic_write(path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{os.getpid()}.{random.randrange(1 << 20)}.tmp")
        try:
            with open(temporary, "wb") as handle:
                handle.write(data)
                handle.flush()
                with contextlib.suppress(OSError):
                    os.fsync(handle.fileno())
            os.replace(temporary, path)
        except OSError as exc:
            with contextlib.suppress(OSError):
                temporary.unlink()
            msg = f"写入失败，旧状态保留: {path.name}: {exc}"
            raise ControlError(msg, EXIT_STORAGE) from exc

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        self._atomic_write(path, text.encode("utf-8"))

    def _append_jsonl(self, path: Path, payload: dict[str, Any]) -> None:
        line = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "ab") as handle:
                handle.write(line)
                handle.flush()
                with contextlib.suppress(OSError):
                    os.fsync(handle.fileno())
        except OSError as exc:
            msg = f"审计记录写入失败: {path.name}: {exc}"
            raise ControlError(msg, EXIT_STORAGE) from exc

    def _read_jsonl(self, path: Path) -> list[dict[str, Any]]:
        if not path.is_file():
            return []
        records = []
        try:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.strip():
                    value = json.loads(line)
                    if not isinstance(value, dict):
                        msg = f"第 {number} 行不是对象"
                        raise ValueError(msg)
                    records.append(value)
        except (OSError, ValueError) as exc:
            msg = f"审计台账损坏: {path.name}: {exc}"
            raise ControlError(msg, EXIT_STORAGE) from exc
        return records

    def _read_documents(self) -> dict[str, Any]:
        if not self.documents_path.is_file():
            return {}
        try:
            value = json.loads(self.documents_path.read_text(encoding="utf-8"))
            if not isinstance(value, dict):
                msg = "documents.json 顶层必须是对象"
                raise ValueError(msg)
            return value
        except (OSError, ValueError) as exc:
            msg = f"documents.json 损坏: {exc}"
            raise ControlError(msg, EXIT_STORAGE) from exc

    def _hash_target(self, rel: str) -> str | None:
        target = self.root / rel
        if target.is_file():
            hasher = hashlib.sha256()
            with open(target, "rb") as handle:
                while block := handle.read(1 << 20):
                    hasher.update(block)
            return hasher.hexdigest()[:16]
        if target.is_dir():
            hasher = hashlib.sha256()
            for path in sorted(p for p in target.rglob("*") if p.is_file()):
                relative = path.relative_to(target).as_posix()
                hasher.update(relative.encode("utf-8"))
                hasher.update((self._hash_target(f"{rel}/{relative}") or "missing").encode("ascii"))
            return "dir:" + hasher.hexdigest()[:16]
        return None

    # ---------- 会话生命周期 ----------
    def _start_payload(self, *, sid: str, task: str, title: str, role: str,
                       spec: str | None, tasks: str | None, handoffs: list[str] | None,
                       next_action: str, base_snapshot: str,
                       normalized_hashes: list[str], decision_ids: list[str] | None,
                       timestamp: str) -> dict[str, Any]:
        specs = {}
        for kind, value in (("spec_path", spec), ("tasks_path", tasks)):
            specs[kind] = self.normalize_path(value) if value else ""
        active_ids = decision_ids or [item["decision_id"] for item in self.active_decisions(task)]
        from session_process_identity import current_identity

        identity = current_identity(persistent_host=False)
        return {
            "schema_version": SCHEMA, "session_id": sid, "task_id": task,
            "task_title": _safe_text(title or task, "title", 200), "role": role,
            "parent_integrator": "omega" if role == "worker" else "", "status": "active",
            **specs, "handoff_paths": [self.normalize_path(item) for item in (handoffs or [])],
            "decision_ids": active_ids, "base_snapshot": base_snapshot,
            "base_hashes": {item: self._hash_target(item) for item in normalized_hashes},
            "claimed_targets": [], "changed_files": [], "verified": [], "external_blockers": [],
            "next_action": _safe_text(next_action, "next_action", 1000), "breakpoint_path": "",
            "started_at": timestamp, "updated_at": timestamp, "last_heartbeat_at": timestamp,
            "pid": identity["pid"], "pid_scope": identity["pid_scope"],
            "process_identity": identity, "reviewed_hashes": {},
            "notes": "仅保存任务协调摘要；不保存密钥、聊天全文或小说正文",
        }

    def start(self, task: str, title: str = "", role: str = "worker",
              session_id: str | None = None, spec: str | None = None,
              tasks: str | None = None, handoffs: list[str] | None = None,
              next_action: str = "继续当前任务", base_snapshot: str | None = None,
              hash_paths: list[str] | None = None, decision_ids: list[str] | None = None) -> dict[str, Any]:
        started = time.perf_counter()
        task = _safe_text(task, "task", 160)
        if not task:
            msg = "--task 不能为空"
            raise ControlError(msg)
        if role not in {"worker", "omega"}:
            msg = "role 只能是 worker 或 omega"
            raise ControlError(msg)
        sid = _session_id(session_id) or _id(task[:32])
        path = self._session_path(sid)
        if path.exists():
            msg = f"session_id 已存在，禁止同 ID 覆盖: {sid}"
            raise ControlError(msg, EXIT_SESSION_NOT_FOUND,
                               next_action="使用 status 辨认旧会话；新会话请使用新的 --session-id")
        normalized_hashes = sorted({self.normalize_path(item) for item in (hash_paths or [])})
        if base_snapshot is None:
            snapshot = _load_ledger().save_snapshot(label=sid, root=self.root)
            base_snapshot = snapshot["name"]
        else:
            base_snapshot = Path(base_snapshot).name
        timestamp = now_iso()
        payload = self._start_payload(
            sid=sid, task=task, title=title, role=role, spec=spec, tasks=tasks,
            handoffs=handoffs, next_action=next_action, base_snapshot=base_snapshot,
            normalized_hashes=normalized_hashes, decision_ids=decision_ids, timestamp=timestamp)
        with self._global_lock():
            if path.exists():
                msg = f"session_id 已存在: {sid}"
                raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
            self._write_json(path, payload)
        self._metric("start", sid, started, scanned=1 + len(normalized_hashes))
        return payload

    def _read_session(self, session_id: str, recover: bool = False) -> dict[str, Any]:
        path = self._session_path(session_id)
        if not path.is_file():
            msg = f"session 不存在: {session_id}"
            raise ControlError(msg, EXIT_SESSION_NOT_FOUND,
                               next_action="运行 status 确认 ID；上下文丢失时按 task/next_action 辨认，禁止自动合并")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("session_id") != session_id:
                msg = "session_id 与文件名不一致"
                raise ValueError(msg)
            return payload
        except (OSError, ValueError) as exc:
            if recover:
                quarantine = self.sessions_dir / "corrupted"
                quarantine.mkdir(exist_ok=True)
                target = quarantine / f"{session_id}.{time.strftime('%Y%m%d_%H%M%S')}.json"
                with contextlib.suppress(OSError):
                    os.replace(path, target)
                return {"session_id": session_id, "task_id": "unknown", "status": "unknown",
                        "next_action": "JSON 损坏，已隔离；由 Ω 根据断点和哈希恢复",
                        "corrupted_path": self._home_relative(target),
                        "updated_at": now_iso(), "last_heartbeat_at": now_iso()}
            msg = f"session JSON 损坏: {session_id}: {exc}"
            raise ControlError(msg, EXIT_STORAGE) from exc

    def _save_session(self, session: dict[str, Any]) -> None:
        session["updated_at"] = now_iso()
        self._write_json(self._session_path(session["session_id"]), session)

    def get_session(self, session_id: str) -> dict[str, Any]:
        return self._read_session(session_id)

    def heartbeat(self, session_id: str, next_action: str | None = None) -> dict[str, Any]:
        with self._global_lock():
            session = self._read_session(session_id)
            if session["status"] in TERMINAL_STATUSES:
                msg = "终态 session 不能 heartbeat；请新建 session"
                raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
            session["last_heartbeat_at"] = now_iso()
            if next_action is not None:
                session["next_action"] = _safe_text(next_action, "next_action")
            self._save_session(session)
            return session

    def block(self, session_id: str, reason: str, external: bool = False) -> dict[str, Any]:
        reason = _safe_text(reason, "reason")
        with self._global_lock():
            session = self._read_session(session_id)
            session["status"] = "blocked_external" if external else "waiting_user"
            session["block_reason"] = reason
            session["external_blockers"] = [reason] if external else []
            session["next_action"] = reason
            session["last_heartbeat_at"] = now_iso()
            self._save_session(session)
            return session

    def _apply_finish_details(self, session: dict[str, Any], changed_files: list[str] | None,
                              verified: list[dict[str, str]] | None,
                              breakpoint_path: str | None) -> None:
        if changed_files:
            normalized = [self.normalize_path(item) for item in changed_files]
            session["changed_files"] = sorted(set(session.get("changed_files", []) + normalized))
        if verified:
            clean = [{
                "command": _safe_text(item.get("command", ""), "verify.command", 500),
                "result": _safe_text(item.get("result", "unknown"), "verify.result", 80),
                "at": now_iso(),
            } for item in verified]
            session["verified"] = session.get("verified", []) + clean
        if breakpoint_path:
            session["breakpoint_path"] = breakpoint_path.replace("\\", "/")[:300]

    def finish(self, session_id: str, next_action: str = "已完成，等待 Ω 整合",
               breakpoint_path: str | None = None, merged: bool = False,
               verified: list[dict[str, str]] | None = None,
               changed_files: list[str] | None = None, **kwargs: Any) -> dict[str, Any]:
        if "breakpoint" in kwargs:
            breakpoint_path = kwargs.pop("breakpoint")
        if kwargs:
            message = f"unexpected finish arguments: {sorted(kwargs)}"
            raise TypeError(message)
        next_action = _safe_text(next_action, "next_action")
        with self._global_lock():
            session = self._read_session(session_id)
            self._apply_finish_details(session, changed_files, verified, breakpoint_path)
            session["status"] = "merged" if merged else "done"
            session["next_action"] = next_action
            session["finished_at"] = now_iso()
            self._save_session(session)
            for claim in self.active_claims():
                if claim["session_id"] == session_id:
                    target = claim["path"] + ("#" + claim["section"] if claim.get("section") else "")
                    self.release(session_id, target, token=claim["token"])
            return session

    # ---------- claim / override ----------
    @staticmethod
    def _covers(a: str, b: str) -> bool:
        left, right = a.casefold().rstrip("/"), b.casefold().rstrip("/")
        return left == right or right.startswith(left + "/") or left.startswith(right + "/")

    def _claim_covers(self, claim: dict[str, Any], path: str, section: str = "") -> bool:
        if claim.get("mode") == "doc_section":
            return claim["path"].casefold() == path.casefold() and (
                not section or not claim.get("section") or claim.get("section") == section
                or claim.get("section") == "*")
        if claim.get("mode") == "code_region":
            if claim["path"].casefold() != path.casefold():
                return False
            if not section:
                return True
            from code_region_index import region_overlaps
            return region_overlaps(claim.get("section", ""), section)
        return self._covers(claim["path"], path)

    def _read_claim_file(self, path: str, section: str = "") -> dict[str, Any] | None:
        claim_path = self._claim_path(path, section)
        if not claim_path.is_file():
            return None
        try:
            return json.loads(claim_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            msg = f"claim 损坏: {path}"
            raise ControlError(msg, EXIT_STORAGE) from exc

    def active_claims(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for path in sorted(self.claims_dir.glob("*.json")):
            try:
                claim = json.loads(path.read_text(encoding="utf-8"))
            except ValueError as exc:
                msg = f"claim 文件损坏: {path.name}"
                raise ControlError(msg, EXIT_STORAGE) from exc
            if claim.get("status") == "active":
                result.append(claim)
        return result

    def _conflicting_claim(self, path: str, session_id: str, section: str = "") -> dict[str, Any] | None:
        for claim in self.active_claims():
            if claim["session_id"] != session_id and self._claim_covers(claim, path, section):
                return claim
        return None

    @staticmethod
    def is_shared_asset(path: str) -> bool:
        folded = path.casefold().rstrip("/")
        return any(folded == asset.casefold().rstrip("/")
                   or folded.startswith(asset.casefold().rstrip("/") + "/")
                   for asset in SHARED_ASSETS)

    def _validate_claim_target(self, rel: str, mode: str, session_id: str) -> None:
        if mode not in {"file_write", "dir_write", "doc_section", "code_region", "generated_assets"}:
            msg = "mode 只能是 file_write/dir_write/doc_section/generated_assets"
            raise ControlError(msg)
        control_prefix = "test_output/session_control"
        with contextlib.suppress(ValueError):
            control_prefix = self.home.resolve().relative_to(self.root).as_posix()
        if rel.casefold() == control_prefix.casefold() \
                or rel.casefold().startswith(control_prefix.casefold() + "/"):
            msg = "CURRENT/session/decision 等协调文件由工具自身原子写入，不走普通 claim"
            raise ControlError(msg, EXIT_BAD_ARGUMENT)
        if self.is_shared_asset(rel):
            session = self._read_session(session_id)
            if session.get("role") != "omega" or mode != "generated_assets":
                msg = "共享资产只能由 Ω/指定整合者以 --mode generated_assets 登记"
                raise ControlError(
                    msg, EXIT_AUTHORITY_CONFLICT,
                    {"path": rel, "shared_assets": list(SHARED_ASSETS)},
                    "子会话只报告新增测试/基线建议，不直接更新总闸、指纹、质量基线或模块卡")

    def _claim_conflict(self, rel: str, session_id: str, section: str) -> None:
        conflict = self._conflicting_claim(rel, session_id, section)
        if not conflict:
            return
        msg = f"claim 冲突: {rel} owner={conflict['session_id']}"
        raise ControlError(
            msg, EXIT_CLAIM_CONFLICT,
            {"owner": conflict["session_id"], "path": rel,
             "next_action": conflict.get("next_action", conflict.get("reason", "")),
             "last_heartbeat": conflict.get("heartbeat_at")},
            "先重读目标文件并 reconcile；心跳过期不等于可抢占，接管需用户/Ω override")

    def claim(self, session_id: str, path: str, mode: str = "file_write",
              section: str = "", reason: str = "", wait_seconds: float = 0.0) -> dict[str, Any]:
        deadline = time.monotonic() + max(0.0, min(float(wait_seconds), 300.0))
        while True:
            try:
                return self._claim_once(session_id, path, mode, section, reason)
            except ControlError as exc:
                if exc.code != EXIT_CLAIM_CONFLICT or time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)

    def _resolve_claim_region(self, rel: str, mode: str, section: str) -> Any:
        if mode != "code_region":
            return None
        from code_region_index import RegionNotFound, index_file

        if not section:
            msg = "code_region 必须提供唯一 --section/--symbol"
            raise ControlError(msg)
        try:
            regions = index_file(self.root / rel)
        except RegionNotFound as exc:
            raise ControlError(
                str(exc), EXIT_BAD_ARGUMENT,
                next_action="先修复源码语法/读取问题，或改用文件级 claim；禁止在无法确认区域边界时并行写入",
            ) from exc
        if section != "module:*" and section not in regions:
            msg = f"代码区域不存在: {section}"
            raise ControlError(msg)
        return regions.get(section)

    def _new_claim(self, rel: str, mode: str, section: str, session_id: str,
                   reason: str, generation: int, region: Any) -> dict[str, Any]:
        timestamp = now_iso()
        current_hash = self._hash_target(rel)
        return {
            "schema_version": SCHEMA,
            "claim_id": self._key(rel + section),
            "path": rel,
            "mode": mode,
            "section": section,
            "session_id": session_id,
            "status": "active",
            "token": "claim-" + _id("") + "-" + os.urandom(9).hex(),
            "generation": generation,
            "base_hash": current_hash,
            "region_hash": region.content_sha256 if region else "",
            "reviewed_hash": current_hash,
            "reason": reason,
            "claimed_at": timestamp,
            "heartbeat_at": timestamp,
            "released_at": "",
        }

    def _same_active_claim(self, existing: dict[str, Any] | None, session_id: str,
                           rel: str, section: str) -> bool:
        return bool(existing and existing.get("status") == "active"
                    and existing["session_id"] == session_id
                    and self._claim_covers(existing, rel, section))

    def _require_claim_priority(self, rel: str, session_id: str) -> None:
        priority = self.global_priority(rel, session_id)
        if not priority:
            return
        msg = (f"GLOBAL-PRIORITY-ACTIVE decision={priority['decision_id']} "
               f"owner={priority.get('owner_session', '')}")
        raise ControlError(
            msg, EXIT_AUTHORITY_CONFLICT, {"decision_id": priority["decision_id"]},
            "等待最高优先级专项关闭、到期或由用户 supersede",
        )

    def _claim_once(self, session_id: str, path: str, mode: str,
                    section: str, reason: str) -> dict[str, Any]:
        started = time.perf_counter()
        rel = self.normalize_path(path)
        self._validate_claim_target(rel, mode, session_id)
        section = _safe_text(section, "section", 240)
        reason = _safe_text(reason, "reason", 500)
        region = self._resolve_claim_region(rel, mode, section)
        with self._global_lock(), self._path_lock(rel):
            session = self._read_session(session_id)
            if session["status"] in TERMINAL_STATUSES:
                msg = "终态 session 不能获取 claim"
                raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
            self._require_claim_priority(rel, session_id)
            self._claim_conflict(rel, session_id, section)
            existing = self._read_claim_file(rel, section if section else "")
            if self._same_active_claim(existing, session_id, rel, section):
                assert existing is not None
                return existing
            generation = int(existing.get("generation", 0)) + 1 if existing else 1
            claim = self._new_claim(rel, mode, section, session_id, reason, generation, region)
            timestamp = claim["claimed_at"]
            self._write_json(self._claim_path(rel, section if section else ""), claim)
            targets = set(session.get("claimed_targets", []))
            targets.add(rel if not section else f"{rel}#{section}")
            session["claimed_targets"] = sorted(targets)
            session["last_heartbeat_at"] = timestamp
            self._save_session(session)
            self._append_event(self.events_path, {
                "at": timestamp, "event": "claim", "session_id": session_id, "path": rel,
                "region": section if mode == "code_region" else "",
                "generation": generation, "reason": reason, "result": "acquired",
                "wait_ms": round((time.perf_counter() - started) * 1000, 2),
            })
        self._metric("claim", session_id, started, scanned=1)
        return claim

    def _section_release_candidates(self, session_id: str, rel: str,
                                    token: str | None) -> list[dict[str, Any]]:
        return [item for item in self.active_claims()
                if item["session_id"] == session_id
                and item["path"].casefold() == rel.casefold()
                and item.get("mode") in {"doc_section", "code_region"}
                and (not token or item.get("token") == token)]

    def _validate_release_token(self, claim: dict[str, Any], session_id: str,
                                token: str | None) -> None:
        if claim["session_id"] != session_id:
            msg = "token/session 不匹配，禁止释放他人 claim"
            raise ControlError(msg, EXIT_SESSION_NOT_FOUND, {"owner": claim["session_id"]})
        if token and token != claim.get("token"):
            msg = "claim token 已失效；可能已被 Ω override，停止写入并重读"
            raise ControlError(msg, EXIT_SESSION_NOT_FOUND,
                               {"generation": claim.get("generation")})

    def _resolve_release_claim(self, session_id: str, rel: str, section: str,
                               token: str | None) -> tuple[dict[str, Any], str]:
        claim = self._read_claim_file(rel, section)
        if claim is None and not section:
            candidates = self._section_release_candidates(session_id, rel, token)
            if len(candidates) > 1:
                msg = "同一路径有多个 section claim；释放时请使用 path#section"
                raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
            if candidates:
                section = candidates[0].get("section", "")
                claim = self._read_claim_file(rel, section)
        if claim is None:
            msg = f"没有 claim: {rel}"
            raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
        self._validate_release_token(claim, session_id, token)
        return claim, section

    def release(self, session_id: str, path: str | None = None, token: str | None = None,
                all_paths: bool = False) -> dict[str, Any] | list[dict[str, Any]]:
        if all_paths or path is None:
            claims = [item for item in self.active_claims() if item["session_id"] == session_id]
            released: list[dict[str, Any]] = []
            for item in claims:
                target = item["path"] + ("#" + item["section"] if item.get("section") else "")
                result = self.release(session_id, target, token=item["token"])
                if isinstance(result, dict):
                    released.append(result)
            return released
        rel = self.normalize_path(path.split("#", 1)[0])
        section = path.split("#", 1)[1] if "#" in path else ""
        with self._global_lock(), self._path_lock(rel):
            claim, section = self._resolve_release_claim(session_id, rel, section, token)
            return self._persist_release(session_id, rel, section, claim)

    def _persist_release(self, session_id: str, rel: str, section: str,
                         claim: dict[str, Any]) -> dict[str, Any]:
        if claim.get("status") != "active":
            return claim
        claim["status"] = "released"
        claim["released_at"] = now_iso()
        claim["release_reason"] = "finish_or_release"
        self._write_json(self._claim_path(rel, section), claim)
        session = self._read_session(session_id)
        target_key = f"{rel}#{section}" if section else rel
        session["claimed_targets"] = [item for item in session.get("claimed_targets", [])
                                      if item.casefold() != target_key.casefold()]
        self._save_session(session)
        self._append_event(self.events_path, {"at": now_iso(), "event": "release",
                                               "session_id": session_id, "path": rel,
                                               "generation": claim["generation"]})
        return claim

    def override(self, path: str, old_session: str, new_session: str,
                 reason: str, approved_by: str) -> dict[str, Any]:
        raw_path, separator, raw_section = path.partition("#")
        section = raw_section if separator else ""
        rel = self.normalize_path(raw_path)
        reason = _safe_text(reason, "reason")
        approved_by = _safe_text(approved_by, "approved_by", 40)
        if approved_by not in {"user", "omega"}:
            msg = "override 必须由 user 或 Ω 批准并记录 --approved-by"
            raise ControlError(msg)
        with self._global_lock(), self._path_lock(rel):
            old = self._read_claim_file(rel, section)
            if not old or old.get("status") != "active" or old["session_id"] != old_session:
                msg = "旧 owner 的 active claim 不存在；拒绝盲目 override"
                raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
            new = self._read_session(new_session)
            if new["status"] in TERMINAL_STATUSES:
                msg = "新 session 已终止，不能接管"
                raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
            old_hash = self._hash_target(rel)
            old["status"] = "overridden"
            old["overridden_at"] = now_iso()
            old["override_reason"] = reason
            self._write_json(self._claim_path(rel, section), old)
            timestamp = now_iso()
            claim = dict(old)
            claim.update({
                "session_id": new_session, "status": "active",
                "token": "claim-" + _id("") + "-" + os.urandom(9).hex(),
                "generation": int(old.get("generation", 1)) + 1,
                "base_hash": old_hash, "reason": f"override: {reason}",
                "claimed_at": timestamp, "heartbeat_at": timestamp, "released_at": "",
                "previous_session": old_session,
            })
            self._write_json(self._claim_path(rel, section), claim)
            target_key = rel + ("#" + section if section else "")
            for sid, add in ((old_session, False), (new_session, True)):
                session = self._read_session(sid)
                targets = set(session.get("claimed_targets", []))
                if add:
                    targets.add(target_key)
                else:
                    targets.discard(target_key)
                session["claimed_targets"] = sorted(targets)
                self._save_session(session)
            audit = {"at": timestamp, "path": rel, "section": section, "old_session": old_session,
                     "new_session": new_session, "old_token": old.get("token", "")[:8] + "…",
                     "old_generation": old.get("generation"), "new_generation": claim["generation"],
                     "old_hash": old_hash, "reason": reason, "approved_by": approved_by}
            self._append_jsonl(self.overrides_path, audit)
            event = {"at": timestamp, "event": "override", "path": rel, **audit}
            self._append_event(self.events_path, event)
            return claim

    # ---------- 状态、基线与归属 ----------
    def _session_status_issue(self, session: dict[str, Any], sid: str) -> dict[str, Any] | None:
        if session.get("status") != "active":
            return None
        try:
            heartbeat = datetime.fromisoformat(session.get("last_heartbeat_at", ""))
            if heartbeat.tzinfo is None:
                heartbeat = heartbeat.replace(tzinfo=UTC)
            age = (datetime.now(UTC) - heartbeat.astimezone(UTC)).total_seconds()
            if age <= self.stale_seconds:
                return None
            session["stale"] = True
            return {"type": "stale_pending_review", "session_id": sid,
                    "last_heartbeat_at": session.get("last_heartbeat_at"),
                    "action": "不自动释放；由用户/Ω 确认后 override"}
        except (ValueError, TypeError):
            return {"type": "invalid_heartbeat", "session_id": sid}

    def _collect_session_statuses(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        sessions, issues = [], []
        for path in sorted(self.sessions_dir.glob("*.json")):
            sid = path.stem
            try:
                session = self._read_session(sid)
            except ControlError:
                session = self._read_session(sid, recover=True)
                issues.append({"type": "corrupt_session_isolated", "session_id": sid})
            session["stale"] = False
            issue = self._session_status_issue(session, sid)
            if issue:
                issues.append(issue)
            sessions.append(session)
        return sessions, issues

    def _document_issue(self) -> dict[str, Any] | None:
        try:
            self._read_documents()
        except ControlError as exc:
            return {"type": "documents_corrupt", "action": str(exc)}
        return None

    def status(self, include_all: bool = False) -> dict[str, Any]:
        started = time.perf_counter()
        document_issue = self._document_issue()
        sessions, issues = self._collect_session_statuses()
        issues.extend({"type": "authority_conflict", **conflict}
                       for conflict in self.authority_conflicts())
        if document_issue:
            issues.append(document_issue)
        active = [item for item in sessions if item.get("status") not in TERMINAL_STATUSES]
        self._metric("status", os.environ.get("XIAOXI_SESSION_ID", ""), started, scanned=len(sessions))
        if include_all:
            view, hidden_stale = sessions, 0
        else:
            view, hidden_stale = self._slim_session_view(active)
        return {"generated_at": now_iso(), "sessions": view,
                "hidden_stale": hidden_stale,
                "active": active, "claims": self.active_claims(), "issues": issues,
                "priorities": [item for item in self.active_decisions()
                               if (item.get("scope") or {}).get("kind") == "global"
                               and item.get("priority") == "critical"]}

    @staticmethod
    def _slim_session_view(active: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
        """默认视图隐藏 48h 未更新的 blocked_external 归档；--all 全量。"""
        cutoff = datetime.now(UTC) - timedelta(hours=48)
        view: list[dict[str, Any]] = []
        hidden = 0
        for item in active:
            if item.get("status") != "blocked_external":
                view.append(item)
                continue
            stamp = item.get("updated_at") or item.get("last_heartbeat_at") or item.get("started_at")
            try:
                recent = datetime.fromisoformat(str(stamp)) >= cutoff
            except ValueError:
                recent = True  # 时间缺失/损坏 → 保持可见，避免静默吞会话
            if recent:
                view.append(item)
            else:
                hidden += 1
        return view, hidden

    def _resolve_snapshot(self, ref: str) -> dict[str, Any]:
        candidate = Path(ref)
        if not candidate.is_absolute():
            candidate = self.root / "test_output" / "change_ledger_snapshots" / candidate.name
        if not candidate.is_file():
            msg = f"本会话基线快照缺失: {ref}"
            raise ControlError(msg, EXIT_BASELINE_MISSING,
                               next_action="重新 watch 并把新基线标为新起点；禁止伪造历史差异")
        try:
            return json.loads(candidate.read_text(encoding="utf-8"))
        except ValueError as exc:
            msg = f"基线快照损坏: {ref}: {exc}"
            raise ControlError(msg, EXIT_BASELINE_MISSING) from exc

    @staticmethod
    def _watched_new_source(rel: str) -> bool:
        return (rel in {"main.py", "xiaoxi_launcher.py", "register_engines.py",
                        "requirements.txt", ".env", "config_defaults.json"}
                or (rel.split("/", 1)[0] in {"core", "launcher", "tools", "tests", "test_50w"}
                    and rel.endswith(".py")))

    def reconcile(self, session_id: str, paths: list[str] | None = None,
                  review_hashes: bool = False) -> dict[str, Any]:
        from session_reconcile import reconcile

        return reconcile(self, session_id, paths, review_hashes)

    def register_host(self, session_id: str, pid: int) -> dict[str, Any]:
        from session_process_identity import identity_for_pid

        if int(pid) <= 0:
            msg = "host pid 必须为正整数"
            raise ControlError(msg, EXIT_BAD_ARGUMENT)
        with self._global_lock():
            session = self._read_session(session_id)
            if session["status"] in TERMINAL_STATUSES:
                msg = "终态 session 不能登记 host"
                raise ControlError(msg, EXIT_SESSION_NOT_FOUND)
            identity = identity_for_pid(int(pid), persistent_host=True)
            session["pid"] = identity["pid"]
            session["pid_scope"] = "persistent_host"
            session["process_identity"] = identity
            self._save_session(session)
            self._append_event(self.events_path, {
                "at": now_iso(), "event": "host_registered", "session_id": session_id,
                "process_identity": identity,
            })
            return session

    def classify_session(self, session: dict[str, Any]) -> dict[str, Any]:
        from session_recovery import classify
        return classify(self, session)

    def recover_session(self, session_id: str, *, approved_by: str,
                        apply: bool = False, force: bool = False,
                        reason: str = "", acknowledge_hash_drift: bool = False) -> dict[str, Any]:
        from session_recovery import recover_session
        return recover_session(
            self, session_id, approved_by=approved_by, apply=apply, force=force,
            reason=reason, acknowledge_hash_drift=acknowledge_hash_drift,
        )

    def _mtime(self, rel: str) -> str:
        path = self.root / rel
        if not path.exists():
            return ""
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds")

    # ---------- 决策与文档权威（实现见 session_decisions） ----------
    def decide(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        from session_decisions import decide
        return decide(self, *args, **kwargs)

    def active_decisions(self, task: str | None = None) -> list[dict[str, Any]]:
        from session_decisions import active_decisions
        return active_decisions(self, task)

    def global_priority(self, path: str, session_id: str | None = None) -> dict[str, Any] | None:
        from session_decisions import global_priority
        return global_priority(self, path, session_id)

    def close_decision(self, decision_id: str, *, actor: str = "user", reason: str = "") -> dict[str, Any]:
        from session_decisions import close_decision
        return close_decision(self, decision_id, actor=actor, reason=reason)

    def authority_conflicts(self, task: str | None = None, path: str | None = None) -> list[dict[str, Any]]:
        from session_decisions import authority_conflicts
        return authority_conflicts(self, task, path)

    def bind_doc(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        from session_decisions import bind_doc
        return bind_doc(self, *args, **kwargs)

    def document_authority(self, task: str, kind: str, path: str) -> str:
        from session_decisions import document_authority
        return document_authority(self, task, kind, path)

    def _session_claim_decision(self, rel: str, session_id: str,
                                claims: list[dict[str, Any]]) -> dict[str, Any]:
        others = [claim for claim in claims if claim["session_id"] != session_id]
        if others:
            owner = others[0]
            return {"blocked": True, "exit_code": EXIT_CLAIM_CONFLICT,
                    "lines": [f"SESSION-CLAIM-CONFLICT owner={owner['session_id']} "
                              f"generation={owner.get('generation', '?')} "
                              f"heartbeat={owner.get('heartbeat_at', owner.get('claimed_at', '?'))}"],
                    "next_action": "停止编辑；先重读文件并 reconcile，接管必须 override"}
        own = [claim for claim in claims if claim["session_id"] == session_id]
        if own:
            return {"blocked": False, "exit_code": 0,
                    "lines": [f"SESSION-CLAIM-OK generation={own[0]['generation']}"]}
        if self.is_shared_asset(rel):
            return {"blocked": True, "exit_code": EXIT_AUTHORITY_CONFLICT,
                    "lines": ["SESSION-SHARED-ASSET-BLOCKED: 无 Ω generated_assets claim"],
                    "next_action": "由 Ω/指定整合者 start 并 claim；子会话不得更新共享基线"}
        return {"blocked": False, "exit_code": 0,
                "lines": ["SESSION-CLAIM-MISSING: 普通文件未 claim，仅警告；并行/接管时应先 claim"],
                "next_action": "若有其他会话或刚接管，先 claim/reconcile；普通单会话可继续"}

    def reconcile_region(self, session_id: str, path: str, region: str) -> dict[str, Any]:
        from session_recovery import reconcile_region
        return reconcile_region(self, session_id, path, region)

    def check_pre_edit(self, path: str, session_id: str | None = None,
                       region: str = "") -> dict[str, Any]:
        from session_pre_edit import check
        return check(self, path, session_id, region)

    # ---------- CURRENT / 审计 / 指标 ----------
    def render(self, expected_revision: int | None = None) -> dict[str, Any]:
        with self._global_lock():
            self.documents = self._read_documents()
            current_path = self.home / "current.json"
            old_revision = 0
            if current_path.is_file():
                try:
                    old_current = json.loads(current_path.read_text(encoding="utf-8"))
                    if not isinstance(old_current, dict) or not isinstance(old_current.get("revision"), int):
                        msg = "current.json 缺少整数 revision"
                        raise ValueError(msg)
                    old_revision = old_current["revision"]
                except (OSError, ValueError, TypeError) as exc:
                    msg = f"current.json 损坏；拒绝静默覆盖，请先人工备份/隔离后重建: {exc}"
                    raise ControlError(
                        msg,
                        EXIT_STORAGE, next_action="将损坏 current.json 移到 archive/，再 render-current") from exc
            if expected_revision is not None and expected_revision != old_revision:
                msg = f"CURRENT revision 已变化: expected={expected_revision}, actual={old_revision}"
                raise ControlError(msg,
                                   EXIT_REVISION_CONFLICT,
                                   next_action="重新读取 current.json 后再渲染，禁止覆盖他人更新")
            status_data = self.status(include_all=True)
            revision = old_revision + 1
            payload = {
                "schema_version": "current/1.0", "revision": revision,
                "generated_at": now_iso(), "provisional": False,
                "documents": self.documents, "sessions": status_data["sessions"],
                "claims": status_data["claims"], "issues": status_data["issues"],
                "next_action": "新会话先读本文件与 current tasks；承接任务时 status/reconcile 并确认 session_id",
            }
            markdown = self._render_markdown(payload)
            self._write_current_pair(payload, markdown)
            return payload

    def _write_current_pair(self, payload: dict[str, Any], markdown: str) -> None:
        md_path = self.home / "CURRENT.md"
        json_path = self.home / "current.json"
        old_md = md_path.read_bytes() if md_path.is_file() else None
        md_tmp = self.home / f".CURRENT.{os.getpid()}.{random.randrange(1 << 20)}.tmp"
        json_tmp = self.home / f".current.{os.getpid()}.{random.randrange(1 << 20)}.tmp"
        try:
            md_tmp.write_text(markdown, encoding="utf-8")
            json_tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            with contextlib.suppress(OSError), open(md_tmp, "rb") as handle:
                os.fsync(handle.fileno())
            with contextlib.suppress(OSError), open(json_tmp, "rb") as handle:
                os.fsync(handle.fileno())
            os.replace(md_tmp, md_path)
            try:
                os.replace(json_tmp, json_path)
            except OSError:
                if old_md is None:
                    with contextlib.suppress(OSError):
                        md_path.unlink()
                else:
                    self._atomic_write(md_path, old_md)
                raise
        except OSError as exc:
            for temporary in (md_tmp, json_tmp):
                with contextlib.suppress(OSError):
                    temporary.unlink()
            msg = f"CURRENT 渲染失败，旧版本保留: {exc}"
            raise ControlError(msg, EXIT_STORAGE) from exc

    @staticmethod
    def _render_markdown(payload: dict[str, Any]) -> str:
        from session_render import render_markdown
        return render_markdown(payload, TERMINAL_STATUSES)

    def read_jsonl(self, path: Path) -> list[dict[str, Any]]:
        return self._read_jsonl(path)

    def read_documents(self) -> dict[str, Any]:
        return self._read_documents()

    def audit(self, task: str | None = None, session_id: str | None = None) -> dict[str, Any]:
        from session_audit import audit
        return audit(self, task, session_id)

    def doctor(self) -> dict[str, Any]:
        from session_audit import doctor
        return doctor(self, _load_ledger)

    def _metric(self, operation: str, session_id: str, started: float,
                scanned: int = 0) -> None:
        record = {"at": now_iso(), "operation": operation, "session_id": session_id,
                  "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                  "scanned_files": scanned, "llm_called": False}
        with contextlib.suppress(OSError, ControlError):
            self._append_jsonl(self.metrics_path, record)

    def _append_event(self, path: Path, payload: dict[str, Any]) -> None:
        # claim/release 审计与状态同等重要：失败必须向上返回，禁止静默丢失。
        self._append_jsonl(path, payload)

