#!/usr/bin/env python3
"""sessionctl CLI：参数解析与退出码；协调实现见 session_control_store。"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from session_cli_commands import execute as execute_command
from session_control_store import (  # noqa: F401  # 测试与调用方兼容导出
    EXIT_AUTHORITY_CONFLICT,
    EXIT_BAD_ARGUMENT,
    EXIT_BASELINE_MISSING,
    EXIT_CLAIM_CONFLICT,
    EXIT_OK,
    EXIT_REVISION_CONFLICT,
    EXIT_SESSION_NOT_FOUND,
    EXIT_STORAGE,
    ControlError,
    ControlStore,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="会话协调与防漂移")
    parser.add_argument("--project-root", help="项目根，默认由脚本位置推断")
    parser.add_argument("--control-home", help="协调目录，默认 test_output/session_control")
    parser.add_argument("--stale-seconds", type=int, default=1800)
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start")
    start.add_argument("--task", required=True)
    start.add_argument("--title", default="")
    start.add_argument("--role", choices=["worker", "omega"], default="worker")
    start.add_argument("--session-id")
    start.add_argument("--spec")
    start.add_argument("--tasks")
    start.add_argument("--handoff", action="append", default=[])
    start.add_argument("--next", dest="next_action", default="继续当前任务")
    start.add_argument("--base-snapshot")
    start.add_argument("--hash-path", action="append", default=[])

    status = sub.add_parser("status")
    status.add_argument("--json", action="store_true")
    status.add_argument("--all", action="store_true")

    claim = sub.add_parser("claim")
    claim.add_argument("--session", required=True)
    claim.add_argument("--path", required=True)
    claim.add_argument("--mode", choices=["file_write", "dir_write", "doc_section", "code_region", "generated_assets"],
                       default="file_write")
    claim.add_argument("--section", default="")
    claim.add_argument("--reason", default="")
    claim.add_argument("--wait-seconds", type=float, default=0.0)

    release = sub.add_parser("release")
    release.add_argument("--session", required=True)
    release.add_argument("--path")
    release.add_argument("--token")
    release.add_argument("--all", action="store_true")

    heartbeat = sub.add_parser("heartbeat")
    heartbeat.add_argument("--session", required=True)
    heartbeat.add_argument("--next")

    block = sub.add_parser("block")
    block.add_argument("--session", required=True)
    block.add_argument("--reason", required=True)
    block.add_argument("--external", action="store_true")

    finish = sub.add_parser("finish")
    finish.add_argument("--session", required=True)
    finish.add_argument("--next", default="已完成，等待 Ω 整合")
    finish.add_argument("--breakpoint")
    finish.add_argument("--merged", action="store_true")
    finish.add_argument("--verify", action="append", default=[], help="命令=pass/fail，可重复")
    finish.add_argument("--changed", action="append", default=[])

    reconcile = sub.add_parser("reconcile")
    reconcile.add_argument("--session", required=True)
    reconcile.add_argument("--paths", nargs="*", default=[])
    reconcile.add_argument("--json", action="store_true")
    reconcile.add_argument("--region", default="")
    reconcile.add_argument("--review-hashes", action="store_true",
                           help="逐路径核对差异后，显式确认当前哈希；不覆盖或合并文本")

    reconcile_region = sub.add_parser("reconcile-region")
    reconcile_region.add_argument("--session", required=True)
    reconcile_region.add_argument("--path", required=True)
    reconcile_region.add_argument("--region", required=True)

    render = sub.add_parser("render-current")
    render.add_argument("--expected-revision", type=int)

    decide = sub.add_parser("decide")
    decide.add_argument("--task", required=True)
    decide.add_argument("--summary", required=True)
    decide.add_argument("--topic", default="general")
    decide.add_argument("--actor", choices=["user", "omega", "session"], default="user")
    decide.add_argument("--supersedes", action="append", default=[])
    decide.add_argument("--spec")
    decide.add_argument("--tasks")
    decide.add_argument("--handoff", action="append", default=[])
    decide.add_argument("--scope-path", action="append", default=[])
    decide.add_argument("--source-ref", default="")
    decide.add_argument("--scope", choices=["task", "global"], default="task")
    decide.add_argument("--priority", choices=["normal", "high", "critical"], default="normal")
    decide.add_argument("--owner-session", default="")
    decide.add_argument("--expires-at", default="")

    close_decision = sub.add_parser("close-decision")
    close_decision.add_argument("--decision", required=True)
    close_decision.add_argument("--actor", choices=["user", "omega"], default="user")
    close_decision.add_argument("--reason", default="")

    bind = sub.add_parser("bind-doc")
    bind.add_argument("--task", required=True)
    bind.add_argument("--kind", choices=["spec", "tasks", "handoff"], required=True)
    bind.add_argument("--path", required=True)
    bind.add_argument("--decision", required=True)
    bind.add_argument("--status", choices=["current", "historical"], default="current")

    override = sub.add_parser("override")
    override.add_argument("--path", required=True)
    override.add_argument("--old-session", required=True)
    override.add_argument("--new-session", required=True)
    override.add_argument("--reason", required=True)
    override.add_argument("--approved-by", required=True)

    recover = sub.add_parser("recover-session")
    recover.add_argument("--session", required=True)
    recover.add_argument("--approved-by", choices=["user", "omega"], required=True)
    recover.add_argument("--apply", action="store_true")
    recover.add_argument("--force", action="store_true")
    recover.add_argument("--reason", default="")
    recover.add_argument("--acknowledge-hash-drift", action="store_true",
                         help="user/Ω 已逐路径核对未知改动并明确承担回收责任")

    register_host = sub.add_parser("register-host")
    register_host.add_argument("--session", required=True)
    register_host.add_argument("--pid", type=int, required=True,
                               help="持久 TRAE/终端宿主 PID，而非一次性 sessionctl CLI PID")

    audit = sub.add_parser("audit")
    audit.add_argument("--task")
    audit.add_argument("--session")
    audit.add_argument("--json", action="store_true")
    sub.add_parser("doctor")
    documents = sub.add_parser("documents")
    documents.add_argument("--task")
    decisions = sub.add_parser("decisions")
    decisions.add_argument("--task")
    decisions.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(stream, io.TextIOWrapper):
                stream.reconfigure(errors="replace")
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        store = ControlStore(args.control_home, args.project_root, args.stale_seconds)
        return execute_command(store, args)
    except ControlError as exc:
        print(f"SESSION-ERROR code={exc.code}: {exc}", file=sys.stderr)
        if exc.details:
            print(json.dumps(exc.details, ensure_ascii=False), file=sys.stderr)
        print(f"NEXT: {exc.next_action}", file=sys.stderr)
        return exc.code
    except OSError as exc:
        print(f"SESSION-ERROR code=7: 存储失败: {exc}", file=sys.stderr)
        return EXIT_STORAGE


if __name__ == "__main__":
    raise SystemExit(main())
