# -*- coding: utf-8 -*-
"""
测试运行时护栏自测 —— 「测试进兜底 = 测试失败」红线的实证（回归资产契约 R3 反空壳要求的真实断言套件）

🌟 给后来者：本套件证明 tests/conftest.py 的三大护栏真实生效（不是摆设）。
护栏本身失守 = 全体回归测试的绿灯失去信号价值，本套件就是护栏的"测试"。
"""
import socket
import types

import pytest

import core.fallback_trace as fallback_trace
# 护栏异常类单源化：从 core.fallback_trace 导入（conftest.py 抛出的也是这两类）。
# 历史坑：tests/ 包化后 pytest 以 "th2.tests.conftest" 名加载 conftest.py，而旧测试用
# "from tests.conftest import" 又拉起第二份模块 → 两个类对象，pytest.raises 漏捕。
# 现两类单源定义于 core.fallback_trace（稳定顶层模块名），导入路径统一后类身份天然一致。
from core.fallback_trace import FallbackTriggeredError, NetworkAccessBlockedError


class TestRuntimeGuard:
    """护栏行为契约。"""

    def test_g1_fallback_during_test_raises_and_records(self, fallback_records):
        """护栏1·主路径：测试期间触发静默兜底 → 立即抛 FallbackTriggeredError（红线）。"""
        with pytest.raises(FallbackTriggeredError) as exc_info:
            fallback_trace.note_quiet_fallback("guard_selftest_deliberate", hint="护栏自测：故意触发")
        message = str(exc_info.value)
        assert "测试红线" in message
        assert "guard_selftest_deliberate" in message
        # 事件在案（收尾对账数据源）；自测结束后清空，避免收尾对账把本测试判红
        assert len(fallback_records.fallback_events) == 1
        assert fallback_records.fallback_events[0]["signature"] == "guard_selftest_deliberate"
        fallback_records.fallback_events.clear()

    def test_g2_fallback_alias_reference_also_caught(self, fallback_records):
        """护栏1·防绕过：`from core.fallback_trace import note_quiet_fallback` 别名调用同样被捕获。"""
        alias = fallback_trace.note_quiet_fallback  # 模拟生产代码的别名引用
        with pytest.raises(FallbackTriggeredError):
            alias("guard_selftest_alias", hint="别名调用")
        assert any(e["signature"] == "guard_selftest_alias" for e in fallback_records.fallback_events)
        fallback_records.fallback_events.clear()

    @pytest.mark.allow_quiet_fallback(reason="护栏自测：验证豁免通道与事件记录链路")
    def test_g3_optin_marker_allows_but_records(self, fallback_records):
        """护栏1·豁免通道：显式标记放行原逻辑，但事件仍被记录（不会静默放过）。"""
        result = fallback_trace.note_quiet_fallback("guard_selftest_optin", hint="豁免通道")
        assert result is None  # 原逻辑正常返回（note_quiet_fallback 无返回值）
        assert any(e["signature"] == "guard_selftest_optin" for e in fallback_records.fallback_events)

    def test_g4_optin_marker_requires_reason(self):
        """护栏1·防滥用：allow_quiet_fallback 标记不带理由 → 测试失败（不可随手绕过）。"""
        # 说明：无理由标记在夹具阶段即 pytest.fail，属于运行时行为；
        # 此处以契约文本断言固化要求，防止后来者误删该约束。
        import inspect
        import tests.conftest as guard_conftest
        source = inspect.getsource(guard_conftest._runtime_guard)
        assert "必须提供豁免理由" in source

    def test_g5_network_during_test_blocked_and_records(self, fallback_records):
        """护栏2·主路径：测试期间意外外网访问 → NetworkAccessBlockedError。"""
        with pytest.raises(NetworkAccessBlockedError) as exc_info:
            socket.create_connection(("93.184.216.34", 80), timeout=0.2)
        assert "测试红线" in str(exc_info.value)
        assert len(fallback_records.network_events) >= 1
        fallback_records.network_events.clear()

    @pytest.mark.allow_network(reason="护栏自测：验证网络豁免通道（仅回环，不出网）")
    def test_g6_network_optin_marker_allows_localhost(self, fallback_records):
        """护栏2·豁免通道（正反双向真实行为断言，全程不出网）：
        带 allow_network 标记 → localhost 真实建连放行且在案记账（打桩/本地服务类测试可行）；
        不带标记（用监工同一份 _check_host 逻辑的无标记克隆验证）→ 本机白名单放行不记账、
        非本机地址在真正建连之前就被 NetworkAccessBlockedError 拦截。
        """
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client = None
        accepted = None
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(1)
        port = server.getsockname()[1]
        try:
            client = socket.create_connection(("127.0.0.1", port), timeout=1)
            # ① 放行标记真实生效：监工未在建连前抛出，TCP 握手在回环上真正完成
            accepted, peer = server.accept()
            assert peer[0] == "127.0.0.1"
            # ② 链路真的可用（不是"没抛异常"的假放行）：回环数据往返成功
            client.sendall(b"ping")
            assert accepted.recv(4) == b"ping"
            # ③ 豁免分支在案：allow_network 分支放行的同时必须记账
            #    （对照 conftest：不带标记时 localhost 走本机白名单——放行但不记账）
            assert {"host": "127.0.0.1"} in fallback_records.network_events

            # ④ 无标记对照（零出网）：克隆监工内部 _check_host 并把闭包里的 allow_net
            #    置空，执行同一份拦截逻辑。不克隆会篡改 fixture 共享闭包（收尾对账会误判），
            #    且拦截发生在真正 connect 之前，绝不产生任何真实网络 I/O。
            watched_connect = socket.socket.connect
            checker = next(
                (
                    cell.cell_contents
                    for cell in (watched_connect.__closure__ or ())
                    if callable(cell.cell_contents)
                    and getattr(cell.cell_contents, "__name__", "") == "_check_host"
                ),
                None,
            )
            assert checker is not None, "conftest 网络监工实现已变更：未找到 _check_host，本自测需同步"
            unmarked_cells = tuple(
                types.CellType(None if name == "allow_net" else cell.cell_contents)
                for name, cell in zip(checker.__code__.co_freevars, checker.__closure__)
            )
            unmarked_check = types.FunctionType(
                checker.__code__, checker.__globals__, checker.__name__,
                checker.__defaults__, unmarked_cells,
            )
            events_before = len(fallback_records.network_events)
            unmarked_check("127.0.0.1")  # 无标记·本机白名单：放行且不新增记账
            assert len(fallback_records.network_events) == events_before
            with pytest.raises(NetworkAccessBlockedError) as exc_info:
                unmarked_check("192.0.2.1")  # 无标记·非本机（TEST-NET 文档地址）：建连前拦截
            assert "测试红线" in str(exc_info.value)
            assert "192.0.2.1" in str(exc_info.value)
            assert len(fallback_records.network_events) == events_before + 1
        finally:
            if accepted is not None:
                accepted.close()
            if client is not None:
                client.close()
            server.close()

    def test_g7_storage_isolation_reroutes_globals(self, isolate_global_storage):
        """护栏3·存储隔离：全局路径常量被重定向到 tmp，真实项目目录零污染。"""
        workspace = isolate_global_storage
        import core.timeline_manager as timeline_manager
        import core.project_state_manager as project_state_manager

        assert str(timeline_manager.TASK_TRACKING_DIR).startswith(str(workspace))
        assert str(project_state_manager.STATE_STORAGE_DIR).startswith(str(workspace))
        # 常量目录已在隔离区创建
        assert timeline_manager.TASK_TRACKING_DIR.exists()
        assert project_state_manager.STATE_STORAGE_DIR.exists()
