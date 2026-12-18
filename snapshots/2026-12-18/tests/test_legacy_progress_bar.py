"""Progress values and Tk stage callbacks must remain bounded."""

from __future__ import annotations

from core.progress_bar import ConsoleProgressBar, TkProgressBar


class _Var:
    def __init__(self):
        self.value = None

    def __setitem__(self, _key, value):
        self.value = value


class _Label:
    def __init__(self):
        self.text = None

    def config(self, **kwargs):
        self.text = kwargs.get("text")


class _Root:
    def __init__(self):
        self.callbacks = []

    def after(self, _delay, callback):
        self.callbacks.append(callback)


def test_console_negative_delta_cannot_go_below_zero():
    bar = ConsoleProgressBar(total=10)
    bar.current = 2

    bar.update(delta=-5)

    assert bar.current == 0


def test_tk_stage_refresh_after_last_stage_does_not_raise():
    root = _Root()
    label = _Label()
    bar = TkProgressBar(root, _Var(), label, total=10, stages=["one"])
    bar.next_stage("one")
    bar.next_stage()
    bar.update(value=1)

    for callback in root.callbacks:
        callback()

    assert label.text is None


def test_tk_negative_delta_is_clamped():
    root = _Root()
    bar = TkProgressBar(root, _Var(), _Label(), total=10)
    bar.current = 1

    bar.update(delta=-5)

    assert bar.current == 0
