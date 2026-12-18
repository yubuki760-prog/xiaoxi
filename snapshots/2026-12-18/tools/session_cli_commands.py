"""sessionctl 子命令实现：从主入口分离，保持薄 CLI 与稳定输出。"""
from __future__ import annotations

import contextlib
import json
from typing import Any

if __package__:
    from .session_control_store import EXIT_STORAGE, ControlError, ControlStore
else:
    from session_control_store import EXIT_STORAGE, ControlError, ControlStore


def _render_quiet(store: ControlStore) -> None:
    with contextlib.suppress(ControlError):
        store.render()


def _start(store: ControlStore, args: Any) -> int:
    session = store.start(args.task, args.title, args.role, args.session_id, args.spec,
                          args.tasks, args.handoff, args.next_action, args.base_snapshot,
                          args.hash_path)
    print(f"SESSION-STARTED {session['session_id']} base={session['base_snapshot']}")
    print(f"next: {session['next_action']}")
    _render_quiet(store)
    print("后续普通收尾: finish --session " + session["session_id"])
    return 0


def _status(store: ControlStore, args: Any) -> int:
    data = store.status(args.all)
    if args.json:
        print(json.dumps(data, ensure_ascii=False))
        return 0
    for session in data["sessions"]:
        print(f"{session['session_id']} [{session.get('status')}] {session.get('next_action', '')}")
    for issue in data["issues"]:
        print(f"ISSUE {issue['type']}: {json.dumps(issue, ensure_ascii=False)}")
    hidden = int(data.get("hidden_stale") or 0)
    if not args.all and hidden:
        print(f"HIDDEN {hidden} stale blocked_external sessions (status --all 查看全量)")
    print(f"CLAIMS {len(data['claims'])}; ISSUES {len(data['issues'])}")
    return 0


def _claim(store: ControlStore, args: Any) -> int:
    claim = store.claim(args.session, args.path, args.mode, args.section, args.reason,
                        wait_seconds=args.wait_seconds)
    print(f"CLAIM-OK {claim['path']} generation={claim['generation']} token={claim['token']}")
    return 0


def _release(store: ControlStore, args: Any) -> int:
    result = store.release(args.session, args.path, args.token, args.all)
    print("RELEASE-OK " + (str(len(result)) if isinstance(result, list) else result["path"]))
    return 0


def _heartbeat(store: ControlStore, args: Any) -> int:
    session = store.heartbeat(args.session, args.next)
    print(f"HEARTBEAT-OK {session['session_id']} {session['last_heartbeat_at']}")
    return 0


def _block(store: ControlStore, args: Any) -> int:
    session = store.block(args.session, args.reason, args.external)
    print(f"SESSION-{session['status'].upper()} {session['session_id']}")
    return 0


def _finish(store: ControlStore, args: Any) -> int:
    verified = []
    for item in args.verify:
        command_text, separator, result = item.rpartition("=")
        verified.append({"command": command_text if separator else item,
                          "result": result if separator else "recorded"})
    session = store.finish(args.session, args.next, args.breakpoint, args.merged,
                           verified, args.changed)
    print(f"SESSION-{session['status'].upper()} {session['session_id']} claims_released=yes")
    _render_quiet(store)
    return 0


def _reconcile(store: ControlStore, args: Any) -> int:
    report = store.reconcile(args.session, args.paths,
                             review_hashes=getattr(args, "review_hashes", False))
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
        return 0
    for path, info in report["paths"].items():
        print(f"{info['status']}: {path} owner={info['claim_owner']}")
    print(f"RECONCILE-OK scanned={report['scanned_files']} llm=false "
          f"report={report.get('report_path', '')}")
    return 0


def _reconcile_region(store: ControlStore, args: Any) -> int:
    result = store.reconcile_region(args.session, args.path, args.region)
    reviewed_hash = result.get("reviewed_hash") or "pending-new-file"
    print(f"RECONCILE-REGION-OK {result['path']}#{result['region']} hash={reviewed_hash[:12]}")
    return 0


