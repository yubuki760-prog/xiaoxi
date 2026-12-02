"""R3 真问题回归：core/ai_self_upgrade_engine.py 两处未绑定路径（NameError 被吞）。

缺陷 1（total_runs，原 L552）：`_report_meta_stages` 首个 try（upgrade_memory 导入）失败时
    total_runs 未绑定，第二个 try 触发 NameError 被 except 吞并打出假报错
    「重建依赖图失败」，依赖图重建永远无法执行。
缺陷 2（rel_path，原 L1066）：`_validate_patch` 文件分类器 except 路径引用未绑定 rel_path，
    f-string 内二次 NameError 遮蔽真因，「文件分类器获取分类失败」日志永远打不出来。

RED→GREEN：修复前两用例红（断言失败），修复后绿（2026-12-01 R3 子批 3.1）。
"""
import sys
from pathlib import Path
from types import SimpleNamespace

from core.ai_self_upgrade_engine import AISelfUpgradeEngine


class _StubDCP:
    """动态核心保护桩：满足 _report_meta_stages / _validate_patch 最小调用面。"""

    def check_protection(self, name):
        return {"level": "OBSERVE"}

    def get_protection_statistics(self):
        return {}

    def record_modification_effect(self, **kwargs):
        pass

    def evaluate_protection_levels(self):
        return {}

    def build_dependency_graph(self):
        pass


def _bare_engine(project_root, messages):
    engine = object.__new__(AISelfUpgradeEngine)
    engine.project_root = Path(project_root)
    engine._coordinator = None
    engine._file_classifier = None
    engine.log_callback = lambda msg, **kw: messages.append(str(msg))
    return engine


def test_report_meta_stages_no_unbound_total_runs_when_upgrade_memory_missing(tmp_path, monkeypatch):
    """缺陷1：upgrade_memory 导入失败时不得打出含 total_runs / 重建依赖图失败 的 NameError 假报错。"""
    messages: list[str] = []
    engine = _bare_engine(tmp_path, messages)
    # None in sys.modules 使 from ... import 抛 ImportError，精确复现首 try 失败路径
    monkeypatch.setitem(sys.modules, "core.upgrade_memory", None)
    monkeypatch.setitem(sys.modules, "core.self_evolution_engine", None)  # 隔离重模块副作用
    import core.dynamic_core_protection as dcp_mod
    monkeypatch.setattr(dcp_mod, "get_dynamic_protection", lambda root=None: _StubDCP())

    report: dict = {}
    engine._report_meta_stages(report, applied=[], all_ok=True, run_detection={})

    bad = [m for m in messages if "total_runs" in m or "重建依赖图失败" in m]
    assert not bad, f"未绑定 total_runs 仍触发 NameError 假报错：{bad}"
    assert "dynamic_protection_stats" in report, "动态保护统计应正常写入报告"


def test_validate_patch_classify_failure_log_uses_bound_name(tmp_path, monkeypatch):
    """缺陷2：relative_to 抛 ValueError 时分类失败日志必须打出，且不得出现 rel_path NameError。"""
    messages: list[str] = []
    engine = _bare_engine(tmp_path, messages)
    # project_root 不 resolve → target.relative_to(self.project_root) 必然 ValueError
    engine.project_root = Path("relative_root")
    engine._file_classifier = SimpleNamespace(
        get_category=lambda p: SimpleNamespace(value="x"),
        is_true_core=lambda p: False,
    )
    import core.dynamic_core_protection as dcp_mod
    monkeypatch.setattr(dcp_mod, "get_dynamic_protection", lambda root=None: _StubDCP())

    patch = {"file": "x.py", "operation": "write_text"}
    result = engine._validate_patch(patch)

    assert any("文件分类器获取分类失败" in m for m in messages), f"分类失败日志未打出：{messages}"
    assert not any("rel_path" in m for m in messages), f"except 路径 rel_path 二次 NameError：{messages}"
    assert result.get("allowed") is True, f"分类失败不应拦截补丁校验：{result}"
