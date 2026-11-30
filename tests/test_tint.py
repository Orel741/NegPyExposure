import pytest

from negpy.features.exposure.logic import kelvin_to_wb, tint_to_wb, wb_to_kelvin, wb_to_tint


@pytest.mark.parametrize("magenta,yellow", [(0.0, 0.0), (0.2, -0.1), (-0.3, 0.25)])
def test_tint_round_trips_and_keeps_temperature(magenta, yellow):
    kelvin = wb_to_kelvin(magenta, yellow)
    m2, y2 = tint_to_wb(0.3, magenta, yellow)
    assert wb_to_tint(m2, y2) == pytest.approx(0.3)
    assert wb_to_kelvin(m2, y2) == pytest.approx(kelvin)


def test_temperature_keeps_tint():
    m, y = tint_to_wb(-0.2, 0.0, 0.0)
    m2, y2 = kelvin_to_wb(4500.0, m, y)
    assert wb_to_tint(m2, y2) == pytest.approx(-0.2)


def test_positive_tint_adds_magenta():
    m, _y = tint_to_wb(0.5, 0.0, 0.0)
    assert m > 0
