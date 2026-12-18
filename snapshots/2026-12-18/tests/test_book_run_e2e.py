"""AC-Autonomy/Quality/Secondary 的真实活跃链端到端验收。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from core.book_run import BookRunStore

DRIVER = r"""
import json, os, sys, random
from pathlib import Path
from types import SimpleNamespace
from core.ai_controller_helpers import AIControllerHelperMixin
from core.book_run import BookRunStore, BookRunRunner
from core.book_run_adapter import ActiveChainBookAdapter

project = Path(sys.argv[1]); mode = sys.argv[2]; kill_at = int(sys.argv[3])

class Inspector:
    def inspect_chapter(self, **kwargs):
        text = kwargs["content"]
        if kwargs["chapter_num"] == 1 and ((mode == "l0" and "主路径" in text) or mode == "s1fail"):
            return {"score": 99, "passed": True, "issues": [], "l0_violations": ["时间线矛盾"]}
        return {"score": 80, "passed": True, "issues": [], "l0_violations": []}

class Generator:
    def __init__(self): self.calls = 0
    def generate_chapter(self, **kwargs):
        chapter = kwargs["chapter_num"]
        self.calls += 1
        marker = project / "chain_calls.jsonl"
        with marker.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"pid": os.getpid(), "chapter": chapter, "call": self.calls}, ensure_ascii=False) + "\n")
        if kill_at and chapter == kill_at:
            os._exit(23)
        path = Path(kwargs["task_plan"]["project_dir"]) / "02_章节" / f"第{chapter:03d}章" / "正文.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        label = "主路径" if mode == "l0" else "正式"
        subjects = ("林夏", "周远", "陈默", "苏晴", "顾川", "沈青")
        events = (
            "在旧档案馆翻出一页被涂改的名单", "从监控录像里认出陌生的访客",
            "沿着排水沟找到生锈的钥匙", "在医院走廊听见断续的呼救",
            "把藏在书页里的密码抄进笔记本", "核对船票后发现时间被人改动",
        )
        actions = (
            "决定连夜查明真相", "握紧门把手推开房门", "取出地图标记新的路线",
            "答应与知情者见面", "发现档案缺少关键一页", "意识到有人提前来过",
        )
        rng = random.Random(1000 + chapter)
        body = "".join(
            f"{rng.choice(subjects)}{rng.choice(events)}，随后{rng.choice(actions)}。"
            for _ in range(8)
        )
        path.write_text(f"第{chapter}章 {label}\n\n{body}", encoding="utf-8")
        return {"success": True, "filepath": str(path)}
    def _call_model_with_timeout(self, prompt, options=None):
        if "只做一次聚焦连续性审查" in prompt:
            return json.dumps({"l0_violations": [], "facts_usable": True, "score": 70})
        if "次级场景方案" in prompt:
            return json.dumps({"goal": "结果", "beats": ["目标", "阻碍", "选择", "结果"]}, ensure_ascii=False)
        if mode == "s1fail":
            return "拒答：我无法继续。"
        return "【次级产出·正文】\n\n" + "简化场景但因果完整。" * 30

controller = SimpleNamespace()
controller.chapter_generator = Generator()
controller.quality_inspector = Inspector()
controller.progress_tracker = SimpleNamespace(update_progress=lambda **kwargs: None)
controller._log = lambda *args, **kwargs: None
controller._gcb_build_outline_context = lambda *args: {"chapters": []}
controller._build_chapter_rewrite_feedback = lambda inspection: "修正 L0，保持无关剧情"
controller._read_chapter_content_from_disk = lambda result, plan, chapter: Path(result["filepath"]).read_text(encoding="utf-8")
controller.outline_manager = None

plan = {"task_id": "task-e2e", "project_dir": str(project), "total_chapters": 3, "genre": "都市", "quality_rules": {}}
store = BookRunStore(project)
run = store.get("run-e2e")
adapter = ActiveChainBookAdapter(controller, plan, project_dir=project)
if kill_at == 99:
    original_commit = adapter._commit_chapter_state
    def commit_then_kill(run_data, chapter, content, payload):
        original_commit(run_data, chapter, content, payload)
        if chapter == 1 and payload.get("accepted"):
            os._exit(24)
    adapter._commit_chapter_state = commit_then_kill
