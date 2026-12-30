"""Collect saved answers into docs/data.js for the demo page. Free.   python scripts/make_demo.py"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pour import core  # noqa: E402

TABLES = [("concrete.csv", "Lab sheet", "1,030 concrete samples"), ("concrete_oops.csv", "Same sheet, after an accident", "someone sorted one column without the others"),
          ("steel_plates.csv", "Steel plates", "1,941 faulty plates"), ("steel_oops.csv", "Steel plates, after the same accident", "the fault column was sorted by itself"),
          ("powerball.csv", "Powerball", "1,449 lottery draws")]


SHOWN = [["sample", "cement_kg", "water_kg", "age_days", "strength_mpa"], ["plate", "Pixels_Areas", "Steel_Plate_Thickness", "fault"],
         ["draw_date", "weekday", "red_ball_1_draws_ago", "red_ball"]]


def trim(r):
    """What the page needs from one saved answer."""
    out = {k: r[k] for k in ("id", "file", "question", "route", "why", "answer", "seconds", "model")}
    for s in r["steps"]:
        o = s.get("output")
        if s["tool"] == "look_up":
            out["sql"] = s["input"].get("sql")
        if s["tool"] in ("predict", "test_yourself") and isinstance(o, dict):
            t = o.get("self_test") or (o if "verdict" in o else None)
            if t and "better_than_a_dumb_guess_by" in t:
                full = core.self_test(r["file"], s["input"]["target"], s["input"].get("about_the_future", False), s["input"].get("leave_out") or ())
                out["test"] = {k: full[k] for k in ("verdict", "skill", "typical_miss", "dumb_guess_misses_by", "right", "dumb_guess_right", "how", "rows_tested") if k in full}
            if "predictions" in o:
                out["predictions"] = [{k: v for k, v in p.items() if k not in ("closest_measured_rows", "row")} for p in o["predictions"]]
                out["threshold"] = s["input"].get("threshold")
            if "problems" in o:
                out["problems"] = o["problems"]
    return out


def saved(name, ids=None):
    f = ROOT / "results" / f"answers_{name}.json"
    return {r["id"]: trim(r) for r in json.loads(f.read_text()) if r["repeat"] == 0 and (not ids or r["id"] in ids)} if f.exists() else {}


if __name__ == "__main__":
    on = {**saved("haiku_all"), **saved("steel_haiku_gate")}  # one language model throughout, so the switch changes only the self-test
    off = {**saved("haiku_no_gate"), **saved("steel_haiku_no_gate")}
    tables = []
    for file, name, note in TABLES:
        d = pd.read_csv(ROOT / "data" / file)
        keep = next(k for k in SHOWN if set(k) <= set(d.columns))
        tables.append(dict(file=file, name=name, note=note, columns=keep, rows=d[keep].head(40).astype(object).values.tolist(), more=len(d.columns) - len(keep)))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "data.js").write_text("const DATA = " + json.dumps(dict(tables=tables, on=on, off=off), ensure_ascii=False) + ";\n")
    print(len(on), "answers with the self-test,", len(off), "without;", (ROOT / "docs" / "data.js").stat().st_size // 1024, "KB")
