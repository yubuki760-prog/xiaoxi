# -*- coding: utf-8 -*-
"""memory_chain_repair 修复方案配套测试。

Source: plan/memory_chain_repair（.claude/artifacts/plans/memory_chain_repair.md）
覆盖 AC1-AC14，11 用例随步骤 2-19 逐步补齐（TDD：先红后绿）。
"""
import ast
import pathlib
import unittest

CORE_DIR = pathlib.Path(__file__).resolve().parent.parent / "core"


def _load_module_ast(filename: str) -> ast.Module:
    src = (CORE_DIR / filename).read_text(encoding="utf-8")
    return ast.parse(src)


def _find_method(tree: ast.Module, method_name: str):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == method_name:
            return node
    raise AssertionError(f"未找到方法 {method_name}")


# 批21 等价拆分口径（backup_files/latest_backup/batch21_decomplex_20261015/）：
# generate_chapter / build_chapter_context 的接线调用移入 _ghc_* / _cbc_* 拆分 helper。
# AST 接线锚跟随「入口 + 其可达拆分 helper」调用闭包（锚接线事实而非代码形状）；
# 只收入口可达的拆分 helper（孤儿 helper 不入闭包），其他被调方法不展开
# （保持原锚口径，如 _inject_external_lore_blocks 的 MemoryGraph 构造不属图谱块）。
_SPLIT_HELPER_PREFIXES = ("_ghc_", "_cbc_")


