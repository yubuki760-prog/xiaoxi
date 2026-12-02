# -*- coding: utf-8 -*-
"""M8 跨步骤兼容矩阵（回归门合同 run_regression_gate.py 注册项）。

合同目的：验证设定资产能被大纲、章节上下文、质检、补丁、时间线同时消费。

设计要点（逐链路单步验证）：
- 共享唯一资产：{project_dir}/system/setting_ledger.json（设定总账单轨权威，写入通用规则）
  + {project_dir}/03_设定/分层世界观设定.json（人读资产，合法留 03_设定）
- 五个消费方全部走 get_ledger(project_dir) 统一根源接入点（task_plan 不预置账本），
  任何一处读不到同一份资产即判红。
- 零网络：分层设定不带 reveal_constraints（_evaluate_setting_reveal 直接全放行）；
  补丁用 json_parse_failed（allow_llm_advice=False，不触达 LLM 顾问）。
"""
import json
from pathlib import Path

import pytest

from core.outline_manager import OutlineManager
from core.context_builder import ContextBuilder
from core.quality_scoring_rules import render_scoring_prompt
from core.patch_orchestrator import PatchOrchestrator, PatchContext
from core.setting_card_manager import SettingCardManager
from core.setting_ledger_manager import get_ledger


# ---------------------------------------------------------------- 共享资产

SURFACE = "表层设定：灵石是通用货币"
DEEP_CONTENT = "里层设定：阵法核心不得外泄"
DEEP_TIMING = "第10章后"
WRITE_REQ = "写作要求：战斗描写不得少于300字"
REJECTION = "用户拒绝项：不得出现现代枪械"
SUPPLEMENT = "不得新增幕后组织"
PHASE_CARD = "上古大战世界观"
FUTURE_CARD = "后期宗门覆灭"
ICEBERG_SECRET = "冰山秘密不得外泄"


