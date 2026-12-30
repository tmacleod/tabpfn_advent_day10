// Every number comes from docs/data.js (saved runs), except the comparison counts, which tests/test_agent.py checks.
const T = i => DATA.tables[i], on = DATA.on, off = DATA.off, good = on[14], broke = on[36], free = off[36]
const clamp = x => Math.max(0, Math.min(1, x)), ease = x => 1 - (1 - clamp(x)) ** 3, mid = x => { x = clamp(x); return x * x * (3 - 2 * x) }
const at = (s, h, tag = "div", css = "") => `<${tag} data-at="${s}" style="${css}">${h}</${tag}>`
const odds = r => parseInt(r.predictions[0].odds_of_reaching_20)
const bars = (s, t) => { const m = Math.max(t.typical_miss, t.dumb_guess_misses_by); return [["TabPFN-4", t.typical_miss, "us"], ["Dumb guess", t.dumb_guess_misses_by, ""]].map(([n, v, c], i) => `<div class="bar ${c}" data-at="${s + i * .7}"><span>${n}</span><div><i data-grow="${s + i * .7},${78 * v / m}"></i><b>${v.toFixed(1)}</b></div></div>`).join("") }
const Q = "“We need 20 MPa before we can pour the next floor. The slab turns 3 days old tomorrow. Mix: 250 kg cement, 100 kg slag … <b>Can we pour tomorrow?</b>”"
function range(p, need, s) {
  const x = v => 100 * v / 30, [a, b] = p.range_80_percent
  return `<div class="range" data-at="${s}"><div style="left:0;right:0;top:92px;height:4px;background:var(--line)"></div><div style="left:${x(a)}%;width:${x(b) - x(a)}%;top:72px;height:44px;border-radius:10px;background:#a9c3e8"></div>
  <div style="left:${x(p.best_guess)}%;top:60px;width:10px;height:68px;margin-left:-5px;border-radius:5px;background:var(--blue)"></div><b style="left:${x(p.best_guess)}%;top:0;transform:translateX(-50%)">${p.best_guess}</b>
  <span class="soft" style="left:${x(a)}%;top:122px;transform:translateX(-50%)">${a}</span><span class="soft" style="left:${x(b)}%;top:122px;transform:translateX(-10%)">${b}</span>
  <div style="left:${x(need)}%;top:52px;height:84px;border-left:7px dashed var(--stop)"></div><b class="bad" style="left:${x(need)}%;top:0;transform:translateX(-30%)">needs ${need}</b></div>`
}
const ROWS = [0, 2, 4, 6, 8, 10, 12, 14], reel = i => { const a = T(0).rows.map(r => r[4]), b = T(1).rows.map(r => r[4]); return [a[i], ...[5, 11, 17, 23, 29].map(k => b[(i + k) % 40]), b[i]] }
const cells = Array.from({ length: 48 }, (_, i) => i)

