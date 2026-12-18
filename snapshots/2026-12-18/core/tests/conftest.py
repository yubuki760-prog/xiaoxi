"""core/tests/conftest.py —— core/tests 的「同盘隔离工作区」护栏。

🌟 给后来者（重要性标注，请勿删除本文件）：

【为什么需要它（病根）】
本目录下的测试（PPM 写盘原子性 / 工程隔离 / 两层分离 / P1-P2 缺陷回归 / 端到端）
大量使用 `tempfile.mkdtemp(dir=os.getcwd())`——注释写明「同盘，避免跨盘 relpath 失败」，
即刻意把临时目录建在**当前工作目录**，以保证与项目同盘（Windows 跨盘 relpath 会抛
ValueError）。但 pytest 默认从项目根运行，`os.getcwd()` 即**产品根目录**，于是：

  1. 每次跑 core/tests 都会在产品根生成 `tmpXXXX` 临时目录；
  2. 测试用 `shutil.rmtree(tmp, ignore_errors=True)` 清理——**清理失败被静默吞掉**；
  3. Windows 下若删除时句柄未释放，目录进入「删除挂起（delete pending）」态：
     目录枚举仍可见，但 `lstat/stat` 抛 `FileNotFoundError [WinError 2]`；
  4. 残留目录留在产品根 → **下一次 pytest 收集阶段扫到该条目即整会话崩溃**：
     `ERROR collecting test session ... FileNotFoundError: 'D:\\...\\tmpXXXXXXXX'`。

历史实证（2026-10-09 50w 测试前置清理）：清理清单 C 段收录了根目录残留
`tmpolzque17/`、`tmp_jropks6/` 两个临时目录——正是本缺陷的产物；同日回归总闸
第 3 项「历史互斥回归矩阵」收集阶段即因同类残留 `tmp4b3160_u` 报 `WinError 2` 红灯。

【修复层级（非打地鼠）】
根因在「core/tests 缺少隔离 conftest」这一层——tests/ 早有 `conftest.py` 做 cwd 重定向，
core/tests 却裸奔。本文件补上同构护栏：把 cwd 重定向到**项目同盘**的隔离区
（`.runtime/pytest_core_tests/`），使 `mkdtemp(dir=os.getcwd())` 全部落在隔离区，
产品根零污染、残留也只落在隔离区。这与 tests/conftest.py 的 `isolate_global_storage`
是同一设计（同层修复，非点状补丁）。

【兼容性红线】
- 隔离区与项目同盘（均在项目所在盘），`relpath(tmp, os.getcwd())` 仍成立；
- 仅重定向 cwd，不触碰被测代码、不改 sys.path 语义（rootdir 插入照旧）；
- 用 monkeypatch.chdir 以便与测试自身的 monkeypatch.chdir 正确排序（避免 cwd 竞态）。
"""
import shutil
import sys
from pathlib import Path

import pytest

# 保证 `import core` 可用（无论从哪个目录启动 pytest）。
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# 隔离区根：项目同盘、独立于产品目录（.runtime 为工具运行区）。
_SCRATCH_ROOT = _PROJECT_ROOT / ".runtime" / "pytest_core_tests"


@pytest.fixture(scope="session", autouse=True)
def _core_tests_scratch_root():
    """会话级：准备/清理同盘隔离区根目录。"""
    shutil.rmtree(_SCRATCH_ROOT, ignore_errors=True)
    _SCRATCH_ROOT.mkdir(parents=True, exist_ok=True)
    try:
        yield _SCRATCH_ROOT
    finally:
        # 会话结束：cwd 已由各用例恢复，安全清理整个隔离区。
        shutil.rmtree(_SCRATCH_ROOT, ignore_errors=True)


@pytest.fixture(autouse=True)
def _cwd_in_scratch(_core_tests_scratch_root, monkeypatch, tmp_path):
    """用例级：把 cwd 重定向到同盘隔离区（每个用例独立子目录）。

    重定向后，用例里的 `tempfile.mkdtemp(dir=os.getcwd())` 落在隔离区而非产品根。
    用 monkeypatch.chdir 而非 os.chdir：与测试自身的 monkeypatch.chdir 由 pytest
    统一按逆序撤销，杜绝「撤销顺序错位导致 cwd 指向已删目录」的竞态。
    """
    scratch = _SCRATCH_ROOT / f"case_{tmp_path.name}"
    scratch.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(scratch)
    return scratch