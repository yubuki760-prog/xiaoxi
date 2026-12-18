"""M5 · 套件E —— 大纲确认对账账本（回归总闸 M5 锚定测试资产）

总闸合同（tools/run_regression_gate.py M5）:
  name    = 大纲确认对账账本
  command = pytest tests/test_reconciliation_outline_confirmation.py
  purpose = 防止大纲确认退回只打印日志的占位实现；
            验证确认事件能形成可审计账本和最新快照。

🌟 合同要点（溯源：工作台账_回归门修复.md「E合同」，全部实况来自
   探针 probe_e.py → probe_e_out.json，2026-10-04 10/10 组跑通）:
  1. ReconciliationEngine 初始化：reasoning_log_dir 绝对路径 + JSONL 追加锁
  2. record_outline_confirmation 默认参数落盘（5 键骨架）
  3. record_outline_confirmation 带 outline/extra 落盘（extra 可选）
  4. _safe_truncate 截断规则（500 上限、句边界、"未知"兜底）
  5. 账本写失败必须吞异常（不得炸主流程）
  6. confirm_outline 缺大纲 → success=False + 明确 error
  7. confirm_outline 全链路 → 账本 + 快照写回(confirmed/confirmed_at)
     + outline.confirmed 事件
  8. _handle_outline_confirmed 的 source 合同
     = "ai_controller._handle_outline_confirmed"（静态源码合同 + 运行时等价落盘）
  9. JSONL 生产读取方扫描（测试首读合同：生产侧只允许写入方存在）
  10. 生产调用点锚定（confirm_outline / record_outline_confirmation 四处）

🌟 给后来者的结构事实（2026-10-04 探针 part8 坐实，属「架构修复」对话辖区）:
  core/ai_controller.py 类体在 6030 行终止，其后 6032 行起的顶层函数
  _fast_extract_explicit_spec 把 _handle_outline_confirmed@8547 等 62 个
  带 self 的方法吞成嵌套死代码，运行时不在 AIController 类上
  （_register_default_actions 的 _safe_get 会静默兜底到
  _handle_not_implemented，故项目带病可跑）。
  详见工作台账_回归门修复.md 🌟记录。
  ★ 本测试第 8 项因此只断言「def 存在 + 源码合同完整 + 等价落盘成立」，
    不断言 def 的作用域归属——架构修复把方法归位后本测试仍应保持绿。

红线（tests/conftest.py 三大护栏）:
  - 禁止 skip/xfail（测试进兜底 = 测试失败）
  - 禁止外网（离线可跑）
  - 所有落盘一律走 pytest tmp_path（真实项目零污染）
"""
import ast
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from core.outline_manager import OutlineManager
from core.reconciliation_engine import ReconciliationEngine

ROOT = Path(__file__).resolve().parent.parent
JSONL_NAME = "outline_confirmations.jsonl"
SOURCE_LITERAL = "ai_controller._handle_outline_confirmed"


def _make_engine(tmp_path) -> ReconciliationEngine:
    """构造引擎并把账本目录重定向到 tmp（构造期仅 makedirs(exist_ok)，零写入）。"""
    eng = ReconciliationEngine()
    eng.reasoning_log_dir = str(tmp_path)
    return eng


