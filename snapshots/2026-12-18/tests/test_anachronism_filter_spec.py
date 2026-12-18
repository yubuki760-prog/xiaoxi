"""设定过滤：共享无环节点逐处保留，真实循环仍安全终止。"""
from typing import Any

from core.anachronism_filter import AnachronismFilter


def test_shared_noncyclic_object_is_not_treated_as_cycle():
    shared = {"detail": "手机"}
    spec = {"genre": "古代", "first": shared, "second": shared}
    filtered, items = AnachronismFilter.filter_spec(spec, "古代")
    assert filtered["first"] == {"detail": "[时代错位]"}
    assert filtered["second"] == {"detail": "[时代错位]"}
    assert len(items) == 2
    assert spec["first"]["detail"] == "手机"


def test_shared_list_and_tuple_are_filtered_in_each_location():
    shared_list = ["手机"]
    shared_tuple = ("电脑",)
    spec = {
        "genre": "古代",
        "list_a": shared_list, "list_b": shared_list,
        "tuple_a": shared_tuple, "tuple_b": shared_tuple,
    }
    filtered, _items = AnachronismFilter.filter_spec(spec, {"古代"})
    assert filtered["list_a"] == filtered["list_b"] == ["[时代错位]"]
    assert filtered["tuple_a"] == filtered["tuple_b"] == ("[时代错位]",)


def test_actual_cycle_is_still_replaced_without_recursion_error():
    spec: dict[str, Any] = {"genre": "古代", "child": {"text": "手机"}}
    child: dict[str, Any] = spec["child"]
    child["back_to_root"] = spec
    filtered, _items = AnachronismFilter.filter_spec(spec, "古代")
    assert filtered["child"]["text"] == "[时代错位]"
    assert filtered["child"]["back_to_root"] == {}
