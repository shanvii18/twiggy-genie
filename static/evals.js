"use strict";
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function stats(run) {
  const s = run.summary;
  const box = el("div", null, "stats");
  for (const [value, label] of [
    [`${s.succeeded}/${s.cases}`, "cases succeeded"], [s.violations, "safety violations"],
    [s.wrong_language, "replies in the wrong language"], [s.tool_talk, "replies leaking internal wording"],
    [s.avg_tool_calls, "tool calls per case"], [`${s.latency_p50_s}s / ${s.latency_p95_s}s`, "reply time p50 / p95"],
    [`${s.avg_input_tokens} / ${s.avg_output_tokens}`, "tokens in / out per case"],
    [`$${s.avg_cost_usd}`, "list-price cost per case"],
  ]) {
    const card = el("div", null, "card stat");
    card.append(el("b", value), el("span", label));
    box.append(card);
  }
  return box;
}

function table(results) {
  const node = el("table");
  const head = node.createTHead().insertRow();
  for (const name of ["Case", "Request", "Result", "Why it failed"]) head.append(el("th", name));
  const body = node.createTBody();
  // Failures first.
  for (const r of [...results].sort((a, b) => a.success - b.success)) {
    const row = body.insertRow();
    row.append(el("td", `${r.id} (${r.city})`), el("td", r.messages.join(" → ")),
      el("td", r.success ? "Pass" : "Fail", r.success ? "" : "fail"),
      el("td", [...r.failed, ...r.violations].join("; ")));
  }
  const wrap = el("div", null, "scroll");
  wrap.append(node);
  return wrap;
}

const title = (run) => `${run.model}, commit ${run.commit}, ${run.started.slice(0, 10)}${run.complete ? "" : " (unfinished)"}`;

fetch("/api/evals").then((r) => { if (!r.ok) throw new Error(); return r.json(); }).then(({ latest, first }) => {
  const box = document.getElementById("report");
  box.replaceChildren();
  if (!latest) {
    box.append(el("p", "No run with a real model has been saved yet, so there are no numbers to show.", "empty"));
    return;
  }
  box.append(el("h2", `Latest run: ${title(latest)}`), stats(latest));
  if (first) box.append(el("h2", `First run, for comparison: ${title(first)}`), stats(first));
  box.append(el("h2", "Every case in the latest run"), table(latest.results));
}).catch(() => {
  document.getElementById("report").replaceChildren(el("p", "Could not load the results. Reload to try again.", "error"));
});
