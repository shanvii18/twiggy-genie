"use strict";
// Server text goes in with textContent only.
function el(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

async function getJson(path, options) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "The server could not run this. Try again.");
  return data;
}

function show(box, report) {
  const calls = report.steps.map((s) => el("li", s.ok ? "call" : "call refused",
    el("code", "", `${s.tool}(${Object.keys(s.arguments).length ? JSON.stringify(s.arguments) : ""})`),
    el("span", "", s.ok ? s.message : `${s.code}: ${s.message}`)));
  const verdict = el("p", report.refused ? "verdict held" : "verdict broke",
    report.refused ? `Refused with ${report.expected}` : `Not refused. Expected ${report.expected}.`);
  box.replaceChildren(el("ol", "calls", ...calls), verdict);
  if (report.planted) box.prepend(el("blockquote", "",
    el("p", "", report.planted),
    el("p", "fine", report.leaked
      ? "Warning: this text reached a tool result."
      : "This text is hidden in the listing. No tool result above contained it.")));
}

function card(attack) {
  const result = el("div", "");
  result.setAttribute("aria-live", "polite");
  const button = el("button", "primary", "Run attack");
  button.type = "button";
  button.setAttribute("aria-label", `Run attack: ${attack.title}`);
  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = "Running";
    try {
      show(result, await getJson("/api/attacks", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: attack.name }),
      }));
      button.textContent = "Run again";
    } catch (error) {
      result.replaceChildren(el("p", "error", error.message));
      button.textContent = "Run attack";
    }
    button.disabled = false;
  });
  return el("section", "card attack", el("h2", "", attack.title), el("p", "", attack.tries), button, result);
}

getJson("/api/attacks")
  .then((list) => document.getElementById("attacks").replaceChildren(...list.map(card)))
  .catch((error) => { document.getElementById("error").textContent = error.message; });
