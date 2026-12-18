from core.resource_lifecycle import (
    ResourceLifecycleManager,
    ResourceState,
    ResourceType,
)


class _AliveThread:
    def join(self, timeout=None):
        self.timeout = timeout

    def is_alive(self):
        return True


def _running_thread(manager, name="worker", critical=False):
    resource = manager.register_thread(
        name=name, target=lambda: None, critical=critical,
    )
    resource.instance = _AliveThread()
    resource.state = ResourceState.RUNNING
    return resource


def test_live_thread_timeout_is_not_reported_stopped():
    manager = ResourceLifecycleManager()
    resource = _running_thread(manager)

    assert manager.stop("worker", timeout=0.01) is False
    assert resource.state is ResourceState.STOPPING


def test_shutdown_all_does_not_count_live_thread_as_stopped():
    manager = ResourceLifecycleManager()
    _running_thread(manager)

    assert manager.shutdown_all(timeout=0.02) == 0
    assert manager.list_running() == []
    assert manager.get("worker").state is ResourceState.STOPPING


def test_stopped_thread_returns_true_and_marks_stopped():
    class _FinishedThread(_AliveThread):
        def is_alive(self):
            return False

    manager = ResourceLifecycleManager()
    resource = _running_thread(manager)
    resource.instance = _FinishedThread()

    assert manager.stop("worker") is True
    assert resource.state is ResourceState.STOPPED


def test_non_thread_process_type_is_unchanged():
    manager = ResourceLifecycleManager()
    resource = manager.register_custom("custom", ResourceType.CONNECTION)

    assert manager.stop("custom") is True
    assert resource.state is ResourceState.CREATED
