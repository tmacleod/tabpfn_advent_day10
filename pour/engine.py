"""The model behind the forecasts: TabPFN-4 over its API, or a free local stand-in (POUR_ENGINE=free)."""
import json
import os
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("POUR_CACHE", ROOT / "results" / "cache"))
GRID = [round(x, 2) for x in np.arange(.02, .99, .02)]
MAX_ROWS, MAX_COLUMNS, MAX_CLASSES = 50_000, 500, 10
BUDGET = int(os.environ.get("POUR_BUDGET", 800_000))   # tokens this folder may spend in total


def name():
    return "free" if os.environ.get("POUR_ENGINE") == "free" else "TabPFN-4"


def spent():
    f = CACHE / "ledger.jsonl"
    return sum(json.loads(x)["tokens"] for x in f.read_text().splitlines()) if f.exists() else 0


def fit_check(X, y, classify):
    """Does the table suit TabPFN? A list of problems, empty if it does."""
    bad = []
    if len(X) > MAX_ROWS:
        bad.append(f"{len(X):,} rows is over this agent's limit of {MAX_ROWS:,}")
    if X.shape[1] > MAX_COLUMNS:
        bad.append(f"{X.shape[1]} columns is over the limit of {MAX_COLUMNS}")
    if len(X) < 50:
        bad.append(f"only {len(X)} rows with a known answer; at least 50 are needed to test a forecast")
    if classify and pd.Series(y).nunique() > MAX_CLASSES:
        bad.append(f"{pd.Series(y).nunique()} different outcomes; TabPFN takes up to {MAX_CLASSES}")
    if pd.Series(y).nunique() < 2:
        bad.append("the answer is the same in every row, so there is nothing to predict")
    return bad


def forecast(Xa, ya, Xb, classify):
    """Classes: (class names, shares per row). Numbers: (GRID, quantiles per row)."""
    return (_free if name() == "free" else _tabpfn)(Xa, ya, Xb, classify)


def _tabpfn(Xa, ya, Xb, classify):
    from tabpfn_client import TabPFNClassifier, TabPFNRegressor, config
    from tabpfn_client.cost import estimate_cost
    quote = int(estimate_cost(Xa, Xb).estimated_cost)
    if spent() + quote > BUDGET:
        raise RuntimeError(f"stopped before spending: this needs {quote:,} tokens and {BUDGET - spent():,} are left in the budget")
    used = lambda: int(re.search(r"used (\d+)", config.get_api_usage()).group(1))
    before, t0 = used(), time.perf_counter()
    if classify:
        m = TabPFNClassifier(model_path="v4_default", random_state=0).fit(Xa, ya)
        out = [str(c) for c in m.classes_], np.asarray(m.predict_proba(Xb))
    else:
        m = TabPFNRegressor(model_path="v4_default", random_state=0).fit(Xa, ya)
        out = GRID, np.sort(np.asarray(m.predict(Xb, output_type="quantiles", quantiles=GRID)).T, axis=1)
    CACHE.mkdir(exist_ok=True)
    with (CACHE / "ledger.jsonl").open("a") as f:
        f.write(json.dumps(dict(train=len(Xa), test=len(Xb), columns=Xa.shape[1], quote=quote, tokens=used() - before,
                                seconds=round(time.perf_counter() - t0, 1), when=time.strftime("%Y-%m-%dT%H:%M:%S%z"))) + "\n")
    return out


def _free(Xa, ya, Xb, classify):
    from sklearn.ensemble import ExtraTreesClassifier, ExtraTreesRegressor
    both = pd.concat([Xa, Xb])
    both = both.apply(lambda c: c if pd.api.types.is_numeric_dtype(c) else pd.Series(pd.factorize(c)[0], c.index)).fillna(-1).to_numpy(float)
    A, B = both[:len(Xa)], both[len(Xa):]
    if classify:
        m = ExtraTreesClassifier(300, min_samples_leaf=2, random_state=0, n_jobs=4).fit(A, ya)
        return [str(c) for c in m.classes_], m.predict_proba(B)
    m = ExtraTreesRegressor(300, min_samples_leaf=2, random_state=0, n_jobs=4).fit(A, ya)
    return GRID, np.quantile([t.predict(B) for t in m.estimators_], GRID, axis=0).T
