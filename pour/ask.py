"""Ask a question about a table:   python -m pour.ask data/concrete.csv "Can we pour tomorrow?"

Claude Code is the language model here (`claude` must be installed and signed in). It gets this folder's tools and nothing else.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("POUR_MODEL", "claude-sonnet-5-6")


def ask(file, question, gate=True, model=MODEL, show=None):
    """One question, start to finish: {question, route, why, answer, steps, seconds}. gate: True, False, or "ask" (asked to self-test, not forced)."""
    env = {k: v for k, v in os.environ.items() if k.startswith(("POUR_", "TABPFN_")) or k in ("PATH", "HOME")}
    env.update(POUR_GATE=gate if isinstance(gate, str) else "on" if gate else "off", PYTHONPATH=str(ROOT))
    server = dict(command=sys.executable, args=["-m", "pour.server"], env=env)
    os.environ["POUR_GATE"] = env["POUR_GATE"]
    rules = subprocess.run([sys.executable, "-c", "from pour.server import RULES; print(RULES)"], capture_output=True, text=True, check=True, env=env).stdout
    cmd = ["claude", "-p", f"Table: {file}\nQuestion: {question}", "--model", model, "--system-prompt", rules, "--strict-mcp-config",
           "--mcp-config", json.dumps({"mcpServers": {"pour": server}}), "--tools", "", "--allowedTools", "mcp__pour", "--setting-sources", "",
           "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
    out = dict(file=Path(file).name, question=question, gate=gate, model=model, route=None, why=None, answer=None, steps=[])
    calls, t0 = {}, time.time()
    with tempfile.TemporaryDirectory() as empty:
        p = subprocess.Popen(cmd, cwd=empty, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True)
        for line in p.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            for c in (m.get("message") or {}).get("content") or [] if m.get("type") in ("assistant", "user") else []:
                if c.get("type") == "tool_use":
                    calls[c["id"]] = step = dict(tool=c["name"].replace("mcp__pour__", ""), input=c["input"], at=round(time.time() - t0, 1))
                    out["steps"].append(step)
                elif c.get("type") == "tool_result" and c["tool_use_id"] in calls:
                    step, body = calls[c["tool_use_id"]], c["content"]
                    text = body if isinstance(body, str) else "".join(b.get("text", "") for b in body)
                    try:
                        step["output"] = json.loads(text)
                    except ValueError:
                        step["output"] = text
                    if step["tool"] == "choose_route" and isinstance(step["output"], dict):
                        out.update(route=step["output"]["route"], why=step["output"]["why"])
                    if show:
                        show(step)
            if m.get("type") == "result":
                out["answer"] = m.get("result")
        p.wait()
    out["seconds"] = round(time.time() - t0, 1)
    return out


def show(step):
    o = step["output"] if isinstance(step["output"], dict) else {}
    if step["tool"] == "choose_route":
        print(f"  route: {o.get('route', '?').upper()}: {o.get('why', step['output'])}")
    elif step["tool"] == "look_up":
        print(f"  look up: {step['input']['sql']}")
    elif step["tool"] in ("predict", "test_yourself"):
        t = o.get("self_test", o)
        if "verdict" in t:
            print(f"  self-test: {t['verdict']}, better than a dumb guess by {t.get('better_than_a_dumb_guess_by', '?')}")
        for k in ("refused", "problems", "ask_the_user_for"):
            if k in o:
                print(f"  {k.replace('_', ' ')}: {o[k]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("question")
    ap.add_argument("--json", action="store_true", help="print every step")
    ap.add_argument("--no-gate", action="store_true", help="take the self-test away, for comparison")
    o = ap.parse_args()
    f = Path(o.file).resolve() if Path(o.file).exists() else o.file
    r = ask(f, o.question, gate=not o.no_gate, show=None if o.json else show)
    print(json.dumps(r, indent=1) if o.json else f"\n{r['answer']}\n")
