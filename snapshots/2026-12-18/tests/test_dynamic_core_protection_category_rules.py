"""dynamic_core_protection.CATEGORY_RULES 幻影文件名护栏（TDD 红相）。

问题：分类规则表 CATEGORY_RULES 与 _detect_category 硬编码兜底中含 11 个
core/ 下不存在的文件名（其中 settings.py 实存于 launcher/，保留），
其余 10 个为幻影文件名死条目：
  - database.py / models.py（data_layer 整类删空）
  - cross_platform_evolution_executor.py / cross_platform_effect_validator.py
  - cross_language_evolution_strategies.py / cross_platform_dependency_manager.py
  - evolution_aggression_metrics.py / evolution_permission_manager.py
  - ab_testing_framework.py / decision_backtrace_analyzer.py

危害：
1. 误导维护者以为这些模块存在且被归类保护（虚标）；
2. models.py/database.py 等通用名是地雷——未来任意目录出现同名文件会被
   错误归入 data_layer 并套用错误的保护权重；
3. 违反「接入必须溯源」——规则声称覆盖的模块实际不存在。

修复契约：
- CATEGORY_RULES 每个文件名必须在项目本体（排除备份/运行时/第三方目录）真实存在；
- 幻影文件名不再被精确归类（按模糊兜底或 general 落位）；
- settings.py 保留（launcher/settings.py 实存）；
- 真实文件的既有分类不变（兼容性）。
"""
import inspect
import os
from pathlib import Path

import pytest

from core.dynamic_core_protection import DynamicCoreProtection

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# 备份/运行时/第三方目录不计入"项目本体"
SKIP_DIRS = {
    "backup_files", ".runtime", "doubao", "node_modules",
    "__pycache__", ".git", "venv", ".venv", "site-packages",
}

# 修复目标：10 个幻影文件名（settings.py 实存于 launcher/，不在幻影名单）
PHANTOM_FILES = {
    "database.py",
    "models.py",
    "cross_platform_evolution_executor.py",
    "cross_platform_effect_validator.py",
    "cross_language_evolution_strategies.py",
    "cross_platform_dependency_manager.py",
    "evolution_aggression_metrics.py",
    "evolution_permission_manager.py",
    "ab_testing_framework.py",
    "decision_backtrace_analyzer.py",
}


def _exists_in_project(name: str) -> bool:
    """在项目本体源码目录中查找文件名（找到即停）。"""
    for root, dirs, files in os.walk(PROJECT_ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if name in files:
            return True
    return False


def _detector():
    """不跑 __init__（避免建目录/起线程）取 _detect_category——纯类属性查询。"""
    return DynamicCoreProtection.__new__(DynamicCoreProtection)._detect_category


class TestCategoryRulesNoPhantomNames:
    def test_every_rule_file_exists_in_project(self):
        """护栏核心：规则表所有文件名必须在项目本体真实存在。"""
        missing = []
        for category, files in DynamicCoreProtection.CATEGORY_RULES.items():
            for fname in files:
                if not _exists_in_project(fname):
                    missing.append(f"{category}: {fname}")
        assert not missing, f"CATEGORY_RULES 含幻影文件名（项目本体不存在）: {missing}"

    def test_settings_py_stays_because_launcher_has_it(self):
        """删幻影不误删真实：settings.py 实存于 launcher/，config 分类保留它。"""
        assert _exists_in_project("settings.py"), "launcher/settings.py 应使 settings.py 保留"
        assert "settings.py" in DynamicCoreProtection.CATEGORY_RULES.get("config", [])


class TestPhantomNamesNotPreciselyClassified:
    @pytest.mark.parametrize("fname,old_category", [
        ("database.py", "data_layer"),
        ("models.py", "data_layer"),
        ("ab_testing_framework.py", "meta_cognition"),
        ("decision_backtrace_analyzer.py", "meta_cognition"),
        ("evolution_permission_manager.py", "risk_management"),
        ("evolution_aggression_metrics.py", "risk_management"),
        ("cross_platform_evolution_executor.py", "cross_platform"),
        ("cross_platform_dependency_manager.py", "cross_platform"),
    ])
    def test_phantom_name_no_longer_gets_old_precise_category(self, fname, old_category):
        """幻影文件名不再被精确归入原分类（未来同名文件出现不得套用死规则）。"""
        detect = _detector()
        assert detect(fname) != old_category, (
            f"{fname} 是幻影文件名，不应被精确归类为 {old_category}"
        )


class TestSourceGuard:
    def test_source_has_no_phantom_file_names(self):
        """源码护栏：类源码不再引用任何幻影文件名（引号包裹的字符串字面量精确匹配，
        避免 evolution_strategy_database.py 等真实文件名后缀误伤）。"""
        src = inspect.getsource(DynamicCoreProtection)
        leaked = sorted(n for n in PHANTOM_FILES if f'"{n}"' in src)
        assert not leaked, f"源码仍引用幻影文件名: {leaked}"

    def test_no_data_layer_dead_key_in_category_weights(self):
        """data_layer 分类删空后权重表不留死键。"""
        src = inspect.getsource(DynamicCoreProtection)
        assert '"data_layer"' not in src, "权重表 'data_layer' 死键应一并清理"


class TestRealFilesClassificationUnchanged:
    @pytest.mark.parametrize("fname,category", [
        ("meta_cognition_engine.py", "meta_cognition"),
        ("adaptive_configuration_system.py", "meta_cognition"),
        ("experience_distiller.py", "meta_cognition"),
        ("multi_language_code_generator.py", "cross_platform"),
        ("risk_adaptive_engine.py", "risk_management"),
        ("extreme_evolution_executor.py", "risk_management"),
        ("project_file_classifier.py", "risk_management"),
        ("chapter_generator.py", "frontend"),
        ("config.py", "config"),
    ])
    def test_real_files_keep_their_category(self, fname, category):
        """兼容性：真实文件的既有分类不变。"""
        detect = _detector()
        assert detect(fname) == category
