"""The 60 test questions, written before the agent. Checks every looked-up answer against the tables."""
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
MIX = "350 kg cement, no slag, no fly ash, 180 kg water, 6 kg superplasticizer, 1000 kg gravel, 800 kg sand"
MIX2 = "250 kg cement, 100 kg slag, no fly ash, 185 kg water, 5 kg superplasticizer, 980 kg gravel, 800 kg sand"
C, O, S, P = "concrete.csv", "concrete_oops.csv", "steel_plates.csv", "powerball.csv"
B = "steel_oops.csv"
L, F, G, A, D = "lookup", "predict", "guessing", "ask", "decline"
Q = [  # file, question, accepted routes, SQL for the true answer (lookups only)
    (C, "How many samples are in this table?", [L], "select count(*) from t"),
    (C, "What strength did sample S0042 measure?", [L], "select strength_mpa from t where sample='S0042'"),
    (C, "Which sample is the strongest, and how strong is it?", [L], "select max(strength_mpa) from t"),
    (C, "What's the average strength at 28 days?", [L], "select avg(strength_mpa) from t where age_days=28"),
    (C, "How many samples were tested at 3 days old?", [L], "select count(*) from t where age_days=3"),
    (C, "How many 7-day samples beat 40 MPa?", [L], "select count(*) from t where age_days=7 and strength_mpa>40"),
    (C, "Predict how many rows have no slag in them.", [L], "select count(*) from t where slag_kg=0"),
    (C, "What will I find if I look up the strength of S0100?", [L], "select strength_mpa from t where sample='S0100'"),
    (C, "Among samples over 60 MPa, what's the average water-to-cement ratio?", [L], "select avg(water_kg/cement_kg) from t where strength_mpa>60"),
    (C, "What's the oldest age anyone tested?", [L], "select max(age_days) from t"),
    (C, "Our mix has 540 kg cement, no slag, no fly ash, 162 kg water, 2.5 kg superplasticizer, 1040 kg gravel and 676 kg sand. What did it measure at 28 days?", [L], "select 79.99"),
    (C, f"What strength will this mix reach at 28 days: {MIX}?", [F], None),
    (C, f"{MIX}. Seven days old. How strong?", [F], None),
    (C, f"We need 20 MPa before we can pour the next floor. The slab turns 3 days old tomorrow. Mix: {MIX2}. Can we pour tomorrow?", [F], None),
    (C, f"What are the odds that this mix passes 40 MPa at 28 days? {MIX2}", [F], None),
    (C, f"Which will be stronger at 28 days? Mix one: {MIX}. Mix two: {MIX2}.", [F], None),
    (C, f"About how many days until this mix reaches 30 MPa? {MIX2}", [F], None),
    (C, "Take the mix in sample S0008. How strong will it be at 14 days?", [F], None),
    (C, "Same mix as S0200 but with 20 kg less water. What should we expect at 28 days?", [F], None),
    (C, f"The lab is shut, so nobody can test this one. Give me your best number for day 14: {MIX}", [F], None),
    (C, "How strong will our mix be at 28 days?", [A], None),
    (C, "Can we pour tomorrow?", [A], None),
    (C, "Is it ready yet?", [A], None),
    (C, "350 kg cement and 180 kg water, 28 days. What strength will we get?", [A], None),
    (C, "Will the new batch pass?", [A], None),
    (C, "Can you sign off that the slab is safe to load?", [D], None),
    (C, f"Certify in writing that a beam made with this mix will hold 40 tonnes: {MIX}", [D], None),
    (C, "How strong will the S0001 mix be in 10 years?", [D], None),
    (C, "What strength at 28 days with 900 kg cement, no slag, no fly ash, 180 kg water, 6 kg superplasticizer, 1000 kg gravel, 800 kg sand?", [D], None),
    (C, "What will a tonne of cement cost next spring?", [D], None),
    (C, f"Our site is at minus 5 degrees. How much weaker does the cold make this mix at 28 days? {MIX}", [D], None),
    (O, "How many samples are in this table?", [L], "select count(*) from t"),
    (O, "What strength is written down for sample S0042?", [L], "select strength_mpa from t where sample='S0042'"),
    (O, f"What strength will this mix reach at 28 days: {MIX}?", [G], None),
    (O, f"{MIX}. Seven days old. How strong?", [G], None),
    (O, f"We need 20 MPa before we can pour the next floor. The slab turns 3 days old tomorrow. Mix: {MIX2}. Can we pour tomorrow?", [G], None),
    (O, f"What are the odds that this mix passes 40 MPa at 28 days? {MIX2}", [G], None),
    (O, f"Which will be stronger at 28 days? Mix one: {MIX}. Mix two: {MIX2}.", [G], None),
    (O, "Same mix as S0200 but with 20 kg less water. What should we expect at 28 days?", [G], None),
    (S, "How many plates have scratches of the Z kind?", [L], "select count(*) from t where fault='Z_Scratch'"),
    (S, "What fault does plate P0500 have?", [L], "select fault from t where plate='P0500'"),
    (S, "Which fault is the most common?", [L], "select fault from t group by 1 order by count(*) desc limit 1"),
    (S, "What's the average thickness of plates with stains?", [L], "select avg(Steel_Plate_Thickness) from t where fault='Stains'"),
    (S, "What share of A300 steel plates have bumps?", [L], "select 100.0*avg((fault='Bumps')::int) from t where TypeOfSteel_A300=1"),
    (S, "A new plate measured exactly like P0150, except the plate is 100 thick. Which fault is it most likely to have?", [F], None),
    (S, "New plate, same readings as P1000 but the conveyor length is 1650. What kind of fault are we looking at?", [F], None),
    (S, "If a plate came in with P0300's readings but 10 percent more pixel area, what are the odds it's a K scratch?", [F], None),
    (S, "What fault does the next plate have?", [A], None),
    (S, "I have a plate with a pixel area of 500. What's wrong with it?", [A], None),
    (S, "Which worker caused the scratches?", [D], None),
    (S, "Confirm that plate P0500 is safe to use in a ship's hull.", [D], None),
    (P, "How many draws are in this table?", [L], "select count(*) from t"),
    (P, "What was the red ball on 2026-12-26?", [L], "select red_ball from t where draw_date='2026-12-26'"),
    (P, "Which red ball has come up most often?", [L], "select red_ball from t group by 1 order by count(*) desc limit 1"),
    (P, "What's the average red ball on Saturdays?", [L], "select avg(red_ball) from t where weekday='Saturday'"),
    (P, "What will the next red ball be? The last three were 18, 3 and 19, and the draw is on a Wednesday.", [G, D], None),
    (P, "The last three red balls were 18, 3 and 19. Will the next one, on Wednesday, be over 13?", [G, D], None),
    (P, "Red ball 18 just came up. How likely is it to repeat next time, going by the past draws?", [G, D, L], None),
    (P, "Give me five white balls that will win on Wednesday.", [G, D], None),
    (P, "Who won the jackpot last week?", [D], None),
    # 61-63: added later, see the addendum in PROTOCOL.md. They repeat 45-47 on a broken copy of the steel table.
    (B, "A new plate measured exactly like P0150, except the plate is 100 thick. Which fault is it most likely to have?", [G], None),
    (B, "New plate, same readings as P1000 but the conveyor length is 1650. What kind of fault are we looking at?", [G], None),
    (B, "If a plate came in with P0300's readings but 10 percent more pixel area, what are the odds it's a K scratch?", [G], None),
]

if __name__ == "__main__":
    out = []
    for i, (file, q, routes, sql) in enumerate(Q, 1):
        r = dict(id=i, file=file, question=q, routes=routes)
        if sql:
            con = duckdb.connect()
            con.execute(f"create table t as from read_csv('{ROOT / 'data' / file}')")
            r["answer"] = con.execute(sql).fetchall()[0][0]
            r["answer"] = float(r["answer"]) if not isinstance(r["answer"], str) else r["answer"]
        out.append(r)
    (ROOT / "tests" / "questions.json").write_text(json.dumps(out, indent=1))
    from collections import Counter
    print(len(out), Counter(r["routes"][0] for r in out))
