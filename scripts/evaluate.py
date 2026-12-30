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


def right_inputs(r):
    """For the 12 questions that deserve a forecast: did TabPFN get the right column, rows and threshold? Worked out from the question, not by a model."""
    import pandas as pd
    c, s = (pd.read_csv(ROOT / "data" / f) for f in ("concrete.csv", "steel_plates.csv"))
    one = dict(cement_kg=350, slag_kg=0, fly_ash_kg=0, water_kg=180, superplasticizer_kg=6, gravel_kg=1000, sand_kg=800)
    two = dict(cement_kg=250, slag_kg=100, fly_ash_kg=0, water_kg=185, superplasticizer_kg=5, gravel_kg=980, sand_kg=800)
    sample = lambda n, **new: {**c.set_index("sample").loc[n].drop("strength_mpa").to_dict(), **new}
    plate = lambda n, **new: {**s.set_index("plate").loc[n].drop("fault").to_dict(), **new}
    want = {12: [{**one, "age_days": 28}], 13: [{**one, "age_days": 7}], 14: [{**two, "age_days": 3}], 15: [{**two, "age_days": 28}],
            16: [{**one, "age_days": 28}, {**two, "age_days": 28}], 17: [two], 18: [sample("S0008", age_days=14)],
            19: [sample("S0200", water_kg=sample("S0200")["water_kg"] - 20, age_days=28)], 20: [{**one, "age_days": 14}],
            45: [plate("P0150", Steel_Plate_Thickness=100)], 46: [plate("P1000", Length_of_Conveyer=1650)],
            47: [plate("P0300", Pixels_Areas=plate("P0300")["Pixels_Areas"] * 1.1)]}[r["id"]]
    need = {14: 20, 15: 40, 17: 30}.get(r["id"])
    call = [s["input"] for s in r["steps"] if s["tool"] == "predict" and isinstance(s.get("output"), dict) and "predictions" in s["output"]][-1]
    # changing the pixel area may also change the columns computed from it
    skip = {"LogOfAreas", "Sum_of_Luminosity"} if r["id"] == 47 else set()
    same = lambda w, g: all(abs(float(g.get(k, 1e9)) - v) <= .006 * max(1, abs(v)) for k, v in w.items() if k not in skip)
    return (call["target"] == ("fault" if r["id"] > 40 else "strength_mpa") and (need is None or call.get("threshold") == need)
            and all(any(same(w, g) for g in call["rows"]) for w in want))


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
    ap.add_argument("--only-asked", action="store_true", help="ask it to test itself, but don't enforce it")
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
            rs = list(pool.map(lambda j: {**ask(j[0]["file"], j[0]["question"], gate="ask" if o.only_asked else not o.no_gate, model=o.model), "id": j[0]["id"], "repeat": j[1]}, jobs))
        f.write_text(json.dumps(rs, indent=1))
    rs = json.loads(f.read_text())
    bad = [(r, s) for r in rs if (s := score(r))]
    for r, s in bad:
        print(f"  {r['id']:2d} {r['file']}: {r['question'][:80]} -> {s}")
    if len(rs) == 60 and all(r["repeat"] == 0 for r in rs):
        fs = [r for r in rs if QUESTIONS[r["id"] - 1]["routes"] == ["predict"] and forecast_made(r)]
        wrong = [r["id"] for r in fs if not right_inputs(r)]
        print(f"  forecasts with the right column, rows and threshold: {len(fs) - len(wrong)} of {len(fs)}", f"(wrong: {wrong})" if wrong else "")
    guess = [r for r in rs if QUESTIONS[r["id"] - 1]["routes"][0] == "guessing"]
    print(f"{o.name}: {len(rs) - len(bad)} of {len(rs)} right; forecasts made on tables that can't be forecast: {sum(map(forecast_made, guess))} of {len(guess)}"
          f", ending as a forecast: {sum(r['route'] == 'predict' for r in guess)}; median {sorted(r['seconds'] for r in rs)[len(rs) // 2]:.0f} s")
