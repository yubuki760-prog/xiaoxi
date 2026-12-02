# -*- coding: utf-8 -*-
"""章节生成器 → 下游消费者 的返回值契约回归。

🌟 打地鼠标注（勿删）：
本轮实况溯源发现 `ChapterGenerator.generate_chapter` 的「成功返回字典」**不含 content 键**，
且函数末尾执行 `del content, prompt, context` 把正文变量一并释放。后果是一条链式数据丢失：
  1. `ai_controller` 发布 `chapter.generated` 时 `gen_res.get('content','')` 恒为空 →
     事件载荷永远没有正文（与「载荷携带真实章节正文」的注释承诺不符）；
  2. `ai_controller` 直接调用 `ChapterPersistenceSubscriber.on_chapter_generated(content=...)`
     用空串覆盖 `02_章节/第NNN章/正文.md`（与生成器落盘同名同路径）→ **已生成章节被清空**；
  3. 连贯性审计(CAS)、正文设定审计、progress_tracker 跨章摘要、批量卡片命中统计全部拿到空正文。

本文件以 AST 静态契约把「成功返回必须携带 content，且不得再删除 content」钉死：
  - 任一生成路径若再次漏掉 content 键 → 红灯；
  - 若有人用 `del content` 之类的「内存优化」把正文变量清掉 → 红灯。
静态契约的好处：不依赖 LLM、离线可跑、与 `test_no_duplicate_definitions.py` 同款防复发范式，
不因执行环境差异漏检（非打地鼠：锁的是根因——生产者必须回传消费者需要的字段）。
"""
from __future__ import annotations

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHAPTER_GENERATOR_PATH = PROJECT_ROOT / "core" / "chapter_generator.py"

# 消费者（ai_controller / chapter_persistence_subscriber）实际读取的键。
# content 为「致命」键（缺则章节被空串覆盖），其余为「契约」键（缺则降级为空值）。
REQUIRED_KEYS = {"content"}
CONTRACT_KEYS = {"content", "title", "summary", "context", "quality"}


def _parse_generator() -> ast.Module:
    src = CHAPTER_GENERATOR_PATH.read_text(encoding="utf-8")
    return ast.parse(src, filename=str(CHAPTER_GENERATOR_PATH))


def _find_method(tree: ast.Module, class_name: str, method_name: str) -> ast.FunctionDef:
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method_name:
                    return item
    raise AssertionError(f"未找到 {class_name}.{method_name}")


def _success_return_dicts(func: ast.FunctionDef):
    """收集函数内所有「含 success 键」的 return 字典（即成功返回）。"""
    result = []
    for node in ast.walk(func):
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict):
            keys = {
                k.value
                for k in node.value.keys
                if isinstance(k, ast.Constant) and isinstance(k.value, str)
            }
            if "success" in keys:
                result.append((node, keys))
    return result


def test_generate_chapter_success_return_includes_content():
    """成功返回字典必须包含 content（缺则事件载荷为空 + 正文.md 被空串覆盖）。"""
    func = _find_method(_parse_generator(), "ChapterGenerator", "generate_chapter")
    success_dicts = _success_return_dicts(func)
    assert success_dicts, "generate_chapter 应存在含 success 键的返回字典"

    ok_dicts = [(node, keys) for node, keys in success_dicts if REQUIRED_KEYS <= keys]
    assert ok_dicts, (
        "generate_chapter 的成功返回缺少 content 键——会导致 chapter.generated 载荷为空、"
        "六件套落盘用空串覆盖 正文.md（章节被清空）。"
        f"现有成功返回键：{[sorted(k) for _, k in success_dicts]}"
    )


def test_generate_chapter_success_return_has_consumer_contract_keys():
    """成功返回应携带消费者读取的契约键（content/title/summary/context/quality）。"""
    func = _find_method(_parse_generator(), "ChapterGenerator", "generate_chapter")
    success_dicts = _success_return_dicts(func)
    best = max((keys for _, keys in success_dicts), key=lambda s: len(s & CONTRACT_KEYS))
    missing = CONTRACT_KEYS - best
    assert not missing, (
        f"generate_chapter 成功返回缺少契约键：{sorted(missing)}。"
        "下游 ai_controller / 六件套落盘会读到空值。"
    )


def test_generate_chapter_does_not_delete_content():
    """函数体内不得删除 content 变量（删除即让上面的返回契约形同虚设）。"""
    func = _find_method(_parse_generator(), "ChapterGenerator", "generate_chapter")
    for node in ast.walk(func):
        if isinstance(node, ast.Delete):
            deleted = {
                t.id for t in node.targets if isinstance(t, ast.Name)
            }
            assert "content" not in deleted, (
                "generate_chapter 内出现 `del content`——正文变量被释放后无法回传给消费者。"
                "若为内存优化，应只删除 prompt 等一次性变量，正文必须保留。"
            )