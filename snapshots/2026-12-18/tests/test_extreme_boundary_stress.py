# -*- coding: utf-8 -*-
"""回归测试套件 C —— 边界压力（extreme boundary stress）。

覆盖合同：
  1. SettingCardManager._normalize_card / _trim_card_history 边界
  2. SettingUnifiedRepository STRICT/LENIENT 与 initialize 目录布局
  3. TimelineManager 空 id / 不存在加载 / generate_timeline LLM 打桩
  4. ProjectStateManager 单例构造约束与存储隔离
  5. PatchReceiver 超大 payload 与验证失败拒绝
  6. UnifiedOutlinePipeline.create_outline 全防御路径
  7. QualityInspector._check_setting_compliance_ai fail-close
  8. prompt 渲染边界（PromptTemplate / PromptManager）
  9. ContextBuilder 零设定输入
 10. ProjectPersistenceManager._atomic_write 写失败兜底

约束：
  - 禁止 skip/xfail/假断言；LLM 与外网一律打桩；
  - 写盘全部落 pytest tmp 路径；
  - 源码实况与合同不符处以「⚠️ 实况与合同差异」注释标注，按实况断言。
"""

import json
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# 顶层导入全部被测模块：
# conftest.isolate_global_storage 在 fixture 时点按 sys.modules 扫描打桩，
# 顶层导入可确保延迟导入不漏桩（红线 5）。
# ---------------------------------------------------------------------------
import core.enhanced_event_bus as eb_mod
import core.patch_receiver as pm_mod
import core.project_persistence_manager as ppm_mod
import core.project_state_manager as psm_mod

from tests.conftest import FallbackTriggeredError  # noqa: F401  导入 conftest 异常（红线 4，tests 已包化）
from core.context_builder import ContextBuilder
from core.patch_receiver import PatchReceiver, PatchStatus
from core.project_persistence_manager import ProjectPersistenceManager
from core.project_state_manager import ProjectStateManager
from core.prompt_builder import PromptTemplate
from core.prompt_manager import PromptManager
from core.quality_inspector import QualityInspector
from core.setting_card_manager import SettingCardManager
from core.setting_unified_repository import SettingUnifiedRepository
from core.timeline_manager import TimelineManager
from core.unified_outline_pipeline import UnifiedOutlinePipeline


def _silent(*args, **kwargs):
    """静默日志回调（兼容 args/kwargs 两种形态，红线 6）。"""
    return None


# ===========================================================================
# 合同 1：SettingCardManager._normalize_card / _trim_card_history
# ===========================================================================

def test_normalize_card_non_dict_returns_none(tmp_path, monkeypatch):
    """非 dict 输入 → None；空 dict 实况不返回 None（name 兜底）。"""
    # 构造 SettingCardManager 会初始化事件总线，WAL 目录重定向到 tmp 防落真实盘
    monkeypatch.setattr(eb_mod, "SELF_AWARENESS_DIR", tmp_path / "self_awareness", raising=False)
    (tmp_path / "self_awareness").mkdir(parents=True, exist_ok=True)

    mgr = SettingCardManager(log_callback=_silent)

    assert mgr._normalize_card(123) is None
    assert mgr._normalize_card(None) is None
    assert mgr._normalize_card(["角色", "地点"]) is None

    # ⚠️ 实况与合同差异：合同只约定「非 dict → None」。实况空 dict 并不返回 None：
    # name 解析链为 name/title/summary[:24]/"未命名设定"，最终兜底为「未命名设定」；
    # 只有 summary 与 name 均为空白时（如 {"name": "   "}）才返回 None。
    normalized = mgr._normalize_card({})
    assert isinstance(normalized, dict)
    assert normalized["name"] == "未命名设定"
    assert mgr._normalize_card({"name": "   "}) is None


