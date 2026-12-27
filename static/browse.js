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
  $("app").dataset.view = name;
  closeSheet();
  for (const tab of document.querySelectorAll(".tabs button"))
    tab.setAttribute("aria-selected", String(tab.dataset.tab === name));
  for (const panel of document.querySelectorAll(".panel")) panel.hidden = panel.id !== `tab-${name}`;
  for (const button of document.querySelectorAll(".tabbar button"))
    button.toggleAttribute("aria-current", false), button.dataset.nav === name && button.setAttribute("aria-current", "page");
  if (name === "eat") loadRestaurants();
  if (name === "orders") loadOrders();
}

// ---------- restaurants ----------

const veg = (type) => h("span", { class: `mark ${type}`, title: type === "nonveg" ? "Non-veg" : type === "egg" ? "Egg" : "Veg" });

async function loadRestaurants() {
  const box = $("restaurants");
  if (!box.childElementCount) box.replaceChildren(h("p", { class: "empty" }, "Finding kitchens"));
  if (cuisine && !$("find").value.trim()) return showDishes(cuisine);
  const query = searchQuery($("find").value);
  for (const [key, value] of Object.entries(filters)) query.set(key, value);
  if (cuisine) query.set("cuisine", cuisine);
  try {
    const data = await getJson(`/api/restaurants?${query}`);
    const list = data.restaurants.some((r) => r.dishes.length) ? data.restaurants : data.closest;
    const out = [];
    if (data.note) out.push(h("p", { class: "note" }, data.note));
    if (!query.toString()) out.push(...highlights(list));
    out.push(h("h3", { class: "row-title" }, query.toString() ? "Matching restaurants" : "All restaurants"),
      h("div", { class: "grid" }, ...list.map(restaurantCard)));
    box.replaceChildren(...out);
  } catch (error) {
    box.replaceChildren(h("p", { class: "error" }, error.message));
  }
}

const fastest = (r) => Math.min(...r.dishes.map((d) => d.eta_minutes));
const cheapest = (r) => Math.min(...r.dishes.map((d) => d.price));

// Rows worked out from the real ratings, times and prices.
function highlights(list) {
  const open = list.filter((r) => r.dishes.length);
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const row = (title, items) => items.length ? [h("h3", { class: "row-title" }, title),
    h("div", { class: "row" }, ...items.slice(0, 8).map(restaurantCard))] : [];
  return [h("h2", { class: "hello" }, `${greeting}! What are you craving?`),
    h("div", { class: "banner-photo" }, h("b", {}, "Hungry but careful?"),
      h("span", {}, "Every dish here is checked against your diet and allergies before it can be added.")),
    ...row("Best rated near you", [...open].sort((a, b) => b.rating - a.rating)),
    ...row("Quickest to your door", [...open].sort((a, b) => fastest(a) - fastest(b))),
    ...row("Budget friendly", open.filter((r) => cheapest(r) <= 200).sort((a, b) => cheapest(a) - cheapest(b)))];
}

function restaurantCard(r) {
  const open = r.dishes.length > 0;
  // The first dish we have a photograph for.
  const cover = (r.dishes.find((d) => !picture(d.name).includes("/art/")) ?? r.dishes[0])?.name ?? r.cuisine;
  return h("button", { type: "button", class: "place", onclick: () => openMenu(r.restaurant_id) },
    h("span", { class: "cover" }, h("img", { src: picture(cover), alt: "", loading: "lazy" }),
      open ? h("span", { class: "deal" }, `₹${cheapest(r)} for one`) : null,
      h("span", { class: "time" }, open ? `${fastest(r)} min` : "Closed now")),
    h("span", { class: "place-name" }, h("b", {}, r.name), h("span", { class: "rating" }, `${r.rating} ★`)),
    h("span", { class: "fine-line" }, open ? `${r.cuisine}, ${r.dishes[0].name}` : r.cuisine));
}

// ---------- one restaurant ----------

const SECTIONS = { thali: "Combos and thalis", biryani: "Rice and biryani", rice: "Rice and biryani",
  dosa: "South Indian", idli: "South Indian", bread: "Breads", noodles: "Noodles", sweet: "Desserts",
  brownie: "Desserts", pav: "Snacks", chaat: "Snacks", salad: "Healthy", fish: "Main course", curry: "Main course" };
