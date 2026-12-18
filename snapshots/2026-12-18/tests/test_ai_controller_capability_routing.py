# -*- coding: utf-8 -*-
"""M9 高级动作能力路由（回归门合同 run_regression_gate.py 注册项）。

合同目的：防止未注册高级动作退回“尚未实现”死路；
验证其能路由插件能力（plugin_capability_routed）或记录能力缺口补丁（capability_gap_recorded）。

交接备注（严格执行）：
- 假 self unbound 调用：AIController.<method>(fake_self, ...)，不构造真实 AIController 实例
  （构造真实例会拉起监控/插件管理器等重型副作用）。
- _try_online_learning_for_gap 在 fake self 上打桩返 None，防真实联网学习闭环。
- 勿调 start_health_monitoring。

零网络保证（源码实证）：
- 插件路径用进程内假 plugin_manager；
- 缺口路径 llm_advisor=None → PatchOrchestrator._call_llm_advisor 立即返回 {}；
- 所有落盘用例显式传 project_dir（fixture），避免 _reflection_dir 落到 CWD。

断言依据（2026-10-04 实读 core/ai_controller.py:2238-2367 + 五分支探针）：
- 匹配阈值 0.18；探针分数 hit=0.5 / miss=0.0；
- 缺口 + patcher → patch_action=diagnose_then_retry（L3）、patch_type=general_patch；
- 落盘 capability_routing_patch.json + reflection_report.json（stage 不在 STAGE_PATCH_FILES 映射）。
"""
import json

import pytest

from core.ai_controller import AIController
from core.patch_orchestrator import PatchOrchestrator


# ---------------------------------------------------------------- 假 self

class FakeSelf:
    """只带路由所需属性的假 self，方法全部 unbound 调真实 AIController 实现。"""

    def __init__(self, plugin_manager=None, patcher=None, online_result=None):
        self.plugin_manager = plugin_manager
        self.patch_orchestrator = patcher
        self.current_task_id = "task-001"
        self.current_project_id = "proj-001"
        self.logs = []
        self.online_calls = 0
        self._online_result = online_result

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def _capability_match_score(self, user_prompt, descriptor):
        return AIController._capability_match_score(self, user_prompt, descriptor)

    def _try_route_unimplemented_to_plugin(self, user_prompt, kwargs=None):
        return AIController._try_route_unimplemented_to_plugin(self, user_prompt, kwargs)

    def _record_unimplemented_capability_gap(self, user_prompt, kwargs=None):
        return AIController._record_unimplemented_capability_gap(self, user_prompt, kwargs)

    def _try_online_learning_for_gap(self, user_prompt, kwargs):
        # 打桩：真实实现会走联网学习闭环，测试禁止网络。
        self.online_calls += 1
        return self._online_result


PROMPT = "生成一段激烈的战斗场面描写，要有招式交锋"
DESCRIPTOR = "generate_battle_scene 生成激烈战斗场面描写，输出招式交锋与环境破坏细节"
GAP_PROMPT = "完全无关的需求xyzq"


class FakePluginManager:
    """进程内插件管理器：命中路径 + 可注入执行异常。"""

    def __init__(self, capabilities=None, raise_on_execute=False):
        self._capabilities = capabilities if capabilities is not None else [
            {"action": "generate_battle_scene",
             "description": "生成激烈战斗场面描写，输出招式交锋与环境破坏细节"}
        ]
        self._raise = raise_on_execute
        self.executed = None

    def get_all_capabilities(self):
        return self._capabilities

    def execute_action(self, action, params):
        if self._raise:
            raise RuntimeError("模拟插件执行崩溃")
        self.executed = (action, params)
        return {"success": True, "message": "done"}


# ---------------------------------------------------------------- 1. 匹配评分

def test_capability_match_score_thresholds():
    fake = FakeSelf()
    hit = fake._capability_match_score(PROMPT, DESCRIPTOR)
    miss = fake._capability_match_score("查询明天的天气", DESCRIPTOR)
    assert hit >= 0.18          # 路由阈值（源码 ai_controller.py:2282）
    assert hit > 0.3            # 强匹配应远超阈值（探针实测 0.5）
    assert miss == 0.0
    assert fake._capability_match_score("", DESCRIPTOR) == 0.0


# ---------------------------------------------------------------- 2. 插件命中路由

