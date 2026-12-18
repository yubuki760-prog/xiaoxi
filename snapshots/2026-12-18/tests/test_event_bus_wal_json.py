# -*- coding: utf-8 -*-
"""增强事件总线 WAL/DLQ 的 JSON 持久化回归。"""
import json

import core.enhanced_event_bus as _eeb_mod
from core.freeform_task_models import FreeformTask, TaskResult, TaskType


def test_enhanced_wal_and_dlq_persist_nested_task_dataclasses(tmp_path):
    """Enum/dataclass 载荷不得让 WAL 与 DLQ 记录静默丢失。"""
    persistence_dir = tmp_path / "json_wal"
    persistence_dir.mkdir(parents=True)
    bus = _eeb_mod.EnhancedEventBus(
        persistence_dir=persistence_dir, async_delivery=False,
    )
    task = FreeformTask(task_id="wal-task", task_type=TaskType.CONTINUATION)
    result = TaskResult(task_id=task.task_id, generated_content="正文")
    event_data = {"event_name": "freeform.completed", "task": task, "result": result}
    try:
        bus._write_event_wal(event_data)
        bus._write_dlq_wal({"entry_id": "dlq-1", "event": event_data})

        wal_record = json.loads(
            (persistence_dir / "event_bus.wal").read_text(encoding="utf-8").splitlines()[-1]
        )
        dlq_record = json.loads(
            (persistence_dir / "event_bus_dlq.wal").read_text(encoding="utf-8").splitlines()[-1]
        )
        assert wal_record["task"]["task_type"] == "continuation"
        assert wal_record["result"]["generated_content"] == "正文"
        assert dlq_record["event"]["task"]["task_id"] == "wal-task"
    finally:
        bus.shutdown(wait=False)
