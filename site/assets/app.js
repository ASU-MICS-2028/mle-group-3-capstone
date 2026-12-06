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

// Fill <span data-k="meta.model_all.recall" data-f="pct"> with values from the JSON.
function fill(data) {
  const formats = { pct, date: (v) => fmtDate(v, { day: "numeric", month: "long", year: "numeric" }), pm: (v) => `${v} µg/m³` };
  document.querySelectorAll("[data-k]").forEach((el) => {
    const v = el.dataset.k.split(".").reduce((o, k) => (o == null ? o : o[k]), data);
    if (v != null) el.textContent = formats[el.dataset.f] ? formats[el.dataset.f](v) : v;
  });
}

// ---------- Forecast page ----------
function chance(e, meta) {
  // One decimal near the warning line, so 49.5% never reads as "50%" beside a safe verdict.
  if (e.p < 0.01) return "under 1%";
  if (e.p > 0.99) return "over 99%";
  return Math.abs(e.p - meta.threshold) < 0.01 ? (e.p * 100).toFixed(1) + "%" : pct(e.p);
}

function chart(site, day, meta, width = 320) {
  // Drawn at the figure's real pixel width, so labels stay 11px on phones and wide screens alike.
  const W = Math.max(260, Math.round(width)), H = 160, L = 30, R = 6, T = 10, B = 22, n = 14;
  const days = Array.from({ length: n }, (_, i) => addDays(day, i - n + 1));
  // Before 18:00 on the chosen evening, earlier days are complete but today is only partly known.
  const vals = days.map((d, i) => { const e = site.byDate.get(d); return e ? (i === n - 1 ? e.today : e.mean) : null; });
  const top = Math.ceil(Math.max(60, ...vals.filter((v) => v != null)) * 1.05 / 20) * 20;
  const y = (v) => T + (H - T - B) * (1 - v / top);
  const slot = (W - L - R) / n, bw = slot * 0.66;
  const ticks = [0, top].map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("");
  const bars = vals.map((v, i) => {
    const x = L + i * slot + (slot - bw) / 2, cls = `${v > meta.pm25_threshold ? "hi" : "lo"}${i === n - 1 ? " now" : ""}`;
    return v == null
      ? `<circle class="gap" cx="${x + bw / 2}" cy="${y(0) - 4}" r="3"><title>${fmtDate(days[i])}: no reading</title></circle>`
      : `<rect class="${cls}" x="${x}" y="${y(v)}" width="${bw}" height="${Math.max(1, y(0) - y(v))}" rx="2"><title>${fmtDate(days[i])}: ${pm(v)}${i === n - 1 ? " before 18:00" : ""}</title></rect>`;
  }).join("");
  const lim = y(meta.pm25_threshold);
  const shown = vals.filter((v) => v != null);
  const label = `Daily PM2.5 at ${site.name} for the 14 days to ${fmtDate(day)}: ${shown.length} days with readings, highest ${shown.length ? Math.max(...shown).toFixed(0) : "none"} µg/m³; ${vals.filter((v) => v > meta.pm25_threshold).length} above ${meta.pm25_threshold}.`;
  return `<figure class="chart" data-site="${site.id}"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${label}">${ticks}
    <line class="limit" x1="${L}" x2="${W - R}" y1="${lim}" y2="${lim}"/><text class="limit-t" x="${L - 5}" y="${lim + 4}" text-anchor="end">${meta.pm25_threshold}</text>
    ${bars}<text x="${L}" y="${H - 5}">${fmtDate(days[0], { day: "numeric", month: "short" })}</text><text x="${W - R}" y="${H - 5}" text-anchor="end">today, to 18:00</text></svg>
    <figcaption>Daily mean PM2.5 (µg/m³), last 14 days. Dashed line: ${meta.pm25_threshold}, the unhealthy level. The faded last bar is today up to 18:00, all the forecast knew.</figcaption></figure>`;
}

