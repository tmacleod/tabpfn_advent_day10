"""Free tests: no TabPFN tokens, no language model.   python -m pytest -q tests"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.update(POUR_ENGINE="free", POUR_CACHE=tempfile.mkdtemp())
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import evaluate  # noqa: E402
from pour import core, engine  # noqa: E402

MIX = dict(cement_kg=250, slag_kg=100, fly_ash_kg=0, water_kg=185, superplasticizer_kg=5, gravel_kg=980, sand_kg=800, age_days=3)


def test_good_table_passes_and_broken_one_fails():
    assert core.self_test("concrete.csv", "strength_mpa")["verdict"] == "CAN PREDICT"
    assert core.self_test("concrete_oops.csv", "strength_mpa")["verdict"] == "GUESSING"


def test_the_broken_sheet_only_moved_one_column():
    a, b = (pd.read_csv(ROOT / "data" / f) for f in ("concrete.csv", "concrete_oops.csv"))
    assert a.drop(columns="strength_mpa").equals(b.drop(columns="strength_mpa"))
    assert sorted(a.strength_mpa) == sorted(b.strength_mpa) and (a.strength_mpa != b.strength_mpa).mean() > .95


def test_predict_refuses_when_the_self_test_fails():
    r = core.predict("concrete_oops.csv", "strength_mpa", [MIX], threshold=20)
    assert "refused" in r and "predictions" not in r


def test_predict_asks_for_missing_values():
    assert set(core.predict("concrete.csv", "strength_mpa", [{"cement_kg": 350}])["ask_the_user_for"]) == set(MIX) - {"cement_kg"}
    assert "ask_the_user_for" in core.predict("concrete.csv", "strength_mpa", [])


def test_predict_refuses_out_of_range():
    assert "age_days" in core.predict("concrete.csv", "strength_mpa", [{**MIX, "age_days": 3650}])["problems"][0]


def test_forecast_has_a_range_odds_and_reasons():
    r = core.predict("concrete.csv", "strength_mpa", [MIX], threshold=20)
    p = r["predictions"][0]
    assert p["range_80_percent"][0] <= p["best_guess"] <= p["range_80_percent"][1] and p["odds_of_reaching_20"].endswith("%")
    assert len(r["what_moved_the_first_one"]) == 3


def test_same_mix_at_other_ages_is_hidden_together():
    s = core.setup("concrete.csv", "strength_mpa")
    assert s["varies"] == "age_days" and "sample" in s["left_out"]
    assert pd.Series(s["group"]).groupby(s["X"].drop(columns="age_days").astype(str).agg("|".join, axis=1)).nunique().max() == 1


def test_lookup_is_read_only_and_cannot_open_files():
    assert core.lookup("concrete.csv", "select count(*) as n from t")["result"] == [{"n": 1030}]
    for bad in ("drop table t", "select * from read_csv('/etc/passwd')"):
        with pytest.raises(Exception):
            core.lookup("concrete.csv", bad)


def test_fit_check():
    X = pd.DataFrame({"a": np.arange(60)})
    assert not engine.fit_check(X, np.arange(60), False)
    assert engine.fit_check(X, [str(i) for i in range(60)], True)      # 60 classes
    assert engine.fit_check(X[:10], np.arange(10), False)              # too few rows
    assert engine.fit_check(X, np.zeros(60), False)                    # nothing to predict


@pytest.mark.parametrize("answer,truth,ok", [("About 36.7 MPa", 36.7486, True), ("37 MPa", 36.7486, True), ("1,030 samples", 1030, True),
                                             ("about 40", 36.7486, False), ("0.43", .4267, True), ("0", .4267, False), ("K scratch (K_Scatch)", "K_Scatch", True)])
def test_right_number(answer, truth, ok):
    assert evaluate.right_number(answer, truth) == ok


@pytest.mark.parametrize("name", ["gate", "haiku_all"])
def test_saved_answers_still_score_60(name):
    rs = json.loads((ROOT / "results" / f"answers_{name}.json").read_text())
    assert len(rs) == 60 and not [r["id"] for r in rs if evaluate.score(r)]
    fs = [r for r in rs if evaluate.QUESTIONS[r["id"] - 1]["routes"] == ["predict"]]
    assert len(fs) == 12 and all(map(evaluate.right_inputs, fs))


@pytest.mark.parametrize("model,without", [("haiku", 36), ("sonnet", 14)])
def test_comparison_counts_in_the_readme(model, without):
    """The README, the page and the film all quote these."""
    def forecasts(*names):
        rs = [r for n in names for r in json.loads((ROOT / "results" / f"answers_{n}.json").read_text())]
        assert len(rs) == 39
        return sum(r["route"] == "predict" for r in rs)
    assert forecasts(f"{model}_no_gate", f"steel_{model}_no_gate") == without
    assert forecasts(f"{model}_gate", f"steel_{model}_gate") == 0
    assert forecasts(f"{model}_asked") == dict(haiku=1, sonnet=0)[model]


def test_number_codes_are_classes_and_it_asks_when_unsure(tmp_path):
    d = pd.read_csv(ROOT / "data" / "steel_plates.csv")
    names = sorted(d.fault.unique())
    d["fault"] = d.fault.map({n: i + 1 for i, n in enumerate(names)})
    d.to_csv(f := tmp_path / "codes.csv", index=False)
    with pytest.raises(ValueError, match="kind="):
        core.setup(f, "fault")
    r = core.predict(f, "fault", [d.drop(columns=["fault", "plate"]).iloc[0].to_dict()], kind="category")
    assert r["predictions"][0]["most_likely"] in list("1234567")


def test_a_category_never_seen_is_refused_and_a_tiny_table_does_not_fit(tmp_path):
    n = np.arange(200)
    d = pd.DataFrame(dict(a=n % 17, b=n % 5, shop=np.where(n % 2, "north", "south"), y=(n % 17) * 2.5 + n % 5 + n / 1000))
    d.to_csv(f := tmp_path / "t.csv", index=False)
    assert "never appears" in core.predict(f, "y", [dict(a=3, b=2, shop="west")])["problems"][0]
    d.head(30).to_csv(g := tmp_path / "small.csv", index=False)
    r = core.predict(g, "y", [dict(a=3, b=2, shop="north")])
    assert r["route"] == "decline" and "fit" in r["refused"]


def test_an_empty_column_is_not_a_date():
    assert not core.is_date(pd.Series([None, None], dtype=object))
