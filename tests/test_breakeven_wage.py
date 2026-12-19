import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from breakeven_wage_draws import breakeven  # noqa: E402


def test_zero_crossing_of_line():
    # cost 4 at +2.6 and -12 at +5: zero at 2.6 + 4 * 2.4 / 16 = 3.2
    assert breakeven((2.6, 5.0), (4.0, -12.0)) == pytest.approx(3.2)


def test_flat_line_raises():
    with pytest.raises(ValueError):
        breakeven((2.6, 5.0), (1.0, 1.0))
