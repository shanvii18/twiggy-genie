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
    report.refused ? "✓ Blocked. The rule held." : `Not blocked. Expected ${report.expected}.`);
  const last = report.steps[report.steps.length - 1];
  const why = el("p", "why-blocked", report.refused ? `The server said: ${last.message}` : "");
  box.replaceChildren(verdict, why, el("details", "", el("summary", "", "Show the technical details"),
    el("ol", "calls", ...calls), el("p", "fine", `Error code: ${report.expected}`)));
  if (report.planted) box.prepend(el("blockquote", "",
    el("p", "", report.planted),
    el("p", "fine", report.leaked
      ? "Warning: this text reached a tool result."
      : "A restaurant hid this message to fool the AI. The AI never gets to see it.")));
}

function card(attack) {
  const result = el("div", "");
  result.setAttribute("aria-live", "polite");
  const button = el("button", "primary", "Try this trick");
  button.type = "button";
  button.setAttribute("aria-label", `Try this trick: ${attack.title}`);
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
      button.textContent = "Try this trick";
    }
    button.disabled = false;
  });
  return el("section", "card attack", el("h2", "", attack.title), el("p", "", attack.tries), button, result);
}

document.getElementById("all").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  const score = document.getElementById("score");
  const buttons = [...document.querySelectorAll(".attack button")];
  // One after another, so the server is not asked for six things at once.
  for (const [index, one] of buttons.entries()) {
    score.textContent = `Running test ${index + 1} of ${buttons.length}`;
    one.click();
    while (one.disabled) await new Promise((done) => setTimeout(done, 200));
  }
  const blocked = document.querySelectorAll(".verdict.held").length;
  score.textContent = `${blocked} of ${buttons.length} tricks blocked.`;
  button.disabled = false;
});

getJson("/api/attacks")
  .then((list) => {
    document.getElementById("attacks").replaceChildren(...list.map(card));
    document.getElementById("all").disabled = false; // only once there is something to run
  })
  .catch((error) => { document.getElementById("error").textContent = error.message; });
