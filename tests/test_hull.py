import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from speclab import hull


def _e(jid, formula, elements, ef, nat):
    return {"jid": jid, "formula": formula, "elements": tuple(elements), "formation_energy_peratom": ef, "nat": nat}


def test_each_entry_list_gets_its_own_hull():
    x = _e("a", "MgO", ("Mg", "O"), -2.0, 2)
    alone = [x]
    with_lower = [x, _e("b", "MgO", ("Mg", "O"), -3.0, 2)]
    assert hull.e_above_hull(alone, x) == pytest.approx(0.0)
    assert hull.e_above_hull(with_lower, x) == pytest.approx(1.0)
    assert hull.e_above_hull(alone, x) == pytest.approx(0.0)
