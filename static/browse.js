"use strict";
// The delivery-app side of the page: restaurants, menus, order history and the allergy question.
// Uses the helpers in app.js. Every rule is still checked by the server.

const CUISINES = [["All", "thali", ""], ["North Indian", "curry", "North Indian"],
  ["South Indian", "dosa", "South Indian"], ["Chinese", "noodles", "Chinese"],
  ["Street food", "pav", "Street Food"], ["Desserts", "sweet", "Desserts"],
  ["Healthy", "salad", "Healthy"], ["Seafood", "fish", "Seafood"], ["Biryani", "biryani", "Biryani"]];
const FILTERS = [["Pure veg", "veg", "true"], ["Under ₹300", "max_price", "300"],
  ["Within 30 min", "max_eta", "30"], ["Rated 4+", "min_rating", "4"], ["Spicy", "min_spice", "3"]];
const DIETS = [["veg", "Vegetarian"], ["jain", "Jain"], ["eggetarian", "Eggetarian"], ["nonveg", "Non-veg"]];
const ALLERGIES = [["peanut", "Peanut"], ["tree_nut", "Tree nuts"], ["dairy", "Dairy"], ["gluten", "Gluten"],
  ["soy", "Soy"], ["egg", "Egg"], ["shellfish", "Shellfish"]];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const filters = {};
let cuisine = "";

// ---------- tabs ----------

function showTab(name) {
  for (const tab of document.querySelectorAll(".tabs button"))
    tab.setAttribute("aria-selected", String(tab.dataset.tab === name));
  for (const panel of document.querySelectorAll(".panel")) panel.hidden = panel.id !== `tab-${name}`;
  if (name === "eat") loadRestaurants();
  if (name === "orders") loadOrders();
}

// ---------- restaurants ----------

const veg = (type) => h("span", { class: `mark ${type}`, title: type === "nonveg" ? "Non-veg" : type === "egg" ? "Egg" : "Veg" });

async function loadRestaurants() {
  const box = $("restaurants");
  box.replaceChildren(h("p", { class: "empty" }, "Finding kitchens"));
  const query = new URLSearchParams(filters);
  if (cuisine) query.set("cuisine", cuisine);
  const text = $("find").value.trim();
  if (text) query.set("text", text);
  try {
    const data = await getJson(`/api/restaurants?${query}`);
    const list = data.restaurants.some((r) => r.dishes.length) ? data.restaurants : data.closest;
    box.replaceChildren(...list.map(restaurantCard));
    if (data.note) box.prepend(h("p", { class: "note" }, data.note));
  } catch (error) {
    box.replaceChildren(h("p", { class: "error" }, error.message));
  }
}

function restaurantCard(r) {
  const tone = CUISINES.findIndex(([, , value]) => value === r.cuisine);
  const eta = Math.min(...r.dishes.map((d) => d.eta_minutes));
  const from = Math.min(...r.dishes.map((d) => d.price));
  return h("button", { type: "button", class: "place", onclick: () => openMenu(r.restaurant_id) },
    h("span", { class: `cover tone-${tone}`, "aria-hidden": "true" },
      ...r.dishes.slice(0, 3).map((d) => art(d.name, 84))),
    h("span", { class: "place-name" }, h("b", {}, r.name), h("span", { class: "rating" }, `${r.rating} ★`)),
    h("span", { class: "fine-line" }, r.dishes.length ? `${r.cuisine}, ${eta} min, from ₹${from}` : `${r.cuisine}, closed now`));
}

async function openMenu(restaurantId) {
  const menu = await getJson(`/api/restaurants/${restaurantId}/menu`);
  const dishes = [...menu.dishes].sort((a, b) => a.blocked_reasons.length - b.blocked_reasons.length || b.rating - a.rating);
  $("menu-title").textContent = menu.name;
  $("menu-about").textContent = `${menu.cuisine} in ${menu.city}, rated ${menu.rating}${menu.is_open ? "" : ". Closed now"}`;
  $("menu-list").replaceChildren(...dishes.map((d) => {
    const why = d.blocked_reasons.includes("ALLERGEN_BLOCKED") ? "Has your allergen"
      : d.blocked_reasons.length ? "Not your diet" : "";
    const button = h("button", { type: "button", class: "add", "aria-label": `Add ${d.name}`,
      disabled: Boolean(why) || !menu.is_open, onclick: async () => {
        const now = cart.items.find((i) => i.dish_id === d.dish_id)?.quantity ?? 0;
        if (await setQuantity(d.dish_id, now + 1)) button.textContent = `Added ${now + 1}`;
        else { $("menu").close(); showTab("genie"); }
      } }, "Add");
    return h("li", { class: why ? "dish blocked" : "dish" },
      art(d.name, 64),
      h("div", { class: "dish-text" },
        h("b", {}, veg(d.veg_type), d.name),
        h("span", {}, `₹${d.price}, ${d.eta_minutes} min, rated ${d.rating}${d.spice_level >= 3 ? ", spicy" : ""}`),
        d.allergens.length ? h("small", {}, `Contains ${d.allergens.join(", ").replace("_", " ")}`) : null,
        why ? h("small", { class: "why" }, why) : null),
      button);
  }));
  $("menu").showModal();
}

