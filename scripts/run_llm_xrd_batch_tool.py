"""Arm B (with the simulate_pattern tool) through the Message Batches API, one batch per round.

Each round submits every unfinished item's full conversation; replies that stop with tool_use get
their tool results appended and go into the next round. The message sequence per item is
identical to the synchronous runner, so results are comparable; the price is half.

  --set public|heldout|t3ext  --model claude-opus-5-5  --run N  --effort high  --poll 60  --max-rounds 14
State per item lives in results/xrd/<run>/state/<item>.json; rounds in rounds.json. Safe to
re-invoke: a round whose batch was submitted but not collected is collected, never resubmitted.

Tool-call limit (from 2026-12-07, the arm B2 lesson): an item that reaches --max-tool-calls gets
its tool results plus one instruction to answer, and one final round with tool_choice "none".
It is never closed inside a tool turn. Arm B public and held-out never reached the limit, so
those runs are unaffected.
"""
import argparse, json, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from speclab import xrd, llm, prompts
import anthropic

ap = argparse.ArgumentParser()
ap.add_argument("--set", default="public"); ap.add_argument("--run", type=int, default=1); ap.add_argument("--effort", default="high")
ap.add_argument("--poll", type=int, default=60); ap.add_argument("--max-rounds", type=int, default=14)
ap.add_argument("--model", default=llm.MODEL, choices=sorted(llm.PRICE)); ap.add_argument("--max-tool-calls", type=int, default=12)
ap.add_argument("--arm", default="B", choices=["B", "B2"], help="B: simulate_pattern only. B2: plus fit_and_residual")
ap.add_argument("--budget", type=float, default=40.0, help="hard stop in USD at batch price: no round is submitted once the running total exceeds it")
ap.add_argument("--pilot", type=int, default=0, help="run only the first N items of each tier (cost measurement before a full run); run name gets a _pilotN suffix")
ap.add_argument("--resume-errored", action="store_true", help="reopen items whose last round errored at the API (e.g. a spend cap) and continue them; their earlier rounds are kept")
a = ap.parse_args()
key = os.environ.get("SPECLAB_ANTHROPIC_KEY") or os.environ.get("ANTHROPIC_API_KEY")
if not key:
    sys.exit("no key: set SPECLAB_ANTHROPIC_KEY")
client = anthropic.Anthropic(api_key=key)
SETS = {"public": ("items/xrd_public.json", "items/xrd_public_answers.json"), "t3ext": ("items/xrd_t3ext.json", "items/xrd_t3ext_answers.json"),
        "heldout": ("data/heldout/xrd_heldout.json", "data/heldout/xrd_heldout_answers.json")}
items_path, ans_path = (Path(p) for p in SETS[a.set])
items = json.loads(items_path.read_text()); answers = json.loads(ans_path.read_text())
if a.pilot:
    keep = []
    for tier in ("T1", "T2", "T3"):
        keep += [it for it in items if it["tier"] == tier][: a.pilot]
    items = keep; answers = {k: v for k, v in answers.items() if k in {it["id"] for it in items}}
by_id = {it["id"]: it for it in items}
run_name = f"{a.model}_arm{a.arm}_batch_{a.set}_run{a.run}" + (f"_pilot{a.pilot}" if a.pilot else "")
PIN, POUT = llm.PRICE[a.model]
def spent_so_far(states):
    return sum(s["usage"]["input"] for s in states.values()) / 1e6 * PIN * 0.5 + sum(s["usage"]["output"] for s in states.values()) / 1e6 * POUT * 0.5
SYSTEM = prompts.SYSTEM_XRD_TOOL2 if a.arm == "B2" else prompts.SYSTEM_XRD_TOOL
TOOLS = [llm.TOOL, llm.TOOL_RESIDUAL] if a.arm == "B2" else [llm.TOOL]
out = Path("results/xrd") / run_name; (out / "state").mkdir(parents=True, exist_ok=True)
rounds_path = out / "rounds.json"
rounds = json.loads(rounds_path.read_text()) if rounds_path.exists() else []


def state_path(iid): return out / "state" / f"{iid}.json"


def load_state(it):
    p = state_path(it["id"])
    if p.exists():
        return json.loads(p.read_text())
    payload = xrd.prompt_payload(it) | {"id": it["id"]}
    return {"id": it["id"], "messages": [{"role": "user", "content": prompts.user_xrd(payload)}], "usage": {"input": 0, "output": 0},
            "tool_calls": 0, "rounds": 0, "done": False, "stop_reason": None, "final_text": "", "parsed": None, "error": None}


def save_state(s): state_path(s["id"]).write_text(json.dumps(s, indent=1, default=str))


def simulate(item, cid):
    import numpy as np
    from pymatgen.core import Structure
    c = next((c for c in item["candidates"] if c["id"] == cid), None)
    if c is None:
        return {"error": "unknown candidate id"}
    x, y = xrd.peaks(Structure.from_str(c["cif"], fmt="cif"))
    p = xrd.profile(x, y, fwhm=0.2); p = p / max(p.max(), 1e-9) * 100
    return {"candidate_id": cid, "intensity": np.round(p, 2).tolist()}


def finish(s, text):
    s["done"] = True; s["final_text"] = text; s["parsed"] = llm.parse(text)


