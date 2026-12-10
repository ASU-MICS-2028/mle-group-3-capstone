// AirWatch Accra: reads data/forecasts.json (built by `python -m src.site_data`) and fills the page.
// Status always comes from the saved `warn` flag, never from the rounded chance.
"use strict";

const ADVICE = { // Draft wording from app/app.py; the Problem lead confirms it (issues #23, #25).
  warning: "Move PE, sports and assemblies indoors. Let parents of children with asthma know.",
  safe: "Outdoor activities can go ahead as normal.",
  no_data: "This sensor had no reading before 18:00, so there is no prediction. Use your usual judgement.",
};
const HEADLINE = { warning: "Warning: unhealthy air likely", safe: "Likely safe", no_data: "No prediction" };
const OUTCOME = {
  caught: "Bad day, warned in time",
  missed: "Bad day, missed",
  bad_no_forecast: "Bad day, no forecast (no reading before 18:00)",
  false_alarm: "False alarm",
  correct_safe: "Safe day, no warning",
  unknown: "No reading next day to check",
  no_prediction: "No prediction (no reading before 18:00)",
};
const ORDER = ["caught", "missed", "bad_no_forecast", "false_alarm", "correct_safe", "unknown", "no_prediction"];
const DAY = 864e5;

// Module icons from Lucide (ISC licence, lucide.dev), drawn in the text colour.
const svg = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const I = {
  warning: svg('<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/> <path d="M12 9v4"/> <path d="M12 17h.01"/>'),
  safe: svg('<circle cx="12" cy="12" r="10"/> <path d="m9 12 2 2 4-4"/>'),
  no_data: svg('<circle cx="12" cy="12" r="10"/> <path d="M8 12h8"/>'),
  list: svg('<path d="M8 2v4"/> <path d="M16 2v4"/> <rect width="18" height="18" x="3" y="4" rx="2"/> <path d="M3 10h18"/> <path d="M8 14h.01"/> <path d="M12 14h.01"/> <path d="M16 14h.01"/> <path d="M8 18h.01"/> <path d="M12 18h.01"/> <path d="M16 18h.01"/>'),
  gauge: svg('<path d="m12 14 4-4"/> <path d="M3.34 19a10 10 0 1 1 17.32 0"/>'),
  drop: svg('<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z"/>'),
  bars: svg('<path d="M3 3v16a2 2 0 0 0 2 2h16"/> <path d="M18 17V9"/> <path d="M13 17V5"/> <path d="M8 17v-3"/>'),
  eye: svg('<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/> <circle cx="12" cy="12" r="3"/>'),
  target: svg('<circle cx="12" cy="12" r="10"/> <circle cx="12" cy="12" r="6"/> <circle cx="12" cy="12" r="2"/>'),
  left: svg('<path d="m15 18-6-6 6-6"/>'),
  right: svg('<path d="m9 18 6-6-6-6"/>'),
  pin: svg('<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/> <circle cx="12" cy="10" r="3"/>'),
  locate: svg('<line x1="2" x2="5" y1="12" y2="12"/> <line x1="19" x2="22" y1="12" y2="12"/> <line x1="12" x2="12" y1="2" y2="5"/> <line x1="12" x2="12" y1="19" y2="22"/> <circle cx="12" cy="12" r="7"/>'),
  why: svg('<line x1="21" x2="14" y1="4" y2="4"/> <line x1="10" x2="3" y1="4" y2="4"/> <line x1="21" x2="12" y1="12" y2="12"/> <line x1="8" x2="3" y1="12" y2="12"/> <line x1="21" x2="16" y1="20" y2="20"/> <line x1="12" x2="3" y1="20" y2="20"/> <line x1="14" x2="14" y1="2" y2="6"/> <line x1="8" x2="8" y1="10" y2="14"/> <line x1="16" x2="16" y1="18" y2="22"/>'),
};

const $ = (sel) => document.querySelector(sel);
const toDate = (iso) => new Date(iso + "T00:00:00Z");
const iso = (date) => date.toISOString().slice(0, 10);
const addDays = (isoDate, n) => iso(new Date(toDate(isoDate).getTime() + n * DAY));
const fmtDate = (isoDate, opts = { weekday: "short", day: "numeric", month: "short", year: "numeric" }) =>
  toDate(isoDate).toLocaleDateString("en-GB", { ...opts, timeZone: "UTC" });
const pct = (x) => Math.round(x * 100) + "%";
const pm = (x) => (x == null ? "no reading" : `${x.toFixed(1)} µg/m³`);
const statusOf = (e) => (!e || e.today == null ? "no_data" : e.warn ? "warning" : "safe");
const coords = (s) => `${s.lat.toFixed(3)}° N, ${Math.abs(s.lon).toFixed(3)}° ${s.lon < 0 ? "W" : "E"}`;
const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } } };

// Fill <span data-k="meta.model_all.recall" data-f="pct"> with values from the JSON.
function fill(data) {
  const formats = { pct, date: (v) => fmtDate(v, { day: "numeric", month: "long", year: "numeric" }), pm: (v) => `${v} µg/m³` };
  document.querySelectorAll("[data-k]").forEach((el) => {
    const v = el.dataset.k.split(".").reduce((o, k) => (o == null ? o : o[k]), data);
    if (v != null) el.textContent = formats[el.dataset.f] ? formats[el.dataset.f](v) : v;
  });
}

function chance(e, meta) {
  // One decimal near the warning line, so 49.5% never reads as "50%" beside a safe verdict.
  if (e.p < 0.01) return "under 1%";
  if (e.p > 0.99) return "over 99%";
  return Math.abs(e.p - meta.threshold) < 0.01 ? (e.p * 100).toFixed(1) + "%" : pct(e.p);
}
const chanceShort = (e, meta) => chance(e, meta).replace("under ", "<").replace("over ", ">");

