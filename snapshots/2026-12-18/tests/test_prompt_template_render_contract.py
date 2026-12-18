"""测试：Prompt 模板渲染契约 + 活链路接线防漂移（批5 prompt 升级收尾）。

契约来源（core/prompt_manager.py）：_render_raw 只认纯 ``{{ var }}`` 占位符（支持点号），
不支持 Jinja2 过滤器（``| default`` / ``| tojson``）与 ``{% if %}``——违规语法不会被替换、
会字面透传进 LLM。本测试锁死该契约，并锁死 4 条活链路调用方传参与模板变量的一致性。
"""
import glob
import json
import os
import re

from core.paths import PROMPT_TEMPLATES_DIR
from core.prompt_manager import PromptManager

PURE_VAR = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")
PLACEHOLDER_ANY = re.compile(r"\{\{.*?\}\}", re.S)

# 活链路接线契约：模板名 -> 调用方 PromptManager.render 实参名
# project_meta_extraction / outline_generation ← core/project_template_generator.py
# project_plan ← core/project_plan_builder.py；initial_state ← core/ai_controller.py
LIVE_WIRING = {
    "project_meta_extraction": {"user_input", "context"},
    "outline_generation": {"project_meta", "constraints"},
    "project_plan": {"project_meta"},
    "initial_state": {"user_prompt", "placeholder"},
}

INITIAL_STATE_SCHEMA = {
    "character": {"name", "health", "belief"},
    "world": {"start_time", "current_time", "location", "world_rules"},
}


def _template_paths():
    return sorted(glob.glob(os.path.join(PROMPT_TEMPLATES_DIR, "*.txt")))


def _dummy_vars(var_names):
    """按变量名构造哑值，点号路径构造嵌套 dict；同名前缀不互相覆盖。"""
    values = {}
    for name in sorted(var_names, key=lambda v: v.count("."), reverse=True):
        parts = name.split(".")
        cur = values
        for part in parts[:-1]:
            nxt = cur.setdefault(part, {})
            if not isinstance(nxt, dict):
                nxt = {}
                cur[part] = nxt
            cur = nxt
        leaf = parts[-1]
        if not isinstance(cur.get(leaf), dict):
            cur[leaf] = "哑值"
    return values


def test_templates_use_pure_placeholders_only():
    """全部模板只能出现纯 {{ var }} 占位符，禁止过滤器与 {% %} 语法透传进 LLM。"""
    paths = _template_paths()
    assert paths, f"模板目录为空: {PROMPT_TEMPLATES_DIR}"
    for path in paths:
        text = open(path, encoding="utf-8").read()
        assert "{%" not in text, f"{path} 含 {{% %}} 语法（PromptManager 不支持）"
        for ph in PLACEHOLDER_ANY.findall(text):
            assert PURE_VAR.fullmatch(ph), f"{path} 占位符非纯语法: {ph!r}"


def test_render_leaves_no_residual_placeholder():
    """哑变量渲染后不得残留 {{，否则字面进 LLM。"""
    for path in _template_paths():
        text = open(path, encoding="utf-8").read()
        names = set(PURE_VAR.findall(text))
        rendered = PromptManager._render_raw(text, _dummy_vars(names))
        assert "{{" not in rendered, f"{path} 渲染后残留占位符"
        assert "哑值" in rendered, f"{path} 占位符未被替换"


def test_live_wiring_matches_template_variables():
    """4 条活链路：模板变量名必须与调用方 render 实参名完全一致（防接线漂移）。"""
    for name, expected in LIVE_WIRING.items():
        path = os.path.join(PROMPT_TEMPLATES_DIR, f"{name}.txt")
        assert os.path.isfile(path), f"活链路模板缺失: {path}"
        text = open(path, encoding="utf-8").read()
        found = set(PURE_VAR.findall(text))
        assert found == expected, f"{name} 变量漂移: 模板={sorted(found)} 调用方={sorted(expected)}"


def test_initial_state_schema_matches_controller_fallback():
    """initial_state.txt 返回 JSON 键必须与 ai_controller 兜底结构一致。"""
    path = os.path.join(PROMPT_TEMPLATES_DIR, "initial_state.txt")
    text = open(path, encoding="utf-8").read()
    _, _, tail = text.partition("返回严格 JSON")
    assert tail, "initial_state.txt 缺少返回结构说明"
    schema = json.loads(tail[tail.index("{"):])
    assert set(schema) == set(INITIAL_STATE_SCHEMA), f"顶层键漂移: {sorted(schema)}"
    for top, keys in INITIAL_STATE_SCHEMA.items():
        assert set(schema[top]) == keys, f"{top} 键漂移: {sorted(schema[top])}"
