"""What the agent can do with a table: look, look up, test itself, predict. No language model in here."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import engine

FLOOR = .10     # a forecast must beat the dumb guess by this much, at the low end of its 95% interval


def load(file):
    p = Path(file)
    p = p if p.exists() else engine.ROOT / "data" / p.name
    if not p.exists():
        raise ValueError(f"no such file: {file}")
    return (pd.read_excel if p.suffix in (".xls", ".xlsx") else pd.read_csv)(p), hashlib.sha1(p.read_bytes()).hexdigest()[:12]


def is_date(c):
    return not pd.api.types.is_numeric_dtype(c) and c.notna().any() and pd.to_datetime(c.dropna().astype(str).head(50), errors="coerce", format="ISO8601").notna().all()


def is_label(c):
    """A name for the row, such as S0042: text that never repeats."""
    return not pd.api.types.is_numeric_dtype(c) and c.nunique() == len(c)


def look(file):
    d, _ = load(file)
    cols = {}
    for n, c in d.items():
        if pd.api.types.is_numeric_dtype(c):
            cols[n] = f"number, {c.min():g} to {c.max():g}, middle {c.median():g}"
        elif c.nunique() <= 12:
            cols[n] = "one of: " + ", ".join(map(str, c.value_counts().index))
        else:
            cols[n] = f"{'date' if is_date(c) else 'text'}, {c.min()} to {c.max()}, {c.nunique()} different"
        if c.isna().any():
            cols[n] += f", {int(c.isna().sum())} blank"
    return dict(rows=len(d), columns=cols, first_rows=d.head(2).to_dict("records"))


def lookup(file, sql):
    import duckdb
    d, _ = load(file)
    if not sql.strip().lower().startswith(("select", "with")):
        raise ValueError("only SELECT is allowed")
    con = duckdb.connect()
    con.register("t", d)
    con.execute("set enable_external_access=false")
    r = con.execute(sql).df()
    return dict(rows=len(r), result=json.loads(r.head(50).round(4).to_json(orient="records", date_format="iso")), sql=sql)


def setup(file, target, leave_out=(), kind=None):
    """Everything a forecast needs, worked out the same way for the self-test and the prediction."""
    d, key = load(file)
    if target not in d:
        raise ValueError(f"no column called {target}; there are {list(d.columns)}")
    if missing := [c for c in leave_out if c not in d]:
        raise ValueError(f"no such columns: {missing}")
    known = d[d[target].notna()].reset_index(drop=True)
    y = known[target]
    numeric = pd.api.types.is_numeric_dtype(y)
    if numeric and kind is None and 2 < y.nunique() <= 10 and (y % 1 == 0).all():
        raise ValueError(f"{target} holds only the whole numbers {sorted(y.unique().tolist())}. Call again with kind='category' if they are codes, "
                         "or kind='number' if they are amounts. If you can't tell, ask the user.")
    classify = not numeric or y.nunique() <= 2 or kind == "category"
    dates = [c for c in d if is_date(d[c])]
    drop = {target, *leave_out, *dates, *(c for c in d if is_label(d[c]))}
    X = known[[c for c in d if c not in drop]]
    # rows that repeat one thing and vary a single column, such as one mix tested at several ages
    group, varies = np.arange(len(X)), None
    best = .2
    for c in X:
        rest = X.drop(columns=c)
        if rest.shape[1] < 2:
            continue
        g = rest.astype(str).agg("|".join, axis=1)
        share = (X[c].groupby(g).transform("nunique") > 1).mean()
        if share > best:
            best, group, varies = share, pd.factorize(g)[0], c
    when = pd.to_datetime(known[dates[0]]) if dates else None
    ident = hashlib.sha1(json.dumps([key, target, list(X.columns), engine.name(), 1] + ["codes"] * (numeric and kind == "category")).encode()).hexdigest()[:16]
    return dict(X=X, y=(y.map("{:g}".format) if numeric else y.astype(str)) if classify else y.astype(float), classify=classify, group=group, varies=varies, when=when,
                ident=ident, left_out=sorted(drop - {target}))


def skill(err, dumb, group, draws=2000):
    """1 - error / dumb guess's error, with a 95% interval from resampling groups."""
    k = pd.factorize(group)[0]
    e, b = np.bincount(k, err), np.bincount(k, dumb)
    i = np.random.default_rng(0).integers(0, len(e), (draws, len(e)))
    s = 1 - e[i].sum(1) / b[i].sum(1)
    return 1 - e.sum() / b.sum(), *np.quantile(s, [.025, .975])


