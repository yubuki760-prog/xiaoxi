#!/usr/bin/env python3
"""AC-10 并发治理可重跑压力证据。

只使用标准库；sessionctl 与基线更新均通过真实子进程执行。所有会话、项目
文件、快照、基线分片和锁都位于临时目录，不接触真实 session/基线/用户原稿。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
SESSIONCTL = TOOLS / "sessionctl.py"
PYTHON = ROOT / ".runtime" / "python311_full" / "python.exe"
if not PYTHON.exists():
    PYTHON = Path(sys.executable)

EXIT_CLAIM_CONFLICT = 3
BASELINE_OWNERS = ("core", "tests", "tools", "plugins", "shared", "launcher", "root")

SCALES = {
    "smoke": {
        "claims": 24, "sessions": 3, "claim_workers": 6,
        "baseline_entries": 12, "baseline_workers": 4,
        "heartbeats": 6, "reconciles": 4,
    },
    "full": {
        "claims": 500, "sessions": 8, "claim_workers": 8,
        "baseline_entries": 300, "baseline_workers": 8,
        "heartbeats": 40, "reconciles": 20,
    },
}


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def percentiles(values: list[float]) -> dict[str, float | int]:
    if not values:
        return {"count": 0, "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
    ordered = sorted(values)

    def nearest_rank(fraction: float) -> float:
        index = max(0, min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1))
        return round(ordered[index], 2)

    return {
        "count": len(ordered),
        "p50_ms": nearest_rank(0.50),
        "p95_ms": nearest_rank(0.95),
        "max_ms": round(ordered[-1], 2),
    }


class Results:
    def __init__(self) -> None:
        self.records: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def add(self, category: str, record: dict[str, Any]) -> None:
        self.records[category].append(record)

    def summary(self, category: str) -> dict[str, Any]:
        items = self.records.get(category, [])
        codes = Counter(str(item.get("returncode")) for item in items)
        conflicts = sum(item.get("classification") == "conflict" for item in items)
        errors = sum(item.get("classification") == "error" for item in items)
        successes = sum(item.get("classification") == "success" for item in items)
        other = len(items) - successes - conflicts - errors
        timing = percentiles([float(item["elapsed_ms"]) for item in items if "elapsed_ms" in item])
        return {
            **timing, "success": successes, "conflict": conflicts, "error": errors, "other": other,
            "return_codes": dict(sorted(codes.items())),
        }


class Stress:
    def __init__(self, scale: str, temp_root: Path) -> None:
        self.scale, self.cfg = scale, SCALES[scale]
        self.temp_root, self.project = temp_root, temp_root / "project"
        self.home, self.baseline_dir = temp_root / "session_control", temp_root / "baseline_shards"
        self.baseline_lock_root = temp_root / "baseline_lock_root"
        self.started_session_ids: list[str] = []
        self.recovery_session_ids: set[str] = set()
        self.results, self.assertions = Results(), []
        self.unexpected: list[dict[str, Any]] = []
        self.started, self.started_at = time.perf_counter(), utc_now()
        self.environment = self._environment()
        self.env = dict(os.environ)
        self.env["XIAOXI_SESSION_CONTROL_HOME"] = str(self.home)
        self.env["PYTHONPATH"] = str(TOOLS) + (os.pathsep + self.env["PYTHONPATH"] if self.env.get("PYTHONPATH") else "")
        self.env.pop("XIAOXI_SESSION_ID", None)
        self.env["PYTHONIOENCODING"] = "utf-8"
        self.env["PYTHONDONTWRITEBYTECODE"] = "1"

    @staticmethod
    def _environment() -> dict[str, Any]:
        windows = platform.win32_ver() if os.name == "nt" else ("", "", "", "")
        return {
            "python": sys.version.replace("\n", " "), "python_executable": str(Path(sys.executable).resolve()),
            "runtime_python_expected": str(PYTHON), "platform": platform.platform(),
            "system": platform.system(), "release": platform.release(),
            "windows_version": " ".join(part for part in windows if part), "machine": platform.machine(),
            "cpu_logical_count": os.cpu_count(), "processor": platform.processor(),
        }

    def assert_true(self, name: str, passed: bool, details: Any = None) -> None:
        self.assertions.append({"name": name, "passed": bool(passed), "details": details})

    def _record_unexpected(self, category: str, record: dict[str, Any]) -> None:
        if record.get("classification") == "error" and len(self.unexpected) < 30:
            self.unexpected.append({
                "category": category, "returncode": record.get("returncode"),
                "stderr": str(record.get("stderr", ""))[-1200:],
                "stdout": str(record.get("stdout", ""))[-400:],
            })

    def cli(self, args: list[str], *, timeout: float = 45.0) -> dict[str, Any]:
        command = [
            str(PYTHON), str(SESSIONCTL), "--project-root", str(self.project),
            "--control-home", str(self.home), "--stale-seconds", "1800", *args,
        ]
        started = time.perf_counter()
        try:
            completed = subprocess.run(  # nosec B603 - 固定调用 SESSIONCTL 与受控参数，无 shell 或外部输入拼接
                command, env=self.env, cwd=str(self.project), capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = {
                "returncode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr,
                "elapsed_ms": elapsed_ms, "timed_out": False,
            }
        except subprocess.TimeoutExpired as exc:
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = {
                "returncode": None, "stdout": exc.stdout or "", "stderr": exc.stderr or "",
                "elapsed_ms": elapsed_ms, "timed_out": True, "timeout_seconds": timeout,
            }
        return_code = result.get("returncode")
        if return_code == 0:
            result["classification"] = "success"
        elif return_code == EXIT_CLAIM_CONFLICT:
            result["classification"] = "conflict"
        else:
            result["classification"] = "error"
        return result

    def run_cli_category(self, category: str, args: list[str], *, timeout: float = 45.0) -> dict[str, Any]:
        record = self.cli(args, timeout=timeout)
        self.results.add(category, record)
        self._record_unexpected(category, record)
        return record

    def prepare_project(self) -> None:
        for directory in (
            "core", "tools", "docs", "shared", "dirs/bucket_0", "dirs/bucket_1",
            "dirs/bucket_2", "generated", "wait", "recovery", "workers",
            "test_output/change_ledger_snapshots",
        ):
            (self.project / directory).mkdir(parents=True, exist_ok=True)
        (self.project / "tools" / "stress_regions.py").write_text(
            '"""Temporary synthetic region target."""\n\n' + "".join(
                f"def fn_{index}():\n    return {index}\n\n" for index in range(16)
            ), encoding="utf-8",
        )
        (self.project / "docs" / "stress_doc.md").write_text(
            "# Synthetic stress document\n\n" + "".join(
                f"## section_{index}\n\ncontent {index}\n\n" for index in range(4)
            ), encoding="utf-8",
        )
        for index in range(6):
            (self.project / "shared" / f"hot_{index}.txt").write_text(f"hot-{index}\n", encoding="utf-8")
            (self.project / "generated" / f"asset_{index}.json").write_text(
                json.dumps({"asset": index}) + "\n", encoding="utf-8",
            )
        (self.project / "wait" / "hot.txt").write_text("wait-hot\n", encoding="utf-8")
        (self.project / "recovery" / "legacy.txt").write_text("legacy\n", encoding="utf-8")
        (self.project / "recovery" / "dead.txt").write_text("dead\n", encoding="utf-8")

        files: dict[str, str] = {}
        for path in sorted(self.project.rglob("*")):
            if not path.is_file() or "change_ledger_snapshots" in path.parts:
                continue
            relative = path.relative_to(self.project).as_posix()
            files[relative] = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        snapshot = self.project / "test_output" / "change_ledger_snapshots" / "stress-snapshot.json"
        snapshot.write_text(json.dumps({"schema_version": "stress-snapshot/1.0", "files": files}), encoding="utf-8")

    def start_sessions(self, count: int, prefix: str = "stress") -> list[str]:
        ids = [f"{prefix}-{index}" for index in range(count)]
        for session_id in ids:
            result = self.run_cli_category("start", [
                "start", "--task", "concurrency-stress", "--session-id", session_id,
                "--base-snapshot", "stress-snapshot.json", "--next", "stress test",
            ])
            if result["returncode"] != 0:
                message = f"start failed for {session_id}: {result.get('stderr', '')[-800:]}"
                raise RuntimeError(message)
            self.started_session_ids.append(session_id)
        return ids

    @staticmethod
    def claim_spec(index: int, sessions: list[str]) -> tuple[str, list[str]]:
        session = sessions[index % len(sessions)]
        kind = index % 10
        if kind in {0, 1, 2, 8}:
            bucket = index % 4
            name = "hot" if kind != 8 else "other"
            path = f"shared/{name}_{bucket}.txt"
            args = ["claim", "--session", session, "--path", path, "--mode", "file_write"]
        elif kind in {3, 4}:
            path = f"dirs/bucket_{index % 3}"
            args = ["claim", "--session", session, "--path", path, "--mode", "dir_write"]
        elif kind == 5:
            path = f"generated/asset_{index % 5}.json"
            args = ["claim", "--session", session, "--path", path, "--mode", "generated_assets"]
        elif kind == 6:
            args = [
                "claim", "--session", session, "--path", "tools/stress_regions.py",
                "--mode", "code_region", "--section", f"fn_{index % 12}",
            ]
        elif kind == 7:
            args = [
                "claim", "--session", session, "--path", "docs/stress_doc.md",
                "--mode", "doc_section", "--section", f"section_{index % 4}",
            ]
        else:
            path = f"workers/s{index % len(sessions)}/item_{index}.txt"
            args = ["claim", "--session", session, "--path", path, "--mode", "file_write"]
        if index % 5 == 0:
            args.extend(["--wait-seconds", "0.20"])
        args.extend(["--reason", f"AC-10 synthetic claim {index}"])
        return session, args

    def _assert_claims_completed(self, total: int, records: list[dict[str, Any]], allowed_codes: set[int]) -> None:
        completed = len(records) == total and all(
            item.get("returncode") in allowed_codes and not item.get("timed_out") for item in records
        )
        successful = sum(item["returncode"] == 0 for item in records)
        self.assert_true("all_claim_calls_completed_with_allowed_codes", completed, {
            "requested": total, "records": len(records), "successful": successful,
            "conflicts": sum(item["returncode"] == EXIT_CLAIM_CONFLICT for item in records),
            "unexpected": [
                {"returncode": item.get("returncode"), "stderr": item.get("stderr", "")[-400:]}
                for item in records if item.get("returncode") not in allowed_codes][:10],
        })

    def run_claims(self, sessions: list[str]) -> dict[str, Any]:
        total = int(self.cfg["claims"])
        jobs = [self.claim_spec(index, sessions)[1] for index in range(total)]

        def invoke(args: list[str]) -> dict[str, Any]:
            return self.run_cli_category("claim", args, timeout=45.0)

        with concurrent.futures.ThreadPoolExecutor(max_workers=int(self.cfg["claim_workers"])) as pool:
            records = list(pool.map(invoke, jobs))
        by_mode: dict[str, Counter[str]] = defaultdict(Counter)
        for args, record in zip(jobs, records, strict=True):
            mode = args[args.index("--mode") + 1]
            by_mode[mode][record["classification"]] += 1
        self._assert_claims_completed(total, records, {0, EXIT_CLAIM_CONFLICT})
        return {
            "requested": total,
            "sessions": len(sessions),
            "process_model": "one real sessionctl subprocess per claim; bounded concurrent subprocess slots",
            "concurrent_cli_slots": self.cfg["claim_workers"],
            "by_mode": {mode: dict(sorted(codes.items())) for mode, codes in sorted(by_mode.items())},
            "wait_requested_claims": sum("--wait-seconds" in args for args in jobs),
            "expected_conflict_exit_code": EXIT_CLAIM_CONFLICT,
        }

    def claim_wait_drills(self, sessions: list[str]) -> dict[str, Any]:
        owner, challenger = sessions[0], sessions[1]
        path = "wait/hot.txt"
        first = self.run_cli_category("claim_wait_setup", [
            "claim", "--session", owner, "--path", path, "--mode", "file_write",
        ])
        if first["returncode"] != 0:
            return {"success": False, "reason": "could not acquire initial wait claim"}

        def delayed_release() -> dict[str, Any]:
            time.sleep(0.55)
            return self.cli(["release", "--session", owner, "--path", path])

        releaser: dict[str, Any] = {}

        def release_later() -> None:
            nonlocal releaser
            releaser = delayed_release()
            self.results.add("delayed_release", releaser)

        thread = threading.Thread(target=release_later, name="stress-delayed-release", daemon=True)
        thread.start()
        started = time.perf_counter()
        waited = self.run_cli_category("claim_wait_success", [
            "claim", "--session", challenger, "--path", path, "--mode", "file_write",
            "--wait-seconds", "5",
        ], timeout=20.0)
        observed_success_wait = time.perf_counter() - started
        thread.join(timeout=15)

        timeout_result = self.run_cli_category("claim_wait_timeout", [
            "claim", "--session", owner, "--path", path, "--mode", "file_write",
            "--wait-seconds", "0.30",
        ], timeout=15.0)
        release = self.run_cli_category("wait_cleanup", [
            "release", "--session", challenger, "--path", path,
        ])
        success_ok = waited["returncode"] == 0 and releaser.get("returncode") == 0
        timeout_ok = (
            timeout_result["returncode"] == EXIT_CLAIM_CONFLICT
            and timeout_result.get("elapsed_ms", 0) >= 200
        )
        result = {
            "bounded_success": {
                "passed": success_ok, "exit_code": waited["returncode"],
                "observed_seconds": round(observed_success_wait, 3),
                "release_exit_code": releaser.get("returncode"),
            },
            "bounded_timeout": {
                "passed": timeout_ok, "exit_code": timeout_result["returncode"],
                "observed_ms": round(timeout_result.get("elapsed_ms", 0), 1),
                "configured_wait_seconds": 0.30,
            },
            "cleanup_release_exit_code": release["returncode"],
        }
        self.assert_true("claim_bounded_wait_success", success_ok, result["bounded_success"])
        self.assert_true("claim_bounded_wait_timeout", timeout_ok, result["bounded_timeout"])
        return result

    def _assert_heartbeat_reconcile(self, heartbeat_count: int, reconcile_count: int) -> None:
        heartbeat_failed = [item for item in self.results.records["heartbeat"] if item.get("returncode") != 0]
        reconcile_failed = [item for item in self.results.records["reconcile"] if item.get("returncode") != 0]
        self.assert_true("heartbeat_and_reconcile_all_completed", not heartbeat_failed and not reconcile_failed, {
            "heartbeat_requested": heartbeat_count, "heartbeat_failed": len(heartbeat_failed),
            "reconcile_requested": reconcile_count, "reconcile_failed": len(reconcile_failed),
            "reconcile_exit_codes": dict(Counter(str(item.get("returncode"))
                                                 for item in self.results.records["reconcile"])),
        })

    def heartbeat_and_reconcile(self, sessions: list[str]) -> None:
        heartbeat_count = int(self.cfg["heartbeats"])
        reconcile_count = int(self.cfg["reconciles"])
        heartbeat_jobs = [
            ["heartbeat", "--session", sessions[index % len(sessions)], "--next", f"stress heartbeat {index}"]
            for index in range(heartbeat_count)
        ]
        reconcile_jobs = [
            [
                "reconcile", "--session", sessions[index % len(sessions)],
                "--paths", "shared/hot_0.txt", "tools/stress_regions.py", "--json",
            ]
            for index in range(reconcile_count)
        ]
        jobs = [("heartbeat", args) for args in heartbeat_jobs]
        jobs += [("reconcile", args) for args in reconcile_jobs]

        def invoke(item: tuple[str, list[str]]) -> None:
            category, args = item
            self.run_cli_category(category, args, timeout=45.0)

        with concurrent.futures.ThreadPoolExecutor(max_workers=int(self.cfg["claim_workers"])) as pool:
            list(pool.map(invoke, jobs))
        self._assert_heartbeat_reconcile(heartbeat_count, reconcile_count)

    @staticmethod
    def baseline_child(directory: Path, lock_root: Path, index: int) -> int:
        sys.path.insert(0, str(TOOLS))
        from baseline_shard_store import update_shards

        owner = BASELINE_OWNERS[index % len(BASELINE_OWNERS)]
        key = f"{owner}/assets/asset_{index:04d}.json"
        started = time.perf_counter()
        try:
            update_shards(
                directory,
                {key: {"index": index, "writer_pid": os.getpid(), "value": f"synthetic-{index}"}},
                kind="stress_assets", lock_root=lock_root,
            )
            payload = {
                "ok": True, "index": index, "key": key, "writer_pid": os.getpid(),
                "update_ms": round((time.perf_counter() - started) * 1000, 2),
            }
            print(json.dumps(payload), flush=True)
            return 0
        except Exception as exc:  # 子进程必须把真实异常交给父进程汇总
            print(json.dumps({"ok": False, "index": index, "error": repr(exc)}), flush=True)
            return 1

    def baseline_one(self, index: int) -> dict[str, Any]:
        command = [
            str(PYTHON), str(Path(__file__).resolve()), "--baseline-worker",
            "--baseline-dir", str(self.baseline_dir), "--lock-root", str(self.baseline_lock_root),
            "--index", str(index),
        ]
        started = time.perf_counter()
        try:
            completed = subprocess.run(  # nosec B603 - 固定调用本脚本的基线子进程模式，无 shell 或外部输入拼接
                command, env=self.env, cwd=str(self.temp_root), capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=90, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            parsed: dict[str, Any] = {}
            for line in reversed((completed.stdout or "").splitlines()):
                try:
                    candidate = json.loads(line)
                    if isinstance(candidate, dict):
                        parsed = candidate
                        break
                except ValueError:
                    continue
            code = completed.returncode
            classification = "success" if code == 0 and parsed.get("ok") else "error"
            record = {
                "returncode": code, "classification": classification, "elapsed_ms": elapsed_ms,
                "stdout": completed.stdout, "stderr": completed.stderr, **parsed,
            }
        except subprocess.TimeoutExpired as exc:
            record = {
                "returncode": None, "classification": "error", "timed_out": True,
                "elapsed_ms": (time.perf_counter() - started) * 1000,
                "stdout": exc.stdout or "", "stderr": exc.stderr or "",
            }
        self.results.add("baseline_update", record)
        self._record_unexpected("baseline_update", record)
        return record

    def run_baseline(self) -> dict[str, Any]:
        total = int(self.cfg["baseline_entries"])
        with concurrent.futures.ThreadPoolExecutor(max_workers=int(self.cfg["baseline_workers"])) as pool:
            records = list(pool.map(self.baseline_one, range(total)))
        failed = [item for item in records if item.get("returncode") != 0 or item.get("timed_out")]
        self.assert_true("all_baseline_update_processes_completed", len(records) == total and not failed, {
            "requested": total, "records": len(records), "failed": len(failed),
            "samples": [
                {"index": item.get("index"), "returncode": item.get("returncode"),
                 "stderr": str(item.get("stderr", ""))[-500:], "stdout": str(item.get("stdout", ""))[-500:]}
                for item in failed[:5]
            ],
        })
        return {
            "requested": total, "independent_interpreters": total,
            "concurrent_slots": self.cfg["baseline_workers"],
            "lock_timeout_seconds": 30,
            "child_update_ms_p50": percentiles([
                float(item["update_ms"]) for item in records if "update_ms" in item
            ])["p50_ms"],
        }

    @staticmethod
    def _legacy_unknown_passed(result: dict[str, Any], report: dict[str, Any],
                              after: dict[str, Any], own_active: list[dict[str, Any]]) -> bool:
        return (result["returncode"] == EXIT_CLAIM_CONFLICT
                and report.get("blocked") is True and report.get("would_recover") == 0
                and report.get("classification", {}).get("state") == "identity_unknown"
                and after.get("status") == "active"
                and len(own_active) == 1 and own_active[0].get("status") == "active")

    def recover_legacy_unknown(self, sessions: list[str]) -> dict[str, Any]:
        session_id = sessions[-1]
        self.run_cli_category("recovery_setup", [
            "claim", "--session", session_id, "--path", "recovery/legacy.txt", "--mode", "file_write",
        ])
        path = self.home / "sessions" / f"{session_id}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["pid"] = 0
        payload["pid_scope"] = "legacy_unknown"
        payload["process_identity"] = {"pid": 0, "pid_scope": "legacy_unknown", "process_started_at": ""}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        started = time.perf_counter()
        result = self.cli([
            "recover-session", "--session", session_id, "--approved-by", "user",
            "--reason", "AC-10 legacy unknown dry-run",
        ], timeout=30)
        result["elapsed_ms"] = (time.perf_counter() - started) * 1000
        # CLI 的安全阻断退出码为 3；这不是 claim 冲突，而是预期恢复结果。
        result["classification"] = "success" if result["returncode"] == EXIT_CLAIM_CONFLICT else "error"
        self.results.add("recovery_legacy_unknown", result)
        report: dict[str, Any] = {}
        with contextlib.suppress(ValueError):
            report = json.loads(result["stdout"])
        after = json.loads(path.read_text(encoding="utf-8"))
        own_active = self._recovery_claims(session_id, "recovery/legacy.txt")
        passed = self._legacy_unknown_passed(result, report, after, own_active)
        self.assert_true("legacy_unknown_dry_run_blocks_without_mutation", passed, {
            "exit_code": result["returncode"], "report": report,
            "session_status": after.get("status"), "claim_still_active": len(own_active) == 1,
        })
        return {"passed": passed, "exit_code": result["returncode"], "report": report}

    @staticmethod
    def _process_started_at(pid: int) -> str:
        try:
            sys.path.insert(0, str(TOOLS))
            from session_process_identity import process_started_at
            started, error = process_started_at(pid)
            return started if not error else ""
        except Exception:
            return ""

    @staticmethod
    def _terminate_controlled_child() -> tuple[int, str]:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        child = subprocess.Popen(  # nosec B603 - 仅启动固定测试命令，无外部输入
            [str(PYTHON), "-c", "import time; time.sleep(30)"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creationflags,
        )
        started_at = Stress._process_started_at(child.pid)
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
        return child.pid, started_at

    def _rewrite_as_synthetic_host(self, session_id: str, pid: int, started_at: str) -> Path:
        path = self.home / "sessions" / f"{session_id}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload.update({
            "pid": pid, "pid_scope": "persistent_host",
            "process_identity": {
                "pid": pid, "pid_scope": "persistent_host",
                "process_started_at": started_at, "host": environment_host(),
                "synthetic_record": True,
            },
        })
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return path

    def _recovery_claims(self, session_id: str, claim_path: str = "recovery/dead.txt") -> list[dict[str, Any]]:
        claims = []
        for item_path in (self.home / "claims" / "files").glob("*.json"):
            item = json.loads(item_path.read_text(encoding="utf-8"))
            if item.get("session_id") == session_id and item.get("path") == claim_path:
                claims.append(item)
        return claims

    @staticmethod
    def _parse_cli_json(record: dict[str, Any]) -> dict[str, Any]:
        try:
            return json.loads(record.get("stdout", ""))
        except ValueError:
            return {}

    @staticmethod
    def _dead_host_safe_non_mutation(dry: dict[str, Any], dry_report: dict[str, Any],
                                     after_unknown: dict[str, Any], dead_claim_files: list[dict[str, Any]]) -> bool:
        return (dry["returncode"] == EXIT_CLAIM_CONFLICT and dry_report.get("blocked") is True
                and dry_report.get("would_recover") == 0 and after_unknown.get("status") == "active"
                and len(dead_claim_files) == 1 and dead_claim_files[0].get("status") == "active")

    @staticmethod
    def _dead_host_apply_passed(applied: dict[str, Any], apply_report: dict[str, Any], session_id: str,
                                after: dict[str, Any], own_claims: list[dict[str, Any]]) -> bool:
        return (applied["returncode"] == 0 and session_id in apply_report.get("recovered", [])
                and after.get("status") == "recovered"
                and all(item.get("status") == "released" for item in own_claims))

    def _unresolved_dead_host_result(self, session_id: str, path: Path, dry: dict[str, Any],
                                      dry_report: dict[str, Any], state: str, result: dict[str, Any]) -> dict[str, Any]:
        after_unknown = json.loads(path.read_text(encoding="utf-8"))
        dead_claim_files = self._recovery_claims(session_id)
        blocked_safely = self._dead_host_safe_non_mutation(dry, dry_report, after_unknown, dead_claim_files)
        result.update({
            "status": "unknown" if state != "process_dead" else "failed",
            "reason": "无法可靠判定 process_dead；未执行 apply，不声称崩溃恢复通过",
            "dry_run_exit_code": dry["returncode"], "dry_run_report": dry_report,
            "safe_non_mutation": blocked_safely, "session_status": after_unknown.get("status"),
        })
        self.assert_true("synthetic_process_dead_unresolved_safe_block", blocked_safely, result)
        return result

    def recover_synthetic_dead_host(self, sessions: list[str]) -> dict[str, Any]:
        """真实已退出 PID + 合成 persistent_host 记录；不冒充真实宿主崩溃。"""
        session_id = sessions[0] + "-dead"
        started_session = self.run_cli_category("recovery_dead_setup_start", [
            "start", "--task", "concurrency-stress-dead", "--session-id", session_id,
            "--base-snapshot", "stress-snapshot.json",
        ])
        if started_session["returncode"] != 0:
            self.assert_true("synthetic_process_dead_setup", False, {"stage": "start", "result": started_session})
            return {"status": "unknown", "session_created": False, "reason": "synthetic session start failed"}
        self.recovery_session_ids.add(session_id)
        claimed = self.run_cli_category("recovery_dead_setup_claim", [
            "claim", "--session", session_id, "--path", "recovery/dead.txt", "--mode", "file_write",
        ])
        if claimed["returncode"] != 0:
            self.assert_true("synthetic_process_dead_setup", False, {"stage": "claim", "result": claimed})
            return {"status": "unknown", "session_created": True, "reason": "synthetic claim failed"}

        pid, started_at = self._terminate_controlled_child()
        path = self._rewrite_as_synthetic_host(session_id, pid, started_at)

        dry = self.run_cli_category("recovery_dead_dry_run", [
            "recover-session", "--session", session_id, "--approved-by", "omega",
            "--reason", "AC-10 synthetic dead host dry-run",
        ], timeout=30)
        dry_report = self._parse_cli_json(dry)
        state = dry_report.get("classification", {}).get("state", "unknown")
        result: dict[str, Any] = {
            "record_type": "synthetic_persistent_host",
            "dead_pid_source": "controlled_subprocess_terminated_before_recovery",
            "process_start_identity_available": bool(started_at), "classification_state": state,
            "real_host_crash_verified": False,
            "note": "仅验证合成记录的恢复路径；不是真实持久对话宿主崩溃，PID 复用由启动时间防护。",
        }
        if state != "process_dead" or dry["returncode"] != 0:
            return self._unresolved_dead_host_result(session_id, path, dry, dry_report, state, result)

        applied = self.run_cli_category("recovery_dead_apply", [
            "recover-session", "--session", session_id, "--approved-by", "omega", "--apply",
            "--reason", "AC-10 synthetic dead host apply",
        ], timeout=30)
        apply_report = self._parse_cli_json(applied)
        after = json.loads(path.read_text(encoding="utf-8"))
        own_claims = self._recovery_claims(session_id)
        passed = self._dead_host_apply_passed(applied, apply_report, session_id, after, own_claims)
        result.update({
            "status": "verified_synthetic" if passed else "failed", "dry_run": dry_report, "apply": apply_report,
            "session_status": after.get("status"), "claims_released": len(own_claims),
        })
        self.assert_true("synthetic_process_dead_apply_recovers_claims", passed, result)
        return result

    def _read_control_json(self) -> tuple[list[str], int, list[dict[str, Any]], list[dict[str, Any]], int]:
        errors: list[str] = []
        other_count = 0
        for path in sorted(self.home.rglob("*.json")):
            if path.parent in {self.home / "sessions", self.home / "claims" / "files"}:
                continue
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(value, (dict, list)):
                    errors.append(f"JSON top-level not object/array: {path.name}")
                other_count += 1
            except (OSError, ValueError) as exc:
                errors.append(f"{path.relative_to(self.home)}: {exc}")
        sessions = self._read_session_files(errors)
        claims = self._read_claim_files(errors)
        jsonl_count = self._check_jsonl_files(errors)
        return errors, other_count, sessions, claims, jsonl_count

    def _read_session_files(self, errors: list[str]) -> list[dict[str, Any]]:
        sessions = []
        for path in sorted((self.home / "sessions").glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if payload.get("session_id") != path.stem:
                    errors.append(f"session id mismatch: {path.name}")
                sessions.append(payload)
            except (OSError, ValueError) as exc:
                errors.append(f"{path.name}: {exc}")
        return sessions

    def _read_claim_files(self, errors: list[str]) -> list[dict[str, Any]]:
        claims = []
        for path in sorted((self.home / "claims" / "files").glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if not payload.get("claim_id") or not payload.get("path") or not payload.get("session_id"):
                    errors.append(f"claim fields missing: {path.name}")
                claims.append(payload)
            except (OSError, ValueError) as exc:
                errors.append(f"{path.name}: {exc}")
        return claims

    def _check_jsonl_files(self, errors: list[str]) -> int:
        paths = sorted(self.home.rglob("*.jsonl"))
        for path in paths:
            try:
                for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    if line.strip() and not isinstance(json.loads(line), dict):
                        errors.append(f"{path.name}:{line_number} not object")
            except (OSError, ValueError) as exc:
                errors.append(f"{path.relative_to(self.home)}: {exc}")
        return len(paths)

    @staticmethod
    def _duplicate_claim_keys(active_claims: list[dict[str, Any]]) -> dict[str, list[str]]:
        by_key: dict[tuple[str, str], list[str]] = defaultdict(list)
        for claim in active_claims:
            by_key[(claim["path"].casefold(), claim.get("section", ""))].append(claim["session_id"])
        return {
            f"{path}#{section}": owners for (path, section), owners in by_key.items()
            if len(set(owners)) > 1
        }

    def _cross_session_overlaps(self, active_claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
        from session_control_store import ControlStore

        checker = ControlStore(home=self.home, project_root=self.project, stale_seconds=1800)
        overlaps = []
        for left_index, left in enumerate(active_claims):
            for right in active_claims[left_index + 1:]:
                if left["session_id"] == right["session_id"]:
                    continue
                covered = ControlStore._claim_covers(
                    checker, left, right["path"], right.get("section", ""),
                ) or ControlStore._claim_covers(
                    checker, right, left["path"], left.get("section", ""),
                )
                if covered:
                    overlaps.append({
                        "left": [left["session_id"], left["path"], left.get("section", ""), left.get("mode")],
                        "right": [right["session_id"], right["path"], right.get("section", ""), right.get("mode")],
                    })
        return overlaps

    def _session_status(self, json_errors: list[str]) -> tuple[dict[str, Any], dict[str, Any]]:
        status = self.cli(["status", "--all", "--json"], timeout=60)
        try:
            status_payload = json.loads(status["stdout"])
        except ValueError as exc:
            json_errors.append(f"status JSON: {exc}")
            status_payload = {}
        return status, status_payload

    @staticmethod
    def _corrupt_status_issues(status_payload: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            issue for issue in status_payload.get("issues", [])
            if "corrupt" in str(issue.get("type", "")) or "invalid" in str(issue.get("type", ""))
        ]

    def _record_final_status(self, status: dict[str, Any]) -> None:
        self.results.add("final_status", {
            "returncode": status["returncode"], "classification": "success" if status["returncode"] == 0 else "error",
            "elapsed_ms": status.get("elapsed_ms", 0),
        })

    def verify_session_state(self) -> dict[str, Any]:
        json_errors, other_json_count, sessions, claims, jsonl_count = self._read_control_json()
        leftover_temps = [
            str(path.relative_to(self.home)) for path in self.home.rglob("*.tmp")
            if path.is_file()
        ]
        active_claims = [item for item in claims if item.get("status") == "active"]
        duplicate_active_keys = self._duplicate_claim_keys(active_claims)
        cross_session_overlaps = self._cross_session_overlaps(active_claims)

        status, status_payload = self._session_status(json_errors)
        corrupt_issues = self._corrupt_status_issues(status_payload)
        status_claim_count = len(status_payload.get("claims", []))
        session_ids = {item.get("session_id") for item in sessions}
        expected_sessions = set(self.started_session_ids)
        expected_sessions.update(self.recovery_session_ids)
        passed = all((
            not json_errors, not corrupt_issues, status["returncode"] == 0,
            session_ids == expected_sessions, status_claim_count == len(active_claims),
            not leftover_temps, not duplicate_active_keys, not cross_session_overlaps,
        ))
        details = {
            "session_files": len(sessions), "expected_sessions": len(expected_sessions),
            "missing_sessions": sorted(expected_sessions - session_ids),
            "unexpected_sessions": sorted(str(item) for item in session_ids - expected_sessions),
            "claim_files": len(claims), "other_json_files": other_json_count, "jsonl_files": jsonl_count,
            "active_claims": len(active_claims), "status_claims": status_claim_count,
            "status_exit_code": status["returncode"], "json_errors": json_errors[:20],
            "corrupt_issues": corrupt_issues, "leftover_temps": leftover_temps,
            "duplicate_active_keys": duplicate_active_keys, "cross_session_overlaps": cross_session_overlaps[:10],
        }
        self.assert_true("session_claim_and_audit_json_integrity", passed, details)
        self._record_final_status(status)
        return details

    def _check_baseline_shards(self) -> tuple[list[str], list[Path]]:
        parse_errors: list[str] = []
        shard_files = sorted(self.baseline_dir.glob("*.json"))
        for path in shard_files:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if payload.get("schema_version") != 2 or payload.get("kind") != "stress_assets":
                    parse_errors.append(f"bad schema/kind: {path.name}")
                if not isinstance(payload.get("entries"), dict):
                    parse_errors.append(f"entries not object: {path.name}")
            except (OSError, ValueError) as exc:
                parse_errors.append(f"{path.name}: {exc}")
        return parse_errors, shard_files

    @staticmethod
    def _expected_baseline_keys(expected: int) -> set[str]:
        return {
            f"{BASELINE_OWNERS[index % len(BASELINE_OWNERS)]}/assets/asset_{index:04d}.json"
            for index in range(expected)
        }

    @staticmethod
    def _wrong_baseline_values(entries: dict[str, Any]) -> list[str]:
        wrong_values = []
        for key, value in entries.items():
            try:
                expected_index = int(key.rsplit("asset_", 1)[1].split(".", 1)[0])
            except (IndexError, ValueError):
                expected_index = -1
            invalid = (not isinstance(value, dict) or value.get("index") != expected_index
                       or not isinstance(value.get("writer_pid"), int)
                       or value.get("value") != f"synthetic-{expected_index}")
            if invalid:
                wrong_values.append(key)
        return wrong_values

    def verify_baseline(self, expected: int) -> dict[str, Any]:
        sys.path.insert(0, str(TOOLS))
        from baseline_shard_store import load_shards

        parse_errors, shard_files = self._check_baseline_shards()
        entries: dict[str, Any] = {}
        load_error = ""
        try:
            _metadata, entries = load_shards(self.baseline_dir)
        except Exception as exc:
            load_error = repr(exc)
        expected_keys = self._expected_baseline_keys(expected)
        missing = sorted(expected_keys - set(entries))
        unexpected = sorted(set(entries) - expected_keys)
        wrong_values = self._wrong_baseline_values(entries)
        temporary_files = [path.name for path in self.baseline_dir.glob(".*.tmp")]
        passed = all((
            expected == len(entries), not missing, not unexpected, not wrong_values,
            not parse_errors, not load_error, not temporary_files,
        ))
        details = {
            "expected_entries": expected, "actual_entries": len(entries), "shard_files": len(shard_files),
            "missing_count": len(missing), "unexpected_count": len(unexpected), "wrong_values": wrong_values[:10],
            "parse_errors": parse_errors[:20], "load_error": load_error, "temporary_files": temporary_files,
            "owners": sorted({key.split("/", 1)[0] for key in entries}),
        }
        self.assert_true("baseline_300_entries_lossless_json_parseable" if expected == 300
                         else "baseline_smoke_entries_lossless_json_parseable", passed, details)
        return details

    def _assert_isolated_paths(self) -> None:
        isolated_paths = (self.project, self.home, self.baseline_dir, self.baseline_lock_root)
        isolation_ok = all(path.resolve().is_relative_to(self.temp_root.resolve()) for path in isolated_paths)
        self.assert_true("all_coordination_paths_inside_temporary_root", isolation_ok, {
            "temporary_root": str(self.temp_root),
            "paths": [str(path) for path in isolated_paths],
            "environment_home": self.env.get("XIAOXI_SESSION_CONTROL_HOME"),
        })

    def _assert_no_unexpected_operations(self) -> None:
        self.assert_true("no_unexpected_operation_errors", not self.unexpected, {
            "count": len(self.unexpected), "samples": self.unexpected,
        })

    def _operations_summary(self) -> dict[str, Any]:
        operations = {
            category: self.results.summary(category)
            for category in sorted(self.results.records)
        }
        operations["_total"] = {
            "calls": sum(len(items) for items in self.results.records.values()),
            "timed_out": sum(bool(item.get("timed_out")) for items in self.results.records.values() for item in items),
            **{
                field: sum(self.results.summary(category)[field] for category in self.results.records)
                for field in ("success", "conflict", "error", "other")
            },
        }
        return operations

    def run(self) -> dict[str, Any]:
        self._assert_isolated_paths()
        self.prepare_project()
        sessions = self.start_sessions(int(self.cfg["sessions"]))
        claims = self.run_claims(sessions)
        wait = self.claim_wait_drills(sessions)
        self.heartbeat_and_reconcile(sessions)
        baseline = self.run_baseline()
        legacy = self.recover_legacy_unknown(sessions)
        dead = self.recover_synthetic_dead_host(sessions)
        session_integrity = self.verify_session_state()
        baseline_integrity = self.verify_baseline(int(self.cfg["baseline_entries"]))
        self._assert_no_unexpected_operations()
        elapsed = time.perf_counter() - self.started
        operations = self._operations_summary()
        all_passed = all(item["passed"] for item in self.assertions)
        return {
            "schema_version": "concurrency-stress/1.0", "scale": self.scale, "success": all_passed,
            "exit_code": 0 if all_passed else 1, "started_at": self.started_at, "finished_at": utc_now(),
            "duration_seconds": round(elapsed, 3), "environment": self.environment,
            "isolation": {
                "temporary_root": str(self.temp_root), "project_root": str(self.project),
                "control_home": str(self.home), "baseline_directory": str(self.baseline_dir),
                "baseline_lock_root": str(self.baseline_lock_root), "real_session_home_used": False,
                "real_baseline_used": False, "real_user_manuscripts_used": False,
                "cleanup": "TemporaryDirectory removed before the JSON report is written",
            },
            "configuration": self.cfg, "operations": operations, "claims": claims, "wait": wait,
            "baseline": {**baseline, "integrity": baseline_integrity},
            "recovery": {"legacy_unknown": legacy, "synthetic_process_dead": dead},
            "session_integrity": session_integrity,
            "integrity": {"assertions": self.assertions, "all_passed": all_passed},
            "limitations": [
                "claim 延迟为 CLI 墙钟时间，包含解释器启动、锁等待、扫描和有限重试，不是纯锁等待。",
                "process_dead 使用受控退出 PID 的合成 persistent_host 记录，不代表真实持久宿主崩溃。",
                "仅终止演练自行创建的受控子进程；未触碰其他进程，未修改真实 session、基线、manifest、R5 或用户原稿。",
                "跨平台锁实现不同；本次结论以报告 environment 中的实际平台为准。",
            ],
        }


def environment_host() -> str:
    return os.environ.get("COMPUTERNAME") or platform.node()


def write_report(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AC-10 隔离并发压力与恢复证据（stdlib only）")
    parser.add_argument("--scale", choices=sorted(SCALES), default="full", help="smoke 快速自测；full 为 500 claims/300 基线")
    parser.add_argument("--output", default="test_output/concurrency_stress_report.json", help="JSON 报告路径；相对路径基于项目根")
    parser.add_argument("--baseline-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--baseline-dir", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--lock-root", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--index", type=int, help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def _baseline_worker_result(args: argparse.Namespace) -> int | None:
    if not args.baseline_worker:
        return None
    if args.baseline_dir is None or args.lock_root is None or args.index is None:
        return 2
    return Stress.baseline_child(args.baseline_dir, args.lock_root, args.index)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    worker_result = _baseline_worker_result(args)
    if worker_result is not None:
        return worker_result

    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    began = time.perf_counter()
    report: dict[str, Any]
    with tempfile.TemporaryDirectory(prefix="xiaoxi-concurrency-stress-") as temporary:
        stress = Stress(args.scale, Path(temporary))
        try:
            report = stress.run()
        except Exception as exc:
            report = {
                "schema_version": "concurrency-stress/1.0", "scale": args.scale,
                "success": False, "exit_code": 1, "environment": Stress._environment(),
                "duration_seconds": round(time.perf_counter() - began, 3),
                "fatal_error": repr(exc),
                "traceback": traceback.format_exc(limit=8),
                "unexpected_operation_samples": stress.unexpected,
                "integrity": {"assertions": stress.assertions, "all_passed": False},
                "limitations": ["运行因异常中止；不得将本报告解释为完整性通过。"],
            }
    report["report_path"] = str(output)
    write_report(output, report)
    summary = (
        f"concurrency-stress scale={args.scale} success={report.get('success')} "
        f"duration={report.get('duration_seconds')}s output={output}"
    )
    print(summary)
    if not report.get("success"):
        failed = [item["name"] for item in report.get("integrity", {}).get("assertions", []) if not item.get("passed")]
        print("FAILED_ASSERTIONS=" + ", ".join(failed))
        if report.get("fatal_error"):
            print("FATAL=" + str(report["fatal_error"]))
    return int(report.get("exit_code", 1))


if __name__ == "__main__":
    raise SystemExit(main())
