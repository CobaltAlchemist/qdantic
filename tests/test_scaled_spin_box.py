import pytest

from qdantic.scaled_spin_box import ScaledSpinBox


@pytest.mark.parametrize(
    ("settings", "value", "text"),
    [
        ({}, 0.25, "0.25"),
        ({"unit": "W"}, 0.8, "0.8 W"),
        ({"unit": "m", "scale": "nano"}, 632.8e-9, "632.8 nm"),
        ({"unit": "W", "scale": "milli"}, 0.8, "800 mW"),
        ({"scale": "percent"}, 0.95, "95 %"),
        ({"unit": "%", "scale": "percent", "decimals": 1}, 0.95, "95.0 %"),
        ({"unit": "m^2", "scale": "micro", "conversion_factor": 1e-12}, 2.5e-12, "2.5 um^2"),
    ],
)
def test_text_is_scaled_and_value_is_not(qtbot, settings, value, text):
    box = ScaledSpinBox(**settings)
    qtbot.addWidget(box)

    box.setValue(value)
    assert box.value() == value
    assert box.text() == text

    box.setValue(0.0)
    box.setScaledValue(float(text.split()[0]))
    assert box.value() == pytest.approx(value)


def test_value_changed_emits_the_unscaled_value(qtbot):
    box = ScaledSpinBox(unit="m", scale="micro")
    qtbot.addWidget(box)
    values: list[float] = []
    box.valueChanged.connect(values.append)

    box.setScaledValue(250.0)

    assert values == [250e-6]


def test_explicit_step_is_in_the_displayed_unit(qtbot):
    box = ScaledSpinBox(unit="m", scale="milli", step=0.25)
    qtbot.addWidget(box)
    box.setValue(1.0e-3)

    box.stepBy(2)

    assert box.value() == 1.5e-3


def test_unknown_scale_is_rejected(qtbot):
    with pytest.raises(ValueError, match="Unsupported scale 'centi'"):
        ScaledSpinBox(scale="centi")
