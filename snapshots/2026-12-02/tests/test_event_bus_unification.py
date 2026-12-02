# -*- coding: utf-8 -*-
"""回归护栏：事件总线统一桥（跨总线订阅不再静默失效）。

根因（架构层）：项目存在两套各自维护订阅表与投递的单例事件总线——
基础总线 core.event_bus.EventBus / get_event_bus()，
增强总线 core.enhanced_event_bus.EnhancedEventBus / get_enhanced_event_bus()。
两者互不相通，任何「在一条总线订阅、在另一条总线发布」的通信都会静默失效，
订阅者永不触发（异常被容错层吞掉，极难察觉）。

真实故障（小说生成全流程）：
- narrative_structure_engine 在基础总线订阅 chapter.generated，而发布方
  ai_controller 在增强总线发布 → 章后叙事结构分析永不触发；
- setting_version_tracker 在基础总线订阅 chapter.completed，而发布方在增强
  总线发布 → 设定稳定性重算永不触发。

本测试钉死统一桥（core/event_bus_bridge.py）：
1. 增强总线发布 → 基础总线订阅者必须收到（护栏本缺陷）；
2. 基础总线发布 → 增强总线订阅者必须收到；
3. 转发不得无限循环（计数稳定）；
4. 两套总线的发布入口必须显式接入转发（源码护栏，防未来回归时被摘除）。
"""
import inspect
import time

import core.enhanced_event_bus as _eeb_mod
import core.event_bus as _eb_mod


def test_enhanced_publish_reaches_basic_subscriber():
    """增强总线发布的事件，基础总线订阅者必须收到（修复前静默失效）。"""
    basic = _eb_mod.get_event_bus()
    enh = _eeb_mod.get_enhanced_event_bus()

    got = []

    def _on_event(**kwargs):
        got.append(kwargs)

    event_name = "_unify_test.enh_to_basic"
    basic.subscribe(event_name, _on_event)
    try:
        enh.publish(event_name, chapter_num=7, content="正文A", source="unify_test")
        deadline = time.time() + 3.0
        while not got and time.time() < deadline:
            time.sleep(0.05)
    finally:
        try:
            basic.unsubscribe(event_name, _on_event)
        except Exception:
            pass

    assert got, "增强总线发布的事件未转发到基础总线订阅者（跨总线订阅失效）"
    assert got[0].get("chapter_num") == 7
    assert got[0].get("content") == "正文A"


def test_basic_publish_reaches_enhanced_subscriber():
    """基础总线发布的事件，增强总线订阅者必须收到（修复前静默失效）。"""
    basic = _eb_mod.get_event_bus()
    enh = _eeb_mod.get_enhanced_event_bus()

    got = []

    def _on_event(**kwargs):
        got.append(kwargs)

    event_name = "_unify_test.basic_to_enh"
    enh.subscribe(event_name, _on_event)
    try:
        basic.publish(event_name, data={"chapter_num": 3}, source="unify_test")
        deadline = time.time() + 3.0
        while not got and time.time() < deadline:
            time.sleep(0.05)
    finally:
        try:
            enh.unsubscribe(event_name, _on_event)
        except Exception:
            pass

    assert got, "基础总线发布的事件未转发到增强总线订阅者（跨总线订阅失效）"
    assert got[0].get("chapter_num") == 3


def test_bridge_does_not_infinite_loop():
    """双向转发不得形成无限循环（计数应稳定为 1）。"""
    basic = _eb_mod.get_event_bus()
    enh = _eeb_mod.get_enhanced_event_bus()

    got = []

    def _on_event(**kwargs):
        got.append(kwargs)

    event_name = "_unify_test.no_loop"
    basic.subscribe(event_name, _on_event)
    try:
        enh.publish(event_name, n=1, source="unify_test")
        time.sleep(0.8)
        first = len(got)
        time.sleep(0.8)
        second = len(got)
    finally:
        try:
            basic.unsubscribe(event_name, _on_event)
        except Exception:
            pass

    assert first == 1, f"事件应恰好投递一次，实际 {first} 次"
    assert second == first, f"事件仍在重复投递（疑似无限循环）：{first} → {second}"


def test_publish_entries_are_wired_to_bridge():
    """源码护栏：两套总线的发布入口必须显式接入跨总线转发。"""
    basic_src = inspect.getsource(_eb_mod)
    assert "_forward_to_enhanced" in basic_src, (
        "基础总线发布入口未接入跨总线转发——增强总线订阅者将收不到基础总线事件"
    )
    enh_src = inspect.getsource(_eeb_mod)
    assert "_forward_to_basic" in enh_src, (
        "增强总线发布入口未接入跨总线转发——基础总线订阅者将收不到增强总线事件"
    )