// PM2.5 colour scale, shared by the chart bars and the CSS scale bar.
const STOPS = [[0, [76, 217, 100]], [15, [197, 232, 74]], [35, [255, 179, 64]], [55, [255, 94, 87]], [75, [176, 74, 216]]];
function pmColor(v) {
  const x = Math.max(0, Math.min(75, v));
  for (let i = 1; i < STOPS.length; i++) {
    const [a, ca] = STOPS[i - 1], [b, cb] = STOPS[i];
    if (x <= b) { const t = (x - a) / (b - a); return `rgb(${ca.map((c, k) => Math.round(c + (cb[k] - c) * t)).join(",")})`; }
  }
  return "rgb(176,74,216)";
}

// ---------- Sky: background colour and drifting dust follow the evening's forecast ----------
const haze = (() => {
  const cv = document.getElementById("haze");
  if (!cv) return { set() {} };
  const ctx = cv.getContext("2d"), still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let parts = [], target = 40, boost = 1, tone = "255,255,255", running = false;
  const size = () => { const r = Math.min(2, devicePixelRatio || 1); cv.width = innerWidth * r; cv.height = innerHeight * r; ctx.setTransform(r, 0, 0, r, 0, 0); };
  const spawn = (fromEdge) => ({
    x: fromEdge ? -8 : Math.random() * innerWidth, y: Math.random() * innerHeight,
    r: 0.5 + Math.random() * 2.1, v: 0.06 + Math.random() * 0.32, a: 0.06 + Math.random() * 0.32, w: Math.random() * 6.28, fade: fromEdge ? 0 : 1,
  });
  function frame() {
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    while (parts.length < target) parts.push(spawn(false));
    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i];
      if (!still) { p.x += p.v; p.w += 0.008; p.y += Math.sin(p.w) * 0.12; }
      if (i >= target) p.fade -= 0.02; else if (p.fade < 1) p.fade += 0.02;
      if (p.fade <= 0) { parts.splice(i, 1); continue; }
      if (p.x > innerWidth + 8) Object.assign(p, spawn(true));
      ctx.beginPath(); ctx.fillStyle = `rgba(${tone},${Math.min(1, p.a * boost) * p.fade})`; ctx.arc(p.x, p.y, p.r, 0, 6.283); ctx.fill();
    }
    if (!still) requestAnimationFrame(frame);
  }
  size();
  addEventListener("resize", () => { size(); if (still) frame(); });
  return {
    set(level, sky) {
      // More particles, a little bolder, as PM2.5 rises: about 6 per µg/m³, up to 480 at 80 and above.
      target = Math.round(Math.min(480, Math.max(24, (level ?? 8) * 6)));
      boost = 0.8 + 0.6 * Math.min(1, (level ?? 8) / 80);
      tone = sky === "warning" ? "255,216,176" : sky === "no_data" ? "214,220,226" : "255,255,255";
      if (still) { parts = []; frame(); } else if (!running) { running = true; frame(); }
    },
  };
})();
const THEME = { safe: "#0d264b", warning: "#261a17", no_data: "#1b2127", night: "#0d1f3d" };
function setSky(sky, level) {
  document.body.dataset.sky = sky; haze.set(level, sky);
  const m = document.querySelector('meta[name="theme-color"]'); if (m && THEME[sky]) m.content = THEME[sky];
}
// The big number rolls to its new value, like a weather app's temperature.
function countTo(el, text) {
  const to = parseFloat(text.replace(/[<>]/g, "")), from = parseFloat(el.dataset.v);
  const draw = (v) => { el.innerHTML = `${String(v).replace(/^([<>])/, '<span class="lt">$1</span>')}<span class="u">%</span>`; };
  el.dataset.v = Number.isFinite(to) ? to : "";
  if (!Number.isFinite(to) || !Number.isFinite(from) || /[<>.]/.test(text) || matchMedia("(prefers-reduced-motion: reduce)").matches) return draw(text);
  const t0 = performance.now(), dur = 450, id = (el.dataset.anim = Math.random());
  const step = (t) => {
    if (el.dataset.anim != id) return;
    const k = Math.min(1, (t - t0) / dur), ease = 1 - Math.pow(1 - k, 3);
    draw(Math.round(from + (to - from) * ease));
    if (k < 1) requestAnimationFrame(step); else draw(text);
  };
  requestAnimationFrame(step);
}

// ---------- Forecast page modules ----------
function adviceMod(status, next) {
  return `<section class="mod mod-advice s-${status}" aria-live="polite">
    <p class="mh">Model forecast · ${fmtDate(next, { weekday: "short", day: "numeric", month: "short", year: "numeric" })}</p>
    <h2 class="adv-h">${HEADLINE[status]}</h2><p>${ADVICE[status]}</p></section>`;
}

function listMod(site, day, meta) {
  const rows = Array.from({ length: 10 }, (_, i) => addDays(day, -i)).filter((d) => d >= meta.first_evening).map((d) => {
    const e = site.byDate.get(d), st = statusOf(e), on = d === day;
    const p = e && e.today != null ? Math.max(e.p, 0.01) : 0;
    const label = on ? "Tonight" : fmtDate(d, { weekday: "short" });
    const bar = st === "no_data" ? "" : `<span class="fill" style="width:${(p * 100).toFixed(1)}%;background-size:${(100 / p).toFixed(0)}% 100%"></span>`;
    const tip = `${fmtDate(d)}: ${HEADLINE[st]}${st === "no_data" ? "" : `, chance ${chance(e, meta)}`}`;
    return `<li><a class="row${on ? " on" : ""}" href="#${d}/${site.id}" aria-label="${tip}"${on ? ' aria-current="date"' : ""}>
      <span class="rd">${label}<small>${fmtDate(d, { day: "numeric", month: "short" })}</small></span>
      <span class="track">${bar}<span class="tick" style="left:${(meta.threshold * 100).toFixed(2)}%"></span></span>
      <span class="rp${st === "no_data" ? " dim" : ""}">${st === "no_data" ? "–" : chanceShort(e, meta)}</span></a></li>`;
  }).join("");
  return `<section class="mod mod-list"><h2 class="mh">${I.list} Last 10 evenings</h2><ol>${rows}</ol>
    <p class="list-key"><span class="tick"></span> Warns from ${pct(meta.threshold)}. Select an evening to open it.</p></section>`;
}

