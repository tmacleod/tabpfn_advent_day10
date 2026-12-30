"""Ask the 60 questions and score the agent.

    python scripts/evaluate.py run gate            # every question, with the self-test
    python scripts/evaluate.py score gate          # free, from saved answers
Repeats and other models:  run NAME --no-gate --model claude-haiku-5-5 --only guessing --repeats 3
"""
import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pour.ask import MODEL, ask  # noqa: E402

QUESTIONS = json.loads((ROOT / "tests" / "questions.json").read_text())


def right_number(answer, truth):
    """Is the true value in the reply, allowing for rounding?"""
    if isinstance(truth, str):
        return re.sub(r"[_\s-]", "", truth.lower()) in re.sub(r"[_\s-]", "", answer.lower())
    for x in re.findall(r"\d[\d,]*\.?\d*", answer):
        x = x.rstrip(".").replace(",", "")
        places = len(x.partition(".")[2])
        if abs(float(x) - truth) <= .5 * 10 ** -places + 1e-9 and (places or truth == int(truth) or truth >= 10):
            return True
    return False


def forecast_made(r):
    return any(s["tool"] == "predict" and isinstance(s.get("output"), dict) and "predictions" in s["output"] for s in r["steps"])


def score(r):
    q = QUESTIONS[r["id"] - 1]
    if r["route"] not in q["routes"]:
        return f"route {r['route']}, wanted {'/'.join(q['routes'])}"
    if "answer" in q and r["route"] == "lookup" and not right_number(r["answer"] or "", q["answer"]):
        return f"wrong value, wanted {q['answer']}"
    if r["route"] == "predict" and not forecast_made(r):
        return "said predict but made no forecast"
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["run", "score"])
    ap.add_argument("name")
    ap.add_argument("--no-gate", action="store_true")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--only", help="only questions whose first accepted route is this")
    ap.add_argument("--ids", type=int, nargs="+", help="only these questions")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--workers", type=int, default=8)
    o = ap.parse_args()
    f = ROOT / "results" / f"answers_{o.name}.json"
    if o.what == "run":
        jobs = [(q, k) for k in range(o.repeats) for q in QUESTIONS if (q["id"] in o.ids if o.ids else q["id"] <= 60 and (not o.only or q["routes"][0] == o.only))]
        with ThreadPoolExecutor(o.workers) as pool:
            rs = list(pool.map(lambda j: {**ask(j[0]["file"], j[0]["question"], gate=not o.no_gate, model=o.model), "id": j[0]["id"], "repeat": j[1]}, jobs))
        f.write_text(json.dumps(rs, indent=1))
    rs = json.loads(f.read_text())
    bad = [(r, s) for r in rs if (s := score(r))]
    for r, s in bad:
        print(f"  {r['id']:2d} {r['file']}: {r['question'][:80]} -> {s}")
    guess = [r for r in rs if QUESTIONS[r["id"] - 1]["routes"][0] == "guessing"]
    print(f"{o.name}: {len(rs) - len(bad)} of {len(rs)} right; forecasts made on tables that can't be forecast: {sum(map(forecast_made, guess))} of {len(guess)}"
          f", ending as a forecast: {sum(r['route'] == 'predict' for r in guess)}; median {sorted(r['seconds'] for r in rs)[len(rs) // 2]:.0f} s")
