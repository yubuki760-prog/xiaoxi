"""图表工具必须明确报告缺失技能，不得在不存在的 cwd 中含糊失败。"""

import pytest

from tools import xiaoxi_chart


def test_run_reports_missing_generate_js(monkeypatch, tmp_path):
    monkeypatch.setattr(xiaoxi_chart, "CWD", str(tmp_path))

    with pytest.raises(RuntimeError, match="XIAOXI_CHART_SKILL_DIR"):
        xiaoxi_chart.run({})
