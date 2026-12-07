"""Trace audit of the stored Opus 5.5 XRD runs (public set): error taxonomy, search depth,
calibration. Exploratory: run after the fact, not registered. Its hypotheses are registered for
the next runs (P60 onwards). No model call; reads results/xrd/<run>/ and the public answers.

  python scripts/trace_audit.py [run_dir ...]      writes results/xrd/trace_audit.json
"""
import json, re, statistics as st, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RUNS = ["claude-opus-5-5_armA_batch_public_run1", "claude-opus-5-5_armB_batch_public_run1",
                "claude-opus-5-5_armB2_batch_public_run1"]
EARLY_STOP = re.compile(r"(didn't|did not|haven't|have not|not)\s+(simulate|check|examine|test)", re.I)


def records(run_dir: Path):
    sub = run_dir / "state" if (run_dir / "state").exists() else run_dir / "raw"
    for f in sorted(sub.glob("*.json")):
        yield json.loads(f.read_text())


def examined(rec):
    """Candidate ids the model asked a tool about (simulate_pattern or fit_and_residual)."""
    seen = set()
    for m in rec.get("messages", []):
        if m["role"] != "assistant" or not isinstance(m["content"], list):
            continue
        for b in m["content"]:
            if b.get("type") == "tool_use":
                inp = b.get("input", {})
                if "candidate_id" in inp:
                    seen.add(inp["candidate_id"])
                seen.update(inp.get("candidate_ids", []))
    return seen


def t3_class(pred, ans):
    major, minor = ans["present"][0], ans["present"][1]
    if ans["weights"][1] > ans["weights"][0]:
        major, minor = minor, major
    p = set(pred)
    if p == {major, minor}: return "correct"
    if p == {major}: return "major only"
    if p == {minor}: return "minor only"
    if major in p: return "major + wrong second"
    if minor in p: return "minor + wrong second"
    return "both wrong"


def single_class(pred, ans):
    p, t = set(pred), set(ans["present"])
    if p == t: return "correct"
    if t <= p: return "right phase + spurious second"
    return "wrong phase"


def calibration(pairs, bins=(0, .5, .7, .8, .9, 1.01)):
    """pairs: (confidence, correct). Returns per-bin accuracy and the expected calibration error."""
    out, ece, n = [], 0.0, len(pairs)
    for lo, hi in zip(bins, bins[1:]):
        g = [(c, ok) for c, ok in pairs if lo <= c < hi]
        if not g: continue
        acc = sum(ok for _, ok in g) / len(g); conf = st.mean(c for c, _ in g)
        out.append({"bin": f"{lo:.1f}-{min(hi, 1):.1f}", "n": len(g), "mean_conf": round(conf, 3), "accuracy": round(acc, 3)})
        ece += len(g) / n * abs(acc - conf)
    return out, round(ece, 3)


def auroc(pairs):
    """Probability that a random correct answer carries a higher confidence than a random wrong one."""
    pos = [c for c, ok in pairs if ok]; neg = [c for c, ok in pairs if not ok]
    if not pos or not neg: return None
    s = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return round(s / (len(pos) * len(neg)), 3)


