# -*- coding: utf-8 -*-
"""
筱溪小说系统 · tests/conftest.py —— 测试运行时兜底监工 + 测试隔离护栏（回归资产契约 R4 保护对象）

🌟 给后来者：本文件是「测试进兜底 = 测试失败」用户红线的运行时执行器，重要性 ⭐⭐⭐⭐⭐。

历史事故（2026-10-03）：tests/ 目录（44 个回归测试 + 本文件）曾被外部清理工具连根删除，
回归总闸 9 项测试资产契约空转却无任何红灯。本文件因此被 core/regression_asset_contract_engine.py
的 R4 规则与 R5 指纹基线钉死——**删除或清空本文件会卡死回归总闸第一道闸**，请勿以任何理由绕过。

三大护栏（全部 autouse 默认生效，测试无需手动开启）：
1. 兜底监工（fail_on_quiet_fallback）——测试期间任何代码调用 core.fallback_trace.note_quiet_fallback
   （含 `from .fallback_trace import note_quiet_fallback` 的别名引用）→ 测试立即失败。
   依据用户红线原文：「如果是测试！进入兜底则算作测试失败！」
   例外通道：确实需要验证兜底行为的测试，必须显式标注 @pytest.mark.allow_quiet_fallback(reason="...")
   并给出理由，事件仍会被记录（不会静默放过）。
2. 网络监工（no_accidental_network）——测试期间意外外网访问 → 测试失败（回环地址放行）。
   依据红线：测试必须可复现、离线可跑；联网路径必须由测试自己打桩。
   例外通道：@pytest.mark.allow_network(reason="...")。
3. 存储隔离（isolate_global_storage）——全局路径常量（时间线/项目状态/知识库）与 cwd 一律重定向
   到 pytest tmp_path，任何测试都不可能污染真实项目目录。

设计要点（防"打地鼠"）：
- 兜底监工的兜底探测不是只 patch 模块属性，而是扫描 sys.modules 摘掉**所有别名引用**——
  无论生产代码以 `core.fallback_trace.note_quiet_fallback` 还是 `from ... import` 形式调用，
  都会被监工捕获。杜绝"换个调用姿势就绕过监工"的地鼠洞。
- 兜底事件采用「立即抛出 + 用例收尾对账」双保险：即使生产代码用宽泛 `except Exception`
  吞掉了立即抛出的断言，收尾对账仍会让该测试失败。杜绝"兜底被吞→假绿灯"地鼠洞。
"""
import os
import socket
import sys
import types
from pathlib import Path

import pytest

# --- 保证 `import core` / `import tools` 可用（无论从哪个目录启动 pytest）---
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import core.fallback_trace as _fallback_trace  # noqa: E402  （导入原始函数用于比对别名）

# 护栏异常类单源化：从 core.fallback_trace 导入（不再本地定义），保证 conftest 无论以
# "tests.conftest" 还是 "th2.tests.conftest" 名加载，抛出的类与测试端导入的类身份一致。
from core.fallback_trace import FallbackTriggeredError, NetworkAccessBlockedError  # noqa: E402


class _Recorder:
    """一次测试运行期间的事件记录器（兜底/网络事件统一收口）。"""

    def __init__(self):
        self.fallback_events = []  # [(signature, stack_summary)]
        self.network_events = []   # [(host, port)]

    def reset(self):
        self.fallback_events.clear()
        self.network_events.clear()


def _patch_all_aliases(monkeypatch, attr_name, replacement, original):
    """把 sys.modules 中所有持有 `original` 引用的 `attr_name` 属性替换为 replacement。

    覆盖 `import module; module.attr(...)` 与 `from module import attr` 两种调用形态，
    防止别名引用绕过监工。
    """
    patched = []
    for mod_name, module in list(sys.modules.items()):
        if not isinstance(module, types.ModuleType):
            continue
        if getattr(module, attr_name, None) is original:
            monkeypatch.setattr(module, attr_name, replacement, raising=False)
            patched.append(mod_name)
    return patched


@pytest.fixture(autouse=True)
def _isolate_psm_singleton():
    """GI-20261217-192423：PSM 单例跨测试隔离，防批跑顺序耦合 RuntimeError。"""
    from core.project_state_manager import ProjectStateManager

    ProjectStateManager.reset_instance_for_test()
    yield
    ProjectStateManager.reset_instance_for_test()


