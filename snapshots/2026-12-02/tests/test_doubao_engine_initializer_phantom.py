"""红相测试：core/ai_self_upgrade_engine.py 导入不存在的模块（豆包问题台账 #1）。

问题概述：ai_self_upgrade_engine.py:123 导入 core.engine_initializer 的
get_engine_initializer / create_default_engine_specs，但 core/ 目录下不存在
该模块（全库也无这两个函数的定义，唯一替代 engine_integration_manager.py
不提供同接口）。该初始化路径每次必然抛 ImportError，被 __init__ 的
try/except 吞掉后永远走 _fallback_manual_initialization() 兜底。

红相断言：被引用的模块 core.engine_initializer 应当存在。未修复时
find_spec 返回 None，断言必然 FAILED。
"""
import importlib.util


def test_engine_initializer_module_exists():
    """被 ai_self_upgrade_engine.py:123 引用的模块应当存在。"""
    spec = importlib.util.find_spec("core.engine_initializer")
    assert spec is not None, (
        "core.engine_initializer 模块不存在：ai_self_upgrade_engine.py:123 的 "
        "from core.engine_initializer import get_engine_initializer, create_default_engine_specs "
        "必然抛 ImportError，V8.0 初始化管理器路径永远不生效"
    )