def test_trim_card_history_keeps_contract_limits(tmp_path, monkeypatch):
    """evolution_log 超 100 条截断为 100（最早5+最近95），timeline.events 超 50 截为最近50。"""
    monkeypatch.setattr(eb_mod, "SELF_AWARENESS_DIR", tmp_path / "self_awareness", raising=False)
    (tmp_path / "self_awareness").mkdir(parents=True, exist_ok=True)

    mgr = SettingCardManager(log_callback=_silent)

    evo = [{"chapter": i, "note": f"第{i}章"} for i in range(120)]
    events = [{"chapter": i} for i in range(60)]
    card = {"name": "主角卡", "evolution_log": evo, "timeline": {"events": events}}

    trimmed = mgr._trim_card_history(card)

    # 合同值 100：最早 5 条 + 最近 95 条 = 100 条
    assert len(trimmed["evolution_log"]) == 100
    assert trimmed["evolution_log"][:5] == evo[:5]
    assert trimmed["evolution_log"][5:] == evo[25:]
    assert "_trim_note" in trimmed

    # 合同值 50：timeline.events 只保留最近 50 条
    assert len(trimmed["timeline"]["events"]) == 50
    assert trimmed["timeline"]["events"] == events[-50:]

    # 实况：浅拷贝返回，原 card 的 evolution_log 不被原地修改
    assert card["evolution_log"] is evo
    assert len(card["evolution_log"]) == 120
    assert card["timeline"]["events"] == events


# ===========================================================================
# 合同 2：SettingUnifiedRepository（临时目录注入）
# ===========================================================================

def test_repository_initialize_creates_layout(tmp_path):
    """initialize 创建 settings 目录及 cards/relations/versions/backup/meta 五个子目录。"""
    repo = SettingUnifiedRepository()
    proj = tmp_path / "repo_proj"

    assert repo.initialize(str(proj)) is True

    settings = proj / "settings"
    assert settings.is_dir()
    for sub in ("cards", "relations", "versions", "backup", "meta"):
        assert (settings / sub).is_dir(), f"缺少子目录: {sub}"


def test_repository_strict_rejects_lenient_accepts_empty_title(tmp_path):
    """STRICT 下 add_card(title=None) → None；LENIENT 下建空标题卡成功。"""
    repo = SettingUnifiedRepository()
    proj = tmp_path / "repo_proj2"
    assert repo.initialize(str(proj)) is True

    repo.set_validation_mode("strict")
    assert repo.add_card(title=None, content="正文内容") is None

    repo.set_validation_mode("lenient")
    card = repo.add_card(title=None, content="正文内容")
    # ⚠️ 实况与合同差异：LENIENT 确实建空卡成功，但返回值是 SettingCard 对象
    # （title 被 StringValidator 规范化为 ""），而非卡片 id 字符串。
    assert card is not None
    assert card.title == ""
    # 落盘只发生在 tmp 项目目录内
    assert (proj / "settings" / "cards").is_dir()


# ===========================================================================
# 合同 3：TimelineManager
# ===========================================================================

def test_timeline_empty_id_and_missing_load(tmp_path):
    """save_timeline(空 id) → False；load_timeline(不存在) → None。"""
    tm = TimelineManager(log_callback=_silent)

    assert tm.save_timeline({}, "") is False
    assert tm.load_timeline("不存在的任务ID_边界压力") is None


def test_generate_timeline_llm_stubbed(tmp_path, monkeypatch):
    """generate_timeline 内部 call_ollama_safe 必须打桩（LLM 不许真调）。"""
    tm = TimelineManager(log_callback=_silent)

    calls = []

    def stub_llm(messages, *args, **kwargs):
        calls.append(messages)
        payload = {
            "title": "测试小说",
            "events": [
                {"chapter": 1, "time": "第一天", "summary": "开端", "characters": [], "location": "王都"}
            ],
        }
        return {"content": json.dumps(payload, ensure_ascii=False)}

    # call_ollama_safe 是 from-import 别名，须打桩宿主模块名（红线 5 同理）
    monkeypatch.setattr("core.timeline_manager.call_ollama_safe", stub_llm)

    result = tm.generate_timeline({"title": "测试小说", "task_id": "t_edge"}, chapter_num=1)

    assert len(calls) == 1  # LLM 调用已走桩，未真调
    assert isinstance(result, dict)
    assert result["task_id"] == "t_edge"
    assert len(result["events"]) == 1
    assert result["events"][0]["chapter"] == 1


# ===========================================================================
# 合同 4：ProjectStateManager
# ===========================================================================

