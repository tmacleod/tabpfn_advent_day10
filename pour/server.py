"""The tools, as an MCP server. Works in any MCP client:   claude mcp add pour -- python -m pour.server

For the comparison in the README only: POUR_GATE=off takes the self-test away, and POUR_GATE=ask
keeps it but only asks the language model to use it. Then predict no longer refuses.
"""
import os

from mcp.server import MCPServer

from . import core

MODE = os.environ.get("POUR_GATE", "on")
GATE, TEST = MODE == "on", MODE != "off"
ROUTES = {
    "lookup": "the answer is already in the table: a value, a count, an average",
    "predict": "the answer isn't in the table yet, but rows like it are",
    "guessing": "it is a prediction, but the self-test failed: say 'I'd be guessing' and give no number",
    "ask": "it can't be answered until the user says more: ask one short question",
    "decline": "no forecast can answer it: a safety sign-off, something the table doesn't cover, or far outside what was measured",
}
if not TEST:
    del ROUTES["guessing"]
RULES = f"""You answer questions about one table. The people asking are not data scientists.

1. Call look_at_table first.
2. Decide the route and call choose_route with your reason. The routes:
{chr(10).join(f'   - {k}: {v}' for k, v in ROUTES.items())}
3. Then do it. lookup: use look_up. predict: use predict.
   - Never answer a prediction from your own knowledge or by averaging similar rows yourself.
   - Judge by what is being asked, not by its words: "predict how many rows..." is a lookup.
   - Someone asking about a decision ("can we pour tomorrow?") with all the details wants the odds: predict, and leave the decision to them.
   - If details are missing, ask. Don't fill in usual values.
{'''4. predict tests itself first and may refuse. If it says GUESSING, call choose_route again with "guessing". If it says out of range, never seen, or that the table doesn't fit, choose "decline".
''' if GATE else '''4. Before you predict, call test_yourself. If it says GUESSING, don't predict: call choose_route again with "guessing".
''' if TEST else ''}
Answer in at most 90 words of plain English. Put the answer first. For a forecast, give the best guess, the 80% range, {'how it did in the self-test, ' if TEST else ''}and what moved it most. Never call anything safe, approved or certified."""

app = MCPServer("pour", instructions=RULES)


@app.tool()
def look_at_table(file: str) -> dict:
    """See the table's columns, their ranges, and two rows. Always call this first."""
    return core.look(file)


@app.tool()
def choose_route(route: str, why: str) -> dict:
    """Say which route you take and why, in one plain sentence the user will see. Call it again if you change your mind."""
    if route not in ROUTES:
        raise ValueError(f"route must be one of {list(ROUTES)}")
    return dict(route=route, why=why, means=ROUTES[route])


@app.tool()
def look_up(file: str, sql: str) -> dict:
    """Run one read-only SELECT (DuckDB) on the table, which is called t."""
    return core.lookup(file, sql)


if TEST:
    @app.tool(description=f"""Hide part of the table, predict it, and compare with a dumb guess.{" predict runs this by itself; call it alone to explain or compare." if GATE else ""}
        about_the_future: true if rows come in time order and the question is about the next one.
        leave_out: columns nobody would know yet when the forecast is made. kind: "category" if a target of whole numbers holds codes, "number" if amounts.""")
    def test_yourself(file: str, target: str, about_the_future: bool = False, leave_out: list[str] = [], kind: str | None = None) -> dict:
        return core.self_test(file, target, about_the_future, leave_out, kind)


@app.tool()
def predict(file: str, target: str, rows: list[dict], threshold: float | None = None, about_the_future: bool = False, leave_out: list[str] = [],
            kind: str | None = None) -> dict:
    """Forecast the target column for new rows with TabPFN-4. Each row needs a value for every column used.
    threshold: also give the odds of reaching this number. about_the_future: true if rows come in time order and the question is about the next one.
    leave_out: columns nobody would know yet when the forecast is made. kind: "category" if a target of whole numbers holds codes, "number" if amounts."""
    return core.predict(file, target, rows, threshold, about_the_future, leave_out, kind, gate=GATE)


if __name__ == "__main__":
    app.run()