def _call_closure(tree: ast.Module, entry_name: str, expand_all: bool = False) -> ast.Module:
    """返回 ast.Module(body=[入口, *可达拆分 helper])，供 ast.walk 扫接线。

    expand_all=True（全分解口径）：展开入口可达的全部同模块函数，不限拆分前缀。
    供「写入唯一性」类锚使用——AC5 context 键写入可能位于任意层级拆分 helper
    （批25 二级拆分把 _global_anchor 等写入移入 _ra_/_kr_* 等新前缀 helper，
    前缀口径会漏），且任何可达方法里的 context 写入都属 AC5 约束面。
    """
    entry = _find_method(tree, entry_name)
    funcs = {
        n.name: n for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    seen: dict = {entry.name: entry}
    queue = [entry]
    while queue:
        cur = queue.pop()
        for node in ast.walk(cur):
            name = None
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    name = node.func.attr
                elif isinstance(node.func, ast.Name):
                    name = node.func.id
            if (
                name and name not in seen
                and (expand_all or name.startswith(_SPLIT_HELPER_PREFIXES))
                and name in funcs
            ):
                seen[name] = funcs[name]
                queue.append(funcs[name])
    return ast.Module(body=list(seen.values()), type_ignores=[])


def _import_lore_retriever():
    """行为测试专用：绕过 core/__init__.py 的重量级顶层导入，直接加载 lore_retriever。

    通过 sys.modules 注入带 __path__ 的轻量 core 包占位，再按序加载真实源码
    safe_utils / log_compat / lore_retriever；返回 (LoreRetriever 类, restore 函数)。
    restore() 须在测试 finally 中调用，恢复 sys.modules 原状，
    避免假包污染同进程内其他测试（回归总闸串行多文件）。
    """
    import importlib.util
    import sys
    import types

    core_dir = pathlib.Path(__file__).resolve().parent.parent / "core"
    names = ("core", "core.safe_utils", "core.log_compat", "core.lore_retriever")
    saved = {n: sys.modules.get(n) for n in names}

    def restore():
        for n, mod in saved.items():
            if mod is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = mod

    try:
        core_mod = sys.modules.get("core")
        if core_mod is None or getattr(core_mod, "__path__", None) is None:
            pkg = types.ModuleType("core")
            pkg.__path__ = [str(core_dir)]
            sys.modules["core"] = pkg
        for n in ("core.safe_utils", "core.log_compat", "core.lore_retriever"):
            if sys.modules.get(n) is None:
                spec = importlib.util.spec_from_file_location(
                    n, core_dir / (n.split(".")[1] + ".py")
                )
                mod = importlib.util.module_from_spec(spec)
                sys.modules[n] = mod
                spec.loader.exec_module(mod)
        return sys.modules["core.lore_retriever"].LoreRetriever, restore
    except Exception:
        restore()
        raise


class _StubVectorMemory:
    """步骤 4 行为桩：只实现真实 API search_content（旧代码探测的 query/search 均不存在）。"""

    def __init__(self, hits=None, raise_error=False):
        self._hits = list(hits or [])
        self._raise = raise_error
        self.calls = []

    def search_content(self, query, project_id=None, limit=10):
        self.calls.append({"query": query, "project_id": project_id, "limit": limit})
        if self._raise:
            raise RuntimeError("stub 检索异常")
        return list(self._hits)


def _import_memory_graph(call_stub=None):
    """步骤 5 行为测试专用：绕过 core/__init__.py 重量级导入加载 memory_graph。

    memory_graph 模块级依赖 core.log_compat / core.safe_exceptions（均 stdlib 轻量）；
    extract_from_chapter 方法内 `from .config import call_ollama_safe`——
    因此向 sys.modules 注入 stub core.config（call_ollama_safe 默认抛异常，
    触发抽取失败路径，绕过真实 LLM）。
    返回 (GraphExtractor 类, MemoryGraph 类, restore 函数)；restore() 须 finally 调用，
    防止 stub core.config 污染同进程其他测试（回归总闸串行多文件）。
    """
    import importlib.util
    import sys
    import types

    core_dir = pathlib.Path(__file__).resolve().parent.parent / "core"
    names = (
        "core", "core.safe_utils", "core.log_compat", "core.safe_exceptions",
        "core.memory_graph", "core.config",
    )
    saved = {n: sys.modules.get(n) for n in names}

    def restore():
        for n, mod in saved.items():
            if mod is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = mod

    try:
        core_mod = sys.modules.get("core")
        if core_mod is None or getattr(core_mod, "__path__", None) is None:
            pkg = types.ModuleType("core")
            pkg.__path__ = [str(core_dir)]
            sys.modules["core"] = pkg
        for n in ("core.safe_utils", "core.log_compat", "core.safe_exceptions"):
            if sys.modules.get(n) is None:
                spec = importlib.util.spec_from_file_location(
                    n, core_dir / (n.split(".")[1] + ".py")
                )
                mod = importlib.util.module_from_spec(spec)
                sys.modules[n] = mod
                spec.loader.exec_module(mod)
        # stub core.config：call_ollama_safe 默认抛异常（触发失败路径，不连真实 LLM）
        cfg = types.ModuleType("core.config")

        def _call_ollama_safe(messages, **kwargs):
            if call_stub is not None:
                return call_stub(messages, **kwargs)
            raise RuntimeError("stub LLM 异常（步骤5失败路径）")

        cfg.call_ollama_safe = _call_ollama_safe
        sys.modules["core.config"] = cfg
        if sys.modules.get("core.memory_graph") is None:
            spec = importlib.util.spec_from_file_location(
                "core.memory_graph", core_dir / "memory_graph.py"
            )
            mod = importlib.util.module_from_spec(spec)
            sys.modules["core.memory_graph"] = mod
            spec.loader.exec_module(mod)
        mg = sys.modules["core.memory_graph"]
        return mg.GraphExtractor, mg.MemoryGraph, restore
    except Exception:
        restore()
        raise


class TestMemoryChainRepair(unittest.TestCase):
    """步骤 2：P0 断链①——store_content 接线（AC1）。"""

    def test_store_content_wired_in_commit(self):
        """Source: plan/memory_chain_repair step 2

        AC1: generate_chapter 提交段（commit 路径）必须调用 VectorMemory.store_content；
        metadata 契约键必须是 "chapter"（对照 vector_memory.py:120 读取点，G1 铁律）；
        写入必须受 (not is_freeform) + save_result success + project_dir 条件保护。
        """
        tree = _load_module_ast("chapter_generator.py")
        method = _call_closure(tree, "generate_chapter")
        calls = [
            n for n in ast.walk(method)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "store_content"
        ]
        self.assertTrue(
            calls,
            "generate_chapter 提交段未调用 VectorMemory.store_content（断链①未修复）",
        )
        call = calls[0]

        # ① metadata 契约键核对（G1 铁律：键名对照源码读取点）
        meta_kw = next((k for k in call.keywords if k.arg == "metadata"), None)
        self.assertIsNotNone(meta_kw, "store_content 调用缺少 metadata 参数")
        self.assertIsInstance(
            meta_kw.value, ast.Dict,
            "metadata 必须是字面量 dict，便于契约逐键核查",
        )
        keys = [k.value for k in meta_kw.value.keys if isinstance(k, ast.Constant)]
        self.assertIn("chapter", keys, 'metadata 必须含 "chapter" 键（vector_memory 读取点契约）')
        self.assertNotIn("chapter_num", keys, '禁用 "chapter_num" 键（vector_memory 读取点不识别）')

        # ② 保护条件：调用点须位于含 is_freeform 与 success 的条件块内
        parent_tests = [
            ast.unparse(n.test)
            for n in ast.walk(method)
            if isinstance(n, ast.If) and any(
                isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
                and x.func.attr == "store_content"
                for x in ast.walk(n)
            )
        ]
        self.assertTrue(
            any("is_freeform" in t and "success" in t for t in parent_tests),
            f"store_content 调用必须受 (not is_freeform) + save success 条件保护，实际条件：{parent_tests}",
        )

    def test_chapter_summary_persisted(self):
        """Source: plan/memory_chain_repair step 3

        AC3: 主生成路径落盘章节摘要——generate_chapter 的 update_progress 调用必须
        传 chapter_summary 关键字参数（progress_tracker.update_progress 七参签名
        第 4 参），且值不能是 None 常量（必须真实构建摘要）；
        成功标记为 success=True（对照 progress_tracker.py:240-256 仅 success 分支写 summary_record）。
        读端 get_previous_chapter_summary 依赖 summary_record 非空（context_builder.py:2300-2304）。
        """
        tree = _load_module_ast("chapter_generator.py")
        method = _call_closure(tree, "generate_chapter")
        calls = [
            n for n in ast.walk(method)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "update_progress"
        ]
        self.assertTrue(
            calls,
            "generate_chapter 未调用 progress_tracker.update_progress（进度/摘要落盘点缺失）",
        )
        # 至少一个 update_progress 调用须传 chapter_summary（断链②修复标志）
        with_summary = [
            c for c in calls
            if any(k.arg == "chapter_summary" for k in c.keywords)
        ]
        self.assertTrue(
            with_summary,
            "update_progress 调用缺少 chapter_summary 参数（断链②未修复：摘要不落盘，"
            "get_previous_chapter_summary 恒空）",
        )
        call = with_summary[0]

        # ① chapter_summary 值不能是 None 常量（必须真实构建摘要文本）
        summary_kw = next(k for k in call.keywords if k.arg == "chapter_summary")
        self.assertFalse(
            isinstance(summary_kw.value, ast.Constant) and summary_kw.value.value is None,
            "chapter_summary 不能传 None 常量（须构建章节摘要）",
        )

        # ② 调用必须带 success=True（progress_tracker 仅 success 分支写 summary_record）
        success_kw = next((k for k in call.keywords if k.arg == "success"), None)
        self.assertIsNotNone(success_kw, "update_progress 调用缺少 success 参数")
        self.assertEqual(
            ast.unparse(success_kw.value), "True",
            "update_progress 调用的 success 须为 True（落盘成功分支）",
        )

        # ③ 保护条件：调用点须位于含 is_freeform 与 exists 的条件块内（提交路径）
        parent_tests = [
            ast.unparse(n.test)
            for n in ast.walk(method)
            if isinstance(n, ast.If) and any(
                isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
                and x.func.attr == "update_progress"
                and any(k.arg == "chapter_summary" for k in x.keywords)
                for x in ast.walk(n)
            )
        ]
        self.assertTrue(
            any("is_freeform" in t for t in parent_tests),
            f"带 chapter_summary 的 update_progress 调用必须在提交路径（not is_freeform 条件内），"
            f"实际条件：{parent_tests}",
        )

    def test_extract_failure_observable_and_counted(self):
        """Source: plan/memory_chain_repair step 5

        AC4（前半句）: GraphExtractor 抽取失败产生可观测信号——内层消裸吞：
        失败计数 extract_failure_count 递增 + 结构化失败返回（success/error/failures 契约键）；
        外层 chapter_generator 图谱块经 _append_graph_extract_failure 用
        safe_utils.atomic_write_json 落盘失败信号（graph_extract_failures.json），不再双层静默。
        注：AC4 后半句「MemoryGraph 实例按 project 复用」属步骤 6，本用例不越界。
        """
        # —— ① 内层 AST：失败计数 + 结构化返回契约键（消裸吞）——
        tree = _load_module_ast("memory_graph.py")
        method = _find_method(tree, "extract_from_chapter")
        names_in_method = {n.id for n in ast.walk(method) if isinstance(n, ast.Name)} | {
            n.attr for n in ast.walk(method) if isinstance(n, ast.Attribute)
        }
        self.assertIn(
            "extract_failure_count", names_in_method,
            "extract_from_chapter 内无失败计数 extract_failure_count（内层仍静默吞异常）",
        )
        consts = {
            n.value for n in ast.walk(method)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        }
        for key in ("success", "error", "failures"):
            self.assertIn(key, consts, f"extract_from_chapter 结构化返回缺契约键 {key!r}")

        # —— ② 内层行为：LLM 抛异常 → 计数递增 + 结构化失败返回 + WARN 可观测 ——
        GraphExtractor, MemoryGraph, restore = _import_memory_graph()
        import shutil
        import tempfile
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="mcg_step5_"))
        try:
            logs = []
            graph = MemoryGraph(str(tmp))
            ex = GraphExtractor(graph, log_callback=lambda msg, **kw: logs.append((msg, kw)))
            self.assertEqual(
                getattr(ex, "extract_failure_count", None), 0,
                "GraphExtractor.__init__ 须初始化 extract_failure_count=0",
            )
            result = ex.extract_from_chapter("第5章正文……", 5)
            self.assertIsInstance(
                result, dict,
                f"失败时须返回结构化 dict，实际 {type(result).__name__}",
            )
            self.assertIs(result.get("success"), False, f"失败须 success=False，实际 {result!r}")
            self.assertTrue(result.get("error"), "失败须带非空 error 文本")
            self.assertEqual(result.get("failures"), 1, f"失败计数须为 1，实际 {result!r}")
            self.assertEqual(
                ex.extract_failure_count, 1, "extract_failure_count 须递增至 1",
            )
            result2 = ex.extract_from_chapter("第6章正文……", 6)
            self.assertEqual(
                result2.get("failures"), 2,
                f"二次失败计数须递增至 2，实际 {result2!r}",
            )
            self.assertTrue(
                any(isinstance(m, str) and "失败" in m for m, _ in logs),
                f"失败须产出可观测 WARN 日志，实际日志 {logs!r}",
            )
        finally:
            restore()
            shutil.rmtree(tmp, ignore_errors=True)

        # —— ③ 外层 AST：generate_chapter → _append_graph_extract_failure → atomic_write_json ——
        tree2 = _load_module_ast("chapter_generator.py")
        gen = _call_closure(tree2, "generate_chapter")
        helper = next(
            (
                n for n in ast.walk(tree2)
                if isinstance(n, ast.FunctionDef)
                and n.name == "_append_graph_extract_failure"
            ),
            None,
        )
        self.assertIsNotNone(
            helper,
            "chapter_generator 缺失败信号落盘助手 _append_graph_extract_failure（AC4 外层未落地）",
        )
        helper_calls = {
            n.func.attr for n in ast.walk(helper)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        }
        self.assertIn(
            "atomic_write_json", helper_calls,
            "落盘助手须用 safe_utils.atomic_write_json（原子写，防失败信号文件损坏）",
        )
        helper_consts = {
            n.value for n in ast.walk(helper)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        }
        self.assertIn(
            "graph_extract_failures.json", helper_consts,
            "失败信号落盘文件名契约缺失（graph_extract_failures.json）",
        )
        gen_calls = {
            n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id
            for n in ast.walk(gen)
            if isinstance(n, ast.Call) and isinstance(n.func, (ast.Attribute, ast.Name))
        }
        self.assertIn(
            "_append_graph_extract_failure", gen_calls,
            "generate_chapter 图谱块未接线失败信号落盘（AC4 外层）",
        )

    def test_memory_graph_instance_reuse(self):
        """Source: plan/memory_chain_repair step 6

        AC4（后半句）: MemoryGraph 实例按 project 复用（不再每章重载）。
        契约（方案步骤 6 / 测试表）：chapter_generator 图谱块的 MemoryGraph
        每章新建改为按 project_dir 缓存复用（仿 DeepLoreExpander 缓存 / 模块级 dict）；
        连续 2 章生成 → 同一 MemoryGraph 实例、图谱 load 只发生 1 次。
        防缺陷断言：不同 project_dir 不共享实例（防跨项目图谱串数据）。
        注：generate_chapter 全链路回归属步骤 14，本用例锁定图谱块路径契约。
        """
        # —— ① AST：generate_chapter 不再每章新建 MemoryGraph，改走缓存入口 ——
        tree = _load_module_ast("chapter_generator.py")
        gen = _call_closure(tree, "generate_chapter")
        ctor_calls = [
            n for n in ast.walk(gen)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id == "MemoryGraph"
        ]
        self.assertFalse(
            ctor_calls,
            "generate_chapter 图谱块仍每章新建 MemoryGraph（AC4 后半句未落地：须改缓存复用）",
        )
        gen_calls = {
            n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id
            for n in ast.walk(gen)
            if isinstance(n, ast.Call) and isinstance(n.func, (ast.Attribute, ast.Name))
        }
        self.assertIn(
            "get_cached_memory_graph", gen_calls,
            "generate_chapter 图谱块未改走缓存入口 get_cached_memory_graph",
        )

        # —— ② AST：memory_graph.py 缓存入口实现形态（模块级 dict + miss 构造）——
        tree_mg = _load_module_ast("memory_graph.py")
        fn = next(
            (
                n for n in ast.walk(tree_mg)
                if isinstance(n, ast.FunctionDef) and n.name == "get_cached_memory_graph"
            ),
            None,
        )
        self.assertIsNotNone(
            fn,
            "memory_graph.py 缺按 project_dir 缓存入口 get_cached_memory_graph",
        )
        fn_names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
        self.assertIn(
            "_MEMORY_GRAPH_CACHE", fn_names,
            "缓存入口未使用模块级缓存 dict _MEMORY_GRAPH_CACHE（按 project_dir 缓存复用）",
        )
        fn_ctor = any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id == "MemoryGraph"
            for n in ast.walk(fn)
        )
        self.assertTrue(fn_ctor, "缓存入口须在 cache miss 时构造 MemoryGraph")

        # —— ③ 行为：连续 2 章图谱块路径 → 同一实例 + load 只 1 次；跨项目不共享 ——
        GraphExtractor, MemoryGraph, restore = _import_memory_graph()
        import shutil
        import sys
        import tempfile

        mg = sys.modules["core.memory_graph"]
        tmp_a = pathlib.Path(tempfile.mkdtemp(prefix="mcg_step6_a_"))
        tmp_b = pathlib.Path(tempfile.mkdtemp(prefix="mcg_step6_b_"))
        load_calls = []
        orig_load = mg.MemoryGraph._load

        def _counting_load(self):
            load_calls.append(self.graph_file)
            return orig_load(self)

        mg.MemoryGraph._load = _counting_load
        try:
            # 模拟连续 2 章生成的图谱块路径：获取图谱（缓存）→ 抽取
            g1 = mg.get_cached_memory_graph(str(tmp_a))
            ex1 = mg.GraphExtractor(g1, log_callback=lambda msg, **kw: None)
            ex1.extract_from_chapter("第1章正文……", 1)
            g2 = mg.get_cached_memory_graph(str(tmp_a))
            ex2 = mg.GraphExtractor(g2, log_callback=lambda msg, **kw: None)
            ex2.extract_from_chapter("第2章正文……", 2)
            self.assertIs(
                g1, g2,
                "连续 2 章须复用同一 MemoryGraph 实例（按 project_dir 缓存）",
            )
            self.assertEqual(
                len(load_calls), 1,
                f"图谱 load 须只发生 1 次，实际 {len(load_calls)} 次",
            )
            g_other = mg.get_cached_memory_graph(str(tmp_b))
            self.assertIsNot(
                g_other, g1,
                "不同 project_dir 不得共享 MemoryGraph 实例（防跨项目图谱串数据）",
            )
        finally:
            mg.MemoryGraph._load = orig_load
            if hasattr(mg, "_MEMORY_GRAPH_CACHE"):
                mg._MEMORY_GRAPH_CACHE.clear()
            restore()
            shutil.rmtree(tmp_a, ignore_errors=True)
            shutil.rmtree(tmp_b, ignore_errors=True)

    def test_context_keys_unique(self):
        """Source: plan/memory_chain_repair step 7

        AC5: context 键双写消除，每键单点写入。
        契约（方案步骤 7 / 测试表）：build_chapter_context 构建的 context 中，
        8 个内容块（semantic_context / _global_anchor / poison_context /
        common_sense_context / kuv_context / learned_knowledge /
        fusion_prompt / platform_strategy）各只写入一个键，
        不再同时 += 到 world_setting 与 previous_context（双写对消除）。
        取舍（backup_files/latest_backup/memory_chain_repair_20261011/_变更说明.md
        步骤 7 取舍表，语义归属判据）：设定事实类 → world_setting；
        写作指令/规则/策略/知识参考 → previous_context。
        """
        tree = _load_module_ast("context_builder.py")
        # AC5 写入唯一性用全分解口径：8 个内容块的写入分散在任意层级拆分 helper，
        # 锚的是"build_chapter_context 分解全集里每个内容块只写一个键"的接线事实。
        method = _call_closure(tree, "build_chapter_context", expand_all=True)

        # 收集对 context['world_setting'] / context['previous_context'] 的写入：
        # 每条写入记录 (目标键, 值表达式中出现的变量名集合)
        writes = []
        for node in ast.walk(method):
            target = None
            value = None
            if isinstance(node, ast.AugAssign):
                target, value = node.target, node.value
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                target, value = node.targets[0], node.value
            if target is None:
                continue
            if not (
                isinstance(target, ast.Subscript)
                and isinstance(target.value, ast.Name)
                and target.value.id == "context"
            ):
                continue
            key_node = target.slice
            if not (
                isinstance(key_node, ast.Constant)
                and key_node.value in ("world_setting", "previous_context")
            ):
                continue
            names = {n.id for n in ast.walk(value) if isinstance(n, ast.Name)}
            writes.append((key_node.value, names))

        expected = {
            "semantic_context": "world_setting",
            "_global_anchor": "previous_context",
            "poison_context": "previous_context",
            "common_sense_context": "previous_context",
            "kuv_context": "previous_context",
            "learned_knowledge": "previous_context",
            "fusion_prompt": "previous_context",
            "platform_strategy": "previous_context",
        }
        for var, want_key in expected.items():
            written_keys = {k for k, names in writes if var in names}
            self.assertEqual(
                written_keys, {want_key},
                f"{var} 须单点写入 {want_key}（AC5 双写消除），"
                f"实际写入键: {sorted(written_keys)}",
            )

    def test_token_estimator_uniform(self):
        """AC6：同一文本经全部 token 估算入口结果一致（统一口径）。

        方案步骤 8-9：safe_utils.estimate_tokens 定全库唯一口径
        （汉字×1.5 + 其他字符×0.3），替换 4 处分歧系数（context_builder
        1.5/1.3/0.5、deep_context_awareness 1.5/0.3、prompt_priority_manager
        1.5/0.3、context_integrity_engine 1.5/0.4）。防遗漏补入写前侦察
        新发现的第 5 处 prompt_builder.estimate_tokens（(汉字+英文词×0.75)
        ×TOKEN_RATIO=1.0）一并统一。RED 前实测 5 入口对同一文本得
        26/26/29/34/14 四组分歧值（实录 test_output/step89_ctor_probe.txt）。
        Source: plan/memory_chain_repair step 8
        """
        t = "沈砚推开书房的门。The old house stood silently in the rain, 123."

        from core.prompt_priority_manager import PromptPriorityManager
        from core.deep_context_awareness import SmartContextCompressor
        from core.context_builder import ContextBuilder
        from core.context_integrity_engine import ContextIntegrityEngine
        from core.prompt_builder import PromptBuilder

        values = {
            "prompt_priority_manager._estimate_tokens":
                PromptPriorityManager()._estimate_tokens(t),
            "deep_context_awareness._estimate_tokens":
                SmartContextCompressor()._estimate_tokens(t),
            "context_builder._estimate_tokens":
                ContextBuilder()._estimate_tokens({"k": t}),
            "context_integrity_engine._estimate_builtin":
                ContextIntegrityEngine._estimate_builtin({"k": t}),
            "prompt_builder.estimate_tokens":
                PromptBuilder().add_text(t).estimate_tokens(),
        }
        self.assertEqual(
            len(set(values.values())), 1,
            f"token 估算口径分歧（AC6 未统一）: {values}",
        )

        # 步骤 8 统一封装落点：estimate_tokens / smart_truncate 须存在且同值
        import core.safe_utils as safe_utils
        self.assertTrue(hasattr(safe_utils, "estimate_tokens"),
                        "safe_utils.estimate_tokens 未新增（步骤 8）")
        self.assertTrue(hasattr(safe_utils, "smart_truncate"),
                        "safe_utils.smart_truncate 未新增（步骤 8）")
        self.assertEqual(
            safe_utils.estimate_tokens(t), next(iter(values.values())),
            "统一封装与各模块入口估算不一致",
        )
        # smart_truncate 基本语义冒烟：超长截断 + 尾标（细行为步骤 11 锁）
        self.assertEqual(safe_utils.smart_truncate("abc", 10), "abc")
        self.assertTrue(safe_utils.smart_truncate("a" * 20, 10).endswith("..."))


