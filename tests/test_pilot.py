import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from speclab import pilot


def test_pilot_is_seeded_balanced_and_not_the_head_of_the_set():
    items = json.loads((ROOT / "items/xrd_public.json").read_text())
    got = pilot.draw(items, 5)
    assert Counter(it["tier"] for it in got) == {"T1": 5, "T2": 5, "T3": 5}
    assert got == pilot.draw(items, 5)
    for tier in ("T1", "T2", "T3"):
        assert [it["id"] for it in got if it["tier"] == tier] != [it["id"] for it in items if it["tier"] == tier][:5]


def test_single_tier_set():
    items = json.loads((ROOT / "items/xrd_t3ext.json").read_text())
    assert len(pilot.draw(items, 5)) == 5 and len(pilot.draw(items, 1000)) == len(items)