function gaugeMod(e, meta) {
  const cx = 100, cy = 100, r = 74, p = e.p, col = e.warn ? "var(--warn)" : "var(--good)";
  const ang = (f) => ((135 + 270 * f) * Math.PI) / 180;
  const pt = (f, rad) => [cx + rad * Math.cos(ang(f)), cy + rad * Math.sin(ang(f))];
  let ticks = "";
  for (let i = 0; i <= 54; i++) {
    const f = i / 54, [x1, y1] = pt(f, r - 11), [x2, y2] = pt(f, r);
    ticks += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${f <= p ? col : "rgba(255,255,255,.22)"}" stroke-width="2.2" stroke-linecap="round"/>`;
  }
  const [t1x, t1y] = pt(meta.threshold, r - 19), [t2x, t2y] = pt(meta.threshold, r + 5), [tlx, tly] = pt(meta.threshold, r + 16);
  const [mx, my] = pt(p, r - 5.5), [ax, ay] = pt(0, r - 4), [bx, by] = pt(1, r - 4);
  return `<section class="mod mod-gauge"><h2 class="mh">${I.gauge} Chance</h2>
    <div class="gauge"><svg viewBox="0 0 200 182" role="img" aria-label="Chance tomorrow is unhealthy: ${chance(e, meta)}. Warning from ${pct(meta.threshold)}.">
      ${ticks}<line x1="${t1x}" y1="${t1y}" x2="${t2x}" y2="${t2y}" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>
      <text class="g-thr" x="${tlx}" y="${tly}" text-anchor="middle">${pct(meta.threshold)}</text>
      <circle cx="${mx}" cy="${my}" r="5" fill="#fff" stroke="rgba(0,0,0,.35)" stroke-width="2"/>
      <text class="g-num" x="100" y="108" text-anchor="middle">${chanceShort(e, meta)}</text>
      <text class="g-sub" x="100" y="128" text-anchor="middle">unhealthy</text>
      <text class="g-lab" x="${ax + 4}" y="${ay + 20}" text-anchor="middle">0</text><text class="g-lab" x="${bx - 4}" y="${by + 20}" text-anchor="middle">100</text></svg></div>
    <p class="mod-foot">Warns from ${pct(meta.threshold)}.</p></section>`;
}

function pmMod(site, e, day, meta) {
  const v = e.today, y = site.byDate.get(addDays(day, -1));
  const cat = v <= meta.who_guideline ? "Within the WHO guideline" : v <= meta.pm25_threshold ? `Above WHO's ${meta.who_guideline}, below ${meta.pm25_threshold}` : `Above ${meta.pm25_threshold}, the unhealthy level`;
  const at = (x) => `${(Math.min(75, x) / 75 * 100).toFixed(2)}%`;
  return `<section class="mod mod-pm"><h2 class="mh">${I.drop} PM2.5 today</h2>
    <div class="pm-top"><b class="pm-v">${v.toFixed(1)}</b><span class="pm-u">µg/m³</span></div>
    <p class="pm-cat">${cat}</p>
    <div class="scale" role="img" aria-label="${v.toFixed(1)} µg/m³ on a scale from 0 to 75">
      <div class="scale-bar"></div><i class="scale-dot" style="left:${at(v)}"></i>
      <span class="scale-mark" style="left:${at(meta.who_guideline)}">${meta.who_guideline} WHO</span>
      <span class="scale-mark" style="left:${at(meta.pm25_threshold)}">${meta.pm25_threshold} unhealthy</span></div>
    <p class="pm-note">Average so far today, up to 18:00.${y && y.mean != null ? ` Yesterday averaged ${pm(y.mean)}.` : ""}</p></section>`;
}

function chart(site, day, meta, width = 600) {
  // Drawn at the figure's real pixel width, so labels stay 11px on phones and wide screens alike.
  const W = Math.max(280, Math.round(width)), H = 196, L = 4, R = 4, T = 24, B = 36, n = 14;
  const days = Array.from({ length: n }, (_, i) => addDays(day, i - n + 1));
  // Before 18:00 on the chosen evening, earlier days are complete but today is only partly known.
  const vals = days.map((d, i) => { const e = site.byDate.get(d); return e ? (i === n - 1 ? e.today : e.mean) : null; });
  const shown = vals.filter((v) => v != null);
  const top = Math.max(50, ...shown) * 1.1, base = H - B;
  const y = (v) => T + (base - T) * (1 - v / top);
  const slot = (W - L - R) / n, bw = Math.min(16, slot * 0.42), sparse = slot < 30;
  const lim = y(meta.pm25_threshold);
  const cols = vals.map((v, i) => {
    const cx = L + slot * i + slot / 2, now = i === n - 1, d = days[i];
    const lab = !sparse || i % 2 === (n - 1) % 2;
    const dl = `<text x="${cx}" y="${H - 19}" text-anchor="middle"${now ? ' class="now-l"' : ""}>${now ? "Today" : lab ? fmtDate(d, { weekday: "narrow" }) : ""}</text>
      <text x="${cx}" y="${H - 5}" text-anchor="middle">${lab || now ? +d.slice(8) : ""}</text>`;
    if (v == null) return `${dl}<circle cx="${cx}" cy="${base - 4}" r="2.5" fill="rgba(255,255,255,.35)"><title>${fmtDate(d)}: no reading</title></circle>`;
    const h = Math.max(bw, base - y(v));
    return `${dl}<rect x="${cx - bw / 2}" y="${base - h}" width="${bw}" height="${h}" rx="${bw / 2}" fill="${pmColor(v)}"${now ? ' fill-opacity=".5" stroke="#fff" stroke-width="1.2" stroke-dasharray="3 2"' : ""}><title>${fmtDate(d)}: ${pm(v)}${now ? " before 18:00" : ""}</title></rect>
      ${!sparse || now || v > meta.pm25_threshold ? `<text class="val" x="${cx}" y="${base - h - 6}" text-anchor="middle">${Math.round(v)}</text>` : ""}`;
  }).join("");
  const label = `Daily PM2.5 at ${site.name} for the 14 days to ${fmtDate(day)}: ${shown.length} days with readings, highest ${shown.length ? Math.max(...shown).toFixed(0) : "none"} µg/m³; ${vals.filter((v) => v > meta.pm25_threshold).length} above ${meta.pm25_threshold}.`;
  return `<figure class="chart" data-site="${site.id}"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${label}">
    <line class="base" x1="${L}" x2="${W - R}" y1="${base}" y2="${base}"/>
    <line class="limit" x1="${L}" x2="${W - R}" y1="${lim}" y2="${lim}"/>
    ${cols}</svg>
    <figcaption>Daily average PM2.5 in µg/m³. The dashed bar is today up to 18:00, all the forecast knew.</figcaption></figure>`;
}