def _write_shared_assets(project_dir: Path) -> Path:
    """写入共享设定资产：总账→system/（单轨权威），分层世界观→03_设定（人读资产）。返回 03_设定 目录。"""
    setting_dir = project_dir / "03_设定"
    setting_dir.mkdir(parents=True, exist_ok=True)
    system_dir = project_dir / "system"
    system_dir.mkdir(parents=True, exist_ok=True)

    ledger = {
        "setting_cards": [
            {
                "id": "card_wv",
                "name": PHASE_CARD,
                "card_type": "worldview",
                "importance": 0.9,
                "detail": {"summary": "上古大战撕裂了灵脉"},
                "timeline": {"active_from_chapter": 1},
            },
            {
                "id": "card_char",
                "name": "主角林远",
                "card_type": "character",
                "importance": 0.8,
                "detail": {"summary": "落魄修士"},
                "timeline": {"active_from_chapter": 1},
            },
            {
                "id": "card_future",
                "name": FUTURE_CARD,
                "card_type": "worldview",
                "importance": 0.6,
                "detail": {"summary": "宗门覆灭之战"},
                "timeline": {"active_from_chapter": 50},
            },
        ],
        "surface_settings": [SURFACE],
        "deep_settings": [{"content": DEEP_CONTENT, "reveal_timing": DEEP_TIMING}],
        "writing_requirements": [WRITE_REQ],
        "user_rejections": [REJECTION],
        "generation_policy": {"supplement_boundary": SUPPLEMENT},
    }
    (system_dir / "setting_ledger.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    layered = [
        {
            "concept": "灵石体系",
            "setting_type": "base",
            "evolution_log": [],
            "layers": [
                {"layer_id": "surface", "layer_name": "表层", "content": "灵石为通用货币"},
                {"layer_id": "iceberg", "layer_name": "冰山层", "content": ICEBERG_SECRET},
            ],
        },
        {
            "concept": "魔宗潜伏",
            "setting_type": "plot",
            "evolution_log": [{"chapter": 3, "content": "魔宗现身"}],
            "layers": [{"layer_id": "surface", "layer_name": "表层", "content": "魔宗潜伏于各大宗门"}],
        },
        {
            "concept": "未来大战",
            "setting_type": "plot",
            "evolution_log": [],
            "layers": [{"layer_id": "surface", "layer_name": "表层", "content": "未来大战内容"}],
        },
    ]
    (setting_dir / "分层世界观设定.json").write_text(
        json.dumps(layered, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return setting_dir


@pytest.fixture()
def asset_dir(project_dir):
    return _write_shared_assets(project_dir)


def _base_task_plan(project_dir: Path) -> dict:
    """统一任务计划：不预置 setting_ledger，逼所有消费方走 get_ledger 根源接入点。"""
    return {
        "genre": "悬疑",
        "title": "测试书",
        "main_character": "林远",
        "worldview": "修士不得泄露阵法核心。",
        "project_dir": str(project_dir),
    }


# ---------------------------------------------------------------- 1. get_ledger

def test_get_ledger_reads_canonical_asset(asset_dir, project_dir):
    data = get_ledger(str(project_dir))
    assert isinstance(data, dict)
    assert len(data["setting_cards"]) == 3
    assert data["user_rejections"] == [REJECTION]


def test_get_ledger_none_states(project_dir, tmp_path):
    assert get_ledger("") is None
    assert get_ledger(str(tmp_path / "不存在的项目")) is None
    # 非 dict 内容 → None（返回约定：调用方按 None 降级）
    # 权威轨（system/）坏账 → None
    bad_dir = tmp_path / "坏账本"
    (bad_dir / "system").mkdir(parents=True)
    (bad_dir / "system" / "setting_ledger.json").write_text("[1, 2]", encoding="utf-8")
    assert get_ledger(str(bad_dir)) is None
    # 旧轨（03_设定）坏账同样不得当有效资产 → None（迁移回退只认 dict）
    bad_legacy = tmp_path / "坏账本旧轨"
    (bad_legacy / "03_设定").mkdir(parents=True)
    (bad_legacy / "03_设定" / "setting_ledger.json").write_text("[1, 2]", encoding="utf-8")
    assert get_ledger(str(bad_legacy)) is None


# ---------------------------------------------------------------- 2. 大纲

def test_outline_packet_consumes_ledger(asset_dir, project_dir):
    manager = OutlineManager(log_callback=None, ai_controller=None)
    packet = manager._build_outline_constraint_packet(_base_task_plan(project_dir), str(project_dir))

    # 拒绝项红线来自账本
    assert REJECTION in packet["high_priority_red_lines"]
    assert REJECTION in packet["user_rejections"]
    # 揭露边界：固定起手句 + 里层设定按 reveal_timing 格式化
    assert packet["reveal_boundary_hard_lines"][0] == (
        "里层设定只能按 reveal_timing 控制揭露，不得提前剧透。"
    )
    assert f"reveal_timing={DEEP_TIMING}：{DEEP_CONTENT}" in packet["reveal_boundary_hard_lines"]
    # 表层 / 写作要求 / 补充边界同源
    assert packet["surface_settings"] == [SURFACE]
    assert packet["deep_settings"][0]["content"] == DEEP_CONTENT
    assert WRITE_REQ in packet["writing_requirements"]
    assert packet["generation_policy"]["supplement_boundary"] == SUPPLEMENT
    assert packet["supplement_boundary"] == SUPPLEMENT
    # 渲染与哈希可用
    assert packet["_rendered"] and len(packet["_hash"]) == 64


# ---------------------------------------------------------------- 3. 章节上下文

def test_semantic_context_consumes_ledger(asset_dir, project_dir):
    cb = ContextBuilder(log_callback=None)
    cb.task_plan = {"project_dir": str(project_dir), "genre": "悬疑"}
    text = cb._format_semantic_setting_context(
        1, {"title": "初入坊市", "summary": "林远购买灵石"}
    )
    assert text.startswith("【🧭 语义设定账本上下文（本章必须遵守）】")
    assert REJECTION in text
    assert SURFACE in text
    assert DEEP_CONTENT in text
    assert WRITE_REQ in text
    # get_ledger 结果回填进 task_plan（V17.0-UX 内存权威副本路径）
    assert isinstance(cb.task_plan.get("setting_ledger"), dict)
    assert cb.task_plan["setting_ledger"]["user_rejections"] == [REJECTION]


def test_layered_settings_filter_iceberg_and_untriggered_plot(asset_dir, project_dir):
    cb = ContextBuilder(log_callback=None)
    out = cb._load_and_filter_settings(str(project_dir), "林远进入坊市", 1)
    # base 设定保留、冰山层物理剔除
    assert "### 灵石体系 [BASE]" in out
    assert "灵石为通用货币" in out
    assert ICEBERG_SECRET not in out
    # plot 有演变日志 → 保留并注入演变
    assert "### 魔宗潜伏 [PLOT]" in out
    assert "第3章演变" in out
    # plot 无演变日志（未发生剧情）→ 整条剔除
    assert "### 未来大战" not in out
    # 全程零 LLM：测试资产不带 reveal_constraints，默认全放行


# ---------------------------------------------------------------- 4. 质检

def test_quality_prompt_consumes_ledger_and_narrative_constraints(asset_dir, project_dir):
    prompt = render_scoring_prompt(
        "林远握紧灵石，阵法核心的光在掌心一闪即逝。",
        1,
        _base_task_plan(project_dir),
        project_dir=str(project_dir),
    )
    # 账本注入（get_ledger 统一入口 → 账本视图拼入基准）
    assert "【语义设定分类账本】" in prompt
    assert REJECTION in prompt
    assert SURFACE in prompt
    # V8.0 动态世界观：叙事约束注入（M8-b 修复后生效的死路径）
    assert "【叙事约束】" in prompt
    assert "阵法核心" in prompt


# ---------------------------------------------------------------- 5. 补丁

def test_patch_setting_stage_locked_recovery(asset_dir, project_dir):
    orch = PatchOrchestrator(log_callback=None)
    result = orch.handle_failure(
        PatchContext(
            stage="setting",
            event="setting_extraction_failed",
            project_dir=str(project_dir),
            error_type="json_parse_failed",
            error_message="模拟设定抽取解析失败",
        )
    )
    assert result.success is True
    # json_parse_failed → L1 确定性修复，零 LLM 建议
    assert result.action == "apply_deterministic_repair"
    assert result.instructions["strategy_hint"] == "locked_spec_recovery"
    assert result.instructions["do_not_overwrite_user_content"] is True
    assert "不得脑补覆盖锁定字段" in result.instructions["prompt_injection"]
    # 落盘于同一项目目录
    patch_path = project_dir / "system" / "reflections" / "setting_patch.json"
    assert patch_path.exists()
    doc = json.loads(patch_path.read_text(encoding="utf-8"))
    assert doc["stage"] == "setting"
    assert doc["instructions"]["strategy_hint"] == "locked_spec_recovery"


# ---------------------------------------------------------------- 6. 时间线

def test_timeline_resolves_from_same_ledger(asset_dir, project_dir):
    ctx = SettingCardManager(log_callback=None).resolve_timeline_context(str(project_dir), 1)
    assert ctx["chapter_num"] == 1
    # 当前阶段 = 活跃世界观卡
    assert ctx["phase_summary"]["name"] == PHASE_CARD
    assert ctx["current_phase"]["card_type"] == "worldview"
    active_names = [c["name"] for c in ctx["active_cards"]]
    inactive_names = [c["name"] for c in ctx["inactive_cards"]]
    assert PHASE_CARD in active_names
    assert "主角林远" in active_names
    assert inactive_names == [FUTURE_CARD]