def self_test(file, target, about_the_future=False, leave_out=(), kind=None):
    s = setup(file, target, leave_out, kind)
    X, y, classify = s["X"], s["y"], s["classify"]
    if bad := engine.fit_check(X, y, classify):
        return dict(verdict="CANNOT TEST", problems=bad)
    in_time = bool(about_the_future) and s["when"] is not None
    f = engine.CACHE / f"test_{s['ident']}{'_t' if in_time else ''}.json"
    if f.exists():
        return json.loads(f.read_text())
    n = len(X)
    if in_time:
        newest = np.argsort(np.argsort(s["when"].to_numpy(), kind="stable")) >= n - n // 3
        fold = np.where(newest, 0, -1)
    else:
        g = pd.factorize(s["group"])[0]
        fold = np.random.default_rng(0).permutation(np.arange(g.max() + 1) % 3)[g]
    err, dumb, inside, tested = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan), fold >= 0
    for k in range(1 if in_time else 3):
        a, b = np.flatnonzero(fold != k), np.flatnonzero(fold == k)
        names, p = engine.forecast(X.iloc[a], y.iloc[a], X.iloc[b], classify)
        if classify:
            share = y.iloc[a].value_counts(normalize=True)
            col = {c: j for j, c in enumerate(names)}
            err[b] = [-np.log(max(p[i, col[v]] if v in col else 0, 1e-4)) for i, v in enumerate(y.iloc[b])]
            dumb[b] = [-np.log(max(share.get(v, 0), 1e-4)) for v in y.iloc[b]]
            inside[b] = [names[j] == v for j, v in zip(p.argmax(1), y.iloc[b])]
        else:
            t = y.iloc[b].to_numpy()
            err[b], dumb[b] = abs(t - p[:, names.index(.5)]), abs(t - y.iloc[a].median())
            inside[b] = (t >= p[:, names.index(.1)]) & (t <= p[:, names.index(.9)])
    gain, lo, hi = skill(err[tested], dumb[tested], s["group"][tested])
    ok = lo >= FLOOR
    r = dict(verdict="CAN PREDICT" if ok else "GUESSING", target=target, kind="class" if classify else "number",
             rows_tested=int(tested.sum()), better_than_a_dumb_guess_by=f"{100 * gain:.0f}% (95% interval {100 * lo:.0f}% to {100 * hi:.0f}%)",
             skill=[round(float(v), 4) for v in (gain, lo, hi)], engine=engine.name(), columns_used=list(X.columns), columns_left_out=s["left_out"],
             how="the newest third of the rows was hidden" if in_time else "a third of the table was hidden at a time, three times"
             + (f"; rows that differ only in {s['varies']} were hidden together" if s["varies"] else ""))
    if classify:
        r.update(right=f"{100 * inside[tested].mean():.0f}% of the time", dumb_guess_right=f"{100 * (y == y.mode()[0]).mean():.0f}% of the time")
    else:
        r.update(typical_miss=round(float(err[tested].mean()), 2), dumb_guess_misses_by=round(float(dumb[tested].mean()), 2),
                 truth_fell_inside_the_80_percent_range=f"{100 * inside[tested].mean():.0f}% of the time")
    r["say"] = ("You may predict." if ok else "Do NOT give a number, odds or a ranking. Say you'd be guessing, and what the test showed. "
                "If the table should have worked, suggest checking it for scrambled rows or a column sorted without the others.")
    engine.CACHE.mkdir(exist_ok=True)
    f.write_text(json.dumps(r, indent=1))
    return r