def test_lore_retriever_uses_search_content():
    """lore_retriever 向量记忆检索改调真实 API search_content 并按契约键解析（AC2）。

    补断链②读端（memory_chain_repair 步骤 4，P0）：
    旧实现 hasattr 探测 query/search（VectorMemory 均无此方法）→ 恒返 []；
    命中解析读 text/content/score/similarity，与 search_content 契约键
    preview/match_score 不匹配（G1 契约键名陷阱）。断言先以 RED 验证断链存在。
    Source: plan/memory_chain_repair step 4
    """
    # —— 结构断言：断链③现场 ——
    tree = _load_module_ast("lore_retriever.py")
    method = _find_method(tree, "_retrieve_from_vector_memory")
    assert method is not None, "未找到 _retrieve_from_vector_memory 方法"

    calls = [n for n in ast.walk(method) if isinstance(n, ast.Call)]
    assert any(
        isinstance(c.func, ast.Attribute) and c.func.attr == "search_content"
        for c in calls
    ), "未直调 vector_memory.search_content 真实 API（断链③未修复）"

    for c in calls:
        if isinstance(c.func, ast.Name) and c.func.id == "hasattr":
            for arg in c.args[1:]:
                if isinstance(arg, ast.Constant) and arg.value in ("query", "search"):
                    raise AssertionError(
                        f"残留假 API hasattr 探测（{arg.value}），须删除并改调 search_content（断链③未修复）"
                    )

    const_vals = {
        n.value for n in ast.walk(method)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }
    assert "preview" in const_vals and "match_score" in const_vals, \
        "命中解析未按 search_content 契约键 preview/match_score 取值（G1 契约键名不符）"

    # —— 行为断言（AC2）：有内容时返回条数 > 0 ——
    LoreRetriever, restore = _import_lore_retriever()
    try:
        stub = _StubVectorMemory(hits=[
            {"content_id": "c1", "preview": "设定文本A", "match_score": 0.9,
             "keyword_matches": {}, "character_matches": {}, "metadata": {}, "chapter": 3},
            {"content_id": "c2", "preview": "设定文本B", "match_score": 0.7,
             "keyword_matches": {}, "character_matches": {}, "metadata": {}, "chapter": 1},
        ])
        lr = LoreRetriever("fake_project", vector_memory=stub)
        raw = lr._retrieve_from_vector_memory("第3章大纲", top_n=5)
        assert isinstance(raw, tuple) and len(raw) == 2, "返回契约须为 (hits, reason) 二元组"
        hits, reason = raw
        assert len(hits) > 0, "AC2: 有内容时返回条数 > 0（断链③未修复则恒为 0）"
        assert hits[0][0] == "设定文本A", "须按 preview 键取文本（G1 契约键）"
        assert stub.calls[0]["query"] == "第3章大纲"
        assert stub.calls[0]["limit"] == 5
    finally:
        restore()


