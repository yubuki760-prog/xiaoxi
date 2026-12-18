"""红相测试：core/project_template_generator.py 臆造符号 self._validate_outline（问题台账 #9）。

问题概述：_auto_generate_outline 在 792/816/828 行调用 self._validate_outline(candidate)，
但 ProjectTemplateGenerator（无基类、无注入点）从未定义该方法，全库仅
enhanced_outline_generator.py:185（另一类）有等价实现。三处调用必抛
AttributeError（被 797/820/832 行 except 吞掉）→ LLM/向量/ReasoningEngine
候选大纲校验永远失败，全部回退合成兜底大纲。

红相断言：类应具备 _validate_outline 契约方法，且对合法/非法大纲返回预期布尔值。
未修复时该测试必然 FAILED（AttributeError / hasattr=False）。
"""
from core.project_template_generator import ProjectTemplateGenerator


def test_validate_outline_method_exists_and_works(tmp_path, monkeypatch):
    # 隔离 NOVEL_PROJECTS_DIR，避免 __init__ 的 ensure_path 触碰真实数据目录
    import core.project_template_generator as pmod

    monkeypatch.setattr(pmod, "NOVEL_PROJECTS_DIR", str(tmp_path))

    gen = ProjectTemplateGenerator(log_callback=None)

    # 契约：方法必须存在
    assert hasattr(gen, "_validate_outline"), "臆造符号：_validate_outline 未定义"

    # 行为：合法大纲应通过，非法大纲应拒绝（与 enhanced_outline_generator:185 等价语义）
    valid = {"title": "测试小说", "chapters": [{"title": "第一章", "summary": "内容"}]}
    assert gen._validate_outline(valid) is True, "合法大纲应通过校验"

    invalid = {"title": "", "chapters": []}
    assert gen._validate_outline(invalid) is False, "非法大纲应被拒绝"
