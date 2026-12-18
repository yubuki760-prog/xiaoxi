"""xiaoxi_data_analyze CLI 错误退出码与 table_map 唯一键回归。

对应工单：GI-20261217-011313 / GI-20261217-011315 / GI-20261217-011316。
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_TOOL = Path(__file__).resolve().parents[1] / "tools" / "xiaoxi_data_analyze.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("xiaoxi_data_analyze_cli", _TOOL)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def tool():
    return _load_tool()


@pytest.fixture()
def con(tool):
    duckdb = pytest.importorskip("duckdb")
    conn = duckdb.connect()
    yield conn
    conn.close()


def _assert_nonzero_exit(exc_info):
    code = exc_info.value.code
    assert code not in (0, None), f"错误场景不得以 0 退出，实际={code!r}"


def test_summary_unknown_table_exits_nonzero(tool, con):
    with pytest.raises(SystemExit) as exc_info:
        tool.action_summary(con, "missing_table", {})
    _assert_nonzero_exit(exc_info)


def test_export_unsupported_suffix_fails_and_query_exits(tool, con, tmp_path, capsys):
    ok = tool._export(["a"], [(1,)], str(tmp_path / "out.txt"))
    assert ok is False, "不支持的导出后缀必须显式报失败"
    with pytest.raises(SystemExit) as exc_info:
        tool.action_query(con, "SELECT 1 AS a", {}, str(tmp_path / "out.txt"))
    _assert_nonzero_exit(exc_info)
    captured = capsys.readouterr()
    assert "已导出" not in captured.out, "失败导出不得打印已导出"


def test_duplicate_file_basenames_keep_both_tables(tool, con, tmp_path):
    d1 = tmp_path / "a"
    d2 = tmp_path / "b"
    d1.mkdir()
    d2.mkdir()
    (d1 / "sales.csv").write_text("x\n1\n", encoding="utf-8")
    (d2 / "sales.csv").write_text("x\n2\n", encoding="utf-8")
    table_map, failures = tool.load_files(con, [str(d1 / "sales.csv"), str(d2 / "sales.csv")])
    assert len(table_map) == 2, f"同名文件不得覆盖 map 键：{table_map}"
    assert len(set(table_map.values())) == 2, "两张表都必须可查"
    assert not failures, f"全成功场景不得有失败记录：{failures}"


def test_partial_load_failure_is_reported(tool, con, tmp_path):
    """GI-20261217-012824：部分文件加载失败必须显式记录，不得静默吞掉。"""
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    good = tmp_path / "good.csv"
    good.write_text("x\n1\n", encoding="utf-8")
    table_map, failures = tool.load_files(con, [str(bad), str(good)])
    assert len(table_map) == 1, f"好文件仍应加载：{table_map}"
    assert failures, "加载失败的文件必须进入失败清单"
    assert str(bad) in [fp for fp, _ in failures], f"失败清单须含坏文件：{failures}"


def test_missing_and_unsupported_files_count_as_failures(tool, con, tmp_path):
    """不存在与不支持格式同样属于加载失败，须进入失败清单。"""
    txt = tmp_path / "notes.txt"
    txt.write_text("hi", encoding="utf-8")
    table_map, failures = tool.load_files(con, [str(tmp_path / "nope.csv"), str(txt)])
    assert not table_map
    assert len(failures) == 2, f"两类失败都要记录：{failures}"


def test_main_partial_failure_exits_nonzero_and_summarizes(tool, tmp_path, monkeypatch, capsys):
    """GI-20261217-012824-81989e 主入口：部分加载失败不得 exit0，stderr 须有失败汇总。"""
    pytest.importorskip("duckdb")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    good = tmp_path / "good.csv"
    good.write_text("x\n1\n", encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv",
        ["xiaoxi_data_analyze.py", "--files", str(bad), str(good), "--action", "inspect"],
    )
    with pytest.raises(SystemExit) as exc_info:
        tool.main()
    code = exc_info.value.code
    assert code not in (0, None), f"部分加载失败不得以 0 退出，实际={code!r}"
    captured = capsys.readouterr()
    assert "bad.json" in captured.err, f"stderr 须给出失败汇总：{captured.err!r}"


def test_duplicate_excel_sheet_names_keep_both_tables(tool, con, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    paths = []
    for i in (1, 2):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Sheet1"
        ws.append(["x"])
        ws.append([i])
        p = tmp_path / f"book_{i}.xlsx"
        wb.save(p)
        paths.append(str(p))
    table_map, failures = tool.load_files(con, paths)
    assert not failures, f"全成功场景不得有失败记录：{failures}"
    assert len(table_map) == 2, f"同名工作表不得覆盖 map 键：{table_map}"
    assert len(set(table_map.values())) == 2, "两个 sheet 表都必须可查"


def test_csv_gbk_explicit_encoding_loads(tool, con, tmp_path):
    """GI-20261217-012822：显式编码的 GBK CSV 必须可加载且内容正确。"""
    p = tmp_path / "章节目录.csv"
    p.write_bytes("章号,标题\n1,觉醒\n".encode("gbk"))
    table_map, failures = tool.load_files(con, [str(p)], encoding="gbk")
    assert not failures, f"显式 GBK 编码应加载成功：{failures}"
    assert table_map, "GBK CSV 须产生可查表"
    tname = next(iter(table_map.values()))
    row = con.execute(f'SELECT "标题" FROM "{tname}"').fetchone()
    assert row is not None and row[0] == "觉醒", f"中文内容须无损：{row!r}"


def test_cli_encoding_flag_reaches_load_files(tool, tmp_path, monkeypatch, capsys):
    """GI-20261217-012822：CLI --encoding 必须传到加载层，GBK 文件 inspect 成功。"""
    pytest.importorskip("duckdb")
    p = tmp_path / "章节目录.csv"
    p.write_bytes("章号,标题\n1,觉醒\n".encode("gbk"))
    monkeypatch.setattr(
        sys, "argv",
        ["xiaoxi_data_analyze.py", "--files", str(p), "--action", "inspect", "--encoding", "gbk"],
    )
    tool.main()
    out = capsys.readouterr().out
    assert "加载" in out, f"inspect 成功须打印加载行：{out!r}"