def audit(run: str, answers: dict):
    run_dir = ROOT / "results/xrd" / run
    rep = {"run": run, "tiers": {}, "t3": {"classes": {}, "by_minor_weight": {}}, "search": {}, "calibration": {}}
    pairs_all, pairs_t3 = [], []
    t3_rows = []
    for rec in records(run_dir):
        ans = answers[rec["id"]]; tier = ans["tier"]
        parsed = rec.get("parsed") or {}
        pred = parsed.get("present")
        tr = rep["tiers"].setdefault(tier, {"n": 0, "answered": 0, "classes": {}, "stop_reasons": {}})
        tr["n"] += 1
        sr = rec.get("stop_reason") or "none"; tr["stop_reasons"][sr] = tr["stop_reasons"].get(sr, 0) + 1
        if not pred:
            continue
        tr["answered"] += 1
        cls = t3_class(pred, ans) if tier == "T3" else single_class(pred, ans)
        tr["classes"][cls] = tr["classes"].get(cls, 0) + 1
        conf = parsed.get("confidence")
        if isinstance(conf, (int, float)):
            pairs_all.append((float(conf), cls == "correct"))
            if tier == "T3": pairs_t3.append((float(conf), cls == "correct"))
        if tier == "T3":
            seen = examined(rec)
            minor = ans["present"][1] if ans["weights"][1] <= ans["weights"][0] else ans["present"][0]
            t3_rows.append({"id": rec["id"], "cls": cls, "minor_w": min(ans["weights"]), "n_examined": len(seen),
                            "minor_examined": minor in seen, "conf": conf, "says_not_checked": bool(EARLY_STOP.search(rec.get("final_text", "")))})
    for r in t3_rows:
        rep["t3"]["classes"][r["cls"]] = rep["t3"]["classes"].get(r["cls"], 0) + 1
        band = "<0.15" if r["minor_w"] < 0.15 else ("0.15-0.25" if r["minor_w"] < 0.25 else ">=0.25")
        b = rep["t3"]["by_minor_weight"].setdefault(band, {"n": 0, "correct": 0}); b["n"] += 1; b["correct"] += r["cls"] == "correct"
    if any(r["n_examined"] for r in t3_rows):
        for ok in (True, False):
            g = [r for r in t3_rows if (r["cls"] == "correct") == ok]
            if not g: continue
            rep["search"]["correct" if ok else "wrong"] = {
                "n": len(g), "median_candidates_examined": st.median(r["n_examined"] for r in g),
                "examined_all_nine": sum(r["n_examined"] >= 9 for r in g),
                "minor_phase_examined": sum(r["minor_examined"] for r in g),
                "final_text_says_some_not_checked": sum(r["says_not_checked"] for r in g)}
        wrong = [r for r in t3_rows if r["cls"] != "correct"]
        rep["search"]["wrong_with_minor_never_examined"] = sum(not r["minor_examined"] for r in wrong)
    for name, pairs in (("all", pairs_all), ("T3", pairs_t3)):
        bins, ece = calibration(pairs)
        rep["calibration"][name] = {"n": len(pairs), "bins": bins, "ece": ece, "auroc": auroc(pairs),
                                    "median_conf_correct": st.median([c for c, ok in pairs if ok]) if any(ok for _, ok in pairs) else None,
                                    "median_conf_wrong": st.median([c for c, ok in pairs if not ok]) if any(not ok for _, ok in pairs) else None,
                                    "wrong_at_conf_ge_0.8": sum(1 for c, ok in pairs if not ok and c >= 0.8)}
    rep["t3"]["rows"] = t3_rows
    return rep


def main():
    runs = sys.argv[1:] or DEFAULT_RUNS
    answers = json.loads((ROOT / "items/xrd_public_answers.json").read_text())
    ext = ROOT / "items/xrd_t3ext_answers.json"
    if ext.exists():
        answers |= json.loads(ext.read_text())
    out = [audit(r, answers) for r in runs]
    (ROOT / "results/xrd/trace_audit.json").write_text(json.dumps(out, indent=1))
    for rep in out:
        print(f"\n== {rep['run']}")
        for t, d in sorted(rep["tiers"].items()):
            print(f"  {t}: answered {d['answered']}/{d['n']} classes {d['classes']} stops {d['stop_reasons']}")
        print("  T3 by minor weight:", rep["t3"]["by_minor_weight"])
        print("  search:", {k: v for k, v in rep["search"].items()})
        for k, v in rep["calibration"].items():
            print(f"  calibration {k}: n {v['n']} ece {v['ece']} auroc {v['auroc']} med conf right {v['median_conf_correct']} wrong {v['median_conf_wrong']} wrong@>=0.8 {v['wrong_at_conf_ge_0.8']}")
            for b in v["bins"]: print("     ", b)


if __name__ == "__main__":
    main()
