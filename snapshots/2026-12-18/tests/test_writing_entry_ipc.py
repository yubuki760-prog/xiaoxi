"""托盘写作中心 IPC：请求、一次性消费、过期与非法内容。"""
from __future__ import annotations

import json
import time

from core.writing_entry_ipc import consume_writing_center_request, request_writing_center


def test_request_is_consumed_once(tmp_path):
    payload = request_writing_center(tmp_path)
    assert payload["action"] == "open_writing_center"
    consumed = consume_writing_center_request(tmp_path)
    assert consumed["request_id"] == payload["request_id"]
    assert consume_writing_center_request(tmp_path) is None


def test_resume_flag_is_explicit_and_invalid_type_is_rejected(tmp_path):
    payload = request_writing_center(tmp_path, resume=True)
    assert payload["resume"] is True
    assert consume_writing_center_request(tmp_path)["resume"] is True
    path = tmp_path / "data" / "runtime" / "writing_center_ipc.json"
    path.write_text(json.dumps({
        "action": "open_writing_center", "requested_at": time.time(), "resume": "yes",
    }), encoding="utf-8")
    assert consume_writing_center_request(tmp_path) is None


def test_expired_and_invalid_requests_are_not_executed(tmp_path):
    path = tmp_path / "data" / "runtime" / "writing_center_ipc.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({
        "action": "open_writing_center", "requested_at": time.time() - 999,
    }), encoding="utf-8")
    assert consume_writing_center_request(tmp_path) is None
    path.write_text("{bad json", encoding="utf-8")
    assert consume_writing_center_request(tmp_path) is None
    path.write_text(json.dumps({"action": "writing.full", "requested_at": time.time()}), encoding="utf-8")
    assert consume_writing_center_request(tmp_path) is None


def test_request_replaced_after_claim_is_not_misdelivered(tmp_path, monkeypatch):
    import core.writing_entry_ipc as ipc

    first = request_writing_center(tmp_path)
    produced = {}
    original_replace = ipc.os.replace
    claimed = False

    def replace_then_add_new_request(src, dst):
        nonlocal claimed
        original_replace(src, dst)
        if str(dst).endswith(".claimed") and not claimed:
            claimed = True
            produced.update(request_writing_center(tmp_path, resume=True))

    monkeypatch.setattr(ipc.os, "replace", replace_then_add_new_request)
    consumed = consume_writing_center_request(tmp_path)
    assert consumed["request_id"] == first["request_id"]
    # 认领后生产的新请求仍留在正式路径，下一次消费可读取，不被本次误删。
    assert consume_writing_center_request(tmp_path)["request_id"] == produced["request_id"]


def test_real_concurrent_consumers_execute_at_most_once(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    payload = request_writing_center(tmp_path)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda _: consume_writing_center_request(tmp_path), range(2),
        ))
    delivered = [item["request_id"] for item in results if item]
    assert delivered == [payload["request_id"]]


def test_repeated_concurrent_claim_never_loses_request(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    for round_no in range(20):
        root = tmp_path / f"round-{round_no}"
        payload = request_writing_center(root)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda _, request_root=root: consume_writing_center_request(request_root), range(2),
            ))
        delivered = [item["request_id"] for item in results if item]
        assert delivered == [payload["request_id"]], (round_no, results)
