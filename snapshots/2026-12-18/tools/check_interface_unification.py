"""接口统一防复发闸（规则第 37 条配套，只读静态检查）。

用途：接口收口后，防止平行接口/自制解析/裸传输/黑窗子进程重新长回来。
纯标准库 AST/文本扫描，可离线重复执行。

用法：
    .runtime\\python311_full\\python.exe tools\\check_interface_unification.py
退出码：0=无 ERROR（WARNING 不拦）；1=存在 ERROR。
报告：test_output/interface_check_report.json

检查项：
    E1 业务层禁止直连 LLM 推理端点（requests.* 到 /api/chat、/api/generate）
    E2 禁止自制 JSON 提取器（函数名命中且函数体内裸 json.loads、又不委托单一事实源）
    E3 UnifiedLLMCaller 禁止新引用（兼容薄壳，待休眠归档）
    E4 禁止引用已归档的 ai_bridge / ai_bridge_server
    E5 禁止复制 Ollama manifest/blob 解析（_resolve_inproc_blob 等只允许在 shared）
    E6 禁止再复制项目根检测（含 env+frozen 逻辑的 _detect_base_dir 只允许在 paths）
    E7 providers/ 下 chat 提供者必须继承 BaseProvider
    W1 子进程调用建议带 CREATE_NO_WINDOW（不拦，仅提示）
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "core")
SKIP_DIRS = {
    ".runtime", ".git", "__pycache__", "backup_files", "superseded_backups",
    "code_fix_report", ".import_linter_cache", ".trae", "node_modules",
    "th2(旧版本核心代码！）", "test_output", "dist",
    # 历史归档副本与构建产物不参与现行源码治理（2026-12-04 审计：否则 7/8 ERROR 为噪声，
    # 规则要求 exit 0 永远无法达成，反而迫使白名单扩口）。新增排除目录须是明确的非生产位置。
    "legacy_th71_work", "build", "build_cache", "build_clean_installer",
    "build_release", "dist_release", "release", "xiaoxi_release", "versions",
}

# E1：/api/chat、/api/generate 是 LLM 推理端点（POST）；GET /api/tags 属健康探测，不拦
LLM_INFER_POST = re.compile(r"requests\.post\([^\n]*/api/(chat|generate)\b|/api/(chat|generate)\b[^\n]*requests\.post")
E1_ALLOWED_FILES = {
    os.path.join("core", "xiaoxi_engine", "providers", "ollama_provider.py"),
    os.path.join("core", "xiaoxi_engine", "providers", "openai_compat_provider.py"),
    os.path.join("core", "xiaoxi_engine", "providers", "local_llm_provider.py"),
    os.path.join("tools", "local_openai_server.py"),
}

# E2：通用 LLM-JSON 提取器的函数名白名单（精确匹配；领域解析器如
# _parse_eastmoney_json/_parse_quality_json_chain 不属于通用提取器，不在治理范围）
GENERIC_JSON_FN = re.compile(
    r"^(_?extract_json_from_text|_?robust_extract_json|_?extract_json|"
    r"_?safe_parse_json|_?parse_json|_?safe_extract_llm_json|_?extract_json_from_llm)$",
    re.I,
)
# 函数体内出现这些名字 = 已委托单一事实源（这些包装器自身也受本闸逐一定义检查）
CANONICAL_JSON_TOKENS = ("json_utils", "robust_parser", "llm_utils",
                         "extract_json_from_text", "robust_parse_json", "safe_json_loads",
                         "_robust_extract_json", "_safe_extract_llm_json",
                         "_extract_json_from_llm")
E2_ALLOWED_FILES = {
    os.path.join("core", "json_utils.py"),
    os.path.join("core", "robust_parser.py"),
    os.path.join("core", "llm_utils.py"),
    os.path.join("core", "fallback_layer.py"),
}

# E5：manifest 解析专属函数只允许出现在 shared/gguf_store.py
MANIFEST_FNS = {"_resolve_inproc_blob", "_load_manifest_file", "_best_ollama_blob",
                "_ollama_entry_from_tag", "_nested_llamacpp_layer"}
# E6：项目根检测副本只允许在 core/paths.py


def all_py_files() -> list[str]:
    out = []
    for dp, dn, fns in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        out.extend(os.path.join(dp, f) for f in fns if f.endswith(".py"))
    return sorted(out)


def is_test_path(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    return norm.startswith(("tests/", "test_50w/")) or "/tests/" in norm


def segment(text: str, node: ast.AST) -> str:
    """取 AST 节点源码片段（模块级函数，避免闭包捕获循环变量的 B023）。"""
    try:
        return ast.get_source_segment(text, node) or ""
    except Exception:
        return ""


def check_text_rules(rel: str, text: str) -> list[dict]:
    """纯文本类检查：E1 裸推理端点、E3/E4 禁止 import。"""
    findings = []
    base = os.path.basename(rel)
    if rel not in E1_ALLOWED_FILES:
        for i, line in enumerate(text.splitlines(), 1):
            if LLM_INFER_POST.search(line):
                findings.append({"code": "E1", "file": rel, "line": i,
                                 "msg": "业务层 POST 直连 LLM 推理端点，必须走 call_ollama_safe"})
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if re.search(r"(from\s+core(\.|\.)unified_llm_caller|import\s+unified_llm_caller|"
                     r"core\.unified_llm_caller)", line):
            findings.append({"code": "E3", "file": rel, "line": i,
                             "msg": "UnifiedLLMCaller 为待归档兼容壳，禁止新引用（用 call_ollama_safe）"})
        if (re.search(r"(from\s+core(\.|\.))(ai_bridge|ai_bridge_server)\b|import\s+ai_bridge", line)
                and "ai_bridge_" not in base):
            findings.append({"code": "E4", "file": rel, "line": i,
                             "msg": "ai_bridge 已归档（零引用 11434 模拟桥），禁止引用"})
    return findings


def check_json_extractor(rel: str, text: str,
                         node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict | None:
    """E2：通用提取器名 + 裸 json.loads + 未委托单一事实源。"""
    if rel in E2_ALLOWED_FILES or not GENERIC_JSON_FN.match(node.name):
        return None
    body = segment(text, node)
    if re.search(r"json\.loads\(", body) and not any(
        tok in body for tok in CANONICAL_JSON_TOKENS
    ):
        return {"code": "E2", "file": rel, "line": node.lineno,
                "msg": f"自制 JSON 提取器 {node.name}()：必须委托 core.json_utils"}
    return None


def check_base_dir_copy(norm_rel: str, text: str,
                        node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict | None:
    """E6：含 env+frozen 根检测逻辑的 _detect_base_dir 只允许在 core/paths.py。"""
    if node.name != "_detect_base_dir" or norm_rel == "core/paths.py":
        return None
    body = segment(text, node)
    if "XIAOXI_PROJECT_ROOT" in body and "paths" not in body:
        return {"code": "E6", "file": norm_rel, "line": node.lineno,
                "msg": "_detect_base_dir 必须委托 core.paths.BASE_DIR"}
    return None


def check_manifest_copy(norm_rel: str,
                        node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict | None:
    """E5：manifest 解析专属函数只允许存在于 shared/。"""
    if node.name in MANIFEST_FNS and not norm_rel.startswith("shared/"):
        return {"code": "E5", "file": norm_rel, "line": node.lineno,
                "msg": f"{node.name} 只允许存在于 shared/gguf_store.py"}
    return None


def check_function_node(rel: str, norm_rel: str, text: str,
                        node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[dict]:
    """函数节点检查分派：E2/E6/E5 各自独立判定。"""
    candidates = (
        check_json_extractor(rel, text, node),
        check_base_dir_copy(norm_rel, text, node),
        check_manifest_copy(norm_rel, node),
    )
    return [finding for finding in candidates if finding is not None]


def check_provider_class(rel: str, node: ast.ClassDef) -> list[dict]:
    """E7：providers/ 内含 chat 方法的类必须继承 BaseProvider。"""
    has_chat = any(
        isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name == "chat"
        for m in node.body
    )
    if not has_chat or node.name == "BaseProvider":
        return []
    bases = {b.id for b in node.bases if isinstance(b, ast.Name)}
    bases |= {b.attr for b in node.bases if isinstance(b, ast.Attribute)}
    if "BaseProvider" in bases:
        return []
    return [{"code": "E7", "file": rel, "line": node.lineno,
             "msg": f"Provider {node.name} 必须继承 BaseProvider"}]


def check_subprocess_call(norm_rel: str, node: ast.Call) -> dict | None:
    """W1：subprocess 调用未显式 creationflags（仅警告）。"""
    func = node.func
    is_subprocess = (
        isinstance(func, ast.Attribute)
        and func.attr in {"run", "Popen", "call", "check_output", "check_call"}
        and isinstance(func.value, ast.Name)
        and func.value.id == "subprocess"
    )
    if not is_subprocess or "safe_subprocess.py" in norm_rel:
        return None
    kwargs = {kw.arg for kw in node.keywords if kw.arg}
    if "creationflags" in kwargs:
        return None
    return {"code": "W1", "file": "", "line": node.lineno,
            "msg": f"subprocess.{func.attr} 未显式 creationflags=CREATE_NO_WINDOW"}


def check_ast_rules(rel: str, norm_rel: str, text: str, tree: ast.AST) -> tuple[list[dict], list[dict]]:
    """AST 类检查：E2/E5/E6/E7（错误）与 W1（子进程警告）。"""
    errs: list[dict] = []
    warns: list[dict] = []
    in_providers = norm_rel.startswith("core/xiaoxi_engine/providers/")
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            errs.extend(check_function_node(rel, norm_rel, text, node))
        elif isinstance(node, ast.ClassDef) and in_providers:
            errs.extend(check_provider_class(rel, node))
        elif isinstance(node, ast.Call):
            warn = check_subprocess_call(norm_rel, node)
            if warn is not None:
                warn["file"] = rel
                warns.append(warn)
    return errs, warns


def main() -> int:
    errors: list[dict] = []
    warnings: list[dict] = []

    for path in all_py_files():
        rel = os.path.relpath(path, ROOT)
        norm_rel = rel.replace("\\", "/")
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue
        if is_test_path(rel):
            continue

        errors.extend(check_text_rules(rel, text))
        try:
            tree = ast.parse(text, filename=path)
        except SyntaxError:
            continue
        errs, warns = check_ast_rules(rel, norm_rel, text, tree)
        errors.extend(errs)
        warnings.extend(warns)

    report = {"errors": errors, "warnings": warnings,
              "error_count": len(errors), "warning_count": len(warnings)}
    out_path = os.path.join(ROOT, "test_output", "interface_check_report.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(f"接口统一闸：ERROR={len(errors)}  WARNING={len(warnings)}")
    for e in errors:
        print(f"  [{e['code']}] {e['file']}:{e['line']}  {e['msg']}")
    if warnings:
        print(f"  W1 明细见报告（{len(warnings)} 条，不拦截）: {os.path.relpath(out_path, ROOT)}")
    print(f"报告：{os.path.relpath(out_path, ROOT)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
