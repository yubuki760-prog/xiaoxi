"""change_ledger CLI 参数与文本/JSON 输出；核心快照 diff 在 change_ledger_session。"""
from __future__ import annotations

import json


def parse_options(argv: list[str]) -> dict:
    options: dict = {"paths": [], "json": False}
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--json":  # nosec B105  # CLI 开关名，非密码
            options["json"] = True
        elif token in {"--since", "--label"}:
            index += 1
            if index >= len(argv):
                message = f"{token} 缺少值"
                raise ValueError(message)
            options[token[2:]] = argv[index]
        elif token == "--paths":  # nosec B105  # CLI 开关名，非密码
            index += 1
            while index < len(argv) and not argv[index].startswith("--"):
                options["paths"].append(argv[index])
                index += 1
            continue
        else:
            options.setdefault("positionals", []).append(token)
        index += 1
    return options


def run_cmd_watch(options: dict, ctx) -> int:
    snapshot = ctx['save_snapshot'](label=options.get('label'))
    print(f"WATCH-OK {snapshot['name']}（{snapshot['file_count']} 文件）")
    print("会话开工基线已落盘；结束时再 watch 一次，用 diff 出改动对账")
    return 0


def run_cmd_diff(options: dict, ctx) -> int:
    if options.get("since"):
        code, result = _since_result(options, ctx, "本会话基线 ↔ 当前")
        if code == 0 and result and not options["json"]:
            print(f"基线: {result['base_snapshot']}")
        elif code == 5:
            print("NEXT: 禁止伪造历史差异，先重新 watch")
        return code
    snaps = ctx['snapshots']()
    if len(snaps) < 2:
        print("FAIL 快照不足两份（<2）。先开工前 watch 一次、结束后再 watch 一次")
        return 1
    old, new = ctx['load'](snaps[-2]), ctx['load'](snaps[-1])
    result = {"base_snapshot": snaps[-2].name, "base_taken_at": old.get("taken_at", "?"),
              "current_taken_at": new.get("taken_at", "?"),
              "changed": sorted(k for k in old.get("files", {}).keys() & new.get("files", {}).keys()
                                if old["files"][k] != new["files"][k]),
              "added": sorted(new.get("files", {}).keys() - old.get("files", {}).keys()),
              "removed": sorted(old.get("files", {}).keys() - new.get("files", {}).keys())}
    changed = ctx['print_result'](f"对账 {snaps[-2].name} ↔ {snaps[-1].name}", result)
    ctx['suggest_verify'](changed)
    print("LEDGER-DIFF-OK")
    return 0


def _since_result(options: dict, ctx, title: str) -> tuple[int, dict | None]:
    try:
        result = ctx['diff_since'](options["since"], options["paths"] or None)
    except FileNotFoundError:
        print(f"FAIL 基线快照不存在: {options['since']}")
        return 5, None
    except ValueError as exc:
        print(f"FAIL 路径无效: {exc}")
        return 2, None
    if options["json"]:
        print(json.dumps(result, ensure_ascii=False))
    else:
        changed = ctx['print_result'](title, result)
        if title.startswith("当前树"):
            state = "DIRTY" if changed or result["added"] or result["removed"] else "CLEAN"
            print(f"LEDGER-STATUS-{state}")
        else:
            ctx['suggest_verify'](changed)
            print("LEDGER-DIFF-OK")
    return 0, result


def _compare_files(old: dict, new: dict, old_taken: str, new_taken: str) -> dict:
    old_files, new_files = old.get("files", {}), new.get("files", {})
    return {"base_taken_at": old_taken, "current_taken_at": new_taken,
            "changed": sorted(key for key in old_files.keys() & new_files.keys()
                              if old_files[key] != new_files[key]),
            "added": sorted(new_files.keys() - old_files.keys()),
            "removed": sorted(old_files.keys() - new_files.keys())}


def run_cmd_status(options: dict, ctx) -> int:
    if options.get("since"):
        code, _ = _since_result(options, ctx, f"当前树 vs 本会话基线 {options['since']}")
        return code
    snaps = ctx['snapshots']()
    if not snaps:
        print("FAIL 无快照；先 python tools/change_ledger.py watch")
        return 1
    latest = ctx['load'](snaps[-1])
    current = ctx['snapshot']()
    result = _compare_files(latest, current, latest.get("taken_at", "?"), current["taken_at"])
    changed = ctx['print_result'](f"未落盘改动 vs {snaps[-1].name}", result)
    print("LEDGER-STATUS-" + ("DIRTY" if changed else "CLEAN"))
    return 0


