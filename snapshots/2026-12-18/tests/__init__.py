"""tests 包标记。

目的：tests/ 与 test_50w/ 各有 conftest.py，混跑（pytest tests/ test_50w/）时
两者争抢 sys.modules["conftest"] 顶层名，导致 from conftest import 解析到错误
对象（ImportError）。包化后 pytest 以 "tests.conftest" 名加载本目录 conftest，
test_50w 保持非包顶层名 "conftest"，冲突消除。
"""
