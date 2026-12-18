"""GI-20261217-014758-cdd601：深路径原子写韧性与吞错透明化（RED→GREEN）。

覆盖三点：
① 唯一 tmp 命名增量受控（≤25 字符）——不再以 pid+uuid4hex(+45) 把 222 字符报告路径顶爆 MAX_PATH；
② Windows 深路径（≥250 字符）原子 JSON / 文本写入可成功（\\?\\ 扩展长度前缀）；
③ atomic_write_json 失败不再吞掉底层原因：last_error 可取、strict 入口抛错并链到底层、
   BookRun 报告写入失败消息必须带底层原因。
"""
import json
import os
from pathlib import Path

import pytest

from core import safe_utils
from core.path_utils import write_text_file
from core.safe_io import extended_path


def _deep_target(tmp_path: Path, *, length: int = 252) -> Path:
    """构造总长 ≥ length 的深路径（Windows MAX_PATH=260 复现现场）。"""
    target = tmp_path / "dpaw"
    while len(str(target)) < length - 24:
        target = target / ("d" * 40)
    return target / ("f" * 16 + ".json")


def test_atomic_write_json_tmp_suffix_overhead_bounded(tmp_path):
    """tmp 命名增量必须受控：`.xxxx...x.tmp` 不能超过 25 字符。"""
    target = tmp_path / "state.json"
    tmp_named = safe_utils.tmp_path_for(target)
    overhead = len(tmp_named.name) - len(target.name)
    assert 0 < overhead <= 25
    assert tmp_named.name.startswith("state.json.")
    assert tmp_named.name.endswith(".tmp")


@pytest.mark.skipif(os.name != "nt", reason="Windows MAX_PATH 现场")
def test_atomic_write_json_deep_path_succeeds(tmp_path):
    target = _deep_target(tmp_path)
    assert safe_utils.atomic_write_json(target, {"章": 1}) is True
    with open(extended_path(target), encoding="utf-8") as f:
        assert json.load(f) == {"章": 1}
    leftovers = list(extended_path(target).parent.glob("*.tmp"))
    assert leftovers == []


@pytest.mark.skipif(os.name != "nt", reason="Windows MAX_PATH 现场")
def test_write_text_file_deep_path_succeeds(tmp_path):
    target = _deep_target(tmp_path).with_suffix(".md")
    extended_path(target.parent).mkdir(parents=True, exist_ok=True)
    ok, error = write_text_file(target, "正文")
    assert ok is True, error
    with open(extended_path(target), encoding="utf-8") as f:
        assert f.read() == "正文"


def test_atomic_write_json_exposes_last_error_and_strict_raises(tmp_path):
    missing = tmp_path / "no_such_dir" / "x.json"
    assert safe_utils.atomic_write_json(missing, {"a": 1}, create_dirs=False) is False
    reason = safe_utils.last_atomic_write_error()
    assert reason, "失败必须暴露底层原因，不许静默吞错"
    with pytest.raises(safe_utils.AtomicWriteError) as exc_info:
        safe_utils.atomic_write_json_strict(missing, {"a": 1}, create_dirs=False)
    assert reason.split(":", 1)[0] in str(exc_info.value)
    assert exc_info.value.__cause__ is not None


def test_atomic_write_json_success_clears_last_error(tmp_path):
    assert safe_utils.atomic_write_json(tmp_path / "ok.json", {"a": 1}) is True
    assert safe_utils.last_atomic_write_error() == ""


def test_bookrun_write_report_error_includes_cause(tmp_path, monkeypatch):
    from core import book_run
    from core.book_run import BookRunStorageError

    store = book_run.BookRunStore(tmp_path)

    def _boom(*_args, **_kwargs):
        msg = "原子写入失败: report.json: 模拟底层原因：磁盘满"
        raise safe_utils.AtomicWriteError(msg)

    monkeypatch.setattr(book_run, "atomic_write_json_strict", _boom)
    with pytest.raises(BookRunStorageError) as exc_info:
        store.write_report({"run_id": "r-1"}, {"ok": True})
    assert "模拟底层原因" in str(exc_info.value)
    assert isinstance(exc_info.value.__cause__, safe_utils.AtomicWriteError)