function nextMod(e, day, meta) {
  const next = addDays(day, 1), wd = fmtDate(next, { weekday: "long" });
  let body, peek;
  if (!e || e.today == null) {
    peek = "–";
    body = `<p>No forecast was made.${e && e.next != null ? ` ${wd} averaged ${pm(e.next)}.` : ""}</p>${e ? `<span class="chip"><i class="o o-${e.outcome}"></i>${OUTCOME[e.outcome]}</span>` : ""}`;
  } else if (e.next == null) {
    peek = "–";
    body = `<p>The archive has no full-day reading for ${fmtDate(next)}, so this forecast cannot be checked.</p><span class="chip"><i class="o o-unknown"></i>${OUTCOME.unknown}</span>`;
  } else {
    peek = e.next.toFixed(1);
    body = `<div class="pm-top"><b class="pm-v">${e.next.toFixed(1)}</b><span class="pm-u">µg/m³</span></div>
      <p>${wd} averaged ${e.next > meta.pm25_threshold ? "above" : "at or below"} ${meta.pm25_threshold}.</p>
      <span class="chip"><i class="o o-${e.outcome}"></i>${OUTCOME[e.outcome]}</span>`;
  }
  return `<details class="mod mod-next"><summary><span class="mh">${I.eye} What happened next</span>
      <span class="peek"><span class="blur" aria-hidden="true">${peek}</span><small>${I.eye} Reveal ${wd}</small></span></summary>
    <div class="next-body">${body}</div></details>`;
}

function recMod(site) {
  const m = site.model, weak = m.recall != null && m.recall < 0.5, all = m.all_bad || 1;
  const seg = (k, n) => (n ? `<span class="${k}" style="flex:${n}"></span>` : "");
  return `<section class="mod mod-rec"><h2 class="mh">${I.target} Test season here</h2>
    <div class="rec-a"><div class="rec-big"><b>${m.caught}</b><span>of ${m.all_bad} bad days warned</span></div></div>
    <div class="rec-b"><div class="stack" role="img" aria-label="${m.caught} warned, ${m.missed} missed, ${m.bad_no_forecast} with no forecast, of ${m.all_bad} bad days">${seg("caught", m.caught)}${seg("missed", m.missed)}${seg("bnf", m.bad_no_forecast)}</div>
    <ul class="rec-legend"><li><i class="sw caught"></i>Warned in time<b>${m.caught}</b></li><li><i class="sw missed"></i>Missed<b>${m.missed}</b></li>
      <li><i class="sw bnf"></i>No reading before 18:00<b>${m.bad_no_forecast}</b></li></ul></div>
    <div class="rec-c"><p class="rec-fa">${m.false_alarm} false alarm${m.false_alarm === 1 ? "" : "s"} on safe days.</p>
    ${weak ? `<p class="weak-note">Bad days are rare here and the forecast missed most of them. Treat “Likely safe” here with care.</p>` : ""}
    <a class="more" href="record.html#${site.id}">See every evening ${I.right}</a></div></section>`;
}


const ug = (v) => `${v.toFixed(1)} µg/m³`;
const WHY = { // Plain names for the model's eight inputs (src/features.py).
  pm25_today: ["Today so far", ug],
  pm25_last6h: ["Last 6 hours", ug],
  pm25_peak_hour: ["Today's worst hour", ug],
  pm25_yesterday: ["Yesterday", ug],
  pm25_change_1d: ["Change since yesterday", (v) => `${v > 0 ? "+" : ""}${v.toFixed(1)} µg/m³`],
  pm25_mean_3d: ["3-day average", ug],
  pm25_mean_7d: ["7-day average", ug],
  days_above_7d: ["Bad days in the past week", (v) => `${Math.round(v)} of 7`],
};
function whyRows(e, features, top = 5) {
  const items = features.map((f, i) => ({ f, c: e.c[i], x: e.x[i] })).sort((a, b) => Math.abs(b.c) - Math.abs(a.c));
  const scale = Math.max(1, ...items.map((t) => Math.abs(t.c)));
  return `<ol class="why">${items.slice(0, top).map(({ f, c, x }) => {
    const [label, fmt] = WHY[f] || [f, (v) => String(v)], up = c >= 0;
    return `<li><span class="w-l">${label}<small>${x == null ? "no reading" : fmt(x)}</small></span>
      <span class="w-bar" aria-hidden="true"><i class="${up ? "up" : "down"}" style="${up ? "left" : "right"}:50%;width:${((Math.abs(c) / scale) * 50).toFixed(1)}%"></i></span>
      <span class="w-v ${up ? "up" : "down"}">${up ? "Raised" : "Lowered"}</span></li>`;
  }).join("")}</ol>`;
}
function whyMod(e, meta) {
  if (!e || !e.c || !meta.features) return "";
  const items = meta.features.map((f, i) => ({ f, c: e.c[i], x: e.x[i] })).sort((a, b) => Math.abs(b.c) - Math.abs(a.c));
  const scale = Math.max(1, ...items.map((t) => Math.abs(t.c)));
  const shown = items.slice(0, 5);
  const rows = shown.map(({ f, c, x }) => {
    const [label, fmt] = WHY[f] || [f, (v) => String(v)], up = c >= 0;
    const w = (Math.abs(c) / scale) * 50;
    return `<li><span class="w-l">${label}<small>${x == null ? "no reading" : fmt(x)}</small></span>
      <span class="w-bar" aria-hidden="true"><i class="${up ? "up" : "down"}" style="${up ? "left" : "right"}:50%;width:${w.toFixed(1)}%"></i></span>
      <span class="w-v ${up ? "up" : "down"}">${up ? "Raised" : "Lowered"}</span></li>`;
  }).join("");
  return `<section class="mod mod-why"><h2 class="mh">${I.why} Why this forecast</h2><ol class="why">${rows}</ol>
    <p class="mod-foot dim">Each bar is how far that input moved the chance from a typical evening.${items.length > shown.length ? ` ${items.length - shown.length} smaller inputs not shown.` : ""}</p></section>`;
}