def _read_jsonl(tmp_path):
    fp = Path(tmp_path) / JSONL_NAME
    if not fp.exists():
        return []
    with open(fp, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


# ---------------------------------------------------------------- 1. 构造
def test_01_engine_init_layout():
    """part1：构造后 reasoning_log_dir 为项目根下绝对路径，且带 JSONL 追加锁。"""
    eng = ReconciliationEngine()
    d = eng.reasoning_log_dir
    assert os.path.isabs(d), f"reasoning_log_dir 必须绝对路径，实得 {d!r}"
    assert os.path.basename(d) == "reasoning_logs", d
    assert os.path.dirname(d) == str(ROOT), d
    assert hasattr(eng, "_jsonl_lock"), "缺 JSONL 追加锁（并发写行交错防护）"


# ------------------------------------------------- 2. 默认参数落盘 5 键骨架
def test_02_record_default_skeleton(tmp_path):
    """part2：不带任何可选参 → 恰好 5 键，outline_snapshot='未知'、source=''。"""
    eng = _make_engine(tmp_path)
    eng.record_outline_confirmation("task_001")

    recs = _read_jsonl(tmp_path)
    assert len(recs) == 1, f"应恰有 1 行账本，实得 {len(recs)}"
    rec = recs[0]
    assert sorted(rec.keys()) == [
        "confirmed_by", "outline_snapshot", "source", "task_id", "timestamp"
    ], sorted(rec.keys())
    assert rec["task_id"] == "task_001"
    assert rec["confirmed_by"] == "user"
    assert rec["source"] == ""
    assert rec["outline_snapshot"] == "未知"
    datetime.fromisoformat(rec["timestamp"])  # 必须是合法 ISO 时间戳


# ------------------------------------------------- 3. 带 outline / extra 落盘
def test_03_record_with_outline_and_extra(tmp_path):
    """part3：带参 → 6 键含 extra、snapshot 为实际内容；无 extra → 无该键。"""
    eng = _make_engine(tmp_path)
    eng.record_outline_confirmation(
        "task_002",
        outline={"chapters": [{"n": 1}]},
        project_dir="P",
        confirmed_by="user",
        source=SOURCE_LITERAL,
        extra={"generation_mode": "分批", "batch_size": 3},
    )
    eng.record_outline_confirmation("task_003", outline={"a": 1})  # 无 extra

    recs = _read_jsonl(tmp_path)
    assert len(recs) == 2, len(recs)
    rec2, rec3 = recs[0], recs[1]

    assert sorted(rec2.keys()) == [
        "confirmed_by", "extra", "outline_snapshot", "source", "task_id", "timestamp"
    ], sorted(rec2.keys())
    assert "chapters" in rec2["outline_snapshot"]
    assert rec2["extra"] == {"generation_mode": "分批", "batch_size": 3}
    assert rec2["source"] == SOURCE_LITERAL

    assert "extra" not in rec3, "无 extra 时不得出现该键"
    assert rec3["outline_snapshot"] == json.dumps({"a": 1}, ensure_ascii=False)


# ------------------------------------------------- 4. 截断规则（500 上限）
def test_04_safe_truncate_rules():
    """part4：空/None→'未知'、短文本原样、长文本 500 上限且句边界截断。"""
    eng = ReconciliationEngine()

    assert eng._safe_truncate("") == "未知"
    assert eng._safe_truncate(cast(Any, None)) == "未知"
    assert eng._safe_truncate("短文本") == "短文本"

    # 1200 字无标点：不腰斩句子（无法找句界）→ 500 + "..." = 503
    long_nopunc = "无标点" * 300
    r1 = eng._safe_truncate(long_nopunc, 500)
    assert len(r1) == 503, len(r1)
    assert r1.endswith("...")

    # 句号结尾长文：在句边界截断 → 恰 500 且以句号收尾
    long_dot = "句子内容。" * 300
    r2 = eng._safe_truncate(long_dot, 500)
    assert len(r2) == 500, len(r2)
    assert r2.endswith("。")


# ------------------------------------------------- 5. 账本写失败必须吞异常
def test_05_record_swallows_write_failure(tmp_path):
    """part5：账本目录指向文件（open 必炸）→ 不得把异常抛给调用方。"""
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")

    eng = ReconciliationEngine()
    eng.reasoning_log_dir = str(blocker)  # 文件而非目录
    eng.record_outline_confirmation("task_err")  # 应吞异常不抛
    # 不抛即通过；blocker 仍是普通文件（没有凭空创建东西）
    assert blocker.is_file()


# ------------------------------------------------- 6. 缺大纲 → success=False
def test_06_confirm_missing_outline(tmp_path):
    """part6：大纲文件缺失 → success=False + 明确 error，不写账本。"""
    om = cast(Any, object.__new__(OutlineManager))
    logs = []
    om._log = lambda msg, level="INFO": logs.append((level, msg))
    om.get_outline = lambda tid, check_only=False: None

    r = om.confirm_outline("task_missing")

    assert r["success"] is False
    assert r["error"] == "大纲文件缺失，无法确认"
    # 🌟 语义断言（替代脆弱的条数计数）：失败路径必须"显式失败、全程 WARN、零静默兜底"。
    # 2026-10-07 接入点③/④ 收敛到权威路径引擎后，解析失败会按调用点逐一显式 WARN
    # （resolve_project_dir 每个调用点一次 + resolve_outline_paths 一次 +
    #  接入点④ 空串声明一次），条数随调用点增减漂移，但以下语义恒定。
    # 打地鼠标注：任何"静默返回 / 静默搬移 invalid_outlines / 降级 INFO"在此变红。
    assert logs, "失败路径必须留痕，零日志=静默兜底（违禁）"
    assert all(lv == "WARN" for lv, _ in logs), f"失败路径日志必须全部 WARN: {logs}"
    joined = "\n".join(m for _, m in logs)
    assert "大纲文件缺失，无法确认" in joined
    assert "resolve_project_dir 四级解析全部失败" in joined, "项目目录解析失败必须显式 WARN"
    assert "不再写入 invalid_outlines" in joined, "接入点④ 反写读错位契约被移除"
    assert _read_jsonl(tmp_path) == [], "失败路径不得写账本"


# ------------------------------------------------- 7. 全链路：账本+快照+事件
def test_07_confirm_full_chain(tmp_path):
    """part7：有大纲 → 账本落盘 + 快照写回 confirmed/confirmed_at
    + outline.confirmed 事件 + 日志含确认回执。"""
    om = cast(Any, object.__new__(OutlineManager))
    logs = []
    om._log = lambda msg, level="INFO": logs.append(msg)

    # 50w OUT-05 修复③b 契约更新：0 章且无卷 = 僵尸大纲（confirm 显式拒绝），
    # 全链路用例夹具改为有章有效大纲；僵尸拒绝行为由 test_outline_empty_zombie_guard.py 覆盖。
    outline = {"title": "测试大纲", "chapters": [{"chapter_num": 1, "title": "第 1 章"}]}
    om.get_outline = lambda tid, check_only=False: dict(outline)

    om.reconciliation_engine = _make_engine(tmp_path)
    om.state_manager = None       # hasattr True 但为 None → 跳过状态更新
    om.chapter_card_manager = None

    opath = tmp_path / "machine_outline.json"
    opath.write_text(
        json.dumps(outline, ensure_ascii=False), encoding="utf-8"
    )
    om._machine_outline_path = lambda tid: str(opath)
    om._atomic_write_json = lambda p, d: Path(p).write_text(
        json.dumps(d, ensure_ascii=False), encoding="utf-8"
    )
    events = []
    om._emit_event = lambda name, **kw: events.append((name, kw))

    r = om.confirm_outline("task_ok")

    # 结果
    assert r["success"] is True, r
    assert r["message"] == "大纲已确认"

    # 最新快照写回
    written = json.loads(opath.read_text(encoding="utf-8"))
    assert written["confirmed"] is True
    assert "confirmed_at" in written

    # 可审计账本
    recs = _read_jsonl(tmp_path)
    assert len(recs) == 1, f"应恰有 1 行账本，实得 {len(recs)}"
    assert recs[0]["source"] == "", "confirm_outline 直记路径 source 为空（占位来源）"

    # 确认事件
    assert events == [("outline.confirmed", {"task_id": "task_ok"})], events

    # 日志回执
    assert any("大纲已确认" in m and "task_ok" in m for m in logs), logs


def _controller_delegate_source() -> tuple[str, str]:
    controller_src = (ROOT / "core" / "ai_controller.py").read_text(encoding="utf-8")
    controller_tree = ast.parse(controller_src)
    methods = [
        node for node in ast.walk(controller_tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_handle_outline_confirmed"
    ]
    assert len(methods) == 1
    return controller_src, ast.get_source_segment(controller_src, methods[0]) or ""


def _confirmation_record_source() -> str:
    src = (ROOT / "core" / "outline_application_service.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    found = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_record_confirmation"
    ]
    assert len(found) == 1
    return ast.get_source_segment(src, found[0]) or ""


def _assert_confirmation_source_contract(seg: str) -> None:
    assert len(seg) > 300, "确认记账辅助必须保留完整 source/extra 合同"
    assert "record_outline_confirmation(" in seg, "服务必须调用账本写入"
    assert f'source="{SOURCE_LITERAL}"' in seg or f"source='{SOURCE_LITERAL}'" in seg, (
        "source 字面量必须为 ai_controller._handle_outline_confirmed"
    )
    assert re.search(
        r"source\s*=\s*['\"]ai_controller\._handle_outline_confirmed['\"]", seg
    ), "source 字面量正则形态（单双引号兼容）不成立"
    assert '"generation_mode"' in seg
    assert '"batch_size"' in seg, "extra 必须携带 generation_mode / batch_size"


# ------------------------------------- 8. _handle_outline_confirmed source 合同
def test_08_handle_outline_confirmed_source_contract(tmp_path):
    """part8（静态 AST + 运行时等价落盘）：

    Task12 起账本写入位于 outline_application_service，控制器只保留薄委托。
    仍断言唯一确认实现携带原 source 与 generation_mode/batch_size 合同。

    🌟 不断言 def 的作用域归属：探针坐实其当前嵌套于顶层
    _fast_extract_explicit_spec（结构事故，架构修复对话辖区），
    修复后 def 回到类上，本测试仍应保持绿。
    """
    _controller_src, delegate = _controller_delegate_source()
    assert "OutlineApplicationService" not in delegate  # 通过共享工厂惰性构造
    assert ".confirm(user_prompt)" in delegate, "控制器必须保留薄委托入口"

    _assert_confirmation_source_contract(_confirmation_record_source())

    # ⑤ 运行时等价落盘
    eng = _make_engine(tmp_path)
    eng.record_outline_confirmation(
        "task_s",
        outline={"t": 1},
        project_dir="p",
        confirmed_by="user",
        source=SOURCE_LITERAL,
        extra={"generation_mode": "分批", "batch_size": 3},
    )
    recs = _read_jsonl(tmp_path)
    assert len(recs) == 1
    assert recs[0]["source"] == SOURCE_LITERAL, recs[0]["source"]
    assert recs[0]["extra"] == {"generation_mode": "分批", "batch_size": 3}


def _outline_confirm_references() -> list[tuple[str, int]]:
    skip_dirs = {
        ".git", ".runtime", "backup_files", "__pycache__", "node_modules",
        "build", "dist", "novel_projects", "reasoning_logs",
        "code_fix_report", "tests", "test_output",
    }
    hits: list[tuple[str, int]] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs and "备份" not in d]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            path = os.path.join(dirpath, fn)
            try:
                with open(path, encoding="utf-8", errors="ignore") as handle:
                    hits.extend(
                        (os.path.relpath(path, ROOT), line_number)
                        for line_number, line in enumerate(handle, 1)
                        if "outline_confirmations" in line
                    )
            except OSError:
                continue
    return hits


# ------------------------------------------------- 9. JSONL 生产读取方扫描
def test_09_jsonl_has_no_production_reader():
    """part9：生产代码中引用 outline_confirmations 的只允许是写入方
    core/reconciliation_engine.py（测试即首读方合同）。"""
    hits = _outline_confirm_references()

    basenames = {os.path.basename(rel) for rel, _ in hits}
    assert basenames == {"reconciliation_engine.py"}, (
        f"账本 JSONL 出现写入方之外的引用（新读取方？合同变更须同步台账）：{sorted(basenames)}"
    )
    assert any(
        rel.replace("\\", "/") == "core/reconciliation_engine.py" for rel, _ in hits
    ), "写入方 core/reconciliation_engine.py 自身必须在扫描中出现"
    # 写入行必须是 join(reasoning_log_dir, 文件名) 形态（锚定不随行号漂移）
    with open(ROOT / "core" / "reconciliation_engine.py", encoding="utf-8") as f:
        joined = [
            ln for ln in f
            if 'os.path.join(self.reasoning_log_dir, "outline_confirmations.jsonl")' in ln
        ]
    assert joined, "写入方必须以 reasoning_log_dir + 固定文件名拼接落盘"


def _production_confirmation_calls() -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for sub in ("core", "tools"):
        base = ROOT / sub
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for fn in filenames:
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(dirpath, fn)
                with open(path, encoding="utf-8", errors="ignore") as handle:
                    hits.extend(
                        (os.path.relpath(path, ROOT).replace("\\", "/"), line.strip())
                        for line in handle
                        if re.search(r"\.confirm_outline\(|\.record_outline_confirmation\(", line)
                    )
    return hits


# ------------------------------------------------- 10. 生产调用点锚定
def test_10_production_call_sites():
    """part10：四处生产调用点必须存在（按文件+调用形态断言，防行号漂移）。"""
    hits = _production_confirmation_calls()

    got = set()
    for rel, text in hits:
        if ".confirm_outline(" in text:
            got.add((rel, "confirm_outline"))
        if ".record_outline_confirmation(" in text:
            got.add((rel, "record_outline_confirmation"))

    expected = {
        ("core/outline_application_service.py", "confirm_outline"),
        ("core/outline_application_service.py", "record_outline_confirmation"),
        ("core/outline_manager.py", "record_outline_confirmation"),
    }
    missing = expected - got
    assert not missing, f"生产调用点缺失（对账链路被拆？）：{sorted(missing)}"


def _backup_manager(tmp_path, monkeypatch):
    from core import config

    machine = tmp_path / "machine.json"
    human = tmp_path / "human.txt"
    machine.write_text('{"chapters": []}', encoding="utf-8")
    human.write_text("大纲", encoding="utf-8")
    monkeypatch.setattr(config, "KNOWLEDGE_BASE_DIR", str(tmp_path / "kb"))
    manager = cast(Any, object.__new__(OutlineManager))
    manager._log = lambda msg, level="INFO": None
    manager._machine_outline_path = lambda task_id: str(machine)
    manager._human_outline_path = lambda task_id: str(human)
    return manager, tmp_path / "kb" / "backups"


def test_outline_backup_same_timestamp_does_not_overwrite(tmp_path, monkeypatch):
    from core import outline_backup_mixin as backup_module

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 12, 12, 0, 0)

    monkeypatch.setattr(backup_module, "datetime", FixedDateTime)
    manager, backup_dir = _backup_manager(tmp_path, monkeypatch)

    first = manager.backup_outline("task_001")
    second = manager.backup_outline("task_001")

    assert first["success"] is True
    assert second["success"] is True
    assert first["backup_path"] != second["backup_path"]
    assert len(list(backup_dir.glob("outline_task_001_*.zip"))) == 2


def test_outline_backup_sanitizes_filename_separators(tmp_path, monkeypatch):
    manager, backup_dir = _backup_manager(tmp_path, monkeypatch)

    result = manager.backup_outline("a/b")

    assert result["success"] is True
    backup_path = Path(result["backup_path"])
    assert backup_path.parent == backup_dir
    assert backup_path.name.startswith("outline_a_b_")
    assert backup_path.is_file()
