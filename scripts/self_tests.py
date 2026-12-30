"""Run the self-test on the four tables and print what the gate decides. Saved results cost nothing to rerun."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pour import core, engine  # noqa: E402

WHITE = [f"white_{i}" for i in range(1, 6)]
TABLES = [("concrete.csv", "strength_mpa", {}), ("concrete_oops.csv", "strength_mpa", {}), ("steel_plates.csv", "fault", {}),
          ("powerball.csv", "red_ball", dict(about_the_future=True, leave_out=WHITE))]

if __name__ == "__main__":
    for file, target, how in TABLES:
        r = core.self_test(file, target, **how)
        detail = f"misses by {r['typical_miss']}, dumb guess {r['dumb_guess_misses_by']}, 80% range right {r['truth_fell_inside_the_80_percent_range']}" \
            if "typical_miss" in r else f"right {r['right']}, dumb guess {r['dumb_guess_right']}"
        print(f"{file:18s} {r['verdict']:12s} better than a dumb guess by {r['better_than_a_dumb_guess_by']}; {detail}")
    print(f"tokens spent by this folder: {engine.spent():,}")