def test_lore_retriever_reason_on_empty_or_error():
    """空结果/异常路径必须返回带 reason 的空结果而非裸 []（AC2 可观测性）。

    三条路径均须可观测：①search_content 返回 0 条；②检索抛异常；
    ③vector_memory 未配置（由 AST 裸返回检查覆盖）。reason 为非空字符串
    说明原因（消裸吞 Exception）。AST 限定 _retrieve_from_vector_memory
    方法体内无裸 return []（其他方法如 _retrieve_by_keywords 的裸 return []
    合法，不得误伤）。
    Source: plan/memory_chain_repair step 4
    """
    # —— AST：方法体内无裸 return [] ——
    tree = _load_module_ast("lore_retriever.py")
    method = _find_method(tree, "_retrieve_from_vector_memory")
    bare = [
        n for n in ast.walk(method)
        if isinstance(n, ast.Return)
        and isinstance(n.value, ast.List) and not n.value.elts
    ]
    assert not bare, (
        "_retrieve_from_vector_memory 内存在裸 return []"
        "（空/异常原因不可观测，须改为 ([], reason) 二元组）"
    )

    # —— 行为：空命中 / 异常 均返回 ([], reason非空) ——
    LoreRetriever, restore = _import_lore_retriever()
    try:
        empty_stub = _StubVectorMemory(hits=[])
        lr1 = LoreRetriever("fake_project", vector_memory=empty_stub)
        hits1, reason1 = lr1._retrieve_from_vector_memory("第3章大纲", top_n=5)
        assert hits1 == [] and isinstance(reason1, str) and reason1, \
            f"空命中须返回 ([], 非空reason)，实际 hits={hits1!r} reason={reason1!r}"

        err_stub = _StubVectorMemory(raise_error=True)
        lr2 = LoreRetriever("fake_project", vector_memory=err_stub)
        hits2, reason2 = lr2._retrieve_from_vector_memory("第3章大纲", top_n=5)
        assert hits2 == [] and isinstance(reason2, str) and reason2, \
            f"异常须返回 ([], 非空reason) 且不裸吞，实际 hits={hits2!r} reason={reason2!r}"
    finally:
        restore()


def _import_state_io_modules(knowledge_base_dir):
    """步骤 10 行为测试专用：绕过 core/__init__.py 重量级导入加载记忆链路 IO 三模块。

    需求面（现场核实）：
    - deep_context_awareness 模块级依赖 core.log_compat；
    - memory_graph 模块级依赖 core.log_compat / core.safe_exceptions，
      extract_from_chapter 方法内 `from .config import call_ollama_safe`（本测试不触发）；
    - vector_memory 模块级依赖 `from . import config`、`from .config import KNOWLEDGE_BASE_DIR`、
      `from .llm_utils import extract_json_from_text`——stub core.config 的
      KNOWLEDGE_BASE_DIR 必须指向临时目录，防止测试写穿真实 knowledge_base。
    三目标模块一律强制重新 exec（不复用缓存），确保模块级绑定指向 stub；
    拿到模块对象后立即 restore()（模块命名空间内已绑定的 stub 引用不受影响），
    防止 stub core.config 污染同进程其他测试。
    返回 (deep_context_awareness, memory_graph, vector_memory, restore)。
    """
    import importlib.util
    import sys
    import types

    core_dir = pathlib.Path(__file__).resolve().parent.parent / "core"
    names = (
        "core", "core.safe_utils", "core.log_compat", "core.safe_exceptions",
        "core.memory_graph", "core.deep_context_awareness", "core.vector_memory",
        "core.config", "core.llm_utils",
    )
    saved = {n: sys.modules.get(n) for n in names}

    def restore():
        for n, mod in saved.items():
            if mod is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = mod

    try:
        core_mod = sys.modules.get("core")
        if core_mod is None or getattr(core_mod, "__path__", None) is None:
            pkg = types.ModuleType("core")
            pkg.__path__ = [str(core_dir)]
            sys.modules["core"] = pkg
        for n in ("core.safe_utils", "core.log_compat", "core.safe_exceptions"):
            if sys.modules.get(n) is None:
                spec = importlib.util.spec_from_file_location(
                    n, core_dir / (n.split(".")[1] + ".py")
                )
                mod = importlib.util.module_from_spec(spec)
                sys.modules[n] = mod
                spec.loader.exec_module(mod)
        # stub core.config：KNOWLEDGE_BASE_DIR 指向临时目录（防写穿真实目录）
        cfg = types.ModuleType("core.config")
        cfg.KNOWLEDGE_BASE_DIR = str(knowledge_base_dir)
        cfg.VECTOR_DB_ENABLED = True
        cfg.is_artifact_enabled = lambda name, default=True: default
        cfg.call_ollama_safe = lambda messages, **kwargs: (_ for _ in ()).throw(
            RuntimeError("stub LLM（步骤10不触发LLM路径）")
        )
        sys.modules["core.config"] = cfg
        llm = types.ModuleType("core.llm_utils")
        llm.extract_json_from_text = lambda text: text
        sys.modules["core.llm_utils"] = llm
        loaded = {}
        for n in ("core.memory_graph", "core.deep_context_awareness", "core.vector_memory"):
            spec = importlib.util.spec_from_file_location(n, core_dir / (n.split(".")[1] + ".py"))
            mod = importlib.util.module_from_spec(spec)
            sys.modules[n] = mod
            spec.loader.exec_module(mod)
            loaded[n] = mod
        mods = (
            loaded["core.deep_context_awareness"],
            loaded["core.memory_graph"],
            loaded["core.vector_memory"],
        )
        restore()
        return mods[0], mods[1], mods[2], restore
    except Exception:
        restore()
        raise


def test_state_io_atomic():
    """Source: plan/memory_chain_repair step 10（AC7 + G4 原子 IO/坏文件隔离）

    契约（plan :195）：写记忆状态后无 `.tmp` 残留；注入坏 JSON → quarantine 文件
    生成且原数据不丢。G4：含索引读取坏文件须 quarantine + WARN，不静默重建空索引。
    """
    import json
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        dca, mg, vm, restore = _import_state_io_modules(td)
        try:
            logs = []

            def _cb(*args, **kwargs):
                logs.append(" ".join(str(a) for a in args))

            bad = '{"fragments": [ {"content": '  # 截断坏 JSON（注入损坏文件）

            # ① 写侧：save 后合法 JSON 且无 .tmp 残留
            cm = dca.CrossChapterMemory(project_dir=td, log_callback=_cb)
            cm.save()
            fpath = os.path.join(td, "system", "cross_chapter_memory.json")
            assert os.path.exists(fpath), f"save 须生成状态文件: {fpath}"
            with open(fpath, encoding="utf-8") as f:
                json.load(f)  # 须是合法 JSON
            tmps = [str(p) for p in pathlib.Path(td).rglob("*.tmp")]
            assert tmps == [], f"写记忆状态后不得残留 .tmp: {tmps}"

            # ② load 侧坏 JSON → quarantine 生成且原数据（坏内容）不丢
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(bad)
            cm2 = dca.CrossChapterMemory(project_dir=td, log_callback=_cb)
            cm2.load()  # 不得抛异常
            quar = [p for p in pathlib.Path(td).rglob("*quarantine*")]
            assert quar, "坏 JSON 须隔离为 quarantine 文件（而非静默丢弃）"
            assert quar[0].read_text(encoding="utf-8") == bad, \
                f"原数据（坏内容）须完整保留在 quarantine: {quar[0]}"

            # ③ MemoryGraph 同规则（plan :29-37）：坏图谱文件 → quarantine
            proj2 = os.path.join(td, "proj_graph")
            gdir = os.path.join(proj2, "03_设定", "记忆图谱")
            os.makedirs(gdir, exist_ok=True)
            with open(os.path.join(gdir, "knowledge_graph.json"), "w", encoding="utf-8") as f:
                f.write(bad)
            mg.MemoryGraph(proj2)  # 不得抛异常
            quar_g = [p for p in pathlib.Path(proj2).rglob("*quarantine*")]
            assert quar_g, "MemoryGraph 坏图谱须隔离为 quarantine 文件"

            # ④ 索引读侧（G4）：坏索引 → quarantine + 可观测警示，不静默重建空索引
            logs.clear()
            vmem = vm.VectorMemory(log_callback=_cb)
            idx = pathlib.Path(vmem.vector_dir) / "indexes" / "characters" / "林黛玉.json"
            idx.parent.mkdir(parents=True, exist_ok=True)
            idx.write_text(bad, encoding="utf-8")
            vmem._index_character_mentions("c1", ["林黛玉"], 1)
            quar_i = [p for p in pathlib.Path(vmem.vector_dir).rglob("*quarantine*")]
            assert quar_i, "坏索引须隔离为 quarantine 文件（G4：禁止静默重建空索引）"
            assert quar_i[0].read_text(encoding="utf-8") == bad, "坏索引原内容须保留在 quarantine"
            assert any(
                any(k in str(l).lower() for k in ("warn", "警告", "隔离", "quarantine", "损坏"))
                for l in logs
            ), f"索引坏文件处置须可观测（WARN/隔离提示），实际日志: {logs}"

            # ⑤ 全链路写后收尾：无 .tmp 残留（契约护栏）
            tmps_end = [str(p) for p in pathlib.Path(td).rglob("*.tmp")]
            assert tmps_end == [], f"全链路 IO 后不得残留 .tmp: {tmps_end}"
        finally:
            restore()


