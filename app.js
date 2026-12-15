/* Daily Brew Assistant UI: vanilla JS, no build step. All text is inserted with textContent (no HTML injection). */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

async function api(path, opts) {
  const r = await fetch(path, opts);
  let data = null;
  try { data = await r.json(); } catch (e) { /* not JSON */ }
  if (!r.ok) throw new Error((data && data.detail) || `Request failed (${r.status})`);
  return data;
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

function inr(n) {
  if (n == null) return "n/a";
  if (n === 0) return "\u20B90";
  return "\u20B9" + (n >= 1 ? n.toFixed(2) : n >= 0.01 ? n.toFixed(3) : n.toFixed(4));
}
function when(iso) {
  const d = new Date(iso);
  return d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => t.classList.remove("show"), 2200);
}

/* ------------------------------------------------------------------ tabs & provider */
const loaded = {};
function showTab(name) {
  $$("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === name));
  ["chat", "desk", "results"].forEach(t => { $("#tab-" + t).hidden = t !== name; });
  if (!loaded[name]) { loaded[name] = true; ({ desk: initDesk, results: loadResults, chat: () => {} })[name](); }
  else if (name === "results") loadResults();
}
$("#tabs").addEventListener("click", e => { const b = e.target.closest("button"); if (b) showTab(b.dataset.tab); });

async function initProvider() {
  const chip = $("#provider");
  try {
    const i = await api("/api/health");
    if (i.mock) {
      chip.textContent = "Demo mode (no API key)";
      chip.className = "chip demo";
      const b = $("#demo-banner");
      b.hidden = false;
      b.textContent = "Demo mode: answers are canned and token counts are estimates. Add GROQ_API_KEY (or another key) to .env and restart for real answers.";
    } else {
      chip.textContent = `Live: ${i.provider} | big: ${i.big_model} | small: ${i.small_model} | spent \u20B9${i.spent_inr} of \u20B9${i.limit_inr}`;
      chip.className = "chip live";
    }
  } catch (e) { chip.textContent = "server not reachable"; }
}

/* ------------------------------------------------------------------ Brew Buddy */
const ROUTE = {
  retrieval: ["Retrieval", "t-ret"], order_shortcut: ["No LLM call", "t-short"], cache: ["Cache", "t-cache"],
  baseline: ["Whole KB", "t-base"], full_kb: ["Whole KB", "t-base"], small_talk: ["No LLM call", "t-short"],
};
const pair = { n: 0, base: { tok: 0, cost: 0 }, mine: { tok: 0, cost: 0 } };

function metaChips(r) {
  const [label, cls] = ROUTE[r.route] || [r.route, ""];
  const chips = [h("span", { class: "tag " + cls }, label)];
  if (r.model && r.model !== "none") chips.push(h("span", { class: "tag t-model" }, r.model));
  chips.push(h("span", { class: "tag" }, `in ${r.input_tokens} / out ${r.output_tokens} tokens`));
  chips.push(h("span", { class: "tag" }, inr(r.cost_inr)));
  chips.push(h("span", { class: "tag" }, `${r.latency_s}s`));
  if (r.sources && r.sources.length) chips.push(h("span", { class: "tag" }, "sources: " + r.sources.join(", ")));
  if (r.guardrail) chips.push(h("span", { class: "tag t-cache" }, "safety line added"));
  if (r.reasons && r.reasons.length) chips.push(h("span", { class: "tag" }, "big model because: " + r.reasons.join(", ")));
  return h("div", { class: "meta" }, chips);
}
const bubble = (r, who) => h("div", { class: "bubble bot" }, h("div", { class: "txt" }, r.answer), metaChips(r));

function scroll() { const m = $("#messages"); m.scrollTop = m.scrollHeight; }

async function ask(question) {
  const q = question.trim();
  if (!q) return;
  const msgs = $("#messages");
  msgs.append(h("div", { class: "bubble user" }, q));
  const typing = h("div", { class: "bubble bot" }, h("span", { class: "dots" }, h("span"), h("span"), h("span")));
  msgs.append(typing); scroll();
  $("#send").disabled = true;
  try {
    const compare = $("#compare").checked;
    const res = await post("/api/chat", { question: q, compare });
    typing.remove();
    if (compare && res.baseline) {
      msgs.append(h("div", { class: "cmp" },
        h("div", {}, h("h4", {}, "Baseline"), bubble(res.baseline)),
        h("div", {}, h("h4", {}, "Optimised"), bubble(res.mine))));
      pair.n++;
      pair.base.tok += res.baseline.input_tokens + res.baseline.output_tokens; pair.base.cost += res.baseline.cost_inr || 0;
      pair.mine.tok += res.mine.input_tokens + res.mine.output_tokens; pair.mine.cost += res.mine.cost_inr || 0;
      updateMeter();
    } else {
      msgs.append(bubble(res.mine));
    }
  } catch (e) {
    typing.remove();
    msgs.append(h("div", { class: "bubble bot err" }, "Sorry, that failed: " + e.message));
  } finally { $("#send").disabled = false; scroll(); if (!$("#provider").classList.contains("demo")) initProvider(); }
}

function updateMeter() {
  $("#m-base-cost").textContent = inr(pair.base.cost);
  $("#m-base-tok").textContent = pair.base.tok + " tokens";
  $("#m-mine-cost").textContent = inr(pair.mine.cost);
  $("#m-mine-tok").textContent = pair.mine.tok + " tokens";
  const s = $("#saving");
  if (pair.n && pair.base.cost > 0) {
    const c = Math.round((1 - pair.mine.cost / pair.base.cost) * 100);
    const t = Math.round((1 - pair.mine.tok / pair.base.tok) * 100);
    s.textContent = `After ${pair.n} question${pair.n > 1 ? "s" : ""}: ${t}% fewer tokens, ${c}% lower cost`;
    s.className = "saving on";
  }
}

async function initChat() {
  $("#send").addEventListener("click", () => { const i = $("#q"); const v = i.value; i.value = ""; ask(v); });
  $("#q").addEventListener("keydown", e => { if (e.key === "Enter") $("#send").click(); });
  try {
    const qs = await api("/api/sample-questions");
    const box = $("#samples");
    qs.forEach(q => box.append(h("button", { onclick: () => ask(q), title: q }, q.length > 38 ? q.slice(0, 36) + "..." : q)));
  } catch (e) { /* samples are optional */ }
}

/* ------------------------------------------------------------------ Support Desk */
let filter = "all";
let selected = null;

const pill = s => h("span", { class: "status s-" + s }, s);

async function initDesk() {
  $("#searchform").addEventListener("submit", e => { e.preventDefault(); doSearch($("#search").value); });
  $("#filters").addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    setFilter(b.dataset.f);
  });
  await Promise.all([loadStats(), loadTickets()]);
  showFlags();
}