def test_project_state_manager_singleton_guard(tmp_path, monkeypatch):
    """直接构造（单例已存在）→ RuntimeError；走 get_instance/reset_instance_for_test。"""
    # STATE_STORAGE_DIR 双重隔离：conftest 重定向 + 本测试进一步指到 tmp
    monkeypatch.setattr(psm_mod, "STATE_STORAGE_DIR", tmp_path / "project_states", raising=False)

    ProjectStateManager.reset_instance_for_test()
    mgr = ProjectStateManager.get_instance()
    assert mgr is not None
    assert Path(psm_mod.STATE_STORAGE_DIR) == tmp_path / "project_states"

    # ⚠️ 实况与合同差异：RuntimeError 的触发条件是「单例已存在（_instance is not None）」，
    # 单例未建立时直接构造并不报错。合同「直接构造实例 → RuntimeError」成立于单例已存在场景。
    with pytest.raises(RuntimeError):
        ProjectStateManager()

    ProjectStateManager.reset_instance_for_test()


# ===========================================================================
# 合同 5：PatchReceiver
# ===========================================================================

def test_patch_receiver_oversize_and_rejected(tmp_path, monkeypatch):
    """超大 payload（>10MB）→ ValueError；验证失败 → 状态 REJECTED。"""
    # DATA_DIR 不在 conftest 重定向清单内：四个路径常量逐一指到 tmp
    pr_dir = tmp_path / "patch_receiver"
    monkeypatch.setattr(pm_mod, "PATCH_RECEIVER_DIR", pr_dir, raising=False)
    monkeypatch.setattr(pm_mod, "PATCH_BACKUP_DIR", pr_dir / "backups", raising=False)
    monkeypatch.setattr(pm_mod, "PATCH_REGISTRY_FILE", pr_dir / "registry.json", raising=False)
    monkeypatch.setattr(pm_mod, "PATCH_LOG_FILE", pr_dir / "patch_log.jsonl", raising=False)

    # 事件总线 WAL 同样必须落 tmp（模块常量 + 已构造实例的持久化目录双打桩）
    bus_dir = tmp_path / "self_awareness"
    bus_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(eb_mod, "SELF_AWARENESS_DIR", bus_dir, raising=False)
    from core.enhanced_event_bus import get_enhanced_event_bus
    bus = get_enhanced_event_bus()
    monkeypatch.setattr(bus, "_persistence_dir", bus_dir, raising=False)

    recv = PatchReceiver(log_callback=_silent)

    oversized = "x" * (10 * 1024 * 1024 + 1)  # > 10MB
    with pytest.raises(ValueError):
        recv.submit_patch("超大补丁", oversized)

    # 验证失败（Python 语法非法）→ 状态为「已拒绝」
    entry = recv.submit_patch("语法非法补丁", "def broken(:")
    assert entry.status == PatchStatus.REJECTED.value
    assert entry.validation is not None
    assert entry.validation.valid is False

    # 操作日志确实写在 tmp 内（证明未污染真实目录）
    assert (pr_dir / "patch_log.jsonl").exists()


# ===========================================================================
# 合同 6：UnifiedOutlinePipeline.create_outline
# ===========================================================================

def test_create_outline_defensive_inputs(tmp_path):
    """全防御路径：坏输入不抛异常，逐字段规范化；重复 id → None。"""
    pipe = UnifiedOutlinePipeline()
    assert pipe.initialize(str(tmp_path / "outline_proj")) is True
    assert pipe._initialized is True

    out = pipe.create_outline(
        outline_id="edge_outline",
        title=None,
        genre=None,
        total_chapters="abc",
        words_per_chapter=-3,
        volume_only="yes",
        metadata=["not", "a", "dict"],
    )

    # 各字段内联防御：不抛异常并返回规范化结果
    assert isinstance(out, dict)
    assert out["title"] == ""
    assert out["genre"] == ""
    assert out["total_chapters"] == 0
    assert out["words_per_chapter"] == 0
    # ⚠️ 实况与合同差异：非 bool 的 volume_only 直接 bool(x)，"yes" → True（不是报错或回落 False）
    assert out["volume_only"] is True
    assert out["metadata"] == {}
    assert out["outline_id"] == "edge_outline"

    # 重复 id → 返回 None（防御结果）
    assert pipe.create_outline(outline_id="edge_outline", title="重复标题") is None


