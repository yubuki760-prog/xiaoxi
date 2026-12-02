"""红相测试：self_healing.py:882 臆造属性 snapshot.checks（豆包问题台账 #7）。

问题概述：_healing_loop 遍历 self._health_monitor.run_all_checks() 返回的
HealthSnapshot 时访问 snapshot.checks，但 HealthSnapshot（health_monitor.py:143-157）
真实字段为 results（146 行），无 checks。每 30 秒一次的循环在 882 行必然抛
AttributeError，被 871-890 行 try/except 吞掉后自愈闭环完全失效
（attempt_recovery 永不调用）。

红相断言：引擎源码引用的 snapshot.<attr> 属性名必须在 HealthSnapshot 定义中
真实存在（字段定义形如 `attr:`）。未修复时提取到 "checks" 而定义无该字段，
断言必然 FAILED。
"""
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent  # tests/ 上一级 = th2 根


def _engine_snapshot_attr() -> str:
    """提取 self_healing.py 中对 snapshot 的属性引用名（882 行）。"""
    src = (PROJECT_ROOT / "core" / "self_healing.py").read_text(encoding="utf-8")
    for m in re.finditer(r"snapshot\.(\w+)", src):
        return m.group(1)
    raise AssertionError("self_healing.py 中未找到 snapshot.<attr> 引用")


def test_engine_snapshot_attr_exists_in_health_snapshot():
    attr = _engine_snapshot_attr()
    snap_src = (PROJECT_ROOT / "core" / "health_monitor.py").read_text(encoding="utf-8")
    assert re.search(rf"^\s+{attr}\s*:", snap_src, re.MULTILINE), (
        f"HealthSnapshot 未定义字段 {attr!r}（self_healing.py:882 引用），"
        "遍历必然抛 AttributeError，自愈循环失效"
    )
