# -*- coding: utf-8 -*-
"""RED 测试：param_mapper.to_ollama_options 必须注入防退化重复默认值 repeat_penalty。

取证依据（test_output/截断取证_20261013.txt）：
- format=json 约束下模型陷入 "zh_zh_zh" 退化重复循环，把 8192 ctx 全部填满
  （usage 合计=8192, finish_reason='length'），JSON 字符串未闭合导致解析失败。
- 修复：在参数唯一换算点 to_ollama_options 的 base_options 注入 repeat_penalty
  默认值，user_options 后入仍可覆盖。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.xiaoxi_engine.pipeline.param_mapper import to_ollama_options  # noqa: E402


class TestRepeatPenaltyDefault:
    def test_default_injects_repeat_penalty(self):
        """默认输出必须含 repeat_penalty，且 >1.0（压退化重复）且 <=1.5（防过度惩罚）。"""
        opts = to_ollama_options()
        assert "repeat_penalty" in opts, "to_ollama_options 未注入 repeat_penalty 默认值"
        rp = opts["repeat_penalty"]
        assert isinstance(rp, (int, float))
        assert 1.0 < float(rp) <= 1.5, f"repeat_penalty={rp} 应在 (1.0, 1.5] 区间"

    def test_user_options_can_override(self):
        """user_options 后入必须可覆盖默认 repeat_penalty。"""
        opts = to_ollama_options(user_options={"repeat_penalty": 1.3})
        assert opts["repeat_penalty"] == 1.3

    def test_existing_contract_untouched(self):
        """既有字段契约不变：num_gpu/num_ctx/temperature/num_predict 照旧。"""
        opts = to_ollama_options(temperature=0.5, max_tokens=4096)
        assert opts["num_gpu"] == 999
        assert opts["temperature"] == 0.5
        assert opts["num_predict"] == 4096
        assert opts["num_ctx"] == 8192  # max(4096, min(4096+4096, 8192))
