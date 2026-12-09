"""红相测试：core/personality.py 臆造符号 self._deep_copy_safe（问题台账 #8）。

问题概述：export_personality（310 行）调用 self._deep_copy_safe(self.personality)，
但该类（无基类、无 monkey-patch 挂载）从未定义该方法，全库 grep 亦零定义。
执行时必抛 AttributeError，被 315 行 except Exception 捕获后静默降级为
"导出失败"——人格导出功能恒失败。

红相断言：走 export_personality 真实路径，断言导出成功且文件内容正确。
未修复时该测试必然 FAILED（AttributeError → success=False）。
"""
import json

from core.personality import PersonalityManager


def test_export_personality_does_not_raise_attribute_error(tmp_path, monkeypatch):
    # 隔离 KNOWLEDGE_BASE_DIR，避免 __init__ 读写真实 data 目录
    import core.personality as pmod

    monkeypatch.setattr(pmod, "KNOWLEDGE_BASE_DIR", str(tmp_path))

    pm = PersonalityManager(log_callback=None)
    pm.personality = {"base": {"name": "测试人格"}, "version": 1}

    target = tmp_path / "out_personality.json"
    result = pm.export_personality(str(target))

    assert result["success"] is True, f"导出应成功，实际：{result}"
    assert target.exists(), "导出文件应已创建"
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["base"]["name"] == "测试人格", "导出内容应与内存数据一致"
