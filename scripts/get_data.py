"""Download and tidy the tables into data/. Free, no key.   python scripts/get_data.py"""
import io
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
UCI = "https://archive.ics.uci.edu/static/public/"


def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python"}), timeout=60).read()


def concrete():
    z = zipfile.ZipFile(io.BytesIO(fetch(UCI + "165/concrete+compressive+strength.zip")))
    d = pd.read_excel(z.open("Concrete_Data.xls"))
    d.columns = ["cement_kg", "slag_kg", "fly_ash_kg", "water_kg", "superplasticizer_kg", "gravel_kg", "sand_kg",
                 "age_days", "strength_mpa"]
    d = d.round(2)
    d.insert(0, "sample", [f"S{i:04d}" for i in range(1, len(d) + 1)])
    return d


def someone_sorted_one_column(d, column="strength_mpa", label="sample"):
    """The classic spreadsheet accident: one column sorted without the others. It still looks normal."""
    d = d.copy()
    order = np.random.default_rng(0).permutation(len(d))     # the sheet's own row order, then one column is sorted
    d = d.iloc[order].reset_index(drop=True)
    d[column] = np.sort(d[column].to_numpy())
    return d.sort_values(label).reset_index(drop=True)    # tidied up again by sample number: nothing looks odd


def steel():
    z = zipfile.ZipFile(io.BytesIO(fetch(UCI + "198/steel+plates+faults.zip")))
    names = z.read("Faults27x7_var").decode().split()
    d = pd.read_csv(z.open("Faults.NNA"), sep=r"\s+", header=None, names=names)
    faults = names[27:]
    out = d[names[:27]].copy()
    out["fault"] = d[faults].idxmax(axis=1)
    out.insert(0, "plate", [f"P{i:04d}" for i in range(1, len(d) + 1)])
    return out


def powerball(last="2026-12-28"):
    d = pd.read_csv(io.BytesIO(fetch("https://data.ny.gov/resource/d6yy-54nr.csv?$limit=5000")))
    d = d[(d.draw_date.str[:10] >= "2015-10-07") & (d.draw_date.str[:10] <= last)].sort_values("draw_date")
    balls = d.winning_numbers.str.split(expand=True).astype(int)
    out = pd.DataFrame({"draw_date": d.draw_date.str[:10].to_numpy()})
    out["weekday"] = pd.to_datetime(out.draw_date).dt.day_name()
    for i in range(5):
        out[f"white_{i + 1}"] = balls[i].to_numpy()
    out["red_ball"] = balls[5].to_numpy()
    for k in (1, 2, 3):
        out[f"red_ball_{k}_draws_ago"] = out.red_ball.shift(k)
    return out.dropna().astype({f"red_ball_{k}_draws_ago": int for k in (1, 2, 3)}).reset_index(drop=True)


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    c, s = concrete(), steel()
    for name, d in dict(concrete=c, concrete_oops=someone_sorted_one_column(c), steel_plates=s, powerball=powerball(),
                        steel_oops=someone_sorted_one_column(s, "fault", "plate")).items():
        d.to_csv(DATA / f"{name}.csv", index=False)
        print(f"{name:14s} {d.shape[0]:5d} rows {d.shape[1]:3d} columns")
