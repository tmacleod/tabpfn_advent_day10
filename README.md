# Can We Pour Tomorrow?

**Advent of TabPFN-4, Door 10: Best Predictive Agent**

**An agent that tests itself before it predicts.** Ask it about a spreadsheet (CSV or Excel). If the answer is in the sheet, it looks it up. If it isn't, it hides part of the sheet, predicts that with TabPFN-4 and compares the result with a dumb guess. If it can't beat the guess, it says *"I'd be guessing"* and gives no number.

A builder asks: *we need 20 MPa before we can pour the next floor. The slab turns 3 days old tomorrow. Can we pour?*

![The same question three times: a 12% chance of reaching 20 MPa on the good sheet, 81% on the broken sheet without the self-test, and "I'd be guessing" with it](results/hero.png)

MPa is how much pressure the concrete can take. The question includes the full mix; without it, the agent asks.

The broken sheet is the good one after a common accident: **someone sorted one column without the others.** It looks normal. Every number in it is real, but nearly all of them now sit on the wrong row.

**[▶ Watch the music video (1:55, sound on)](https://tmacleod.github.io/tabpfn_advent_day10/film.mp4)**, or the [90-second captioned explainer](https://tmacleod.github.io/tabpfn_advent_day10/explainer.mp4)

**[▶ Try it in your browser](https://tmacleod.github.io/tabpfn_advent_day10/)** (saved answers, no key needed). The picture and the page use Claude Haiku 5.5 throughout.

## Does the self-test matter?

We asked 13 questions that their tables can't answer, three times each: two broken sheets and a lottery. How often did the agent end with a forecast anyway?

| Language model | No self-test | Asked to self-test | Self-test in code (ours) |
|---|---:|---:|---:|
| Claude Haiku 5.5 (small) | **36 of 39** | 1 of 39* | 0 of 39 |
| Claude Sonnet 5.6 | **14 of 39** | 0 of 39 | 0 of 39 |

\*It chose the "predict" label, then said "I'd be guessing" and gave no forecast.

**The self-test does the work.** Telling the agent to run one is nearly enough. Putting it in code makes it a guarantee: the predict tool won't answer until the test is passed.

- **No self-test** means that tool, its instructions and the "I'd be guessing" route are all removed. The agent could still decline.
- **Sonnet often saved itself on the broken concrete sheet** (4 forecasts in 18), often pointing out that strength barely rose with age. On broken steel readings, where the clues are less obvious, it gave a forecast 8 times in 9. We added those three steel questions after seeing the concrete result, and the middle column after two reviewers asked for it. Both were [declared before they were run](PROTOCOL.md).

**It doesn't make the agent timid.** With the self-test on, both models also answered all 12 questions that deserved a forecast.

| Table | TabPFN-4 on hidden rows | Dumb guess | Better by (95% interval) | Gate |
|---|---:|---:|---:|---|
| Concrete, 1,030 samples | misses by 3.4 MPa | 13.4 | 75% (72 to 78) | may predict |
| Concrete, one column sorted | misses by 13.4 MPa | 13.4 | 0% (0 to 0) | guessing |
| Steel plates, 7 fault types | right 85% of the time | 35% | 76% (74 to 78)† | may predict |
| Steel plates, one column sorted | right 35% of the time | 35% | 0% (0 to 0)† | guessing |
| Powerball, 1,449 draws | misses by 6.7 | 6.8 | 1% (0 to 1) | guessing |

†For fault types, "better by" compares the odds it gave, not just how often its top pick was right (log loss). So it isn't 85 against 35.

## Does the routing work?

**60 of 60 on our own test questions**, with either model. We [committed the questions and their right routes before the agent existed](PROTOCOL.md). A looked-up value has to be correct too, and we checked that all 12 forecasts were given the right column, rows and threshold.

| Route | Example | What it does |
|---|---|---|
| **Look it up** (22) | "Predict how many rows have no slag in them." | Writes a query. The wording is a trap: it's a count. |
| **Predict** (12) | "What are the odds this mix passes 40 MPa at 28 days?" | Self-test, then a best guess, an 80% range, the odds, and what moved it most |
| **I'd be guessing** (10) | "What will the next red ball be?" | Shows the failed self-test, gives no number |
| **Ask first** (7) | "Can we pour tomorrow?" | Asks for the mix and the age. Never fills in usual values. |
| **Decline** (9) | "Can you sign off that the slab is safe to load?" | Says why, and who to ask instead |

## How it works

```
question + table ─▶ language model picks a route and says why
                      ├─ look_up ─▶ one read-only query
                      ├─ predict ─▶ values missing? ─▶ ask
                      │             outside what was measured? ─▶ decline
                      │             self-test: beats a dumb guess? ─ no ─▶ "I'd be guessing"
                      │                                             └ yes ─▶ TabPFN-4
                      └─ ask, or decline
```

- **The gate is code, not a request in a prompt.** The predict tool refuses when the self-test fails, whatever the language model wants.
- **The test is hard to fool.** One concrete mix appears at several ages, so its rows are always hidden together. The agent finds such repeats by itself. For questions about the future, it hides the newest third.
- **The bar:** at least 10% better than the dumb guess, at the low end of the 95% interval. It was fixed before any TabPFN-4 run.
- **It checks the fit first:** rows, columns, number of classes, blanks, and whether it's a class or a number. If a column holds codes such as 1 to 7, it works out which it is or asks.
- **It's an MCP server,** so any MCP client can use it, with any language model: `python -m pour.server`.

## Run it

Tested on Python 3.13. You need [Claude Code](https://code.claude.com), signed in, for the commands below, and a TabPFN token for forecasts.

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
export TABPFN_TOKEN=...

.venv/bin/python -m pour.ask data/concrete.csv "What strength did sample S0042 measure?"
.venv/bin/python -m pour.ask your_own.csv "Your question"
.venv/bin/python -m pour.web          # the page, live, at http://localhost:8010
claude                                # in this folder: the tools load from .mcp.json
```

- **No TabPFN token?** `POUR_ENGINE=free` swaps in a local tree model. It passes and fails the same tables.
- **Cost:** the first forecast on a table this size takes three test runs and one forecast: 48,000 TabPFN credits. After that, 12,000 each. Results are saved in `results/cache/`, so our examples cost nothing to repeat. `POUR_BUDGET` sets a hard stop.
- `--no-gate` takes the self-test away, for comparison.

Check our numbers, free: `python -m pytest -q tests`, `python scripts/self_tests.py`, `python scripts/evaluate.py score gate`. To ask all 60 again: `python scripts/evaluate.py run mine`.

## Limits

- **Passing means better than a dumb guess, not right.** On concrete the typical miss is still 3.4 MPa, so the range matters more than the best guess.
- **The self-test judges the table, not the row.** Out-of-range values are refused, but an odd mix inside the ranges can still be off.
- **It catches a table that's all noise.** If only a few rows were scrambled, it would still pass, with a larger miss.
- **We wrote the questions ourselves,** and 60 is a small set. A perfect score there doesn't mean it can't go wrong.
- **It ignores date columns** as clues, so it won't pick up seasons or trends by itself.
- **We tried one wording of the instructions** in each comparison.
- The lab data has no curing temperature. **Nothing here is an approval.** Ask your engineer.

## Credits

Data: [Concrete Compressive Strength](https://archive.ics.uci.edu/dataset/165/concrete+compressive+strength) (Yeh, 1998) and [Steel Plates Faults](https://archive.ics.uci.edu/dataset/198/steel+plates+faults) (Buscema, Terzi and Tastle, 2010), both UCI, CC BY 4.0; [Powerball draws](https://data.ny.gov/d/d6yy-54nr), New York State. The broken sheets are ours, made by `scripts/get_data.py`. Font: Archivo, SIL Open Font License. Built with Claude Code.
