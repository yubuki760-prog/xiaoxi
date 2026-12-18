# 模块卡 · core/stock_market_enrichment_support

> 源: `core/stock_market_enrichment_support.py` · 212 行 · 卡生成于 mtime 1797445385
> 职责: 行情增强纯函数：坏数据过滤、一致性修正、融合与完整性计算。

## 入口符号（行号定位用，禁止整读源码）
- def `fetch_limit` L14
- def `_managed_or_synthetic` L23
- def `is_real_snapshot_row` L31
- def `valid_items` L47
- def `valid_tickers` L53
- def `apply_trend_items` L57
- def `_update_trend_percentages` L71
- def `_last_close` L80
- def `_record_snapshot_mismatch` L89
- def `correct_snapshot_kline` L101
- def `can_backfill_turnover` L114
- def `fetch_emergency_detail` L127
- def `merge_emergency_details` L136
- def `_existing_needs_value` L155
- def `_merge_field` L159
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