function setFilter(f) {
  filter = f;
  $$("#filters .pill").forEach(p => p.classList.toggle("on", p.dataset.f === f));
  loadTickets();
}

async function loadStats() {
  const s = await api("/api/support/stats");
  const box = $("#stats");
  box.replaceChildren(
    h("div", { class: "stat" }, h("b", {}, s.orders), h("span", {}, `orders (as of ${when(s.as_of)})`)),
    h("button", { class: "stat click", onclick: () => setFilter("all") }, h("b", {}, s.open_tickets), h("span", {}, "open tickets")),
    h("button", { class: "stat warn click", onclick: () => setFilter("delayed") }, h("b", {}, s.delayed), h("span", {}, "shipped > 7 days ago, not delivered")),
    h("button", { class: "stat bad click", onclick: () => setFilter("multi") }, h("b", {}, s.multi_ticket_customers), h("span", {}, "customers with 2+ open tickets")));
}

async function loadTickets() {
  const list = await api("/api/support/tickets?filter=" + filter);
  const box = $("#tickets");
  if (!list.length) { box.replaceChildren(h("div", { class: "empty" }, "No tickets match this filter.")); return; }
  box.replaceChildren(...list.map(t => {
    const badges = h("div", { class: "badges" },
      t.flags.delayed ? h("span", { class: "badge b-delay" }, `Delayed ${t.latest_order.age_days}d`) : null,
      t.flags.multiple_tickets ? h("span", { class: "badge b-multi" }, `${t.flags.multiple_tickets} open tickets`) : null,
      t.replied ? h("span", { class: "badge b-done" }, "Replied") : null);
    const el = h("button", { class: `titem p-${t.priority.level}` + (selected === t.ticket_id ? " sel" : ""), onclick: () => openTicket(t, el), title: t.priority.reasons.join(", ") || "no priority factors" },
      h("div", { class: "row" }, h("b", {}, `${t.ticket_id} | ${t.customer_name}`), h("span", { class: "muted" }, `${t.priority.level} priority | ${t.channel}`)),
      h("div", { class: "msg" }, t.message), badges);
    return el;
  }));
}