# ===========================================================================
# 合同 7：QualityInspector._check_setting_compliance_ai fail-close
# ===========================================================================

def test_setting_compliance_ai_fail_close_on_llm_error(monkeypatch):
    """LLM 异常必须拒绝采纳，但 50 分是伪造精度；应显式未评估。"""
    inspector = QualityInspector(log_callback=_silent)

    def boom(*args, **kwargs):
        raise RuntimeError("模拟LLM调用故障")

    monkeypatch.setattr(inspector, "_call_model", boom, raising=False)

    result = inspector._check_setting_compliance_ai(
        "正文内容",
        1,
        {"core_details": ["设定A"], "forbidden_settings": [], "main_character": "主角"},
    )

    assert result["passed"] is False
    assert result["score"] is None
    assert result["not_evaluated"] is True
    assert result["evaluation_status"] == "timeout_or_error"
    assert "未完成评估" in str(result.get("issue", ""))


# ===========================================================================
# 合同 8：prompt 渲染边界
# ===========================================================================

def test_prompt_template_missing_variable_renders_empty():
    """PromptTemplate.render 缺变量 → 以空串替换（纯占位模板 → 返回 ""）。"""
    tpl = PromptTemplate(name="边界模板", template="{who}")
    assert tpl.render() == ""
    assert tpl.render(who="世界") == "世界"


def test_prompt_manager_missing_template_and_variable(tmp_path, monkeypatch):
    """PromptManager.render 缺模板 → ValueError；缺变量 → KeyError。"""
    # 类级单例状态：monkeypatch 注入并在测试后自动恢复（前后重置）
    monkeypatch.setattr(PromptManager, "_initialized", True, raising=False)
    monkeypatch.setattr(PromptManager, "_base_dir", str(tmp_path), raising=False)
    monkeypatch.setattr(PromptManager, "_templates", {"greet": "你好{{who}}！"}, raising=False)

    with pytest.raises(ValueError):
        PromptManager.render("不存在的模板")

    with pytest.raises(KeyError):
        PromptManager.render("greet")

    assert PromptManager.render("greet", who="世界") == "你好世界！"


# ===========================================================================
# 合同 9：ContextBuilder 零设定输入
# ===========================================================================

def test_context_builder_zero_setting_returns_empty(tmp_path):
    """零设定输入 → 语义设定上下文为空串。"""
    cb = ContextBuilder(log_callback=_silent)

    # 实况说明：context_builder._format_semantic_setting_context 兜底链路
    # 从 setting_ledger_manager.get_ledger（根源接入点，单轨权威
    # system/setting_ledger.json，旧轨 03_设定/setting_ledger.json 仅迁移回退）
    # 取账本；此处项目目录为空，两轨均读不到 ledger 且无语义规则 → 返回空串。
    cb.task_plan = {"project_dir": str(tmp_path)}
    assert cb._format_semantic_setting_context(1) == ""

    # 无 task_plan 的实例同样直接返回空串（hasattr 防御）
    cb2 = ContextBuilder(log_callback=_silent)
    assert cb2._format_semantic_setting_context(1) == ""


# ===========================================================================
# 合同 10：ProjectPersistenceManager._atomic_write
# ===========================================================================

def test_atomic_write_failure_returns_false(tmp_path, monkeypatch):
    """写失败（monkeypatch 制造）→ 返回 False 且不抛异常。"""
    # ⚠️ 实况与合同差异：C1 批2b-ii 已将 _atomic_write 收敛委托 core.atomic_write
    # 统一实现（DRY，移除 _HAS_SAFE_UTILS / _safe_atomic_write_json 分裂）。
    # 失败注入点随之由旧内部函数改为模块级 write_json_atomic；
    # 行为契约（失败→False、不抛异常、无残留文件）逐字不变。
    assert callable(getattr(ppm_mod, "write_json_atomic", None))

    mgr = ProjectPersistenceManager(str(tmp_path / "ppm_proj"), log_callback=_silent)

    def boom(path, data):
        raise OSError("模拟磁盘写入失败")

    monkeypatch.setattr(ppm_mod, "write_json_atomic", boom)

    target = mgr.system_dir / "atomic_fail.json"
    assert mgr._atomic_write(target, {"k": "v"}) is False
    assert not target.exists()
