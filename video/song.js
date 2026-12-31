// The music video. Words and their times: video/song_lines.txt. Numbers: docs/data.js, from saved runs.
const cl=x=>Math.max(0,Math.min(1,x)),ez=x=>1-(1-cl(x))**3,md=x=>{x=cl(x);return x*x*(3-2*x)}
const on=DATA.on,off=DATA.off,A=DATA.tables[0].rows,B=DATA.tables[1].rows,odds=r=>parseInt(r.predictions[0].odds_of_reaching_20)
const CHIP={ask:["ASK FIRST","#7a4fb5"],lookup:["LOOK IT UP","#1d5fbf"],predict:["PREDICT","#0b7a53"],guess:["I'D BE GUESSING","#c4400d"],decline:["DECLINE","#4a5259"]}
const bar=(n,v,m,c)=>`<div class="b"><span>${n}</span><div><i data-w="${70*v/m}" style="background:${c}"></i><b>${v.toFixed(1)}</b></div></div>`
const X={
 reel:()=>`<table><tr><th style="text-align:left">sample</th><th>cement kg</th><th>water kg</th><th>age days</th><th style="background:#ffd2b3">J: strength MPa</th></tr>${[0,2,4,6,8,10].map(i=>`<tr><td style="text-align:left">${A[i][0]}</td><td>${A[i][1]}</td><td>${A[i][2]}</td><td>${A[i][3]}</td><td style="background:#fff0e4"><div class="reel"><div data-reel>${[A[i][4],...[5,11,17,23].map(k=>B[(i+k)%40][4]),B[i][4]].map(v=>`<span>${v}</span>`).join("")}</div></div></td></tr>`).join("")}</table>`,
 n81:()=>`<div class="big" data-n="${odds(off[36])}">0%</div>`,
 n12:()=>`<div class="big" data-n="${odds(on[14])}">0%</div>`,
 fail:()=>`<p style="font-size:40px;font-weight:650">Typical miss on hidden rows, MPa. The broken sheet:</p>`+bar("TabPFN-4",on[36].test.typical_miss,14,"#1d5fbf")+bar("Dumb guess",on[36].test.dumb_guess_misses_by,14,"#8b959b"),
 pass:()=>`<p style="font-size:40px;font-weight:650">Self-test, good sheet. Typical miss, MPa:</p>`+bar("TabPFN-4",on[14].test.typical_miss,14,"#1d5fbf")+bar("Dumb guess",on[14].test.dumb_guess_misses_by,14,"#8b959b"),
 hide:()=>`<div style="display:grid;grid-template-columns:repeat(12,1fr);gap:14px">${Array.from({length:72},(_,i)=>`<i data-c="${i}" style="height:52px;border-radius:8px;background:#14181b"></i>`).join("")}</div>`,
 dots:()=>`<div style="display:grid;grid-template-columns:repeat(13,1fr);gap:16px">${Array.from({length:39},(_,i)=>`<i data-d="${i}" style="height:120px;border-radius:12px;border:6px solid #14181b"></i>`).join("")}</div>`,
 zero:()=>`<div style="display:grid;grid-template-columns:repeat(13,1fr);gap:16px">${Array.from({length:39},()=>`<i style="height:120px;border-radius:12px;border:6px solid #14181b"></i>`).join("")}</div>`,
 end:()=>`<p style="font-size:66px;font-weight:800">github.com/tmacleod/tabpfn_advent_day10</p><p style="font-size:40px;font-weight:600;margin-top:12px">Built with TabPFN-4. Forecasts aren't approvals: ask your engineer.</p>`,
}
const L=SONG.lines,s=document.getElementById("s")
L.forEach((l,k)=>{l.t=k?l.w[0][1]-.04:0;l.end=k+1<L.length?L[k+1].w[0][1]-.04:SONG.length
 const e=l.el=document.createElement("div");e.className="line "+l.who;const rob="HL".includes(l.who),words=l.w.map(w=>`<span>${w[0]}</span>`).join("")
 e.innerHTML=(rob?`<div class="echo" style="top:20px">${[0,1,2,3,4].map(()=>`<i>${(l.w.map(w=>w[0]).join(" ")+" ").repeat(9)}</i>`).join("")}</div>`:`<div class="bars"></div>`)+`<div class="txt">${words}</div>`+(l.x?`<div class="x">${X[l.x]()}</div>`:"")+`<div class="hud">CAN WE POUR TOMORROW?</div>`+(l.chip?`<div class="chip" style="background:${CHIP[l.chip][1]}">${CHIP[l.chip][0]}</div>`:"")+(l.note?`<div class="note">${l.note}</div>`:"")
 s.append(e)})
window.fit=()=>L.forEach(l=>{const e=l.el,t=e.querySelector(".txt");e.style.display="block";const x=e.querySelector(".x"),top=120,h=(x?1080-90-x.offsetHeight-40:1000)-top;t.style.top=top+"px"
 let a=60,b=l.who==="F"?230:520;while(b-a>4){const m=(a+b)/2;t.style.fontSize=m+"px";t.style.height="auto";const over=t.scrollHeight>h||[...t.children].some(c=>c.offsetWidth>1760);over?b=m:a=m}
 t.style.fontSize=a+"px";t.style.height=h+"px";e.style.display="none"})
window.render=t=>{let kick=0;for(const k of SONG.kicks){if(k>t)break;kick=k}const p=kick?Math.exp(-(t-kick)/.11):0
 for(const l of L){const live=t>=l.t&&t<l.end;l.el.style.display=live?"block":"none";if(!live)continue
  const q=t-l.t,T=l.el.querySelector(".txt"),rob="HL".includes(l.who),amp=l.who==="F"?.008:.04
  T.style.transform=`scale(${1+amp*p}) rotate(${l.who==="M"?-1.2*p:0}deg)`
  ;[...T.children].forEach((c,i)=>{const d=t-l.w[i][1]+.035;c.style.visibility=d>=0?"visible":"hidden";const k=ez(d/.11);c.style.transform=l.who==="F"?`translateY(${14*(1-k)}px)`:`scale(${1.5-.5*k}) skewX(${rob?18*(1-k):0}deg)`})
  const g=l.el.querySelector(".bars");if(g)g.style.transform=`translateX(${(t*60)%121}px)`
  l.el.querySelectorAll(".echo i").forEach((c,i)=>c.style.transform=`translateX(${(i%2?-1:1)*(q*190+30*p)-(i%2?0:600)}px)`)
  const x=l.el.querySelector(".x");if(!x)continue
  x.querySelectorAll("[data-n]").forEach(c=>{c.textContent=Math.round(c.dataset.n*ez(q/.45))+"%";c.style.transform=`scale(${1+.03*p})`;c.style.transformOrigin="0 100%"})
  x.querySelectorAll("[data-w]").forEach((c,i)=>c.style.width=c.dataset.w*md((q-.1-i*.2)/.45)+"%")
  x.querySelectorAll("[data-reel]").forEach((c,i)=>c.style.transform=`translateY(${-5*74*md((q-.2-i*.09)/.8)}px)`)
  x.querySelectorAll("[data-c]").forEach(c=>{const i=+c.dataset.c;c.style.opacity=(i/12|0)%3===1&&q>.4+(i%12)*.05?.12:1})
  x.querySelectorAll("[data-d]").forEach(c=>c.style.background=+c.dataset.d<36&&q>.1+c.dataset.d*.025?"#14181b":"transparent")
 }}