def _render(store: ControlStore, args: Any) -> int:
    payload = store.render(args.expected_revision)
    print(f"CURRENT-OK revision={payload['revision']} sessions={len(payload['sessions'])}")
    return 0


def _decide(store: ControlStore, args: Any) -> int:
    decision = store.decide(args.task, args.summary, args.topic, args.actor,
                            args.supersedes, args.spec, args.tasks, args.handoff,
                            args.scope_path, args.source_ref, args.scope,
                            args.priority, args.owner_session, args.expires_at)
    print(f"DECISION-OK {decision['decision_id']} task={decision['task_id']} "
          f"scope={decision['scope']['kind']} priority={decision['priority']}")
    _render_quiet(store)
    return 0


def _close_decision(store: ControlStore, args: Any) -> int:
    decision = store.close_decision(args.decision, actor=args.actor, reason=args.reason)
    print(f"DECISION-CLOSED {decision['decision_id']} by={decision['closed_by']}")
    _render_quiet(store)
    return 0


def _bind_doc(store: ControlStore, args: Any) -> int:
    record = store.bind_doc(args.task, args.kind, args.path, args.decision, args.status)
    if args.status == "historical":
        print(f"DOC-HISTORICAL {args.task} {args.kind}={args.path}")
    else:
        print(f"DOC-CURRENT {args.task} {args.kind}={record.get('current_' + args.kind, args.path)}")
    return 0


def _override(store: ControlStore, args: Any) -> int:
    claim = store.override(args.path, args.old_session, args.new_session,
                           args.reason, args.approved_by)
    print(f"OVERRIDE-OK generation={claim['generation']} new_token={claim['token']}")
    return 0


def _register_host(store: ControlStore, args: Any) -> int:
    session = store.register_host(args.session, args.pid)
    identity = session["process_identity"]
    print(f"HOST-REGISTERED {session['session_id']} pid={identity['pid']} "
          f"started_at={identity.get('process_started_at', '')}")
    return 0


def _recover_session(store: ControlStore, args: Any) -> int:
    report = store.recover_session(
        args.session, approved_by=args.approved_by, apply=args.apply,
        force=args.force, reason=args.reason,
        acknowledge_hash_drift=getattr(args, "acknowledge_hash_drift", False),
    )
    print(json.dumps(report, ensure_ascii=False))
    return 3 if report.get("blocked") else 0


def _audit(store: ControlStore, args: Any) -> int:
    data = store.audit(args.task, args.session)
    if args.json:
        print(json.dumps(data, ensure_ascii=False))
    else:
        print(f"sessions={len(data['sessions'])} decisions={len(data['decisions'])} "
              f"overrides={len(data['overrides'])}")
    return 0


def _doctor(store: ControlStore, _args: Any) -> int:
    report = store.doctor()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else EXIT_STORAGE


def _documents(store: ControlStore, args: Any) -> int:
    data = store.documents.get(args.task) if args.task else store.documents
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def _decisions(store: ControlStore, args: Any) -> int:
    data = store.active_decisions(args.task)
    if args.json:
        print(json.dumps(data, ensure_ascii=False))
        return 0
    for decision in data:
        print(f"{decision['decision_id']} [{decision.get('topic')}] {decision['summary']}")
    return 0


COMMANDS = {
    "start": _start,
    "status": _status,
    "claim": _claim,
    "release": _release,
    "heartbeat": _heartbeat,
    "block": _block,
    "finish": _finish,
    "reconcile": _reconcile,
    "reconcile-region": _reconcile_region,
    "render-current": _render,
    "decide": _decide,
    "close-decision": _close_decision,
    "bind-doc": _bind_doc,
    "override": _override,
    "recover-session": _recover_session,
    "register-host": _register_host,
    "audit": _audit,
    "doctor": _doctor,
    "documents": _documents,
    "decisions": _decisions,
}


def execute(store: ControlStore, args: Any) -> int:
    handler = COMMANDS.get(args.command)
    if handler is None:
        message = f"未知子命令: {args.command}"
        raise ControlError(message)
    return handler(store, args)
