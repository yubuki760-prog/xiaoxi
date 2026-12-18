"""组合需求中无显式 success=False 的 ❌ 回复不得记为 done。"""

from pathlib import Path

from core.demand_application_service import DemandApplicationService


def _execute_response(tmp_path: Path, explanation: str):
    service = DemandApplicationService(
        str(tmp_path),
        {"setting_change": lambda payload: {"success": True, "response": {
            "action": "chat", "explanation": explanation,
        }}},
    )
    return service.execute(
        demand_id="d-failure",
        raw_prompt="修改设定",
        actions=[{"action_id": "a1", "type": "setting_change"}],
    )


def test_unrecognized_genre_without_error_field_is_failed(tmp_path):
    result = _execute_response(tmp_path, "❌ 未能识别目标题材。请明确说明要转变为什么题材。")

    assert result["actions"][0]["status"] == "failed"
    assert result["status"] != "done"


def test_not_found_setting_existing_contract_still_failed(tmp_path):
    result = _execute_response(tmp_path, "❌ 未找到设定 '沈知微'。请检查设定名称是否正确。")

    assert result["actions"][0]["status"] == "failed"


def test_top_level_failure_explanation_is_not_done(tmp_path):
    service = DemandApplicationService(
        str(tmp_path),
        {"generate_plot": lambda payload: {
            "success": True, "explanation": "❌ 未能构建生成请求。",
        }},
    )
    result = service.execute(
        demand_id="d-top-level",
        raw_prompt="写一章",
        actions=[{"action_id": "a1", "type": "generate_plot"}],
    )

    assert result["actions"][0]["status"] == "failed"


def test_success_response_with_check_mark_still_done(tmp_path):
    result = _execute_response(tmp_path, "✅ 设定已更新")

    assert result["actions"][0]["status"] == "done"
