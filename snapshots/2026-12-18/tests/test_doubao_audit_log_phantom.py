"""红相测试：core/ai_self_upgrade_engine.py 臆造符号 self._audit_log（问题台账 #1）。

问题概述：_apply_replace_patch 在 1324 行访问 self._audit_log，
但该类从未赋值该属性（__init__ 与 _fallback_manual_initialization 均无赋值，
唯一可能注入方 core/engine_initializer.py 不存在），访问即抛 AttributeError，
导致补丁应用流程中断。

红相断言：触发 _apply_replace_patch 的真实路径，断言补丁应用成功返回、
不抛 AttributeError。未修复时该测试必然 FAILED（AttributeError）。
"""
import tempfile
from pathlib import Path

from core.ai_self_upgrade_engine import AISelfUpgradeEngine


def test_apply_replace_patch_does_not_raise_attribute_error_for_audit_log():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        target = root / "sample.txt"
        target.write_text("hello\nworld\n", encoding="utf-8")

        engine = AISelfUpgradeEngine(
            project_root=root,
            # 传真实回调避免 #2（_git_snapshot except 直呼 None）先于 #1 触发
            log_callback=lambda msg, level="INFO": None,
        )
        patch = {
            "operation": "replace",
            "file": str(target),
            "old": "hello",
            "new": "HELLO",
            "reason": "red-phase test for #1",
        }

        # 问题本身：1324 行 `if self._audit_log:` 触发 AttributeError。
        # 断言不抛 AttributeError 即证明问题已修复。
        result = engine._apply_replace_patch(patch, target)

        assert result["success"] is True
        assert target.read_text(encoding="utf-8") == "HELLO\nworld\n"