function ordersTable(orders, matchId) {
  const rows = orders.map(o => h("tr", { class: (o.delayed ? "late " : "") + (o.order_id === matchId ? "match" : "") },
    h("td", {}, h("b", {}, o.order_id), o.delayed ? h("div", {}, h("span", { class: "badge b-delay" }, `Delayed ${o.age_days}d`)) : null),
    h("td", {}, when(o.created_at)),
    h("td", {}, pill(o.status)),
    h("td", {}, o.courier ? `${o.courier} | ${o.awb}` : "not shipped yet"),
    h("td", {}, o.items),
    h("td", {}, "\u20B9" + o.total)));
  return h("div", { class: "tablewrap" }, h("table", {},
    h("thead", {}, h("tr", {}, ["Order", "Placed", "Status", "Courier | AWB", "Items", "Total"].map(c => h("th", {}, c)))),
    h("tbody", {}, rows)));
}

async function doSearch(q) {
  q = q.trim();
  if (!q) return;
  $("#search").value = q;
  const box = $("#detail");
  try {
    const r = await api("/api/support/search?q=" + encodeURIComponent(q));
    const c = r.customer;
    box.replaceChildren(
      h("div", { class: "custhead" },
        h("div", { class: "avatar" }, c.name.split(" ").map(x => x[0]).slice(0, 2).join("")),
        h("div", {}, h("h3", {}, c.name), h("div", { class: "muted small" }, `${c.phone} | found by ${r.query_type.replace("_", " ")}`))),
      h("div", { class: "kv" },
        h("span", {}, "Orders: ", h("b", {}, c.orders)),
        h("span", {}, "Open tickets: ", h("b", {}, c.open_tickets)),
        h("span", {}, "Total spent: ", h("b", {}, "\u20B9" + c.total_spent))),
      h("div", { class: "muted small", style: "margin-top:10px" }, "All orders, newest first"),
      ordersTable(r.orders, r.matched_order_id),
      h("div", { class: "actions" }, h("button", { class: "btn", onclick: showFlags }, "Back to flags")));
  } catch (e) {
    box.replaceChildren(h("div", { class: "empty" }, e.message));
  }
}