states = {it["id"]: load_state(it) for it in items}
if a.resume_errored:
    n = 0
    for s_ in states.values():
        if s_["done"] and s_["error"]:
            s_["done"] = False; s_["parsed"] = None; s_["final_text"] = ""; s_.setdefault("errors_cleared", []).append(s_["error"]); s_["error"] = None; s_["rounds"] -= 1
            save_state(s_); n += 1
    print(f"reopened {n} errored items", file=sys.stderr)

# submit a round when nothing is open; collect the open round; repeat until every item is done
while True:
    open_rounds = [rd for rd in rounds if not rd["collected"]]
    if not open_rounds:
        pending = [s for s in states.values() if not s["done"]]
        if not pending or len(rounds) >= a.max_rounds:
            break
        if spent_so_far(states) > a.budget:
            print(f"BUDGET STOP: USD {spent_so_far(states):.2f} spent at batch price exceeds --budget {a.budget}; {len(pending)} items left unfinished", file=sys.stderr)
            (out / "BUDGET_STOP.txt").write_text(f"stopped before round {len(rounds)+1}: spent {spent_so_far(states):.2f} > budget {a.budget}; pending {len(pending)}\n")
            break
        reqs = [{"custom_id": s["id"], "params": {"model": a.model, "max_tokens": 16000, "system": SYSTEM, "output_config": {"effort": a.effort},
                                                 "tools": TOOLS, "messages": s["messages"]} | ({"tool_choice": {"type": "none"}} if s.get("final_turn") else {})}
                for s in pending]
        batch = client.messages.batches.create(requests=reqs)
        rounds.append({"round": len(rounds) + 1, "batch_id": batch.id, "n": len(reqs), "submitted_at": time.time(), "collected": False})
        rounds_path.write_text(json.dumps(rounds, indent=1))
        print(f"round {len(rounds)}: submitted {len(reqs)} items as {batch.id}", file=sys.stderr)
        continue
    rd = open_rounds[0]
    while True:
        b = client.messages.batches.retrieve(rd["batch_id"])
        print(f"round {rd['round']} {b.processing_status} {b.request_counts}", file=sys.stderr)
        if b.processing_status == "ended":
            break
        time.sleep(a.poll)
    for res in client.messages.batches.results(rd["batch_id"]):
        s = states[res.custom_id]; s["rounds"] += 1
        if res.result.type != "succeeded":
            s["error"] = str(getattr(res.result, "error", res.result))[:500]; finish(s, ""); save_state(s); continue
        m = res.result.message
        s["usage"]["input"] += m.usage.input_tokens; s["usage"]["output"] += m.usage.output_tokens; s["stop_reason"] = m.stop_reason
        content = [c.model_dump() for c in m.content]
        text = "".join(c.text for c in m.content if c.type == "text")
        if m.stop_reason == "tool_use" and not s.get("final_turn"):
            s["messages"].append({"role": "assistant", "content": content})
            results = []
            for c in m.content:
                if c.type == "tool_use":
                    s["tool_calls"] += 1
                    if c.name == "fit_and_residual":
                        tr = llm.fit_and_residual(by_id[s["id"]], list(c.input.get("candidate_ids", [])))
                    else:
                        tr = simulate(by_id[s["id"]], c.input.get("candidate_id", ""))
                    results.append({"type": "tool_result", "tool_use_id": c.id, "content": json.dumps(tr)})
            if s["tool_calls"] >= a.max_tool_calls:   # one last turn without tools, never a silent close
                results.append({"type": "text", "text": "Tool-call limit reached. Give your final answer now: the JSON line, no more tool calls."})
                s["final_turn"] = True
            s["messages"].append({"role": "user", "content": results})
        else:
            s["messages"].append({"role": "assistant", "content": content}); finish(s, text)
        save_state(s)
    rd["collected"] = True; rd["collected_at"] = time.time(); rounds_path.write_text(json.dumps(rounds, indent=1))

# summary
responses = {i: s["parsed"]["present"] for i, s in states.items() if s["parsed"]}
usage_in = sum(s["usage"]["input"] for s in states.values()); usage_out = sum(s["usage"]["output"] for s in states.values())
pin, pout = llm.PRICE[a.model]
import statistics
summary = {"run": run_name, "model": a.model, "effort": a.effort, "final_turns": sum(1 for s in states.values() if s.get("final_turn")), "items": len(items), "answered": len(responses), "api_errors": sum(1 for s in states.values() if s["error"]),
           "rounds": len(rounds), "tool_calls_median": statistics.median(s["tool_calls"] for s in states.values()), "tool_calls_max": max(s["tool_calls"] for s in states.values()),
           "output_tokens_median": statistics.median(s["usage"]["output"] for s in states.values()), "max_tokens_stops": sum(1 for s in states.values() if s["stop_reason"] == "max_tokens"),
           "usage": {"input": usage_in, "output": usage_out}, "cost_usd_batch_price": round((usage_in / 1e6 * pin + usage_out / 1e6 * pout) * 0.5, 2),
           "score": xrd.score(answers, responses)}
(out / "responses.json").write_text(json.dumps(responses, indent=1))
(out / "summary.json").write_text(json.dumps(summary, indent=1)); print(json.dumps(summary, indent=1))
