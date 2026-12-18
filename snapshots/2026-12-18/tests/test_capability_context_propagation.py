"""能力中枢上下文传播：只调用真实接收契约，不臆造模块方法。"""

from core.capability_association_hub import CapabilityAssociationHub


class Receiver:
    def __init__(self):
        self.received = []

    def receive_context(self, **payload):
        self.received.append(payload)
        return {"accepted": True}


class NoReceiver:
    pass


def _registered(hub, name, instance):
    hub.register_module(name, instance, [], [], ["context"], ["context"])


def test_propagate_context_delivers_to_registered_receiver_and_reports_skipped():
    hub = CapabilityAssociationHub()
    receiver = Receiver()
    _registered(hub, "quality_inspector", receiver)
    _registered(hub, "progress_tracker", NoReceiver())

    result = hub.propagate_context(
        context_type="chapter_generated",
        context_data={"chapter_num": 3, "content_summary": "摘要"},
        source_module="chapter_generator",
        target_modules=["quality_inspector", "progress_tracker", "missing"],
    )

    assert result["ok"] is True
    assert result["delivered"] == ["quality_inspector"]
    assert result["skipped"] == ["progress_tracker", "missing"]
    assert receiver.received == [{
        "context_type": "chapter_generated",
        "context_data": {"chapter_num": 3, "content_summary": "摘要"},
        "source_module": "chapter_generator",
    }]


def test_propagate_context_isolates_receiver_failure():
    class BrokenReceiver(Receiver):
        def receive_context(self, **payload):
            raise RuntimeError("boom")

    hub = CapabilityAssociationHub()
    receiver = BrokenReceiver()
    _registered(hub, "quality_inspector", receiver)
    assert hub.get_module_info("quality_inspector") is not None

    result = hub.propagate_context(
        context_type="chapter_generated", context_data={},
        source_module="chapter_generator", target_modules=["quality_inspector"],
    )

    assert result["ok"] is False
    assert result["failed"] == ["quality_inspector"]
