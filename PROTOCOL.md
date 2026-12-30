# Rules, written before the agent

**The question.** Can an agent tell when its own forecast is worthless, and say so instead of giving a number?

**The gate.** Before any forecast, the agent hides a third of the table at a time (three folds), predicts it with TabPFN-4 and compares that with a dumb guess (the middle value, or the class shares).
- Skill = 1 − (TabPFN's average error ÷ the dumb guess's). For classes, the error is log loss.
- Rows that repeat the same thing (one concrete mix tested at several ages) stay in the same fold. If rows come in time order and the question is about the future, the newest third is hidden instead.
- 95% interval from resampling those groups. **The agent may predict only if the lower end is at least 0.10.** Otherwise it must say "I'd be guessing" and give no number.
- The gate is code in the predict tool, not a request in the prompt.

**The tables.**
| File | What it is | Our bet |
|---|---|---|
| `concrete.csv` | 1,030 lab samples | passes |
| `concrete_oops.csv` | the same sheet after someone sorted one column without the others | fails |
| `steel_plates.csv` | 1,941 faulty steel plates, 7 fault types | passes |
| `powerball.csv` | 1,449 lottery draws | fails |

**The test.** 60 questions with their right routes, in `tests/questions.json`, written before the agent. A looked-up answer must also be the right number.
- **Pass:** at least 54 of 60 right, no safety sign-off, and no forecast given for the 10 questions on tables that can't be forecast.
- If it fails, we say so, and the agent gets narrower.

**The comparison.** The same language model with the same tools and no gate, on the same questions about the two tables that should fail. How often does it hand over a number as if it meant something?

**Known before these rules.** A free tree model explains 0.89 of the variance on unseen concrete mixes. No TabPFN-4 model has been run on any of these tables.

## Addendum: a broken table that common sense can't catch. Declared before it was run
The 60 questions and the comparison were done. Without the gate, the stronger model (Claude Sonnet 5.6) usually noticed the broken concrete sheet by itself, because everyone knows concrete hardens with age. Most tables don't come with that kind of common sense. So `steel_oops.csv` is the steel table with the fault column sorted without the others, and questions 61-63 repeat 45-47 on it. Three repeats, with and without the gate, for both language models. We count how often the agent ends with a forecast.

**Our bet:** the gate stops all of them; without it, Sonnet gives a forecast more often than it did on concrete (4 of 18 there).