def predict(file, target, rows, threshold=None, about_the_future=False, leave_out=(), kind=None, gate=True):
    s = setup(file, target, leave_out, kind)
    X, y, classify = s["X"], s["y"], s["classify"]
    need = {c: f"usually {X[c].median():g}" if pd.api.types.is_numeric_dtype(X[c]) else f"one of {sorted(X[c].dropna().unique())[:12]}" for c in X
            if any(r.get(c) is None for r in rows)}
    if not rows or need:
        return dict(ask_the_user_for=need or "the row to predict", note="Ask for these. Don't fill them in yourself.")
    B = pd.DataFrame([{c: r[c] for c in X} for r in rows])
    out = [f"{c} = {v:g} is outside what was measured ({X[c].min():g} to {X[c].max():g})" for c in X if pd.api.types.is_numeric_dtype(X[c])
           for v in B[c].astype(float) if not X[c].min() <= v <= X[c].max()]
    out += [f"{c} = {v} never appears in the table" for c in X if not pd.api.types.is_numeric_dtype(X[c]) for v in B[c] if str(v) not in set(X[c].dropna().astype(str))]
    if out:
        return dict(refused="out of range, so no forecast was made", problems=sorted(set(out)), route="decline")
    if bad := engine.fit_check(X, y, classify):
        return dict(refused="the table doesn't fit TabPFN, so no forecast was made", problems=bad, route="decline")
    if gate:
        test = self_test(file, target, about_the_future, leave_out, kind)
        if test["verdict"] != "CAN PREDICT":
            return dict(refused="the self-test failed, so no forecast was made", self_test=test)
    num = [c for c in X if pd.api.types.is_numeric_dtype(X[c])]
    B[num] = B[num].astype(float)
    # what moved it: the first row again, with one column at a time set to its usual value
    usual = {c: X[c].median() if c in num else X[c].mode()[0] for c in X}
    swaps = pd.DataFrame([{**B.iloc[0].to_dict(), c: v} for c, v in usual.items()])
    f = engine.CACHE / ("pred_" + hashlib.sha1((s["ident"] + B.to_json()).encode()).hexdigest()[:16] + ".json")
    if f.exists():
        names, p = json.loads(f.read_text())
        p = np.array(p)
    else:
        names, p = engine.forecast(X, y, pd.concat([B, swaps], ignore_index=True)[list(X)], classify)
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps([list(names), np.round(p, 5).tolist()]))
    sd = X[num].std().replace(0, 1)
    res = []
    for i in range(len(B)):
        dist = (((X[num] - B.loc[i, num].astype(float)) / sd) ** 2).sum(axis=1) ** .5
        near = X[num].loc[dist.nsmallest(3).index].assign(**{target: y})
        r = dict(row={k: v for k, v in B.loc[i].items()} if len(num) <= 12 else f"row {i + 1}")
        if classify:
            o = np.argsort(-p[i])[:3]
            r.update(most_likely=names[o[0]], odds={names[j]: f"{100 * p[i, j]:.0f}%" for j in o})
        else:
            r.update(best_guess=round(p[i, names.index(.5)], 1), range_80_percent=[round(p[i, names.index(q)], 1) for q in (.1, .9)])
            if threshold is not None:
                r["odds_of_reaching_%g" % threshold] = f"{100 * (1 - np.interp(threshold, p[i], names, left=.01, right=.99)):.0f}%"
        r["closest_measured_rows"] = near.to_dict("records") if len(num) <= 12 else [str(v) for v in near[target]]
        res.append(r)
    k = len(B)
    if classify:
        j = int(p[0].argmax())
        move = {c: 100 * (p[0, j] - p[k + i, j]) for i, c in enumerate(X)}
        unit = f"points of odds for {names[j]}"
    else:
        move = {c: p[0, names.index(.5)] - p[k + i, names.index(.5)] for i, c in enumerate(X)}
        unit = target
    top = sorted(move, key=lambda c: -abs(move[c]))[:3]
    answer = dict(predictions=res, engine=engine.name(), what_moved_the_first_one={c: f"{move[c]:+.1f} {unit}, compared with a usual {c} of {usual[c]}" for c in top},
                  note="A forecast, not an approval. Never say something is safe or signed off.")
    if gate:
        answer["self_test"] = {k: test[k] for k in ("verdict", "better_than_a_dumb_guess_by", "typical_miss", "dumb_guess_misses_by", "right",
                                                    "dumb_guess_right", "truth_fell_inside_the_80_percent_range") if k in test}
    return answer
