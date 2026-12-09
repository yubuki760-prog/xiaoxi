# -*- coding: utf-8 -*-
"""问题#12 红相/绿相测试：SystemHealthMonitor._log 臆造符号。

修复前：save_state 失败降级路径（except → self._log）因 _log 不存在抛
AttributeError，覆盖 return False；本测试断言 result is False 将 FAILED。
修复后：_log 存在（print 兜底），返回 False，断言通过。
"""
import pytest

from core import system_health_monitor as shm


@pytest.mark.allow_quiet_fallback(
    reason="core/__init__ 启动防护延迟线程检查（__init__.993）的环境副作用，"
    "与 #12 SystemHealthMonitor._log 断言无关；本测试验证的是 save_state 降级路径"
)
def test_save_state_failure_path_logs_without_attr_error(monkeypatch, tmp_path):
    """save_state 失败降级路径不得因 self._log 不存在而抛 AttributeError。"""
    monitor = shm.SystemHealthMonitor(project_root=tmp_path)

    def boom(*args, **kwargs):
        raise OSError("模拟磁盘写入失败")

    monkeypatch.setattr(shm.json, "dump", boom)
    result = monitor.save_state()
    assert result is False