function forecastPage(data) {
  const { meta } = data, input = $("#evening");
  input.min = meta.first_evening; input.max = meta.last_evening;
  const valid = (d) => /^\d{4}-\d{2}-\d{2}$/.test(d || "") && d >= meta.first_evening && d <= meta.last_evening;
  const state = () => {
    const [d, s] = decodeURIComponent(location.hash.slice(1)).split("/");
    const site = data.sites.find((x) => x.id === s) || data.sites.find((x) => x.id === store.get("aw-site")) || data.sites[0];
    return { day: valid(d) ? d : meta.last_evening, site };
  };
  const go = (day, site) => { if (valid(day)) location.hash = `${day}/${site.id}`; };

  $("#switch").innerHTML = data.sites.map((s) => `<button type="button" data-site="${s.id}">${s.name}</button>`).join("");
  const render = () => {
    const { day, site } = state(), e = site.byDate.get(day), status = statusOf(e), next = addDays(day, 1);
    store.set("aw-site", site.id);
    input.value = day;
    $("#when-text").textContent = `${fmtDate(day, { weekday: "short", day: "numeric", month: "short", year: "numeric" })} · 18:00`;
    $("[data-step='-1']").disabled = day <= meta.first_evening;
    $("[data-step='1']").disabled = day >= meta.last_evening;
    document.querySelectorAll("#switch button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.site === site.id));
    $("#place").textContent = site.name;
    $("#coords").textContent = `Accra · ${coords(site)}`;
    if (status === "no_data") {
      $("#big").innerHTML = '<span class="none">No data</span>'; $("#big").dataset.v = "";
      $("#big-label").textContent = "No prediction this evening";
      $("#status-line").innerHTML = "No reading before 18:00";
    } else {
      const c = chanceShort(e, meta);
      countTo($("#big"), c.replace("%", ""));
      $("#big-label").textContent = `chance tomorrow's air is unhealthy`;
      $("#status-line").innerHTML = `<b>${HEADLINE[status]}</b> · <span class="nw">Today ${e.today.toFixed(1)} µg/m³</span>`;
    }
    $("#picked").textContent = `What a school head would have seen at 18:00 on ${fmtDate(day, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}, for ${fmtDate(next, { weekday: "long" })}.`;
    setSky(status, e && e.today);
    const mods = $("#mods");
    mods.innerHTML = adviceMod(status, next) + listMod(site, day, meta)
      + (status === "no_data" ? "" : gaugeMod(e, meta)) + nextMod(e, day, meta)
      + (status === "no_data" ? "" : pmMod(site, e, day, meta))
      + (status === "no_data" ? "" : whyMod(e, meta))
      + `<section class="mod mod-chart"><h2 class="mh">${I.bars} Last 14 days<span class="mh-key"><i></i>${meta.pm25_threshold} unhealthy</span></h2><figure class="chart" data-site="${site.id}"></figure></section>`
      + recMod(site);
    mods.classList.toggle("mod-no-gauge", status === "no_data");
    mods.classList.remove("swap"); void mods.offsetWidth; mods.classList.add("swap");
    drawChart();
  };
  const drawChart = () => {
    const fig = $("#mods .chart"); if (!fig) return;
    const { day, site } = state();
    fig.outerHTML = chart(site, day, meta, fig.clientWidth);
  };
  let rt; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(drawChart, 120); });
  input.addEventListener("change", () => go(input.value, state().site));
  document.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", () => { const s = state(); go(addDays(s.day, +b.dataset.step), s.site); }));
  $("#latest").addEventListener("click", () => go(meta.last_evening, state().site));
  $(".when-l").addEventListener("click", () => { try { input.showPicker(); } catch { input.focus(); } });
  // Swipe sideways on the hero to change sensor, like paging between places in a weather app.
  let t0 = null;
  $(".hero").addEventListener("touchstart", (ev) => { t0 = ev.touches[0]; }, { passive: true });
  $(".hero").addEventListener("touchend", (ev) => {
    if (!t0) return;
    const t = ev.changedTouches[0], dx = t.clientX - t0.clientX, dy = t.clientY - t0.clientY; t0 = null;
    if (Math.abs(dx) < 60 || Math.abs(dy) > 50) return;
    const s = state(), i = data.sites.indexOf(s.site), n = data.sites.length;
    go(s.day, data.sites[(i + (dx < 0 ? 1 : -1) + n) % n]);
  }, { passive: true });
  $("#switch").addEventListener("click", (ev) => { const b = ev.target.closest("button"); if (b) go(state().day, data.sites.find((s) => s.id === b.dataset.site)); });
  addEventListener("keydown", (ev) => {
    if (ev.target.closest("input, textarea, select") || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") { const s = state(); go(addDays(s.day, ev.key === "ArrowLeft" ? -1 : 1), s.site); }
  });
  addEventListener("hashchange", render);
  render();
}