def test_no_bare_slice_residue() -> None:
    """记忆上下文构造函数内禁止整数字面量裸切片，阈值须走具名常量或统一封装（step 11）。

    量化标准（plan step 11）：5 个靶点函数体内整数字面量切片（[:数字]/[数字:]，含负数界）
    出现次数 = 0。表达式切片（如 [:head_len]、[:max_chars]）为合法形态不计违规，
    故仅捕获 Slice 界为 ast.Constant(int) 的情形。
    Source: plan/memory_chain_repair step 11
    """
    targets = {
        "context_builder.py": ("build_summary_for_chapter", "_smart_truncate_previous_context"),
        "memory_graph.py": ("extract_from_chapter",),
        "chapter_generator.py": ("generate_chapter",),
        "prompt_builder.py": ("_smart_truncate",),
    }
    def _int_literal(bound) -> int | None:
        """提取切片界的整数字面量（含 -N 的 UnaryOp 形态）；非字面量返回 None。"""
        if bound is None:
            return None
        if isinstance(bound, ast.Constant) and isinstance(bound.value, int):
            return bound.value
        if (
            isinstance(bound, ast.UnaryOp)
            and isinstance(bound.op, (ast.USub, ast.UAdd))
            and isinstance(bound.operand, ast.Constant)
            and isinstance(bound.operand.value, int)
        ):
            val = bound.operand.value
            return -val if isinstance(bound.op, ast.USub) else val
        return None

    violations: list[str] = []
    for filename, method_names in targets.items():
        tree = _load_module_ast(filename)
        for method_name in method_names:
            func = _find_method(tree, method_name)
            for node in ast.walk(func):
                if not isinstance(node, ast.Subscript):
                    continue
                sl = node.slice
                if not isinstance(sl, ast.Slice):
                    continue  # a[i] 形态下标不属切片
                for bound, tag in ((sl.lower, "lower"), (sl.upper, "upper")):
                    val = _int_literal(bound)
                    if val is not None:
                        violations.append(
                            f"{filename}:{node.lineno} {method_name} 内 {tag}={val} 裸数字切片"
                        )
    assert violations == [], "step 11 裸切片残留：\n" + "\n".join(violations)


def test_dead_api_quarantined() -> None:
    """死代码退役区验证：setting_context_injector 整模块 + 6 死 API 必须已退役或显式保留。

    量化标准（plan step 12 / ADR 裁决「移入 backup_files/ 退役区不物理删除」）：
    1) core.setting_context_injector 模块 import 必须失败（已移入 backup_files/ 退役区，
       rg 零引用证据留档 _变更说明.md）；
    2) 6 个死 API 属性访问必须抛 AttributeError（方法已退役），或属性带
       __quarantined__/__keep_reason__ 显式保留标记（plan 测试表断言的二选一契约）。
       用类级 getattr 检查替代实例调用（实例化有构造副作用），语义等价。
    Source: plan/memory_chain_repair step 12
    """
    import importlib

    dead_api_specs = (
        ("core.upgrade_memory", "UpgradeMemory", "export_experience"),
        ("core.upgrade_memory", "UpgradeMemory", "import_experience"),
        ("core.upgrade_memory", "UpgradeMemory", "get_full_analysis"),
        ("core.permanent_memory", "PermanentMemory", "merge_duplicate_rules"),
        ("core.permanent_memory", "PermanentMemory", "restore_rules"),
        ("core.context_builder_ccs", "ContextBuilderCCSMixin", "get_completeness_history"),
    )

    problems: list[str] = []

    # 1) 整模块退役：import 必须失败
    try:
        importlib.import_module("core.setting_context_injector")
    except ImportError:
        pass  # 预期：模块已退役到 backup_files/
    else:
        problems.append(
            "core.setting_context_injector 仍可导入，应已移入 backup_files/ 退役区"
        )

    # 2) 6 死 API 退役：访问抛 AttributeError，或带显式保留标记
    for mod_name, cls_name, api_name in dead_api_specs:
        mod = importlib.import_module(mod_name)
        cls = getattr(mod, cls_name)
        try:
            attr = getattr(cls, api_name)
        except AttributeError:
            continue  # 预期：访问抛 AttributeError（已退役）
        if getattr(attr, "__quarantined__", False) or getattr(attr, "__keep_reason__", False):
            continue  # 合法二选一：显式保留标记
        problems.append(
            f"{cls_name}.{api_name} 既未退役（访问不抛 AttributeError）"
            "也无 __quarantined__/__keep_reason__ 保留标记"
        )

    assert problems == [], "step 12 死代码退役缺口：\n" + "\n".join(problems)


def test_memory_health_signals() -> None:
    """Source: plan/memory_chain_repair step 13（AC4 扩展 + G6 并入 + 步骤 18 N=3）

    记忆健康信号汇总契约（plan step 13：汇总各记忆环最近一次写入时间/失败计数）：
    1) MEMORY_FAILURE_WARN_THRESHOLD == 3 定值常量（步骤 18 禁魔法数散落）；
    2) MemoryHealth 记录 record_write/record_failure → get_status 可查
       last_write_time / failure_count / consecutive_failures / last_error；
    3) 连续失败达 N=3 → escalated=True（升级 WARN，ADR-3 可观测不阻断）；
       后续 record_write 成功清零 consecutive_failures 与 escalated，
       但累计 failure_count 不清零；
    4) G6：record_policy_skip(ring) → policy_disabled=True，
       使「记忆恒空」可诊断而非静默（G6 共缺陷）。
    """
    from core.memory_health import (
        KNOWN_RINGS,
        MEMORY_FAILURE_WARN_THRESHOLD,
        MemoryHealth,
    )

    assert MEMORY_FAILURE_WARN_THRESHOLD == 3, "N=3 定值（步骤 18），禁魔法数散落"

    health = MemoryHealth()
    # 各记忆环登记面：四环齐全（向量/图谱/永久/进度）
    for ring in ("vector_memory", "memory_graph", "permanent_memory", "progress_tracker"):
        assert ring in KNOWN_RINGS, f"记忆环 {ring} 应在 KNOWN_RINGS 汇总面内"

    # 最近写入时间可观测
    health.record_write("vector_memory")
    st = health.get_status()["vector_memory"]
    assert st["last_write_time"] is not None

    # 失败计数可观测
    health.record_failure("memory_graph", "boom")
    st = health.get_status()["memory_graph"]
    assert st["failure_count"] == 1
    assert st["consecutive_failures"] == 1
    assert st["last_error"] == "boom"

    # 连续失败 N=3 升级 WARN
    health.record_failure("memory_graph", "boom")
    health.record_failure("memory_graph", "boom")
    st = health.get_status()["memory_graph"]
    assert st["consecutive_failures"] == 3
    assert st["escalated"] is True, "连续失败 3 次须升级 WARN 信号（N=3）"

    # 成功写入清零连续失败，累计失败计数保留
    health.record_write("memory_graph")
    st = health.get_status()["memory_graph"]
    assert st["consecutive_failures"] == 0
    assert st["escalated"] is False
    assert st["failure_count"] == 3, "累计失败计数不因成功清零"

    # G6：策略禁用状态位可见（记忆恒空可诊断）
    health.record_policy_skip("vector_memory")
    st = health.get_status()["vector_memory"]
    assert st["policy_disabled"] is True


def test_read_empty_but_expected_detect() -> None:
    """Source: plan/memory_chain_repair step 13

    「读空但应有数据」检测（plan step 13：build_chapter_context 起始处 WARN，
    不做兜底伪造数据）：
    - 第 1 章读空属合法空（新任务无前文）→ 不告警；
    - 第 2 章起读空 → 返回 WARN 文案（含「读空但应有数据」与数据项标签）；
    - 有数据 → 不告警。
    函数只出信号不改数据（不伪造数据原则）。
    """
    from core.memory_health import warn_if_empty_but_expected

    assert warn_if_empty_but_expected(1, 0) is None, "第 1 章读空属合法空"
    msg = warn_if_empty_but_expected(2, 0, item_label="前文摘要")
    assert msg is not None
    assert "读空但应有数据" in msg
    assert "前文摘要" in msg
    assert warn_if_empty_but_expected(2, 3) is None, "有数据不告警"
    assert warn_if_empty_but_expected(50, 0, item_label="设定卡") is not None


def test_memory_health_wired() -> None:
    """Source: plan/memory_chain_repair step 13（AST 接线断言）

    健康信号全链路接线（AC4 扩展 + G6 并入）：
    1) context_builder.build_chapter_context 内调用 warn_if_empty_but_expected
       （「读空但应有数据」WARN 接入点，plan step 13）；
    2) vector_memory.store_content 内调用 record_policy_skip（G6 静默跳过可诊断）
       与 record_write（最近写入时间信号源）；
    3) chapter_generator._append_graph_extract_failure 内调用 record_failure
       （步骤 5 失败计数并入统一汇总面）。
    """

    def _calls_of(filename: str, method_name: str) -> set[str]:
        tree = _load_module_ast(filename)
        method = _call_closure(tree, method_name)
        names: set[str] = set()
        for n in ast.walk(method):
            if isinstance(n, ast.Call):
                if isinstance(n.func, ast.Name):
                    names.add(n.func.id)
                elif isinstance(n.func, ast.Attribute):
                    names.add(n.func.attr)
        return names

    called = _calls_of("context_builder.py", "build_chapter_context")
    assert "warn_if_empty_but_expected" in called, (
        "build_chapter_context 须调用 warn_if_empty_but_expected（读空但应有数据 WARN）"
    )

    called = _calls_of("vector_memory.py", "store_content")
    # step 19 重构：策略跳过通知收口到 _notify_policy_skip（每会话一次 WARN），
    # store_content 经该方法间接持有 record_policy_skip 接线（契约不变）
    assert "_notify_policy_skip" in called, (
        "G6/AC14: store_content 策略跳过须走 _notify_policy_skip"
    )
    notify_called = _calls_of("vector_memory.py", "_notify_policy_skip")
    assert "record_policy_skip" in notify_called, (
        "G6: _notify_policy_skip 须调用 record_policy_skip（静默跳过可诊断）"
    )
    assert "record_write" in called, (
        "store_content 成功写入须调用 record_write（最近写入时间信号源）"
    )

    called = _calls_of("chapter_generator.py", "_append_graph_extract_failure")
    assert "record_failure" in called, (
        "_append_graph_extract_failure 须调用 record_failure（失败计数入汇总面）"
    )