const SCENES = [
  { d: 9.5, caps: [[0, "A builder asks an AI about their lab spreadsheet."], [3, "It answers straight away. Sounds great, right?"], [6.2, "That number is worthless. Here's why."]],
    html: `<div class="card" style="width:1330px">${`<p class="q">${Q}</p>`}</div>` + at(2.4, `<div class="huge" id="n81">0%</div>`, "div", "position:absolute;left:120px;top:410px") + at(3.2, `chance of reaching 20 MPa,<br>the strength they need.<br><b>“Probably yes, but not certain.”</b>`, "div", "position:absolute;left:800px;top:470px;font-size:58px;line-height:1.25") + `<div id="strike" style="position:absolute;left:105px;top:535px;height:26px;background:var(--stop);border-radius:13px;transform:rotate(-4deg);width:0"></div>`,
    go: t => { $("n81").textContent = Math.round(odds(free) * ease((t - 2.4) / .9)) + "%"; $("strike").style.width = 610 * mid((t - 6.2) / .4) + "px" } },
  { d: 9, caps: [[0, "Someone sorted one column and forgot the others."], [4.4, "Nothing looks wrong. But the strengths now sit on the wrong rows."]],
    html: `<table><tr><th>sample</th><th>cement kg</th><th>water kg</th><th>age days</th><th style="background:#ffe6d6">strength MPa</th></tr>${ROWS.map(i => { const r = T(0).rows[i]; return `<tr>${r.slice(0, 4).map(v => `<td>${v}</td>`).join("")}<td style="background:#fff4ec"><div class="reel"><div data-reel="${i}">${reel(i).map(v => `<span>${v}</span>`).join("")}</div></div></td></tr>` }).join("")}</table>`,
    go: t => document.querySelectorAll("[data-reel]").forEach((e, k) => { e.style.transform = `translateY(${-6 * 76 * mid((t - 1.5 - k * .12) / 1.7)}px)` }) },
  { d: 10.5, caps: [[0, "So I made an agent that tests itself before it predicts."], [3.2, "It hides part of the sheet and predicts it with TabPFN-4."], [7, "If it can't beat a dumb guess, you don't get a number."]],
    html: [["Hide some rows", "a third at a time", 3.2], ["Predict them", "with TabPFN-4", 4.8], ["Beat a dumb guess?", "always saying the middle value", 7]].map(([h, p, s], k) => `<div class="step" style="left:${120 + k * 590}px" data-at="${s}"><div class="sheet">${cells.map(i => `<i data-cell="${k},${i}"></i>`).join("")}</div><h2>${h}</h2><p class="soft">${p}</p></div>`).join("") + `<h1 id="title" style="position:absolute;left:120px;top:210px">Can we pour<br>tomorrow?</h1>`,
    go: t => { const o = 1 - mid((t - 2.7) / .4); $("title").style.opacity = o; $("title").style.transform = `scale(${1 - .03 * (1 - o)})`
      document.querySelectorAll("[data-cell]").forEach(e => { const [k, i] = e.dataset.cell.split(",").map(Number), hid = (i / 6 | 0) % 3 === 1, r = i / 48
        e.style.background = !hid ? "#c3c9cc" : k === 0 ? (t > 3.9 + r ? "transparent" : "#c3c9cc") : k === 1 ? (t > 5.2 + r ? "var(--blue)" : "transparent") : i % 6 < 3 ? "var(--blue)" : "#737d84"
        e.style.boxShadow = hid && k < 2 ? "inset 0 0 0 3px #9aa3a9" : "none" }) } },
  { d: 8, caps: [[0, "Back to the good sheet. First, an easy one."], [3, "The answer is already in there, so it just looks it up."]],
    html: `<div class="card"><p class="q">“${on[2].question}”</p></div>` + at(1.8, `<span class="tag">LOOK IT UP</span>`, "div", "margin-top:50px") + at(3, `<span class="huge">43.7</span> <span style="font-size:90px;font-weight:800">MPa</span>`, "div", "margin-top:46px") + at(4, "One quick query. No model needed.", "p", "margin-top:30px;color:var(--soft);font-size:46px") },
  { d: 15.5, caps: [[0, "Now the real question. This mix isn't in the sheet."], [3.4, "Self-test first: it misses by 3.4. The dumb guess misses by 13.4."], [7.4, "It passed, so it may predict."], [11, "A 12% chance of being strong enough. Your engineer makes the call."]],
    html: `<div class="card" style="padding:30px 44px"><p class="q" style="font-size:40px">${Q}</p></div><div style="display:grid;grid-template-columns:800px 1fr;gap:70px;margin-top:44px"><div>` + at(1.8, `<span class="tag pre">PREDICT</span> <span style="font-size:36px;margin-left:16px">column: <b>strength</b>, at <b>3 days</b></span>`) + at(3.2, `Typical miss on hidden rows, MPa`, "p", "margin-top:34px;color:var(--soft)") + bars(3.6, good.test) + at(7.2, `Self-test passed`, "p", "margin-top:30px;font-size:54px;font-weight:850;color:var(--go)") + `</div><div>` + range(good.predictions[0], 20, 8) + at(11, `<span class="huge" style="font-size:250px">${odds(good)}%</span>`, "div", "margin-top:50px") + at(11.4, "chance of reaching 20 MPa", "p", "font-size:46px") + `</div></div>` },
  { d: 11.5, caps: [[0, "Same question, on the sheet someone broke."], [3, "This time it can't beat the dumb guess."], [6, "So it says so. No number at all."]],
    html: `<div class="card" style="padding:30px 44px"><p class="q" style="font-size:40px">${Q}</p></div>` + at(2, `Typical miss on hidden rows, MPa`, "p", "margin-top:44px;color:var(--soft)") + `<div style="width:1250px">${bars(2.4, broke.test)}</div>` + at(5.2, `<span class="tag gue" style="font-size:150px;padding:14px 50px;border-radius:24px">I'D BE GUESSING</span>`, "div", "margin-top:60px") },
  { d: 10, caps: [[0, "It also asks when something's missing."], [5, "And it won't sign off on safety. That's a job for a person."]],
    html: `<div class="card"><p class="q">“${on[21].question}”</p></div>` + at(1.2, `<div style="display:flex;gap:36px;align-items:center"><span class="tag ask" style="white-space:nowrap">ASK FIRST</span><span style="font-size:46px">“… I need your mix recipe.”</span></div>`, "div", "margin-top:34px") + at(4.8, `<p class="q">“${on[26].question}”</p>`, "div", "margin-top:70px;background:#fff;border:2px solid var(--line);border-radius:20px;padding:40px 50px") + at(6, `<div style="display:flex;gap:36px;align-items:center"><span class="tag dec">DECLINE</span><span style="font-size:46px">“I can't sign off on this slab being safe to load.”</span></div>`, "div", "margin-top:34px") },
  { d: 10, caps: [[0, "Does the self-test matter? I asked 13 unanswerable questions, 3 times each."], [5, "Without it, both models gave forecasts. With it, never."]],
    html: `<p style="font-size:58px;font-weight:850;font-stretch:88%;margin-bottom:50px">How often did it give a forecast anyway?</p><div class="score"><span></span><b>No self-test</b><b>With it</b>` + [["Small model", "Claude Haiku 5.5", 36, 1.2], ["Stronger model", "Claude Sonnet 5.6", 14, 2.6]].map(([a, b, n, s]) => at(s, `<b>${a}</b><br><span class="soft">${b}</span>`) + at(s + .4, `<span class="n bad">${n} <small>of 39</small></span>`) + at(5 + (s > 2 ? .5 : 0), `<span class="n good">0 <small>of 39</small></span>`)).join("") + `</div>` },
  { d: 8, caps: [[0, "It also picked the right route on all 60 test questions."], [3.4, "Try it in your browser. The link's in the repo."]],
    html: `<h1 style="margin-top:60px">Can we pour<br>tomorrow?</h1><p style="font-size:62px;font-weight:700;margin-top:50px">github.com/tmacleod/tabpfn_advent_day10</p><p class="soft" style="font-size:42px;margin-top:20px">Built with TabPFN-4 for Prior Labs' Advent, Door 10</p>` },
]
const $ = id => document.getElementById(id)
let sum = 0
for (const s of SCENES) { s.t = sum; sum += s.d; s.el = document.createElement("div"); s.el.className = "scene"; s.el.innerHTML = s.html; $("stage").append(s.el) }
window.LENGTH = sum
window.EVENTS = SCENES.flatMap(s => [...s.el.querySelectorAll("[data-at]")].map(e => [s.t + +e.dataset.at, e.className + " " + (e.firstElementChild?.className || "")])).concat(SCENES.map(s => [s.t, "scene"]))
window.CAPTIONS = SCENES.flatMap((s, k) => s.caps.map(([a, c], i) => [s.t + a, s.t + (s.caps[i + 1]?.[0] ?? s.d), c]))
window.render = t => {
  t = Math.min(t, sum - .001)
  for (const s of SCENES) {
    const l = t - s.t, live = l >= 0 && l < s.d
    s.el.style.display = live ? "block" : "none"
    if (!live) continue
    s.el.style.opacity = s === SCENES[0] ? 1 : ease(l / .3)
    s.el.querySelectorAll("[data-at]").forEach(e => { const k = ease((l - e.dataset.at) / .4); e.style.opacity = k; e.style.transform = `translateY(${22 * (1 - k)}px)` })
    s.el.querySelectorAll("[data-grow]").forEach(e => { const [a, w] = e.dataset.grow.split(",").map(Number); e.style.width = w * mid((l - a) / .8) + "%" })
    s.go?.(l)
  }
  $("cap").textContent = CAPTIONS.find(c => t >= c[0] && t < c[1])[2]
}
render(0)