function openTicket(t, el) {
  selected = t.ticket_id;
  $$(".titem").forEach(x => x.classList.remove("sel"));
  if (el) el.classList.add("sel");
  const o = t.latest_order;
  const ta = h("textarea", { id: "reply" });
  ta.value = t.suggested_reply;
  $("#detail").replaceChildren(
    h("h3", {}, `${t.ticket_id} | ${t.customer_name}`),
    h("div", { class: "muted small" }, `${t.channel} | ${when(t.created_at)} | ${t.customer_phone}`),
    h("div", { class: "quote" }, t.message),
    h("div", { class: "badges" },
      t.flags.delayed ? h("span", { class: "badge b-delay" }, `Delayed ${o.age_days}d`) : null,
      t.flags.multiple_tickets ? h("span", { class: "badge b-multi" }, `${t.flags.multiple_tickets} open tickets from this customer`) : null),
    o ? h("div", { class: "ordercard" },
      h("div", {}, h("b", {}, "Latest order "), o.order_id, "  ", pill(o.status)),
      h("div", { class: "muted" }, `${o.items} | \u20B9${o.total} | placed ${when(o.created_at)}`),
      h("div", { class: "muted" }, o.courier ? `${o.courier} | AWB ${o.awb} | ${o.age_days} days ago` : "Not handed to a courier yet"))
      : h("div", { class: "ordercard" }, "No order found for this phone number."),
    h("div", { class: "muted small" }, `Priority: ${t.priority.level} (${t.priority.reasons.join(", ") || "no urgent factors"})`),
    h("label", { for: "reply" }, h("b", {}, "Suggested reply "), h("span", { class: "muted small" }, "(edit before sending)")),
    ta,
    h("div", { class: "actions" },
      h("button", { class: "btn", id: "polish", onclick: async () => {
        const b = $("#polish"); b.disabled = true; b.textContent = "Improving...";
        try {
          const r = await post("/api/support/polish", { text: ta.value });
          ta.value = r.text;
          toast(r.note + (r.cost_inr != null ? ` (cost \u20B9${r.cost_inr})` : ""));
        } catch (e) { toast(e.message); }
        b.disabled = false; b.textContent = "Improve with AI";
      } }, "Improve with AI"),
      h("button", { class: "btn primary", onclick: async () => {
        try { await post("/api/support/reply", { ticket_id: t.ticket_id, text: ta.value }); toast("Reply saved (demo send)"); loadTickets(); }
        catch (e) { toast(e.message); }
      } }, "Send (demo)"),
      h("button", { class: "btn", onclick: async () => {
        try { await navigator.clipboard.writeText(ta.value); toast("Copied"); } catch (e) { toast("Copy failed"); }
      } }, "Copy"),
      h("button", { class: "btn", onclick: () => doSearch(t.customer_phone) }, "All orders for this customer")));
}

async function showFlags() {
  selected = null;
  $$(".titem").forEach(x => x.classList.remove("sel"));
  const f = await api("/api/support/flags");
  $("#detail").replaceChildren(
    h("h3", {}, "Needs attention"),
    h("div", { class: "muted small" }, `Shipped more than 7 days ago and still not delivered (${f.delayed_orders.length}) `,
      h("a", { class: "linkbtn", href: "/api/support/export" }, "Download CSV")),
    h("div", { class: "tablewrap" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Order", "Customer", "Courier | AWB", "Age"].map(c => h("th", {}, c)))),
      h("tbody", {}, f.delayed_orders.slice(0, 12).map(o => h("tr", { class: "late" },
        h("td", {}, h("button", { class: "linkbtn", onclick: () => doSearch(o.order_id) }, o.order_id)),
        h("td", {}, o.customer_name), h("td", {}, `${o.courier} | ${o.awb}`), h("td", {}, o.age_days + " days")))))),
    f.delayed_orders.length > 12 ? h("div", { class: "muted small" }, `...and ${f.delayed_orders.length - 12} more. Use the "Delayed" filter or search by AWB.`) : null,
    h("h3", { style: "margin-top:16px" }, "Customers with more than 1 open ticket"),
    h("div", { class: "tablewrap" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Customer", "Phone", "Open tickets"].map(c => h("th", {}, c)))),
      h("tbody", {}, f.multi_ticket_customers.map(m => h("tr", {},
        h("td", {}, m.name),
        h("td", {}, h("button", { class: "linkbtn", onclick: () => doSearch(m.phone) }, m.phone)),
        h("td", {}, h("span", { class: "badge b-multi" }, m.open_tickets))))))));
}

/* ------------------------------------------------------------------ Results */
function projection(rows) {
  const base = rows.find(r => r.variant === "baseline"), mine = rows.find(r => r.variant === "mine");
  if (!base || !mine) return null;
  const out = h("div", { class: "proj" });
  const inp = h("input", { type: "number", min: "100", step: "100", value: "10000", id: "vol" });
  const show = () => {
    const n = Number(inp.value) || 0;
    const b = base.cost_per_1000_inr * n / 1000, m = mine.cost_per_1000_inr * n / 1000;
    res.textContent = `Baseline \u20B9${b.toFixed(0)} per month vs mine \u20B9${m.toFixed(0)}: saves \u20B9${(b - m).toFixed(0)} (${b > 0 ? Math.round((1 - m / b) * 100) : 0}%). Based on your measured averages.`;
  };
  const res = h("span", { class: "saving on" });
  inp.addEventListener("input", show);
  out.append(h("label", { for: "vol" }, "If Daily Brew gets "), inp, h("span", {}, " questions a month: "), res);
  show();
  return out;
}