# ---------------------------------------------------------------------------
# 步骤 16：store_content 写入幂等（AC11）+ 索引 upsert + 并发不翻倍（风险表 AC11 扩展）
# ---------------------------------------------------------------------------

def _vm_count_record_files(vmem) -> int:
    """统计章节记录文件数（排除 indexes 目录）。"""
    import os

    total = 0
    for root, _dirs, files in os.walk(vmem.vector_dir):
        if "indexes" in root:
            continue
        total += sum(1 for f in files if f.endswith(".json"))
    return total


def _vm_event_index(vmem) -> dict:
    import os

    p = os.path.join(vmem.vector_dir, "indexes", "events", "event_index.json")
    return vmem._safe_read_json(p) or {"events": []}


def _vm_character_index(vmem, char_name: str) -> dict:
    import os
    import re

    char_safe = re.sub(r'[^a-zA-Z0-9一-龥]', '_', char_name)
    p = os.path.join(vmem.vector_dir, "indexes", "characters", f"{char_safe}.json")
    return vmem._safe_read_json(p) or {"mentions": []}


def test_store_content_idempotent_same_hash():
    """Source: plan/memory_chain_repair step 16（AC11 写入幂等）

    同一 content_id + 同一 content_hash 连续写入两次：
    第二次返回 {success:True, skipped:True, reason:"duplicate"}，
    仅 1 条记录文件；角色/事件索引中该 content_id 条目不翻倍。
    """
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        try:
            vmem = vm.VectorMemory(log_callback=lambda *a, **k: None)
            # 提取器按 2-4 字连续中文段切分，人名须以【】包围才能成为独立角色条目
            content = "主角【林黛玉】入府。她决定离开。"
            r1 = vmem.store_content("chapter_0001", content, {"chapter": 1})
            r2 = vmem.store_content("chapter_0001", content, {"chapter": 1})

            assert r1.get("skipped") is not True, "首次写入不应跳过"
            assert r2.get("success") is True, "幂等跳过须保持 success=True（调用方无需重试）"
            assert r2.get("skipped") is True, "同 id 同 hash 第二次须标记 skipped"
            assert r2.get("reason") == "duplicate", f"跳过原因须为 duplicate，实际: {r2}"
            assert _vm_count_record_files(vmem) == 1, "重复写入不得产生第二条记录文件"
            char_entries = [m["content_id"] for m in _vm_character_index(vmem, "林黛玉")["mentions"]]
            assert char_entries.count("chapter_0001") == 1, f"角色索引不得翻倍: {char_entries}"
            evt_entries = [e["content_id"] for e in _vm_event_index(vmem)["events"]]
            assert evt_entries.count("chapter_0001") == 1, f"事件索引不得翻倍: {evt_entries}"
        finally:
            restore()


def test_same_id_changed_content_upserts_index():
    """Source: plan/memory_chain_repair step 16（AC11 索引追加前同判 = upsert 语义）

    同一 content_id 但内容变化（章节重写场景）：不判重跳过（hash 不同），
    记录文件仍仅 1 个（同名覆盖）；索引须先剔除该 content_id 旧条目再追加，
    旧角色条目移除、新角色恰 1 条，事件索引同 id 也仅 1 条。
    """
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        try:
            vmem = vm.VectorMemory(log_callback=lambda *a, **k: None)
            content_v1 = "主角【林黛玉】入府。她决定离开。"
            content_v2 = "主角【薛宝钗】进园。她决定远行。"
            r1 = vmem.store_content("chapter_0001", content_v1, {"chapter": 1})
            r2 = vmem.store_content("chapter_0001", content_v2, {"chapter": 1})

            assert r1.get("skipped") is not True
            assert r2.get("skipped") is not True, "内容变化（hash 不同）不得误判 duplicate"
            assert _vm_count_record_files(vmem) == 1, "同 id 覆盖写仍只能有 1 条记录文件"
            old_chars = [m["content_id"] for m in _vm_character_index(vmem, "林黛玉")["mentions"]]
            assert "chapter_0001" not in old_chars, \
                f"内容重写后旧角色索引条目须被 upsert 剔除: {old_chars}"
            new_chars = [m["content_id"] for m in _vm_character_index(vmem, "薛宝钗")["mentions"]]
            assert new_chars.count("chapter_0001") == 1, f"新角色索引须恰 1 条: {new_chars}"
            evt_entries = [e["content_id"] for e in _vm_event_index(vmem)["events"]]
            assert evt_entries.count("chapter_0001") == 1, \
                f"覆盖写后事件索引同 id 不得翻倍: {evt_entries}"
        finally:
            restore()