let openPlace = null; // { menu, dishes, section, best }

async function openMenu(restaurantId) {
  const menu = await getJson(`/api/restaurants/${restaurantId}/menu`);
  const dishes = [...menu.dishes].sort((a, b) => a.blocked_reasons.length - b.blocked_reasons.length || b.rating - a.rating);
  const best = new Set(dishes.filter((d) => !d.blocked_reasons.length).slice(0, 3).map((d) => d.dish_id));
  openPlace = { menu, dishes, best, section: "All" };
  $("menu-title").textContent = menu.name;
  $("menu-about").textContent = `${menu.rating} ★, ${menu.cuisine} in ${menu.city}, about ${Math.min(...dishes.map((d) => d.eta_minutes))} min${menu.is_open ? "" : ". Closed now"}`;
  $("menu-cover").style.backgroundImage = `url("${picture(dishes[0].name)}")`;
  $("menu-find").value = "";
  const sections = ["All", ...new Set(dishes.map((d) => SECTIONS[kindOf(d.name)]))];
  $("menu-cats").replaceChildren(...sections.map((name) => h("button", { type: "button", class: "pill",
    "aria-pressed": String(name === "All"), onclick: (e) => {
      openPlace.section = name;
      for (const b of $("menu-cats").children) b.setAttribute("aria-pressed", String(b === e.currentTarget));
      drawMenu();
    } }, name)));
  drawMenu();
  $("menu").showModal();
  $("menu").scrollTop = 0;
}

function drawMenu() {
  const words = $("menu-find").value.trim().toLowerCase();
  const groups = new Map();
  for (const d of openPlace.dishes) {
    const section = SECTIONS[kindOf(d.name)];
    if (words && !d.name.toLowerCase().includes(words)) continue;
    if (openPlace.section !== "All" && section !== openPlace.section) continue;
    if (!groups.has(section)) groups.set(section, []);
    groups.get(section).push(d);
  }
  $("menu-list").replaceChildren(...[...groups].flatMap(([section, list]) =>
    [h("h3", {}, section), ...list.map(dishRow)]));
  if (!groups.size) $("menu-list").append(h("p", { class: "empty" }, "No dish here matches that."));
  drawMenuCart();
}

function dishRow(d) {
  const why = d.blocked_reasons.includes("ALLERGEN_BLOCKED") ? "Has your allergen"
    : d.blocked_reasons.length ? "Not your diet" : "";
  return h("div", { class: why ? "dish blocked" : "dish", "data-dish": d.dish_id },
    h("div", { class: "dish-text" },
      openPlace.best.has(d.dish_id) ? h("small", { class: "top-tag" }, "Top rated here") : null,
      h("b", {}, veg(d.veg_type), d.name),
      h("span", { class: "price" }, `₹${d.price}`),
      h("span", {}, `${d.rating} ★, ${d.eta_minutes} min${d.spice_level >= 3 ? ", spicy" : ""}`),
      d.allergens.length ? h("small", {}, `Contains ${d.allergens.join(", ").replace("_", " ")}`) : null,
      why ? h("small", { class: "why" }, why) : null),
    h("div", { class: "dish-side" }, art(d.name, 132), control(d, Boolean(why) || !openPlace.menu.is_open)));
}

const inCart = (id) => cart?.items.find((i) => i.dish_id === id)?.quantity ?? 0;

// ADD, which turns into a minus / count / plus once the dish is in the cart.
function control(d, disabled) {
  const count = inCart(d.dish_id);
  const set = (n) => async () => {
    if (!(await setQuantity(d.dish_id, n))) { $("menu").close(); showTab("genie"); return; }
    $("menu-said").textContent = `${d.name}: ${n} in cart`;
    document.querySelector(`#menu-list [data-dish="${d.dish_id}"]`)?.replaceWith(dishRow(d));
    drawMenuCart();
  };
  if (!count) return h("button", { type: "button", class: "add", "aria-label": `Add ${d.name}`, disabled, onclick: set(1) }, "ADD");
  return h("div", { class: "stepper" },
    h("button", { type: "button", "aria-label": `One less ${d.name}`, onclick: set(count - 1) }, "−"),
    h("span", {}, String(count)),
    h("button", { type: "button", "aria-label": `One more ${d.name}`, disabled: count >= 20, onclick: set(count + 1) }, "+"));
}