@pytest.fixture(autouse=True)
def _runtime_guard(request, monkeypatch, tmp_path):
    """运行时护栏总入口：兜底监工 + 网络监工（带理由显式豁免）。"""
    recorder = _Recorder()
    request.node._runtime_recorder = recorder  # 供测试内部取用

    allow_fb = request.node.get_closest_marker("allow_quiet_fallback")
    allow_net = request.node.get_closest_marker("allow_network")

    # —— 标记必须给出理由：防止"随手一标"绕过红线 ——
    for marker, label in ((allow_fb, "allow_quiet_fallback"), (allow_net, "allow_network")):
        if marker is not None:
            reason = ""
            if marker.args:
                reason = str(marker.args[0]).strip()
            if not reason:
                reason = str(marker.kwargs.get("reason", "")).strip()
            if not reason:
                pytest.fail(f"@pytest.mark.{label} 必须提供豁免理由：{label}(reason=\"...\")")

    # —— 护栏1：兜底监工 ——
    original_note = _fallback_trace.note_quiet_fallback

    def _watched_note_quiet_fallback(*args, **kwargs):
        # 真实签名（core/fallback_trace.py）：note_quiet_fallback(context, exc=None, *, hint="")
        # 透传 *args/**kwargs 保持前向兼容（签名演进时不会因包装层参数不匹配而误伤生产调用）。
        context = kwargs.get("context", args[0] if len(args) >= 1 else "未标注现场")
        hint = kwargs.get("hint", "")
        event = {"signature": str(context), "location": str(hint) or "未标注提示"}
        recorder.fallback_events.append(event)
        if allow_fb is not None:
            return original_note(*args, **kwargs)  # 显式豁免：放行原逻辑但记录在案
        raise FallbackTriggeredError(
            "【测试红线】测试期间进入静默兜底 = 测试失败！\n"
            f"  兜底现场: {event['signature']}\n"
            f"  兜底提示: {event['location']}\n"
            "  处置指引：应修复真实根因（自适应处理），不得用兜底掩盖问题；\n"
            "  若本测试确实是在验证兜底机制本身，请标注 @pytest.mark.allow_quiet_fallback(reason=\"...\")。"
        )

    _patch_all_aliases(monkeypatch, "note_quiet_fallback", _watched_note_quiet_fallback, original_note)

    # —— 护栏2：网络监工 ——
    _LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "", None}

    original_connect = socket.socket.connect
    original_create_connection = socket.create_connection

    def _check_host(host):
        if allow_net is not None:
            recorder.network_events.append({"host": str(host)})
            return
        if host in _LOCAL_HOSTS:
            return
        recorder.network_events.append({"host": str(host)})
        raise NetworkAccessBlockedError(
            f"【测试红线】测试期间意外访问外网: {host}！测试必须离线可复现。\n"
            "  处置指引：测试应自行打桩联网组件（如 SelfLearningEngine 构造联网、requests.get）；\n"
            "  若本测试确实需要联网，请标注 @pytest.mark.allow_network(reason=\"...\")。"
        )

    def _watched_connect(self, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        _check_host(host)
        return original_connect(self, address, *args, **kwargs)

    def _watched_create_connection(address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        _check_host(host)
        return original_create_connection(address, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", _watched_connect)
    monkeypatch.setattr(socket, "create_connection", _watched_create_connection)

    yield recorder

    # —— 收尾对账（防"兜底被生产代码吞掉"）：事件在案且未豁免 → 测试失败 ——
    if recorder.fallback_events and allow_fb is None:
        details = "; ".join(f"{e['signature']}@{e['location']}" for e in recorder.fallback_events)
        pytest.fail(
            f"【测试红线】本测试运行期间共触发 {len(recorder.fallback_events)} 次静默兜底（疑似被宽泛捕获后吞掉）: {details}"
        )
    if recorder.network_events and allow_net is None:
        hosts = "; ".join(e["host"] for e in recorder.network_events)
        pytest.fail(f"【测试红线】本测试运行期间共触发 {len(recorder.network_events)} 次外网访问: {hosts}")


@pytest.fixture(autouse=True)
def isolate_global_storage(monkeypatch, tmp_path):
    """存储隔离：全局路径常量 + cwd 一律重定向到 tmp_path（真实项目零污染）。"""
    workspace = tmp_path / "_workspace"
    workspace.mkdir(parents=True, exist_ok=True)

    # XIAOXI_PROJECT_ROOT 重定向（core.paths 读取该环境变量定位项目根）
    monkeypatch.setenv("XIAOXI_PROJECT_ROOT", str(workspace))

    # cwd 隔离：任何相对路径写入（如 learning_logs/、audit/）都落在 tmp
    monkeypatch.chdir(workspace)

    # 全局存储常量重定向（先显式导入宿主模块，再覆盖所有 from-import 别名）。
    # 注意：必须先 import 宿主模块——若测试运行中模块尚未导入，事后才 import 的模块
    # 会从源头绑定原始常量而逃过打桩（延迟导入漏桩陷阱）。
    redirects = [
        ("TASK_TRACKING_DIR", workspace / "tasks", "core.timeline_manager"),
        ("STATE_STORAGE_DIR", workspace / "state", "core.project_state_manager"),
        ("KNOWLEDGE_BASE_DIR", workspace / "knowledge", "core.knowledge_manager"),
    ]
    for const_name, target, home_module in redirects:
        target.mkdir(parents=True, exist_ok=True)
        try:
            __import__(home_module)
        except Exception:  # noqa: BLE001 模块缺失不影响其它常量打桩（兼容性容错）
            continue
        original = getattr(sys.modules[home_module], const_name, None)
        # 宿主模块 + 所有持有该属性名的模块（含 from-import 别名）统一打桩
        for mod_name, module in list(sys.modules.items()):
            if not isinstance(module, types.ModuleType):
                continue
            if module is sys.modules.get(home_module) or hasattr(module, const_name):
                if original is None:
                    original = getattr(module, const_name, None)
                monkeypatch.setattr(module, const_name, target, raising=False)

    yield workspace


@pytest.fixture
def project_dir(tmp_path):
    """标准小说项目目录（供测试填充内容，位于 tmp 隔离区）。"""
    p = tmp_path / "小说项目"
    p.mkdir(parents=True, exist_ok=True)
    return p


@pytest.fixture
def fallback_records(request):
    """取用本测试运行期间的兜底/网络事件记录（配合 allow_* 标记做行为断言）。"""
    recorder = getattr(request.node, "_runtime_recorder", None)
    if recorder is None:
        pytest.fail("运行时护栏未挂载，无法取用兜底记录")
    return recorder


def pytest_configure(config):
    """注册自定义 marker（消除 unknown marker 警告并纳入 -W error 也安全）。"""
    config.addinivalue_line(
        "markers",
        "allow_quiet_fallback(reason): 显式豁免兜底监工——仅限验证兜底机制本身的测试，必须给出理由",
    )
    config.addinivalue_line(
        "markers",
        "allow_network(reason): 显式豁免网络监工——仅限确实需要联网的测试，必须给出理由",
    )