def test_concurrent_store_no_duplicate():
    """Source: plan/memory_chain_repair step 16（风险表 AC11 扩展：并发写索引）

    8 线程并发写同一 content_id：原子写保证记录文件仅 1 个，
    _index_lock + upsert 保证索引条目不翻倍且 JSON 不损坏。
    """
    import tempfile
    import threading

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        try:
            vmem = vm.VectorMemory(log_callback=lambda *a, **k: None)
            content = "主角【林黛玉】入府。她决定离开。"
            errors: list[Exception] = []

            def _worker() -> None:
                try:
                    vmem.store_content("chapter_0009", content, {"chapter": 9})
                except Exception as exc:  # noqa: BLE001 - 并发测试需收集工作线程异常
                    errors.append(exc)

            threads = [threading.Thread(target=_worker) for _ in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            assert errors == [], f"并发写入不得抛异常: {errors}"
            assert _vm_count_record_files(vmem) == 1, "并发写同名 id 须仅 1 个记录文件（原子 rename）"
            char_entries = [m["content_id"] for m in _vm_character_index(vmem, "林黛玉")["mentions"]]
            assert char_entries.count("chapter_0009") == 1, f"并发下角色索引不得翻倍/损坏: {char_entries}"
            evt_entries = [e["content_id"] for e in _vm_event_index(vmem)["events"]]
            assert evt_entries.count("chapter_0009") == 1, f"并发下事件索引不得翻倍/损坏: {evt_entries}"
        finally:
            restore()


def test_idempotency_wired():
    """Source: plan/memory_chain_repair step 16（AST 护栏：幂等契约防回退）

    - store_content 须存在 content_hash 比对与 "duplicate" 契约返回；
    - 两个 _index_* 方法追加前须按 content_id 过滤旧条目（不得无条件 append）。
    """
    tree = _load_module_ast("vector_memory.py")
    store_src = ast.unparse(_find_method(tree, "store_content"))
    commit_src = ast.unparse(_find_method(tree, "_build_and_commit"))
    # 幂等判重契约落在提交方法，store_content 须经该方法提交（编排与临界区分离）
    assert "_build_and_commit" in store_src, "store_content 须经 _build_and_commit 临界区提交"
    assert "duplicate" in commit_src, "提交路径须保留 duplicate 幂等契约"
    assert "content_hash" in commit_src, "判重须基于 content_hash（同 id 不同内容不得误跳）"

    for method_name in ("_index_character_mentions", "_index_key_events"):
        src = ast.unparse(_find_method(tree, method_name))
        assert "content_id" in src and ("!= content_id" in src or "== content_id" in src), (
            f"{method_name} 追加前须按 content_id 剔除旧条目（upsert，防覆盖写翻倍）"
        )
    # 角色索引按角色分文件：还须存在旧角色差集清理方法并在提交路径中被调用
    diff_src = ast.unparse(_find_method(tree, "_remove_mention_from_character_index"))
    assert "content_id" in diff_src, "须存在旧角色索引条目差集清理方法"
    assert "_remove_mention_from_character_index" in commit_src, (
        "覆盖写时须调用旧角色差集清理（旧有新无角色的陈旧关联）"
    )


# ---------------------------------------------------------------------------
# 步骤 17：容量自适应收口（AC12）—— mentions 上限 + 容量信号 + 手动清理警示
# ---------------------------------------------------------------------------

def test_character_mentions_cap_keeps_latest():
    """Source: plan/memory_chain_repair step 17（AC12 容量上限）

    角色提及索引超上限后不再无限增长：截断留最新；截断动作 WARN 可观测。
    实例遮蔽 cap 常量为 5 以小容量快速验证（实现须以 self. 常量引用，可被遮蔽）。
    """
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        try:
            logs: list[str] = []
            vmem = vm.VectorMemory(
                log_callback=lambda *a, **k: logs.append(" ".join(str(x) for x in a))
            )
            vmem._CHARACTER_INDEX_MAX_ENTRIES = 5
            for i in range(8):
                vmem._index_character_mentions(f"chapter_{i:04d}", ["林黛玉"], i)

            ids = [m["content_id"] for m in _vm_character_index(vmem, "林黛玉")["mentions"]]
            assert len(ids) == 5, f"超上限后须恰留上限条（5），实际 {len(ids)}: {ids}"
            assert ids == [f"chapter_{i:04d}" for i in range(3, 8)], \
                f"截断须保留最新 5 条，实际: {ids}"
            assert any(("上限" in line or "截断" in line) for line in logs), \
                f"mentions 截断须 WARN 可观测，实际日志: {logs}"
        finally:
            restore()


def test_get_storage_stats_reports_capacity():
    """Source: plan/memory_chain_repair step 17（AC12 get_storage_stats 容量信号）

    旧键（total_records/total_size_mb/by_chapter）保持兼容；
    新增角色索引文件数/mentions 总条数/达上限角色数/事件条数/归档条数/记录文件数。
    """
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        try:
            vmem = vm.VectorMemory(log_callback=lambda *a, **k: None)
            vmem.store_content("chapter_0001", "主角【林黛玉】入府。她决定离开。", {"chapter": 1})
            vmem.store_content("chapter_0002", "主角【薛宝钗】进园。她决定远行。", {"chapter": 2})

            stats = vmem.get_storage_stats()
            assert stats["total_records"] == 2, "正文记录文件数须为 2"
            assert "total_size_mb" in stats and "by_chapter" in stats, "旧容量键须保持兼容"
            assert stats["character_index_files"] >= 2, "须统计角色索引文件数"
            assert stats["character_mentions_total"] >= 2, "须统计 mentions 总条数"
            assert isinstance(stats["character_mentions_capped"], int), \
                "须报达上限角色文件数（容量预警）"
            assert stats["events_count"] >= 2, "须统计事件索引条数（每章至少 1 事件）"
            assert stats["events_archived_count"] == 0, "无溢出时归档条数为 0"
        finally:
            restore()


def test_capacity_guardrails_wired():
    """Source: plan/memory_chain_repair step 17（AST 护栏 + ADR-6 手动清理）

    - 类常量 _CHARACTER_INDEX_MAX_ENTRIES 存在且被索引方法以 self. 引用；
    - cleanup_old_records docstring 须含「自动流程禁用/失忆风险」警示；
    - 全项目（core/ + main.py）无任何自动调用方（定义处除外）。
    """
    tree = _load_module_ast("vector_memory.py")

    cap_found = False
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "VectorMemory":
            for stmt in node.body:
                if isinstance(stmt, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "_CHARACTER_INDEX_MAX_ENTRIES"
                    for t in stmt.targets
                ):
                    cap_found = True
    assert cap_found, "须定义 _CHARACTER_INDEX_MAX_ENTRIES 类常量（禁魔法数）"

    index_src = ast.unparse(_find_method(tree, "_index_character_mentions"))
    assert "_CHARACTER_INDEX_MAX_ENTRIES" in index_src, "索引截断须引用上限常量"

    cleanup = _find_method(tree, "cleanup_old_records")
    doc = ast.get_docstring(cleanup) or ""
    assert ("自动" in doc and ("手动" in doc or "禁" in doc or "勿" in doc)) and "失忆" in doc, (
        f"cleanup_old_records docstring 须警示「禁止自动流程/手动调用/失忆风险」，实际: {doc!r}"
    )

    # 全项目零自动调用（定义处文本为 "def cleanup_old_records"，不含 ".cleanup_old_records("）
    root = CORE_DIR.parent
    callers = []
    for py in list((root / "core").rglob("*.py")) + [root / "main.py"]:
        if not py.exists() or py.name == "vector_memory.py":
            continue
        if ".cleanup_old_records(" in py.read_text(encoding="utf-8"):
            callers.append(str(py.relative_to(root)))
    assert callers == [], f"cleanup_old_records 不得接入任何自动/生产流程（ADR-6），发现调用方: {callers}"


# ---------------------------------------------------------------------------
# 步骤 18：章节记忆覆盖率自检 + 幂等补写 + N=3 升级信号（AC13）
# ---------------------------------------------------------------------------

def test_coverage_self_check_detects_missing():
    """Source: plan/memory_chain_repair step 18（AC13 覆盖率自检）

    有 chapter_NNNN 记忆记录的章节 / 已生成章节：人为缺失第 2 章须被检出；
    expected_chapters=None 时以最大已记忆章号为期望上界（检中间缺章）；补全后缺口清空。
    """
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        try:
            vmem = vm.VectorMemory(log_callback=lambda *a, **k: None)
            vmem.store_content("chapter_0001", "主角【林黛玉】入府。她决定离开。", {"chapter": 1})
            vmem.store_content("chapter_0003", "主角【薛宝钗】进园。她决定远行。", {"chapter": 3})

            report = vmem.coverage_self_check(expected_chapters=3)
            assert report["missing"] == [2], f"须检出缺记忆的第 2 章: {report}"
            assert report["remembered"] == [1, 3]
            assert report["total_expected"] == 3
            assert abs(report["coverage_rate"] - 2 / 3) < 1e-9, report

            auto = vmem.coverage_self_check()
            assert auto["missing"] == [2], f"无参自检以最大章号为上界，仍须检出缺章: {auto}"

            vmem.store_content("chapter_0002", "主角【史湘云】到访。她决定留下。", {"chapter": 2})
            assert vmem.coverage_self_check(expected_chapters=3)["missing"] == []
        finally:
            restore()


def test_backfill_idempotent_with_main_flow():
    """Source: plan/memory_chain_repair step 18（AC13 幂等补写 × 步骤 16 判重联动）

    backfill 的 content_id 与主链路同源（chapter_NNNN）：补写缺章成功；
    再次补写同内容走 duplicate 跳过；记录文件与索引均不翻倍。
    """
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        try:
            vmem = vm.VectorMemory(log_callback=lambda *a, **k: None)
            vmem.store_content("chapter_0001", "主角【林黛玉】入府。她决定离开。", {"chapter": 1})
            vmem.store_content("chapter_0003", "主角【薛宝钗】进园。她决定远行。", {"chapter": 3})
            items = [{"chapter": 2, "content": "主角【史湘云】到访。她决定留下。"}]

            r1 = vmem.backfill_chapters(items)
            assert r1["backfilled"] == 1 and r1["skipped"] == 0 and r1["failed"] == 0, r1
            assert _vm_count_record_files(vmem) == 3
            backfilled = os.path.join(
                vmem.vector_dir, "chapter_00", "chapter_0002.json"
            )
            assert os.path.exists(backfilled), "补写须与主链路同名 chapter_0002.json"

            r2 = vmem.backfill_chapters(items)
            assert r2["backfilled"] == 0 and r2["skipped"] == 1 and r2["failed"] == 0, r2
            assert _vm_count_record_files(vmem) == 3, "重复补写不得新增记录文件"
            entries = [m["content_id"] for m in _vm_character_index(vmem, "史湘云")["mentions"]]
            assert entries.count("chapter_0002") == 1, f"补写重试索引不得翻倍: {entries}"
            assert vmem.coverage_self_check(expected_chapters=3)["missing"] == []
        finally:
            restore()


def test_record_failure_escalation_returns_newly() -> None:
    """Source: plan/memory_chain_repair step 18（N=3 升级 WARN 一次性触发语义）

    record_failure 返回「本次是否新升级」：第 3 次连续失败 True（供调用方打一次 WARN），
    其余 False（不重复告警）；record_write 后重新计数；累计 failure_count 不清零。
    """
    from core.memory_health import MemoryHealth

    health = MemoryHealth()
    flags = [health.record_failure("vector_memory", "boom") for _ in range(4)]
    assert flags == [False, False, True, False], f"仅新升级当次返回 True: {flags}"

    health.record_write("vector_memory")
    assert health.record_failure("vector_memory", "again") is False
    st = health.get_status()["vector_memory"]
    assert st["failure_count"] == 5, "累计失败数不清零"
    assert st["consecutive_failures"] == 1
    assert st["escalated"] is False


def test_coverage_recorded_in_health() -> None:
    """Source: plan/memory_chain_repair step 18（覆盖率纳入步骤 13 健康汇总面）"""
    from core.memory_health import MemoryHealth

    health = MemoryHealth()
    health.record_coverage_check(
        "vector_memory", missing_count=2, total_expected=5, missing_chapters=[3, 4]
    )
    cov = health.get_status()["vector_memory"]["coverage"]
    assert cov is not None
    assert cov["missing_count"] == 2 and cov["total_expected"] == 5
    assert cov["missing_chapters"] == [3, 4]
    assert abs(cov["coverage_rate"] - 0.6) < 1e-9
    assert health.get_status()["lore"]["coverage"] is None, "未自检的环 coverage 默认 None"


def test_step18_wiring_ast():
    """Source: plan/memory_chain_repair step 18（AST 接线护栏）"""
    tree = _load_module_ast("vector_memory.py")
    commit_src = ast.unparse(_find_method(tree, "_build_and_commit"))
    signal_src = ast.unparse(_find_method(tree, "_signal_write_failure"))
    assert "_signal_write_failure" in commit_src, "落盘失败分支须调失败信号上报"
    assert "record_failure" in signal_src, "失败信号须上报健康面（连续失败 N=3 可升级）"
    for name in ("coverage_self_check", "backfill_chapters", "_scan_remembered_chapters"):
        assert _find_method(tree, name) is not None, f"须存在 {name}"
    # 覆盖率自检须接入健康汇总面
    coverage_src = ast.unparse(_find_method(tree, "coverage_self_check"))
    assert "record_coverage_check" in coverage_src, "覆盖率自检结果须纳入健康汇总面"
    # 补写 content_id 必须与主链路同源（chapter_NNNN），判重才能联动
    backfill_src = ast.unparse(_find_method(tree, "backfill_chapters"))
    assert "chapter_" in backfill_src and "store_content" in backfill_src, (
        "backfill 须以 chapter_NNNN 同源 content_id 走 store_content（幂等联动）"
    )


# ---------------------------------------------------------------------------
# 步骤 19：策略门可观测——skipped 每会话一次 WARN 归因（AC14）
# ---------------------------------------------------------------------------

def test_policy_skip_warns_once_per_session():
    """Source: plan/memory_chain_repair step 19（AC14 策略门 WARN）

    is_artifact_enabled=False 时连续写入：全部 skipped（success=False + reason 含 policy）；
    WARN 每实例（会话）仅一次且含「策略/恒空」归因文案；其后跳过不重复 WARN。
    状态位 record_policy_skip 每次落（步骤 13 健康面可一键归因）。
    """
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        _dca, _mg, vm, restore = _import_state_io_modules(td)
        # 🌟 卫生修复（接线缺口补修批发现）：此补丁挂在 vm.config 模块对象上，
        # _import_state_io_modules 的 restore() 只还原 sys.modules、不还原模块属性，
        # 不手动还原会泄漏给后续测试（is_artifact_enabled 恒 False → 误判 policy_disabled）。
        _orig_is_artifact = getattr(vm.config, "is_artifact_enabled", None)
        try:
            vm.config.is_artifact_enabled = lambda *a, **k: False
            logs: list[tuple[str, str]] = []
            vmem = vm.VectorMemory(
                log_callback=lambda msg, level="INFO": logs.append((level, msg))
            )

            for _ in range(3):
                result = vmem.store_content("chapter_0001", "主角【林黛玉】入府。她决定离开。")
                assert result["success"] is False
                assert result["skipped"] is True
                assert "policy" in result["reason"]

            warn_msgs = [msg for level, msg in logs if level == "WARN"]
            assert len(warn_msgs) == 1, (
                f"策略禁用 WARN 每实例/会话须仅一次，实际 {len(warn_msgs)}: {warn_msgs}"
            )
            assert "恒空" in warn_msgs[0] and "策略" in warn_msgs[0], (
                f"WARN 须含「策略禁用→记忆恒空」归因文案，实际: {warn_msgs[0]}"
            )
            assert vmem._policy_skip_warned is True
        finally:
            if _orig_is_artifact is not None:
                vm.config.is_artifact_enabled = _orig_is_artifact
            restore()


def test_policy_skip_wiring_ast():
    """Source: plan/memory_chain_repair step 19（AST 护栏）"""
    tree = _load_module_ast("vector_memory.py")
    store_src = ast.unparse(_find_method(tree, "store_content"))
    notify_src = ast.unparse(_find_method(tree, "_notify_policy_skip"))
    assert "_notify_policy_skip" in store_src, "策略门分支须走统一通知方法"
    assert "_policy_skip_warned" in notify_src, "须有每会话一次标志位"
    assert "record_policy_skip" in notify_src, "每次跳过仍须落健康状态位"
    assert '"WARN"' in notify_src or "'WARN'" in notify_src, "首次跳过须为 WARN 级别"


# ---------------------------------------------------------------------------
# 接线缺口补修：coverage 自检 + 缺章补写接入生成主链路（AC13 生产收口）
# ---------------------------------------------------------------------------

def test_memory_coverage_repair_wired_in_generate_chapter():
    """Source: memory_chain_repair step 18 收口（AC13 生产接线缺口补修）

    背景：coverage_self_check / backfill_chapters 此前仅单测调用、零生产调用点，
    真实长跑时缺章记忆永远不会被检测/补写。generate_chapter 生成第 N 章前必须
    调 _memory_coverage_repair（自检前 N-1 章 + 缺章幂等补写），受
    (not is_freeform) 保护，异常自吞不阻断生成（ADR-3）。
    """
    tree = _load_module_ast("chapter_generator.py")
    method = _find_method(tree, "generate_chapter")
    calls = [
        n for n in ast.walk(method)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "_memory_coverage_repair"
    ]
    assert calls, "generate_chapter 未接入 _memory_coverage_repair（步骤18 自愈能力未进生产链路）"

    # ① 调用点须在 (not is_freeform) 保护块内（自由写作不参与章节记忆覆盖自检）
    parent_tests = [
        ast.unparse(n.test)
        for n in ast.walk(method)
        if isinstance(n, ast.If) and any(
            isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
            and x.func.attr == "_memory_coverage_repair"
            for x in ast.walk(n)
        )
    ]
    assert any("is_freeform" in t for t in parent_tests), (
        f"覆盖率补写调用须受 not is_freeform 保护，实际条件：{parent_tests}"
    )

    # ② helper 必须真调两个能力，异常自吞，自检范围为前 N-1 章
    helper = _find_method(tree, "_memory_coverage_repair")
    helper_src = ast.unparse(helper)
    assert "coverage_self_check" in helper_src, "helper 须调 coverage_self_check（缺章检测）"
    assert "backfill_chapters" in helper_src, "helper 须调 backfill_chapters（缺章幂等补写）"
    assert "except" in helper_src, "helper 须异常自吞（可观测不阻断，ADR-3）"
    assert "chapter_num - 1" in helper_src, "自检范围须为前 N-1 章（生成第 N 章前查 1..N-1）"


def test_memory_coverage_repair_backfills_missing():
    """Source: memory_chain_repair step 18 收口——缺章补写行为。

    自检范围 = 前 N-1 章；缺章中磁盘有正文的按 chapter_NNNN 同源补写
    （metadata 带 chapter 键，读取点契约）；磁盘无正文的跳过不硬造。
    """
    import os
    import tempfile

    from core.chapter_generator import ChapterGenerator

    class _StubVM:
        def __init__(self):
            self.coverage_args = None
            self.backfill_items = None

        def coverage_self_check(self, expected_chapters=None):
            self.coverage_args = expected_chapters
            return {"remembered": [], "missing": [1, 2], "total_expected": 2, "coverage_rate": 0.0}

        def backfill_chapters(self, items):
            self.backfill_items = list(items)
            return {"backfilled": len(items), "skipped": 0, "failed": 0}

    with tempfile.TemporaryDirectory() as td:
        ch1_dir = os.path.join(td, "02_章节", "第001章")
        os.makedirs(ch1_dir)
        with open(os.path.join(ch1_dir, "正文.md"), "w", encoding="utf-8") as f:
            f.write("第001章 测试\n\n主角【林黛玉】进入贾府。")

        gen = ChapterGenerator.__new__(ChapterGenerator)
        stub = _StubVM()
        gen._vector_memory = stub
        logs = []
        gen._log = lambda msg, level="INFO": logs.append((level, msg))

        result = gen._memory_coverage_repair(3, {"project_dir": td})

        assert stub.coverage_args == 2, f"须自检前 N-1=2 章，实际 {stub.coverage_args}"
        assert stub.backfill_items is not None, "有缺章且磁盘有正文时必须触发补写"
        chapters = [it["chapter"] for it in stub.backfill_items]
        assert chapters == [1], f"只补写磁盘有正文的缺章（第2章无正文应跳过），实际 {chapters}"
        item = stub.backfill_items[0]
        assert item["metadata"]["chapter"] == 1, "补写 metadata 须带 chapter 键（读取点契约）"
        assert "林黛玉" in item["content"], "补写内容须来自磁盘正文"
        assert result.get("backfill", {}).get("backfilled") == 1


def test_memory_coverage_repair_noop_and_no_raise():
    """Source: memory_chain_repair step 18 收口——无缺失零补写；异常自吞不抛（ADR-3）。"""
    import os
    import tempfile

    from core.chapter_generator import ChapterGenerator

    class _NoMissingVM:
        def __init__(self):
            self.backfill_called = False

        def coverage_self_check(self, expected_chapters=None):
            return {"remembered": [1], "missing": [], "total_expected": 1, "coverage_rate": 1.0}

        def backfill_chapters(self, items):
            self.backfill_called = True
            return {"backfilled": 0, "skipped": 0, "failed": 0}

    class _BoomVM:
        def coverage_self_check(self, expected_chapters=None):
            raise RuntimeError("boom")

    with tempfile.TemporaryDirectory() as td:
        gen = ChapterGenerator.__new__(ChapterGenerator)
        stub = _NoMissingVM()
        gen._vector_memory = stub
        gen._log = lambda msg, level="INFO": None

        result = gen._memory_coverage_repair(2, {"project_dir": td})
        assert stub.backfill_called is False, "无缺失时不得调用补写"
        assert result.get("missing") == [] and result.get("backfill") is None

        gen2 = ChapterGenerator.__new__(ChapterGenerator)
        gen2._vector_memory = _BoomVM()
        gen2._log = lambda msg, level="INFO": None
        result2 = gen2._memory_coverage_repair(2, {"project_dir": td})
        assert result2.get("skipped") == "error", f"异常须转为可观测结果而非抛出，实际 {result2}"

        # 第 1 章无前章可查：直接跳过，不调 VM
        class _TrapVM:
            def coverage_self_check(self, expected_chapters=None):
                raise AssertionError("第1章不应触发自检")

        gen3 = ChapterGenerator.__new__(ChapterGenerator)
        gen3._vector_memory = _TrapVM()
        gen3._log = lambda msg, level="INFO": None
        assert gen3._memory_coverage_repair(1, {"project_dir": td}).get("skipped") == "no_prior_chapter"


if __name__ == "__main__":
    unittest.main()
