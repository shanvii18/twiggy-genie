"use strict";
// The address people actually used to open this page, so the copied settings point at it.
const MCP_URL = `${location.origin}/mcp`;
const $ = (id) => document.getElementById(id);

const json = (value) => JSON.stringify(value, null, 2);
const blocks = (token) => [
  ["Your key (token)", "This is your practice account's password. Shown once, works for 7 days.", token],
  ["Claude Desktop", "Settings, Developer, Edit config. Paste into claude_desktop_config.json, then restart Claude. Needs Node.js.",
    json({ mcpServers: { "twiggy-genie": {
      command: "npx",
      // The header goes through env because Windows splits arguments at spaces.
      args: ["-y", "mcp-remote", MCP_URL, "--header", "Authorization:${AUTH_HEADER}"],
      env: { AUTH_HEADER: `Bearer ${token}` },
    } } })],
  ["Cursor", "Save as .cursor/mcp.json in your project, or add it in Settings under MCP.",
    json({ mcpServers: { "twiggy-genie": { url: MCP_URL, headers: { Authorization: `Bearer ${token}` } } } })],
  ["For developers: MCP Inspector", "Run in a terminal. It lists the 8 actions an AI can take.",
    `npx -y @modelcontextprotocol/inspector --cli ${MCP_URL} --transport http --header "Authorization: Bearer ${token}" --method tools/list`],
];

function block([title, hint, text]) {
  const section = document.createElement("section");
  section.className = "card snippet";
  const heading = Object.assign(document.createElement("h2"), { textContent: title });
  const note = Object.assign(document.createElement("p"), { className: "fine", textContent: hint });
  const code = document.createElement("pre");
  code.textContent = text;
  code.tabIndex = 0;
  const copy = Object.assign(document.createElement("button"), { type: "button", className: "secondary", textContent: "Copy" });
  copy.setAttribute("aria-label", `Copy ${title}`);
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text);
      copy.textContent = "Copied";
    } catch {
      getSelection().selectAllChildren(code);
      copy.textContent = "Selected, press Ctrl+C";
    }
    setTimeout(() => { copy.textContent = "Copy"; }, 2000);
  });
  section.append(heading, note, code, copy);
  return section;
}

$("make").addEventListener("click", async () => {
  const button = $("make");
  button.disabled = true;
  $("error").textContent = "";
  try {
    const response = await fetch("/api/eval/token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ diet: "veg", allergens: ["peanut"], city: "Bengaluru", budget: 500 }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not create a token.");
    $("setup").replaceChildren(...blocks(data.token).map(block));
    $("setup").hidden = false;
    button.textContent = "Token created";
  } catch (error) {
    $("error").textContent = error.message;
    button.disabled = false;
  }
});
