"""共享的 BookRun 工作包测试夹具。"""

from __future__ import annotations

from pathlib import Path

from core.chapter_lifecycle import content_sha256


def package_adapter(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter
    return ActiveChainBookAdapter(object(), {"title": "测试书"}, project_dir=tmp_path / "project")


def package_report(adapter, states):
    chapters = {}
    for number, state in states.items():
        directory = Path(adapter.layout.chapter_dir(number))
        directory.mkdir(parents=True, exist_ok=True)
        record = {"state": state, "accepted": state not in {"failed", "missing", "secondary_prose", "secondary_outline"}}
        if state != "secondary_outline" and state != "missing":
            name = "失败候选.md" if state == "failed" else "正文.md"
            source = directory / name
            source.write_text(f"第{number}章正文", encoding="utf-8")
            record["filepath"] = str(source)
            if state not in {"failed", "secondary_prose"}:
                record["content_hash"] = content_sha256(source.read_text(encoding="utf-8-sig"))
        elif state == "secondary_outline":
            source = directory / "次级产出_章纲.json"
            source.write_text('{"beat": "章纲"}', encoding="utf-8")
            record["outline_path"] = str(source)
        chapters[str(number)] = record
    counts = {state: list(states.values()).count(state) for state in set(states.values())}
    return {"target": {"start": 1, "end": max(states)}, "counts": counts, "chapters": chapters}