def test_unregistered_action_routes_to_plugin():
    pm = FakePluginManager()
    fake = FakeSelf(plugin_manager=pm)
    result = AIController._handle_not_implemented(fake, PROMPT, project_dir="X")
    assert result["action"] == "plugin_capability_routed"
    assert result["success"] is True
    assert result["plugin_action"] == "generate_battle_scene"
    assert result["matched_capability"]["action"] == "generate_battle_scene"
    assert result["explanation"] == "已通过插件能力处理：generate_battle_scene"
    # 用户原始需求必须传给插件（合同核心：不丢需求）
    action, params = pm.executed
    assert action == "generate_battle_scene"
    assert params["user_prompt"] == PROMPT
    assert params["task_id"] == "task-001"
    assert params["project_id"] == "proj-001"
    assert params["project_dir"] == "X"
    # 命中路径不应触达缺口记录
    assert fake.online_calls == 0


def test_plugin_execute_exception_still_routes_safely():
    pm = FakePluginManager(raise_on_execute=True)
    fake = FakeSelf(plugin_manager=pm)
    result = AIController._handle_not_implemented(fake, PROMPT)
    # 执行崩溃不回退死路：仍按已路由处理，success 如实为 False
    assert result["action"] == "plugin_capability_routed"
    assert result["success"] is False
    assert "模拟插件执行崩溃" in result["plugin_result"]["message"]
    assert any(level == "WARN" for level, _ in fake.logs)


# ---------------------------------------------------------------- 3. 未命中 → 缺口补丁

def test_unmatched_action_records_capability_gap(project_dir):
    fake = FakeSelf(patcher=PatchOrchestrator(log_callback=None))
    result = AIController._handle_not_implemented(
        fake, GAP_PROMPT, project_dir=str(project_dir))
    assert result["action"] == "capability_gap_recorded"
    assert result["success"] is False
    assert result["safe_to_continue"] is True
    assert result["patch_action"] == "diagnose_then_retry"   # L3 默认分级
    assert result["patch_type"] == "general_patch"           # stage 不含五类关键词
    assert "已记录能力缺口并生成后续补丁建议" in result["explanation"]
    assert fake.online_calls == 1                            # 联网学习已打桩截断
    assert len(result["files_written"]) == 2
    # 落盘实证：capability_routing 不在 STAGE_PATCH_FILES 映射 → 默认名
    patch_path = project_dir / "system" / "reflections" / "capability_routing_patch.json"
    assert patch_path.exists()
    doc = json.loads(patch_path.read_text(encoding="utf-8"))
    assert doc["stage"] == "capability_routing"
    assert doc["event"] == "not_implemented"
    assert doc["error_type"] == "unsupported_action"
    assert doc["classification"]["level"] == "L3"
    assert doc["instructions"]["do_not_overwrite_user_content"] is True


def test_plugin_manager_degraded_falls_back_to_gap():
    # 缺 get_all_capabilities 方法 → None → 走缺口
    class NoMethodManager:
        pass

    fake = FakeSelf(plugin_manager=NoMethodManager())
    result = AIController._handle_not_implemented(fake, GAP_PROMPT)
    assert result["action"] == "capability_gap_recorded"

    # 能力列表为空 → 同样回退缺口，不死路
    fake2 = FakeSelf(plugin_manager=FakePluginManager(capabilities=[]))
    result2 = AIController._handle_not_implemented(fake2, GAP_PROMPT)
    assert result2["action"] == "capability_gap_recorded"
    assert fake2.online_calls == 1


# ---------------------------------------------------------------- 4. 缺口兜底与线上短路

def test_gap_without_patch_orchestrator_fallback():
    fake = FakeSelf(patcher=None)
    result = AIController._handle_not_implemented(fake, GAP_PROMPT)
    assert result["action"] == "capability_gap_recorded"
    assert result["success"] is False
    assert result["safe_to_continue"] is True
    assert result["patch_action"] == ""
    assert result["patch_type"] == "capability_gap"
    assert result["files_written"] == []
    assert "补丁编排器未就绪" in result["explanation"]


def test_online_learning_result_short_circuits_gap():
    learned = {"action": "learned_online", "success": True, "explanation": "联网学习命中"}
    fake = FakeSelf(online_result=learned)
    result = AIController._handle_not_implemented(fake, GAP_PROMPT)
    assert result == learned          # 联网结果优先直接返回，不再记录缺口
    assert fake.online_calls == 1