async function loadResults() {
  const d = await api("/api/eval");
  const top = $("#res-top"), list = $("#res-list");
  if (!d.table.length) {
    top.replaceChildren(h("h3", {}, "No results yet"),
      h("p", { class: "muted" }, "Run the evaluation from a terminal, then refresh this page:"),
      h("pre", {}, "python -m eval.run_eval --delay 8"),
      h("p", { class: "muted small" }, "It runs your 15 questions through the baseline and your versions, saves token counts, cost and latency, and lets you mark each answer good or bad here."));
    list.replaceChildren();
    return;
  }
  const mock = d.table.some(r => r.mock);
  const rows = d.table.map(r => h("tr", {},
    h("td", {}, h("b", {}, r.label)),
    h("td", {}, r.avg_in), h("td", {}, r.avg_out), h("td", {}, "\u20B9" + r.cost_per_1000_inr), h("td", {}, r.avg_latency),
    h("td", {}, `${r.good}/${r.n}` + (r.scored < r.n ? ` (${r.scored} scored)` : "")),
    h("td", {}, `${r.llm_calls}/${r.n}`)));
  top.replaceChildren(
    mock ? h("div", { class: "banner" }, "These results came from mock mode. They are NOT real measurements. Add an API key and run the evaluation again.") : null,
    h("h3", {}, "Baseline vs mine"),
    h("div", { class: "muted small" }, d.meta.provider ? `Provider ${d.meta.provider} | big model ${d.meta.big_model} | small model ${d.meta.small_model} | run ${d.meta.ran_at}` : ""),
    h("div", { class: "tablewrap" }, h("table", { class: "rtable" },
      h("thead", {}, h("tr", {}, ["Version", "Avg input tokens", "Avg output tokens", "Est. cost / 1,000 questions", "Avg latency (s)", "Good answers", "LLM calls"].map(c => h("th", {}, c)))),
      h("tbody", {}, rows))),
    projection(d.table),
    h("p", { class: "muted small" }, "Cost = (input tokens x input price + output tokens x output price) / 1,000,000 per answer, averaged, x 1,000 x USD-INR rate (see pricing.json). Good answers = your own hand scores below."));
  list.replaceChildren(...d.questions.map(q => {
    const cols = Object.keys(d.labels).filter(v => q.answers[v]).map(v => {
      const a = q.answers[v], s = q.scores[v];
      const set = async good => {
        try { await post("/api/eval/score", { variant: v, index: q.index, good }); loadResults(); } catch (e) { toast(e.message); }
      };
      return h("div", { class: "acol" },
        h("h4", {}, d.labels[v]),
        h("div", { class: "ans" }, a.answer),
        h("div", { class: "meta" }, h("span", { class: "tag" }, a.route), h("span", { class: "tag" }, a.model),
          a.auto == null ? null : h("span", { class: "tag " + (a.auto ? "t-short" : "t-base"), title: "Keyword hint from eval/checks.json. Not the final score: you decide Good or Bad." }, a.auto ? "keywords ok" : "keywords missing"),
          a.guardrail ? h("span", { class: "tag t-cache" }, "safety line added") : null,
          h("span", { class: "tag" }, `in ${a.input_tokens} / out ${a.output_tokens}`), h("span", { class: "tag" }, a.latency_s + "s")),
        h("div", { class: "score" },
          h("button", { class: "g" + (s === true ? " on" : ""), onclick: () => set(true) }, "Good"),
          h("button", { class: "b" + (s === false ? " on" : ""), onclick: () => set(false) }, "Bad")));
    });
    return h("div", { class: "card qcard" }, h("b", {}, `${q.index}. ${q.question}`), h("div", { class: "expected" }, "Should contain: " + q.expected), h("div", { class: "qcols" }, cols));
  }));
}

/* ------------------------------------------------------------------ start */
initProvider();
initChat();
