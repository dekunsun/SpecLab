"""Generate items/xrd_t3ext.json (+ answers): 60 two-phase (T3) items from the same pool and the
same generator as the public set, with a new seed. Registered 2026-12-07 (P66-P69) to narrow the
two-phase estimate, which rested on 40 public and 20 held-out items. Public like the public set:
never sent to a model before its registered run."""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from speclab import data, spec as specmod, xrd

SEED, N = 20261207, 60
sp = specmod.load("high_k_gate_dielectric")
data.download()
pool = [e for e in data.load() if specmod.composition_ok(sp, e.elements)[0] and specmod.stability_ok(sp, e.e_above_hull)]
cache = {}
def structure_of(e):
    if e.material_id not in cache:
        cache[e.material_id] = data.structure(e)
    return cache[e.material_id]

rng = random.Random(SEED)
items, answers = [], {}
for i in range(N):
    it, ans = xrd.make_item(i, "T3", pool, rng, structure_of)
    it["id"] = ans["id"] = f"xrd3x-{i:03d}"; ans["tier"] = "T3"
    items.append(it); answers[it["id"]] = ans
Path("items/xrd_t3ext.json").write_text(json.dumps(items))
Path("items/xrd_t3ext_answers.json").write_text(json.dumps(answers, indent=1))
w = sorted(min(a["weights"]) for a in answers.values())
print("pool", len(pool), "items", len(items), "minor weight < 0.15:", sum(x < 0.15 for x in w), "median minor weight", round(w[len(w)//2], 3))
print("items sha256:", xrd.sha256(items)); print("answers sha256:", xrd.sha256(answers))
