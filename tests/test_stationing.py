import pytest

from takeoff.stationing import Alignment, format_station, parse_station


@pytest.mark.parametrize("m,text", [
    (10250.0, "10+250.000"),
    (0.0, "0+000.000"),
    (999.9996, "1+000.000"),  # rounds to the millimetre before splitting
    (12.3456, "0+012.346"),
    (-35.5, "-0+035.500"),
])
def test_format(m, text):
    assert format_station(m) == text


@pytest.mark.parametrize("text,m", [("10+250.000", 10250.0), ("10+000", 10000.0), ("0+5.5", 5.5), ("10250", 10250.0)])
def test_parse(text, m):
    assert parse_station(text) == m


def test_parse_rejects_bad_metres():
    with pytest.raises(ValueError):
        parse_station("1+1000")


def test_round_trip():
    for m in (0.0, 0.001, 999.999, 10250.125, 123456.789):
        assert parse_station(format_station(m)) == pytest.approx(m)


def test_locate_on_bent_alignment():
    al = Alignment([(0, 0), (100, 0), (100, 50)], start=10000)
    assert al.length == 150
    assert al.locate((40, 3)) == pytest.approx((10040, 3))
    assert al.locate((102, 20)) == pytest.approx((10120, 2))
