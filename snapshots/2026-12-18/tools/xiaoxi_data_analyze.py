#!/usr/bin/env python3
"""xiaoxi_data_analyze.py — 筱溪项目离线数据分析工具（DuckDB，零网络依赖）

CLI 兼容全局 data-analysis 技能的 analyze.py，但不触发 `INSTALL spatial`
（国外扩展仓库在国内被墙会卡死）。CSV/JSON 走 DuckDB 原生读取，
Excel 走 openpyxl 读入后注册为内存表。

用法:
  python tools/xiaoxi_data_analyze.py --files a.csv b.xlsx --action inspect
  python tools/xiaoxi_data_analyze.py --files a.csv --action query --sql "SELECT * FROM a_csv LIMIT 10"
  python tools/xiaoxi_data_analyze.py --files a.csv --action summary --table a_csv
  python tools/xiaoxi_data_analyze.py --files a.csv --action query --sql "..." --output-file out.csv
  python tools/xiaoxi_data_analyze.py --files gbk_report.csv --action inspect --encoding gbk
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile

try:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if isinstance(sys.stderr, io.TextIOWrapper):
        sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

CACHE_DIR = os.path.join(tempfile.gettempdir(), ".xiaoxi-data-cache")
os.makedirs(CACHE_DIR, exist_ok=True)


def sanitize(name: str) -> str:
    name = re.sub(r"[^0-9a-zA-Z_\u4e00-\u9fff]", "_", name).strip()
    if not name:
        name = "table"
    if name[0].isdigit():
        name = "t_" + name
    return name


def _quote_path(p: str) -> str:
    return p.replace("'", "''")


def _qident(name: str) -> str:
    """SQL 标识符安全引用：双引号包裹并把内部 `"` 翻倍（防列名/表名引号注入）。"""
    return '"' + name.replace('"', '""') + '"'


def _transcode_csv(fp: str, encoding: str) -> str:
    """按显式编码读入并转存 UTF-8 临时文件，供 DuckDB 加载；返回临时路径。"""
    key = hashlib.md5(
        f"{fp}|{encoding}|{os.path.getmtime(fp)}".encode(), usedforsecurity=False
    ).hexdigest()[:12]
    tmp = os.path.join(CACHE_DIR, f"csv_{key}.csv")
    if not os.path.exists(tmp):
        with open(fp, encoding=encoding, newline="") as src, open(
            tmp, "w", newline="", encoding="utf-8-sig"
        ) as dst:
            dst.write(src.read())
    return tmp


def _csv_source_with_encoding(fp, encoding):
    """返回 (DuckDB读取路径, 编码错误)；未指定编码时沿用原文件。"""
    if not encoding:
        return fp, ""
    try:
        return _transcode_csv(fp, encoding), ""
    except (UnicodeDecodeError, LookupError, OSError) as exc:
        return fp, f"编码 {encoding} 读取失败: {exc}"


def load_files(con, files, encoding=None):
    """把文件加载为内存表，返回 ({原始名: 表名}, [(文件, 失败原因), ...])。

    单个文件失败不中断整体加载，但必须进入失败清单，由调用方决定退出码。
    encoding 为 CSV/TSV 显式编码（如 gbk、gb18030）；给定时先转存 UTF-8 再交 DuckDB。
    """
    table_map = {}
    failures = []
    for fp in files:
        if not os.path.exists(fp):
            print(f"[warn] 文件不存在，跳过: {fp}", file=sys.stderr)
            failures.append((fp, "文件不存在"))
            continue
        ext = os.path.splitext(fp)[1].lower()
        base = os.path.splitext(os.path.basename(fp))[0]
        tname = sanitize(base)
        # 重名加后缀（map 键与表名同步去重，避免同名文件互相覆盖）
        orig = tname
        suffix = ""
        i = 2
        while tname in table_map.values():
            suffix = f"_{i}"
            tname = f"{orig}{suffix}"
            i += 1
        try:
            if ext in (".csv", ".tsv"):
                src, encoding_error = _csv_source_with_encoding(fp, encoding)
                if encoding_error:
                    print(f"[error] 按{encoding_error}：{fp}", file=sys.stderr)
                    failures.append((fp, encoding_error))
                    continue
                con.execute(
                    f"CREATE TABLE {_qident(tname)} AS "  # nosec B608
                    f"SELECT * FROM read_csv_auto('{_quote_path(src)}')"
                )
            elif ext in (".json", ".jsonl", ".ndjson"):
                con.execute(
                    f"CREATE TABLE {_qident(tname)} AS "  # nosec B608
                    f"SELECT * FROM read_json_auto('{_quote_path(fp)}')"
                )
            elif ext in (".xlsx", ".xls"):
                before = len(table_map)
                _load_excel(con, fp, table_map)
                if len(table_map) == before:
                    failures.append((fp, "无有效工作表数据"))
                continue
            else:
                print(f"[warn] 不支持的格式 {ext}: {fp}", file=sys.stderr)
                failures.append((fp, f"不支持的格式 {ext}"))
                continue
            table_map[f"{base}{suffix}"] = tname
            n = con.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0]  # nosec B608
            print(f"  加载 {base} -> 表 {tname} ({n} 行)")
        except Exception as e:
            print(f"[error] 加载 {fp} 失败: {e}", file=sys.stderr)
            failures.append((fp, f"加载失败: {e}"))
    return table_map, failures


def _load_excel(con, fp, table_map):
    import openpyxl

    wb = openpyxl.load_workbook(fp, read_only=True, data_only=True)
    try:
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue
            # 写临时 CSV，交给 duckdb 做类型推断（比 register list 更稳）
            key = hashlib.md5(f"{fp}|{sheet}".encode(), usedforsecurity=False).hexdigest()[:12]
            tmp = os.path.join(CACHE_DIR, f"xlsx_{key}.csv")
            with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                for r in rows:
                    w.writerow(["" if v is None else v for v in r])
            tname = sanitize(sheet)
            orig = tname
            suffix = ""
            i = 2
            while tname in table_map.values():
                suffix = f"_{i}"
                tname = f"{orig}{suffix}"
                i += 1
            con.execute(
                f"CREATE TABLE {_qident(tname)} AS "  # nosec B608
                f"SELECT * FROM read_csv_auto('{_quote_path(tmp)}')"
            )
            table_map[f"{sheet}{suffix}"] = tname
            n = con.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0]  # nosec B608
            print(f"  加载 Excel sheet {sheet} -> 表 {tname} ({n} 行)")
    finally:
        wb.close()


def action_inspect(con, table_map):
    if not table_map:
        print("没有可用的表。")
        return
    for orig, tname in table_map.items():
        n = con.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0]  # nosec B608
        cols = con.execute(f'DESCRIBE "{tname}"').fetchall()  # nosec B608
        print(f"\n=== 表 {tname}（来源: {orig}）{n} 行 ===")
        print("列:")
        for cname, ctype, *_ in cols:
            print(f"  - {cname}: {ctype}")
        try:
            sample = con.execute(f'SELECT * FROM "{tname}" LIMIT 3').fetchall()  # nosec B608
            if sample:
                print("前 3 行:")
                for row in sample:
                    print("  " + " | ".join("" if v is None else str(v) for v in row))
        except Exception as e:
            print(f"  (取样本失败: {e})")


def action_query(con, sql, table_map, output_file):
    if not sql:
        print("[error] query 动作需要 --sql", file=sys.stderr)
        sys.exit(2)
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = cur.fetchall()
    print(f"查询返回 {len(rows)} 行，列: {', '.join(cols)}")
    for row in rows[:20]:
        print("  " + " | ".join("" if v is None else str(v) for v in row))
    if len(rows) > 20:
        print(f"  ...（仅显示前 20 行，共 {len(rows)} 行）")
    if output_file:
        if not _export(cols, rows, output_file):
            sys.exit(1)
        print(f"已导出到 {output_file}")


def action_summary(con, table, table_map):
    if not table:
        print("[error] summary 动作需要 --table", file=sys.stderr)
        sys.exit(2)
    tname = table_map.get(table, table)
    try:
        cols = con.execute(f'DESCRIBE "{tname}"').fetchall()
    except Exception as e:
        print(f"[error] 找不到表 {tname}: {e}", file=sys.stderr)
        sys.exit(1)
    num_types = {"DOUBLE", "FLOAT", "REAL", "INTEGER", "BIGINT",
                 "SMALLINT", "TINYINT", "HUGEINT", "UBIGINT", "UINTEGER"}
    print(f"\n=== {tname} 统计摘要 ===")
    print(" | ".join(["column", "type", "count", "nulls", "unique",
                      "min", "max", "mean", "std", "q25", "q50", "q75"]))
    for c in cols:
        cname, ctype = c[0], c[1]
        cu = ctype.upper()
        total, non_null, uniq = con.execute(
            f"SELECT COUNT(*), COUNT({_qident(cname)}), COUNT(DISTINCT {_qident(cname)}) "  # nosec B608
            f"FROM {_qident(tname)}"
        ).fetchone()
        row = [cname, ctype, str(total), str(total - non_null), str(uniq)]
        if any(t in cu for t in num_types) or cu.startswith("DECIMAL"):
            agg = con.execute(
                f"SELECT MIN({_qident(cname)}), MAX({_qident(cname)}), AVG({_qident(cname)}), "  # nosec B608
                f"STDDEV({_qident(cname)}), quantile_cont({_qident(cname)}, 0.25), "
                f"quantile_cont({_qident(cname)}, 0.5), quantile_cont({_qident(cname)}, 0.75) "
                f"FROM {_qident(tname)}"
            ).fetchone()
            row += ["" if v is None else (str(round(v, 4)) if isinstance(v, float) else str(v)) for v in agg]
        else:
            try:
                mm = con.execute(
                    f"SELECT CAST(MIN({_qident(cname)}) AS VARCHAR), "  # nosec B608
                    f"CAST(MAX({_qident(cname)}) AS VARCHAR) FROM {_qident(tname)}"
                ).fetchone()
                row += [mm[0] or "", mm[1] or "", "", "", "", "", ""]
            except Exception:
                row += ["", "", "", "", "", "", ""]
        print(" | ".join(row))


def _export(cols, rows, path):
    ext = os.path.splitext(path)[1].lower()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if ext == ".csv":
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
    elif ext == ".json":
        with open(path, "w", encoding="utf-8") as f:
            json.dump([dict(zip(cols, r, strict=False)) for r in rows], f, ensure_ascii=False, indent=2, default=str)
    elif ext == ".md":
        with open(path, "w", encoding="utf-8") as f:
            f.write("| " + " | ".join(cols) + " |\n")
            f.write("|" + "|".join(["---"] * len(cols)) + "|\n")
            for r in rows:
                f.write("| " + " | ".join("" if v is None else str(v).replace("|", "\\|") for v in r) + " |\n")
    else:
        print(f"[error] 不支持导出格式 {ext}，仅支持 .csv/.json/.md", file=sys.stderr)
        return False
    return True


def main():
    p = argparse.ArgumentParser(description="筱溪离线数据分析（DuckDB，零网络）")
    p.add_argument("--files", nargs="+", required=True)
    p.add_argument("--action", required=True, choices=["inspect", "query", "summary"])
    p.add_argument("--sql", default=None)
    p.add_argument("--table", default=None)
    p.add_argument("--output-file", default=None)
    p.add_argument("--encoding", default=None, help="CSV/TSV 显式编码（如 gbk、gb18030）")
    args = p.parse_args()

    import duckdb

    con = duckdb.connect()  # 内存库，不 INSTALL 任何扩展
    table_map, failures = load_files(con, args.files, encoding=args.encoding)
    if not table_map:
        print("[error] 没有加载到任何表，请检查文件路径与格式。", file=sys.stderr)
        sys.exit(1)
    if failures:
        print(
            f"[warn] {len(failures)}/{len(args.files)} 个文件加载失败，"
            f"后续分析可能基于不完整数据：",
            file=sys.stderr,
        )
        for fp, reason in failures:
            print(f"  - {fp}: {reason}", file=sys.stderr)
    if args.action == "inspect":
        action_inspect(con, table_map)
    elif args.action == "query":
        action_query(con, args.sql, table_map, args.output_file)
    elif args.action == "summary":
        action_summary(con, args.table, table_map)
    con.close()
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