// ---------- Live page ----------
// The reading inside a chip coloured on the PM2.5 scale, with text dark or light for contrast.
function badge(v) {
  const c = pmColor(v), [r, g, b] = c.match(/\d+/g).map(Number);
  // Dark or white text, whichever contrasts more with this badge colour (WCAG relative luminance).
  const L = [r, g, b].map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((sum, v, k) => sum + v * [0.2126, 0.7152, 0.0722][k], 0);
  // Black (not near-black) guarantees at least 4.5:1 with one of the two for any colour.
  const ink = (L + 0.05) / 0.05 > 1.05 / (L + 0.05) ? "#000000" : "#ffffff";
  return `<b class="badge" style="background:${c};color:${ink}">${Math.round(v)}</b>`;
}
const hhmm = (isoUtc) => { const t = new Date(isoUtc); return t.toISOString().slice(11, 16); };
const dayOf = (isoUtc) => isoUtc.slice(0, 10);
function livePage(data) {
  const sites = data.sites, withNow = sites.filter((s) => s.now != null);
  const today = dayOf(data.generated_at);
  const vals = withNow.map((s) => s.now).sort((a, b) => a - b);
  const median = vals.length ? (vals.length % 2 ? vals[(vals.length - 1) / 2] : (vals[vals.length / 2 - 1] + vals[vals.length / 2]) / 2) : null;
  const above = withNow.filter((s) => s.now > 35).length;
  const fc = sites.filter((s) => s.forecast), warn = fc.filter((s) => s.forecast.warn);
  const ageH = (Date.now() - new Date(data.generated_at)) / 36e5;
  $("#live-sub").textContent = `Updated ${fmtDate(today, { day: "numeric", month: "short" })}, ${hhmm(data.generated_at)} · ${withNow.length} sensors across the city`;
  if (median == null) {
    $("#big").innerHTML = '<span class="none">No data</span>';
    $("#big-label").textContent = "No live readings came through";
  } else {
    $("#big").innerHTML = `${Math.round(median)}<span class="uu">µg/m³</span>`;
    $("#big-label").textContent = "PM2.5, middle of the latest readings";
    $("#status-line").innerHTML = `<b>${above} of ${withNow.length}</b> sites above 35 right now`;
  }
  setSky(median > 35 ? "warning" : "safe", median);
  if (ageH > 36) { const box = $("#error"); box.hidden = false; box.textContent = `These readings are from ${fmtDate(today)}; the hourly update may have stopped.`; }

  const days = [...new Set(fc.map((s) => s.forecast.d))].sort();
  const first = days[0], last = days[days.length - 1];
  const span = !days.length ? "" : first === last ? fmtDate(first, { day: "numeric", month: "short" })
    : first.slice(0, 7) === last.slice(0, 7) ? `${+first.slice(8)}–${fmtDate(last, { day: "numeric", month: "short" })}`
    : `${fmtDate(first, { day: "numeric", month: "short" })} – ${fmtDate(last, { day: "numeric", month: "short" })}`;
  const status = warn.length ? "warning" : fc.length ? "safe" : "no_data";
  const head = warn.length ? `Warnings at ${warn.length} of ${fc.length} sites` : fc.length ? `No warnings at ${fc.length} sites` : "No forecast yet";
  const advice = warn.length ? `Schools near a warning site: ${ADVICE.warning.charAt(0).toLowerCase() + ADVICE.warning.slice(1)}` : fc.length ? ADVICE.safe : "The live feed is too thin for a forecast at any site.";
  const summary = `<section class="mod mod-advice s-${status}"><p class="mh">Model forecast · ${span}</p>
    <h2 class="adv-h">${head}</h2><p>${advice}</p></section>`;

  const rows = sites.map((s) => {
    const f = s.forecast, st = f ? (f.warn ? "warning" : "safe") : "no_data";
    const when = s.now_at ? (dayOf(s.now_at) === today ? hhmm(s.now_at) : `${fmtDate(dayOf(s.now_at), { day: "numeric", month: "short" })}, ${hhmm(s.now_at)}`) : "";
    const chip = f ? `<span class="lf s-${st}">${f.warn ? "Warning" : "Likely safe"} · ${chanceShort(f, { threshold: data.threshold })}</span>` : `<span class="lf s-no_data">No forecast</span>`;
    const body = f ? `<p>Forecast made at 18:00 on ${fmtDate(f.d, { weekday: "long", day: "numeric", month: "long" })} for ${fmtDate(f.for, { weekday: "long", day: "numeric", month: "long" })}. That day up to 18:00 averaged ${pm(f.today)}.</p>${f.c ? whyRows(f, data.features, 4) : ""}`
      : `<p>Not enough readings before 18:00 on any recent evening (needs ${data.min_cut_hours} hours).</p>`;
    return `<details class="lrow" id="site-${s.id}"><summary>
        <span class="ln">${s.name}<small>${s.now != null ? `Latest reading ${when}` : "No recent reading"}</small></span>
        <span class="lnow">${s.now != null ? `${badge(s.now)}<small>µg/m³</small>` : "–"}</span>
        ${chip}<span class="lchev" aria-hidden="true">${I.right}</span></summary><div class="lbody">${body}</div></details>`;
  }).join("");
  const list = `<section class="mod mod-sites"><h2 class="mh">${I.list} Across Accra<span class="mh-key mh-plain">Now · Latest forecast</span></h2>${rows}</section>`;

  const ck = data.checked;
  const how = `<section class="mod mod-how"><h2 class="mh">${I.eye} How the live page works</h2>
    <p><b>Right now</b> is the latest hourly PM2.5 from each sensor, straight from OpenAQ. No model is involved.</p>
    <p><b>Forecasts</b> use the same saved model and rules as the rest of the site. The live feed fills in late, so each site's forecast is for the most recent evening with at least ${data.min_cut_hours} hours of readings before 18:00.</p>
    ${ck && ck.recall ? `<p>The model learnt from two other sensors. Checked unchanged at these sites, it warned on ${pct(ck.recall.est)} of bad days, and ${pct(ck.precision.est)} of its warnings were right.</p>` : ""}
    <a class="more" href="replay.html">See how it did over a whole year ${I.right}</a></section>`;
  const near = `<section class="mod mod-near"><h2 class="mh">${I.pin} Near you</h2>
    <form id="find" role="search"><label class="sr-only" for="find-q">A place in Greater Accra</label>
      <input id="find-q" type="search" placeholder="e.g. Madina, Osu, Legon" autocomplete="off" enterkeyhint="search">
      <button type="submit">Find</button><button type="button" id="find-me">${I.locate} Use my location</button></form>
    <p class="find-msg" id="find-msg" aria-live="polite"></p>
    <p class="find-note">Greater Accra only. Places you type are looked up on <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>. If you share your location, it stays on this device.</p></section>`;
  $("#mods").innerHTML = near + summary + list + how;
  nearYou(sites);
}