result = BookRunRunner(store, adapter, owner=f"pid-{os.getpid()}", lease_seconds=0).run(run["run_id"])
print(json.dumps({"status": result["status"], "counts": result["counts"]}, ensure_ascii=False))
"""


def run_child(project: Path, mode: str, kill_at: int = 0):
    env = dict(os.environ)
    root = Path(__file__).resolve().parents[1]
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-c", DRIVER, str(project), mode, str(kill_at)],
        cwd=root, env=env, capture_output=True, text=True, timeout=120,
    )


def test_three_chapters_two_real_kills_accepted_cas_and_work_package(tmp_path):
    store = BookRunStore(tmp_path)
    store.create(
        run_id="run-e2e", task_id="task-e2e", start_chapter=1, end_chapter=3,
        total_chapters=3, plan_revision=1,
    )
    first = run_child(tmp_path, "formal", 1)
    assert first.returncode == 23, first.stderr
    second = run_child(tmp_path, "formal", 2)
    assert second.returncode == 23, second.stderr
    third = run_child(tmp_path, "formal")
    assert third.returncode == 0, third.stderr

    final = store.get("run-e2e")
    assert final["status"] == "completed"
    assert final["counts"]["formal"] == 3
    assert final["finalization"]["status"] == "done"
    for chapter in (1, 2, 3):
        state = json.loads((tmp_path / "02_章节" / f"第{chapter:03d}章" / "system" / "state.json").read_text(encoding="utf-8"))
        assert state["source_status"] == "accepted_ai"
        assert state["accepted_hash"]
        assert state["projection_status"] == "current"
    calls = [json.loads(line) for line in (tmp_path / "chain_calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [item["chapter"] for item in calls] == [1, 1, 2, 2, 3]
    assert len({item["pid"] for item in calls}) == 3
    exports = list((tmp_path / "06_导出").glob("BookRun_run-e2e_未完成工作包*/manifest.json"))
    assert len(exports) == 1
    manifest = json.loads(exports[0].read_text(encoding="utf-8"))
    assert manifest["formal_complete"] is True
    assert manifest["s1_in_formal"] is False


def test_accepted_but_bookrun_uncommitted_kill_reconciles_without_rewrite(tmp_path):
    store = BookRunStore(tmp_path)
    store.create(
        run_id="run-e2e", task_id="task-e2e", start_chapter=1, end_chapter=3,
        total_chapters=3, plan_revision=1,
    )
    first = run_child(tmp_path, "formal", 99)
    assert first.returncode == 24, first.stderr
    assert "1" not in store.get("run-e2e")["chapters"]

    second = run_child(tmp_path, "formal")
    assert second.returncode == 0, second.stderr
    final = store.get("run-e2e")
    assert final["counts"]["formal"] == 3
    calls = [json.loads(line) for line in (tmp_path / "chain_calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [item["chapter"] for item in calls] == [1, 2, 3]
    assert calls[0]["pid"] != calls[1]["pid"]


def test_l0_exhaustion_transitions_s1_then_stops_and_exports(tmp_path):
    store = BookRunStore(tmp_path)
    store.create(
        run_id="run-e2e", task_id="task-e2e", start_chapter=1, end_chapter=3,
        total_chapters=3, plan_revision=1,
    )
    result = run_child(tmp_path, "l0")
    assert result.returncode == 0, result.stderr
    final = store.get("run-e2e")
    assert final["counts"]["secondary_prose"] == 1
    assert final["counts"]["formal"] == 2
    s1 = tmp_path / "02_章节" / "第001章" / "次级产出_正文.md"
    assert s1.exists()
    assert not (tmp_path / "02_章节" / "第001章" / "正文.md").exists()
    assert final["status"] == "completed"  # 目标范围已走完，但交付状态必须含次级标签
    report = json.loads((tmp_path / "system" / "book_runs" / "reports" / "run-e2e_report.json").read_text(encoding="utf-8"))
    assert report["delivery_status"] == "complete_with_secondary"
    assert report["counts"]["secondary_prose"] == 1


def test_s1_failure_becomes_s2_and_no_formal_prose(tmp_path):
    store = BookRunStore(tmp_path)
    store.create(
        run_id="run-e2e", task_id="task-e2e", start_chapter=1, end_chapter=3,
        total_chapters=3, plan_revision=1,
    )
    result = run_child(tmp_path, "s1fail")
    assert result.returncode == 0, result.stderr
    final = store.get("run-e2e")
    assert final["counts"]["secondary_outline"] == 1
    assert final["counts"]["missing_prose"] == 1
    assert final["status"] == "blocked"
    assert (tmp_path / "02_章节" / "第001章" / "次级产出_章纲.json").exists()
    assert not (tmp_path / "02_章节" / "第001章" / "正文.md").exists()