function drawMenuCart() {
  const count = cart?.items.reduce((n, i) => n + i.quantity, 0) ?? 0;
  $("menu-cart").hidden = !count;
  $("menu-cart").replaceChildren(h("span", {}, `${count} item${count > 1 ? "s" : ""}, ₹${cart?.total ?? 0}`), h("span", {}, "View cart"));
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
      reviewOrder();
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
  } }, h("img", { src: `/static/photos/${kind}.jpg`, alt: "", width: 64, height: 64 }), h("span", {}, label)));
for (const [label, key, value] of FILTERS)
  $("filters").append(h("button", { type: "button", class: "pill", "aria-pressed": "false", onclick: (e) => {
    const on = !(key in filters);
    if (on) filters[key] = value; else delete filters[key];
    e.currentTarget.setAttribute("aria-pressed", String(on));
    loadRestaurants();
  } }, label));
$("find-form").addEventListener("submit", (e) => { e.preventDefault(); loadRestaurants(); });
$("menu-close").addEventListener("click", () => $("menu").close());
$("menu-find").addEventListener("input", drawMenu);
$("menu-cart").addEventListener("click", () => {
  $("menu").close();
  showTab("genie");
  $("side").classList.add("open");
  $("cartbar").setAttribute("aria-expanded", "true");
});
for (const button of document.querySelectorAll(".tabbar button"))
  button.addEventListener("click", () => {
    closeSheet();
    const where = button.dataset.nav;
    if (where === "home") { history.replaceState(null, "", "/"); showLanding(); }
    else if (where === "profile") $("profile-btn").click();
    else showTab(where);
  });
$("ask").addEventListener("cancel", (e) => e.preventDefault()); // Escape does not skip the question

$("where").addEventListener("click", () => $("profile-btn").click());

// The shortcuts in the empty cart.
function browseCuisine(name) {
  showTab("eat");
  [...$("cuisines").children].find((b) => b.textContent === name)?.click();
}

// "something spicy under 100" becomes a price limit, a spice level and the words left over.
function searchQuery(typed) {
  const query = new URLSearchParams();
  let text = typed.toLowerCase();
  const price = text.match(/(?:under|below|₹)\s*₹?\s*(\d+)|(\d+)\s*(?:ke andar|se kam)/);
  if (price) query.set("max_price", price[1] ?? price[2]);
  if (/spicy|teekha|tikha/.test(text)) query.set("min_spice", "3");
  text = text.replace(price?.[0] ?? "", " ")
    .replace(/\b(something|some|spicy|teekha|tikha|food|good|kuch|kch|achha|accha|khana|me|in)\b/g, " ")
    .replace(/\s+/g, " ").trim();
  if (text) query.set("text", text);
  return query;
}

// Suggestions under the search box while typing.
let typing = null;
$("find").addEventListener("input", () => {
  clearTimeout(typing);
  typing = setTimeout(async () => {
    const box = $("suggest");
    const typed = $("find").value.trim();
    if (typed.length < 2) { box.hidden = true; return; }
    const data = await getJson(`/api/restaurants?${searchQuery(typed)}`).catch(() => null);
    if (!data || typed !== $("find").value.trim()) return;
    const rows = data.restaurants.flatMap((r) => r.dishes.filter((d) => !d.blocked_reasons.length).map((d) => ({ d, r })))
      .filter((x, i, all) => all.findIndex((y) => y.d.name === x.d.name && y.r.name === x.r.name) === i)
      .slice(0, 8).map(({ d, r }) => h("button", { type: "button", onclick: () => { box.hidden = true; openMenu(r.restaurant_id); } },
        h("img", { src: picture(d.name), alt: "" }), h("span", {}, d.name, h("small", {}, `${r.name}, ₹${d.price}`))));
    box.replaceChildren(...(rows.length ? rows : [h("p", {}, "Nothing safe matches that yet.")]));
    box.hidden = false;
  }, 300);
});
$("find-form").addEventListener("submit", () => { clearTimeout(typing); $("suggest").hidden = true; });
document.addEventListener("click", (e) => { if (!e.target.closest(".wrap")) $("suggest").hidden = true; });

