#!/usr/bin/env python3
"""测试脚手架生成器（compat_toolset 扩展 · 工具10）。

规则摩擦：R2 反向契约要求 tests/ 下每个测试文件必须挂进
tools/run_regression_gate.py build_checks()（写了不进总闸=没写）；R3 反空壳
禁止 assert True 充数。本工具生成合规起点：
  - 草稿落 test_output/scaffold_drafts/scaffold_<名>.py（故意不用 test_ 前缀，
    防止 pytest 从根目录误收集占位断言）；
  - 打印入列三步（填真实断言 → 移入 tests/ → 挂 build_checks + 登记指纹）。

用法：
    python tools/new_test_scaffold.py <测试名> <被测模块路径>
示例：
    python tools/new_test_scaffold.py compat_router core/xiaoxi_engine/compat_router.py
    python tools/new_test_scaffold.py config core/config.py
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DRAFT_DIR = PROJECT_ROOT / "test_output" / "scaffold_drafts"

TEMPLATE = '''"""测试：{mod}（scaffold 生成草稿，禁止原样入 tests/）。

⚠️ 反空壳红线（R3）：assert True 充数 / 整文件 skip = 总闸红灯。
入 tests/ 前必须完成三步：
  1. 把下方占位断言换成对 {mod} 真实行为的断言；
  2. 文件改名 test_{name}.py 移入 tests/；
  3. 把 tests/test_{name}.py 加入所属 tests/regression_manifests/<group>.json
     的 tests 和 owned_tests（R2），再跑
     python -m core.regression_asset_contract_engine --update-baseline
     --paths tests/test_{name}.py。
"""
from {src} import {symbol}


def test_{name}_behavior():
    # TODO: 断言 {symbol} 的真实行为（占位，填完删除本行断言）
    assert {symbol} is not None, "scaffold 占位：换成真实行为断言"
'''


def _import_parts(module_path: str) -> tuple[str, str]:
    """core/ 相对路径 → (from 模块, import 名)。

    core/xiaoxi_engine/compat_router.py → ("core.xiaoxi_engine", "compat_router")；
    core/config.py → ("core", "config")。包 __init__ 退化为上一段可导入名。
    """
    p = Path(module_path.replace("\\", "/"))
    parts = [seg for seg in p.with_suffix("").parts if seg]
    if parts and parts[0] == "core":
        parts = parts[1:]
    if not parts:
        return "core", "config"
    if len(parts) >= 2:
        return "core." + ".".join(parts[:-1]), parts[-1]
    return "core", parts[-1]


def main(argv: list[str]) -> int:
    import contextlib
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            if isinstance(_s, io.TextIOWrapper):
                _s.reconfigure(errors="replace")
    usage = "用法: new_test_scaffold.py <测试名> <被测模块路径>"
    if "--help" in argv or "-h" in argv:
        print(usage)
        return 0
    args = [a for a in argv if not a.startswith("-")]
    if len(args) != 2:
        print(usage)
        return 2
    name, module_path = args
    mod = module_path.replace("\\", "/")
    src, symbol = _import_parts(mod)
    content = TEMPLATE.format(name=name, mod=mod, src=src, symbol=symbol)
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    out = DRAFT_DIR / f"scaffold_{name}.py"
    out.write_text(content, encoding="utf-8")
    print(f"SCAFFOLD-OK {out.relative_to(PROJECT_ROOT)}")
    print(f"入列三步：1 填真实断言（R3）→ 2 改名 test_{name}.py 移入 tests/ → "
          f"3 加入所属 regression manifest 的 tests/owned_tests，并定向更新 R5 指纹（R2）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
