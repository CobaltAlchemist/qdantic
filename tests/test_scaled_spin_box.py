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
        ({"unit": "m^2", "scale": "micro"}, 2.5e-12, "2.5 um^2"),
        ({"unit": "m³", "scale": "centi"}, 3e-6, "3 cm³"),
        ({"unit": "m/s^2", "scale": "milli"}, 2.5e-3, "2.5 mm/s^2"),
        ({"unit": "Hz", "scale": "mega"}, 2.4e9, "2400 MHz"),
        ({"unit": "in", "scale": 0.0254}, 0.0508, "2 in"),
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
    box = ScaledSpinBox(unit="um", scale=1e-6)
    qtbot.addWidget(box)
    values: list[float] = []
    box.valueChanged.connect(values.append)

    box.setScaledValue(250.0)

    assert values == [250e-6]


def test_explicit_step_is_in_the_displayed_unit(qtbot):
    box = ScaledSpinBox(unit="mm", scale=1e-3, step=0.25)
    qtbot.addWidget(box)
    box.setValue(1.0e-3)

    box.stepBy(2)

    assert box.value() == 1.5e-3


def test_unknown_scale_is_rejected(qtbot):
    with pytest.raises(ValueError, match="Unknown scale 'mirco'"):
        ScaledSpinBox(scale="mirco")