// ---------- a category shows dishes, from every kitchen in the city ----------
const CATEGORY = {
  "North Indian": /paneer butter|kadai|dal makhani|butter chicken|rogan|paratha|chole|jeera|thali/i,
  "South Indian": /dosa|idli|medu|upma|lemon rice|chettinad/i,
  "Chinese": /noodle|manchurian|chilli paneer|fried rice|kung pao/i,
  "Street Food": /pav|chaat|puri|dabeli|roll|chole/i,
  "Desserts": /gulab|rasmalai|custard|brownie|chikki/i,
  "Healthy": /salad|khichdi|bowl|sprouts|upma|idli/i,
  "Seafood": /fish|prawn|crab/i,
  "Biryani": /biryani/i,
};
const menus = new Map(); // city and profile -> every dish on every menu there

async function cityDishes() {
  const key = $("who").textContent;
  if (!menus.has(key)) {
    const { restaurants, closest } = await getJson("/api/restaurants");
    const all = await Promise.all([...restaurants, ...closest].map((r) => getJson(`/api/restaurants/${r.restaurant_id}/menu`)));
    menus.set(key, all.filter((m) => m.is_open).flatMap((m) =>
      m.dishes.map((d) => ({ ...d, restaurant: m.name, restaurant_id: m.restaurant_id }))));
  }
  return menus.get(key);
}

const fits = (d) => !d.blocked_reasons.length
  && (!filters.veg || d.veg_type === "veg") && (!filters.max_price || d.price <= Number(filters.max_price))
  && (!filters.max_eta || d.eta_minutes <= Number(filters.max_eta))
  && (!filters.min_rating || d.rating >= Number(filters.min_rating))
  && (!filters.min_spice || d.spice_level >= Number(filters.min_spice));

async function showDishes(name) {
  const box = $("restaurants");
  box.replaceChildren(h("p", { class: "empty" }, "Finding dishes"));
  try {
    const found = (await cityDishes()).filter((d) => CATEGORY[name].test(d.name) && fits(d)).sort((a, b) => b.rating - a.rating);
    if (name !== cuisine) return; // another category was pressed meanwhile
    // Take turns between dish names, so the first screen is not one dish again and again.
    const byName = Map.groupBy(found, (d) => d.name.replace(/\s*\(.*?\)/g, ""));
    const mixed = [];
    for (let i = 0; mixed.length < Math.min(found.length, 40); i++)
      for (const list of byName.values()) if (list[i] && mixed.length < 40) mixed.push(list[i]);
    box.replaceChildren(h("h3", { class: "row-title" }, `${name}: ${found.length} dishes safe for you`),
      found.length ? h("div", { class: "grid" }, ...mixed.map(dishCard))
        : h("p", { class: "empty" }, "Nothing here fits your diet, allergies and filters. We never relax diet or allergens."));
  } catch (error) {
    box.replaceChildren(h("p", { class: "error" }, error.message));
  }
}

function dishCard(d) {
  return h("article", { class: "pick" },
    h("div", { class: "pick-photo" }, h("img", { src: picture(d.name), alt: "", loading: "lazy" }), h("span", { class: "rating" }, `${d.rating} ★`)),
    h("div", { class: "pick-body" }, h("b", {}, veg(d.veg_type), d.name),
      h("button", { type: "button", class: "link", onclick: () => openMenu(d.restaurant_id) }, d.restaurant),
      h("span", {}, `${d.eta_minutes} min`),
      h("div", { class: "pick-foot" }, h("strong", {}, `₹${d.price}`),
        h("button", { type: "button", class: "primary", "aria-label": `Add ${d.name}`, onclick: async (e) => {
          const button = e.currentTarget;
          const count = (cart.items.find((i) => i.dish_id === d.dish_id)?.quantity ?? 0) + 1;
          if (await setQuantity(d.dish_id, count)) button.textContent = `Added ${count}`;
          else showTab("genie");
        } }, "Add"))));
}