// ---------- Near you (Live page) ----------
// Finds the closest live sensor to a typed place or to the browser's location. It shows that
// sensor's row; it does not estimate the air between sensors (no such method has been tested).
// Typed places go to OpenStreetMap's Nominatim: one request per search, never while typing,
// because its usage policy forbids autocomplete. The browser's location never leaves the device.
const GREATER_ACCRA = "-0.52,6.12,0.72,5.45"; // viewbox for the search: west, north, east, south
const FAR_KM = 5; // ponytail: a judgement, not a measured range; past it the page warns the air may differ
const esc = (t) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
function km(a, b) { // great-circle (haversine) distance
  const r = Math.PI / 180;
  const h = Math.sin(((b.lat - a.lat) * r) / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(((b.lon - a.lon) * r) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}
function nearYou(sites) {
  const msg = $("#find-msg"), go = $("#find button[type=submit]"), cache = new Map();
  const show = (where, at) => {
    const [s, d] = sites.map((x) => [x, km(at, x)]).sort((a, b) => a[1] - b[1])[0];
    const dist = d < 1 ? "under 1 km" : `${d.toFixed(d < 10 ? 1 : 0)} km`;
    document.querySelectorAll(".lrow.near").forEach((r) => r.classList.remove("near"));
    const row = document.getElementById(`site-${s.id}`), sum = row.querySelector("summary");
    row.classList.add("near");
    row.open = true;
    // The answer stays where the user is looking: the row's reading and forecast, copied up here.
    msg.innerHTML = `Nearest sensor to ${where}: <b>${s.name}</b>, ${dist} away.${d > FAR_KM ? " That is far, so the air where you are may differ." : ""}
      <span class="near-now"><span class="lnow">${sum.querySelector(".lnow").innerHTML}</span>${sum.querySelector(".lf").outerHTML}<a href="#site-${s.id}">Details below</a></span>`;
  };
  $("#find").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const q = $("#find-q").value.trim(), key = q.toLowerCase();
    if (!q || go.disabled) return;
    if (!cache.has(key)) {
      go.disabled = true;
      msg.textContent = "Looking it up…";
      try {
        const r = await fetch("https://nominatim.openstreetmap.org/search?format=jsonv2&addressdetails=1&limit=5&countrycodes=gh&bounded=1"
          + `&viewbox=${GREATER_ACCRA}&accept-language=en&q=${encodeURIComponent(q)}`);
        if (!r.ok) throw new Error(r.status);
        const p = (await r.json()).find((x) => /Greater Accra/i.test((x.address && x.address.state) || ""));
        // Name the area too, so a surprising match shows (a fuel station called "Kumasi" is in Accra).
        const name = p && (p.name || p.display_name.split(",")[0]);
        const area = p && ["suburb", "neighbourhood", "quarter", "town", "city", "village"].map((k) => p.address[k]).find((v) => v && v !== name);
        cache.set(key, p ? { name: area ? `${name}, ${area}` : name, lat: +p.lat, lon: +p.lon } : null);
      } catch {
        msg.textContent = "The place search is not answering right now. Pick a site from the list below.";
        return;
      } finally { go.disabled = false; }
    }
    const hit = cache.get(key);
    if (hit) show(esc(hit.name), hit);
    else msg.textContent = `No place called "${q}" found in Greater Accra. Try a nearby area or landmark.`;
  });
  $("#find-me").addEventListener("click", () => {
    if (!navigator.geolocation) { msg.textContent = "This browser cannot share a location. Type a place instead."; return; }
    msg.textContent = "Finding you…";
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const at = { lat: pos.coords.latitude, lon: pos.coords.longitude }, [w, n, e, s] = GREATER_ACCRA.split(",").map(Number);
        if (at.lon < w || at.lon > e || at.lat < s || at.lat > n) msg.textContent = "You seem to be outside Greater Accra. These sensors only cover Accra.";
        else show("you", at);
      },
      () => { msg.textContent = "Location not shared. Type a place instead."; },
      { timeout: 10000, maximumAge: 600000 });
  });
}

