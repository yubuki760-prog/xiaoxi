"""P1b 字符串引用幻影族清理回归用例（TDD 红灯先行）。

契约（P1b 批 · 2026-10-17 · A/B 测试执行能力归档清退残余收尾）：
- ① core/ai_self_upgrade_engine.py：删除 V7.13 ab init try/except 块。
     _ab_framework 全工程零读取消费方（仅赋值）→ 无引用删除，不留 None 占位；
     禁 try/except 遮蔽幻影导入（P1 批契约 C 同款纪律）。
- ② core/engine_initializer.py：删除 EngineSpec("ab_framework", ...) 条目，
     与 ① 同步删除以保「_DEFAULT_ENGINE_SPECS ↔ _fallback_manual_initialization」
     严格对齐契约（engine_initializer 模块 docstring 明示）。
- ③ core/project_file_classifier.py：EVOLUTION_CORE_PATTERNS 删除幻影文件名
     "ab_testing_framework.py"（清单只列磁盘现实，参照 test_ai_self_upgrade_phantom_getters 契约）。
- ④ core/self_awareness_profile.py：UPGRADE_MODULES_PYTHON 删除 "core/ab_testing_framework.py"。
- ⑤ data/self_engine_center/engine_files/ai_self_upgrade_engine.py 副本 3 处
     （模块清单 / getter 映射 / init 块）与 core 主本同步清退。
- 其余 16 个幻影模块注册表条目不属本批范围（留 P1c，地毯式复扫兜底）。
"""
import re
from pathlib import Path

from core.engine_initializer import create_default_engine_specs

_ROOT = Path(__file__).resolve().parent.parent
_CORE = _ROOT / "core"
_DATA_COPY = _ROOT / "data" / "self_engine_center" / "engine_files" / "ai_self_upgrade_engine.py"


def _src(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_core_ai_self_upgrade_engine_ab_init_block_removed():
    """契约①：V7.13 ab init 块删除，全文不留 ab 字面量（import/getter/属性名）。"""
    src = _src(_CORE / "ai_self_upgrade_engine.py")
    assert "ab_testing_framework" not in src
    assert "ab_framework" not in src  # 同时覆盖 get_ab_framework / _ab_framework


def test_engine_initializer_ab_spec_removed():
    """契约②：EngineSpec 表不再含 ab_framework 条目（源码字面量 + 运行时双验）。"""
    src = _src(_CORE / "engine_initializer.py")
    assert "ab_framework" not in src
    keys = [s.key for s in create_default_engine_specs()]
    assert "ab_framework" not in keys
    assert "core.ab_testing_framework" not in [s.module for s in create_default_engine_specs()]


def test_project_file_classifier_no_phantom_ab_filename():
    """契约③：EVOLUTION_CORE_PATTERNS 只列磁盘现实，幻影文件名移除（引号字面量精确匹配）。"""
    src = _src(_CORE / "project_file_classifier.py")
    assert '"ab_testing_framework.py"' not in src


def test_self_awareness_profile_no_phantom_ab_path():
    """契约④：UPGRADE_MODULES_PYTHON 只列磁盘现实，幻影路径移除。"""
    src = _src(_CORE / "self_awareness_profile.py")
    assert '"core/ab_testing_framework.py"' not in src
    assert "ab_testing_framework" not in src


def test_data_engine_copy_in_sync_with_core():
    """契约⑤：data 副本 3 处（清单/映射/init 块）与 core 主本同步清退。"""
    src = _src(_DATA_COPY)
    assert "ab_testing_framework" not in src
    assert "ab_framework" not in src


def test_engine_spec_fallback_alignment():
    """对齐护栏：_DEFAULT_ENGINE_SPECS 全部 key 必须有对应 _engine_states 记录（防 ①② 删一侧漏一侧）。"""
    spec_keys = {s.key for s in create_default_engine_specs()}
    fb_src = _src(_CORE / "ai_self_upgrade_engine.py")
    fb_keys = set(re.findall(r'_engine_states\["([^"]+)"\]', fb_src))
    assert spec_keys == fb_keys
