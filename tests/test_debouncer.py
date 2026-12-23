import pytest


pytest.importorskip("PySide6")


def test_value_change_debouncer_coalesces_while_held(qtbot):
    from qdantic import ValueChangeDebouncer

    debouncer = ValueChangeDebouncer()
    emissions: list[str] = []
    debouncer.triggered.connect(lambda: emissions.append("emitted"))

    debouncer.hold()
    debouncer.trigger()
    debouncer.trigger()
    qtbot.wait(20)

    assert emissions == []

    debouncer.release()
    qtbot.waitUntil(lambda: emissions == ["emitted"], timeout=1000)


def test_value_change_debouncer_respects_debounce_interval(qtbot):
    from qdantic import ValueChangeDebouncer

    debouncer = ValueChangeDebouncer(debounce_ms=40)
    emissions: list[str] = []
    debouncer.triggered.connect(lambda: emissions.append("emitted"))

    debouncer.trigger()
    debouncer.trigger()
    qtbot.wait(10)

    assert emissions == []

    qtbot.waitUntil(lambda: emissions == ["emitted"], timeout=1000)