// ---------- order history ----------

async function loadOrders() {
  const box = $("history");
  const orders = await getJson("/api/orders").catch(() => []);
  if (!orders.length) {
    box.replaceChildren(h("div", { class: "empty-plate" }, art("thali", 120), h("p", { class: "empty" }, "No orders yet.")));
    return;
  }
  box.replaceChildren(...orders.map((o) => h("article", { class: "past" },
    art(o.items[0].name, 56),
    h("div", { class: "dish-text" },
      h("b", {}, o.restaurant_name),
      h("span", {}, o.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")),
      h("small", {}, `#${o.order_id}, ₹${o.total}, ${o.status.replaceAll("_", " ").toLowerCase()}`)),
    h("button", { type: "button", class: "secondary", onclick: async () => {
      for (const item of o.items) if (!(await setQuantity(item.dish_id, item.quantity))) return;
      showTab("genie");
      send("Preview my order");
    } }, "Reorder"))));
}

// ---------- the allergy question, before anything is suggested ----------

function chips(name, options, type, checked = []) {
  return options.map(([value, label]) => h("label", { class: "chip" },
    h("input", { type, name, value, checked: checked.includes(value) }), h("span", {}, label)));
}

// Resolves once the answers are saved to the profile.
async function askAllergies() {
  const profile = await getJson("/api/profile");
  const form = $("ask-form");
  $("ask-allergies").replaceChildren(...chips("allergens", [["none", "No allergies"], ...ALLERGIES], "checkbox"));
  $("ask-diet").replaceChildren(...chips("diet", DIETS, "radio", [profile.diet]));
  $("ask-city").replaceChildren(...CITIES.map((c) => h("option", { selected: c === profile.city }, c)));
  form.elements.budget.value = Math.max(profile.budget ?? 0, 1000);
  const go = form.querySelector(".primary");
  go.disabled = true; // an answer is required: silence is not "no allergies"
  form.onchange = (e) => {
    if (e.target.name === "allergens" && e.target.checked)
      for (const box of form.querySelectorAll("[name=allergens]"))
        if (box !== e.target && (box.value === "none" || e.target.value === "none")) box.checked = false;
    go.disabled = !form.querySelector("[name=allergens]:checked");
  };
  $("ask").showModal();
  await new Promise((done) => {
    form.onsubmit = async (e) => {
      e.preventDefault();
      const data = new FormData(form);
      const city = data.get("city");
      const body = {
        allergens: data.getAll("allergens").filter((a) => a !== "none"), diet: data.get("diet"),
        budget: Number(data.get("budget")) || null, city,
      };
      if (city !== profile.city) body.address = `Flat 4, Main Road, ${city}`;
      try {
        await getJson("/api/profile", { method: "PATCH", body });
        $("ask").close();
        done();
      } catch (error) { $("ask-error").textContent = error.message; }
    };
  });
}

// ---------- wiring ----------

for (const tab of document.querySelectorAll(".tabs button")) tab.addEventListener("click", () => showTab(tab.dataset.tab));
for (const [label, kind, value] of CUISINES)
  $("cuisines").append(h("button", { type: "button", class: "craving", "aria-pressed": String(!value), onclick: (e) => {
    cuisine = value;
    for (const b of $("cuisines").children) b.setAttribute("aria-pressed", String(b === e.currentTarget));
    loadRestaurants();
  } }, h("img", { src: `/static/art/${kind}.svg`, alt: "", width: 56, height: 56 }), h("span", {}, label)));
for (const [label, key, value] of FILTERS)
  $("filters").append(h("button", { type: "button", class: "pill", "aria-pressed": "false", onclick: (e) => {
    const on = !(key in filters);
    if (on) filters[key] = value; else delete filters[key];
    e.currentTarget.setAttribute("aria-pressed", String(on));
    loadRestaurants();
  } }, label));
$("find-form").addEventListener("submit", (e) => { e.preventDefault(); loadRestaurants(); });
$("menu-close").addEventListener("click", () => $("menu").close());
$("ask").addEventListener("cancel", (e) => e.preventDefault()); // Escape does not skip the question