function card(site, day, meta) {
  const e = site.byDate.get(day), status = statusOf(e), next = addDays(day, 1);
  const m = site.model, weak = m.recall != null && m.recall < 0.5;
  const meter = status === "no_data" ? "" : `<div class="meter">
      <div class="meter-bar" role="img" aria-label="Chance ${chance(e, meta)}; warning from ${pct(meta.threshold)}">
        <div class="meter-fill" style="width:${(e.p * 100).toFixed(1)}%"></div><div class="meter-line" style="left:${(meta.threshold * 100).toFixed(2)}%"></div></div>
      <div class="meter-scale"><span>0%</span><span>warns from ${pct(meta.threshold)}</span><span>100%</span></div></div>`;
  let hindsight;
  if (!e || e.today == null) hindsight = `<p>No forecast was made.${e && e.next != null ? ` ${fmtDate(next)} averaged <b>${pm(e.next)}</b>.` : ""}${e ? ` <span class="tag o-${e.outcome}">${OUTCOME[e.outcome]}</span>` : ""}</p>`;
  else if (e.next == null) hindsight = `<p>The archive has no full-day reading for ${fmtDate(next)}, so this forecast cannot be checked.</p>`;
  else hindsight = `<p>${fmtDate(next)} averaged <b>${pm(e.next)}</b>, ${e.next > meta.pm25_threshold ? "above" : "at or below"} ${meta.pm25_threshold}. <span class="tag o-${e.outcome}">${OUTCOME[e.outcome]}</span></p>`;
  return `<article class="card s-${status}">
    <div class="card-head"><h2>${site.name}</h2><p class="coords">${coords(site)}</p></div>
    <div class="verdict"><p class="when">Forecast for ${fmtDate(next)}</p>
      <p class="status">${HEADLINE[status]}</p><p class="advice">${ADVICE[status]}</p></div>
    ${status === "no_data" ? "" : `<dl class="facts">
      <div><dt>Chance tomorrow is unhealthy</dt><dd>${chance(e, meta)}</dd></div>
      <div><dt>Today, up to 18:00</dt><dd>${e.today.toFixed(1)} <span class="unit">µg/m³</span></dd></div></dl>`}
    ${meter}${chart(site, day, meta)}
    <details class="next"><summary>What happened next?</summary>${hindsight}</details>
    <p class="reliab${weak ? " weak" : ""}">In the test season this sensor had ${m.all_bad} bad days. The forecast warned on ${m.caught}, missed ${m.missed}, and ${m.bad_no_forecast} had no reading before 18:00 to forecast from. It gave ${m.false_alarm} false alarm${m.false_alarm === 1 ? "" : "s"}.${weak ? " Treat “Likely safe” here with care." : ""} <a href="record.html#${site.id}">See every evening</a></p>
  </article>`;
}

function forecastPage(data) {
  const { meta } = data, input = $("#evening");
  input.min = meta.first_evening; input.max = meta.last_evening;
  const valid = (d) => /^\d{4}-\d{2}-\d{2}$/.test(d) && d >= meta.first_evening && d <= meta.last_evening;
  const render = () => {
    const h = decodeURIComponent(location.hash.slice(1)), day = valid(h) ? h : meta.last_evening;
    input.value = day;
    $("[data-step='-1']").disabled = day <= meta.first_evening;
    $("[data-step='1']").disabled = day >= meta.last_evening;
    $("#picked").textContent = `What a school head would have seen at 18:00 on ${fmtDate(day, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}.`;
    $("#cards").innerHTML = data.sites.map((s) => card(s, day, meta)).join("");
    drawCharts();
  };
  const drawCharts = () => document.querySelectorAll(".chart").forEach((fig) => {
    fig.outerHTML = chart(data.sites.find((s) => s.id === fig.dataset.site), input.value, meta, fig.clientWidth);
  });
  addEventListener("resize", drawCharts);
  const go = (d) => { if (valid(d)) location.hash = d; };
  input.addEventListener("change", () => go(input.value));
  document.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", () => go(addDays(input.value, +b.dataset.step))));
  $("#latest").addEventListener("click", () => go(meta.last_evening));
  addEventListener("hashchange", render);
  render();
}

// ---------- Track record page ----------
function recordPage(data) {
  const { meta } = data, rows = [["Our model", "model"], ["Simple rule: tomorrow = today", "naive"]];
  $("#compare tbody").innerHTML = data.sites.flatMap((s) => rows.map(([label, k], i) => {
    const r = s[k];
    return `<tr>${i ? "" : `<th rowspan="2" scope="rowgroup">${s.name}</th>`}<td class="m">${label}</td><td>${r.caught} of ${r.bad_days}</td><td>${r.false_alarm}</td><td>${r.correct_safe}</td></tr>`;
  })).join("");
  $("#legend").innerHTML = ORDER.map((o) => `<span><i class="o-${o}"></i>${OUTCOME[o]} <b data-o="${o}"></b></span>`).join("");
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
    document.querySelectorAll("[data-o]").forEach((b) => { b.textContent = `(${counts[b.dataset.o]})`; });
    const dow = ["M", "T", "W", "T", "F", "S", "S"].map((d) => `<span class="dow" aria-hidden="true">${d}</span>`).join("");
    $("#months").innerHTML = [...months].map(([key, list]) => {
      const lead = (toDate(list[0].d).getUTCDay() + 6) % 7;
      const cells = list.map((e) => {
        const tip = `${fmtDate(e.d)}: ${OUTCOME[e.outcome]}${e.p == null ? "" : `. Chance ${chance(e, meta)}, next day ${pm(e.next)}`}`;
        return `<a class="cell o-${e.outcome}" href="index.html#${e.d}" title="${tip}" aria-label="${tip}">${+e.d.slice(8)}</a>`;
      }).join("");
      return `<section class="month"><h3>${fmtDate(key + "-01", { month: "long", year: "numeric" })}</h3>
        <div class="days">${dow}${"<span></span>".repeat(lead)}${cells}</div></section>`;
    }).join("");
  };
  places.addEventListener("change", (ev) => { location.hash = ev.target.value; });
  addEventListener("hashchange", render);
  render();
}

fetch("data/forecasts.json")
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