// ---------- Track record page ----------
function season(site, months, meta, width = 640) {
  // Bad days per month, split by what the forecast did; false alarms hang below the line.
  const W = Math.max(300, Math.round(width)), H = 200, L = 4, R = 4, T = 18, mid = 146, n = months.length, slot = (W - L - R) / n, bw = Math.min(26, slot * 0.56);
  const tally = months.map(([key, list]) => {
    const c = { caught: 0, missed: 0, bad_no_forecast: 0, false_alarm: 0 };
    list.forEach((e) => { if (e.outcome in c) c[e.outcome]++; });
    return [key, c];
  });
  const top = Math.max(5, ...tally.map(([, c]) => c.caught + c.missed + c.bad_no_forecast));
  const fa = Math.max(3, ...tally.map(([, c]) => c.false_alarm));
  const u = (mid - T) / top, d = Math.min(u, (H - mid - 30) / fa);
  const cols = tally.map(([key, c], i) => {
    const x = L + slot * i + (slot - bw) / 2, cx = x + bw / 2;
    let y = mid, parts = "";
    for (const [k, cls] of [["caught", "s-c"], ["missed", "s-m"], ["bad_no_forecast", "s-n"]]) {
      if (!c[k]) continue;
      const h = c[k] * u; y -= h;
      parts += `<rect class="${cls}" x="${x}" y="${y}" width="${bw}" height="${Math.max(1, h - 1.5)}" rx="3"/>`;
    }
    const total = c.caught + c.missed + c.bad_no_forecast;
    const label = fmtDate(key + "-01", { month: "short" });
    const tip = `${fmtDate(key + "-01", { month: "long", year: "numeric" })}: ${total} bad days (${c.caught} warned, ${c.missed} missed, ${c.bad_no_forecast} no forecast), ${c.false_alarm} false alarms`;
    return `<g><title>${tip}</title>${parts}${total ? `<text class="val" x="${cx}" y="${y - 5}" text-anchor="middle">${total}</text>` : ""}
      ${c.false_alarm ? `<rect class="s-f" x="${x}" y="${mid + 3}" width="${bw}" height="${c.false_alarm * d}" rx="3"/>` : ""}
      <text x="${cx}" y="${H - 4}" text-anchor="middle">${label}</text></g>`;
  }).join("");
  return `<h2 class="mh">${I.bars} Month by month at ${site.name}</h2>
    <svg class="season-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Bad days per month at ${site.name}, split into warned, missed and no forecast, with false alarms below the line">
      <line class="base" x1="${L}" x2="${W - R}" y1="${mid + 1.5}" y2="${mid + 1.5}"/>${cols}</svg>
    <p class="season-key"><span><i class="sw caught"></i>Warned</span><span><i class="sw missed"></i>Missed</span><span><i class="sw bnf"></i>No forecast</span><span><i class="sw fa"></i>False alarms (below the line)</span></p>`;
}

function recordPage(data) {
  const { meta } = data, rows = [["Our model", "model"], ["Simple rule: tomorrow = today", "naive"]];
  $("#compare tbody").innerHTML = data.sites.flatMap((s) => rows.map(([label, k], i) => {
    const r = s[k];
    return `<tr class="${k}">${i ? "" : `<th rowspan="2" scope="rowgroup">${s.name}</th>`}<td class="m">${label}</td><td>${r.caught} of ${r.bad_days}</td><td>${r.false_alarm}</td><td>${r.correct_safe}</td></tr>`;
  })).join("");
  $("#legend").innerHTML = ORDER.map((o) => `<span><i class="o o-${o}"></i>${OUTCOME[o]} <b data-o="${o}"></b></span>`).join("");
  const places = $("#places");
  places.insertAdjacentHTML("beforeend", data.sites.map((s) => `<label><input type="radio" name="place" value="${s.id}"><span>${s.name}</span></label>`).join(""));
  const render = () => {
    const id = decodeURIComponent(location.hash.slice(1));
    const site = data.sites.find((s) => s.id === id) || data.sites[0];
    places.querySelector(`input[value="${site.id}"]`).checked = true;
    const counts = Object.fromEntries(ORDER.map((o) => [o, 0]));
    const months = new Map();
    for (const e of site.evenings) {
      if (e.d < meta.first_evening) continue;
      counts[e.outcome]++;
      const key = e.d.slice(0, 7);
      if (!months.has(key)) months.set(key, []);
      months.get(key).push(e);
    }
    document.querySelectorAll("[data-o]").forEach((b) => { b.textContent = counts[b.dataset.o]; });
    const box = $("#season");
    box.innerHTML = season(site, [...months], meta, box.clientWidth - 32);
    const dow = ["M", "T", "W", "T", "F", "S", "S"].map((d) => `<span class="dow" aria-hidden="true">${d}</span>`).join("");
    $("#months").innerHTML = [...months].map(([key, list]) => {
      const lead = (toDate(list[0].d).getUTCDay() + 6) % 7;
      const cells = list.map((e) => {
        const tip = `${fmtDate(e.d)}: ${OUTCOME[e.outcome]}${e.p == null ? "" : `. Chance ${chance(e, meta)}, next day ${pm(e.next)}`}`;
        return `<a class="cell o-${e.outcome}" href="replay.html#${e.d}/${site.id}" title="${tip}" aria-label="${tip}">${+e.d.slice(8)}</a>`;
      }).join("");
      return `<section class="month glass"><h3>${fmtDate(key + "-01", { month: "long", year: "numeric" })}</h3>
        <div class="days">${dow}${"<span></span>".repeat(lead)}${cells}</div></section>`;
    }).join("");
  };
  places.addEventListener("change", (ev) => { location.hash = ev.target.value; });
  let rt; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(render, 150); });
  addEventListener("hashchange", render);
  render();
}

if (document.body.dataset.sky === "night") haze.set(10, "night");
if (document.body.dataset.page === "live") {
  fetch("data/live.json", { cache: "no-store" })
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(livePage)
    .catch(() => {
      const box = $("#error"); box.hidden = false;
      box.innerHTML = 'Live readings are not available right now. <a href="replay.html">See the replay of past evenings</a>.';
      setSky("night", 10);
    });
} else fetch("data/forecasts.json")
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((data) => {
    data.sites.forEach((s) => { s.byDate = new Map(s.evenings.map((e) => [e.d, e])); });
    fill(data);
    const page = document.body.dataset.page;
    if (page === "forecast") forecastPage(data);
    if (page === "record") recordPage(data);
  })
  .catch((err) => {
    const box = $("#error");
    if (box) { box.hidden = false; box.textContent = `Could not load the forecast data (${err.message}). Try reloading the page.`; }
  });
