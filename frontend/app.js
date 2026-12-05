const TONES = ["#1e3a34", "#3c261c", "#243246", "#3d2c14", "#312843", "#42241f"];

const grid = document.querySelector("#product-grid");
const status = document.querySelector("#status");
const searchForm = document.querySelector("#search-form");
const searchInput = document.querySelector("#search-input");
const brandChips = document.querySelector("#brand-chips");
const dialog = document.querySelector("#product-dialog");
const featured = document.querySelector("#featured");
const cartDialog = document.querySelector("#cart-dialog");
const cartLines = document.querySelector("#cart-lines");
const cartStatus = document.querySelector("#cart-status");
const cartTotal = document.querySelector("#cart-total");
const cartForm = document.querySelector("#cart-form");
const bagCount = document.querySelector("#bag-count");
const checkoutButton = document.querySelector("#checkout-button");

const CART_KEY = "aikickz-cart";

let products = [];
let activeBrand = "";
let activeProduct = null;

function money(value) {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(value);
}

function toneFor(id) {
  return TONES[id % TONES.length];
}

function initials(name) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0] || "")
    .join("")
    .toUpperCase();
}

function setStatus(message, isError = false) {
  status.textContent = message;
  status.classList.toggle("error", isError);
}

async function readError(response, fallback = "The catalog could not be loaded.") {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail[0] && typeof body.detail[0].msg === "string") {
      return body.detail[0].msg;
    }
  } catch (_error) {
    /* The body was not JSON. */
  }
  return fallback;
}

function visibleProducts() {
  const term = searchInput.value.trim().toLowerCase();
  return products.filter((product) => {
    const matchesBrand = !activeBrand || product.brand === activeBrand;
    const haystack = `${product.name} ${product.brand} ${product.description}`.toLowerCase();
    const matchesTerm = !term || haystack.includes(term);
    return matchesBrand && matchesTerm;
  });
}

function renderFeatured() {
  const product = products.find((item) => item.stock > 0) || products[0];
  if (!product) {
    featured.hidden = true;
    return;
  }
  featured.hidden = false;
  featured.style.background = toneFor(product.id);
  featured.style.color = "#f3ecdf";
  document.querySelector("#featured-brand").textContent = product.brand;
  document.querySelector("#featured-name").textContent = product.name;
  document.querySelector("#featured-price").textContent = money(product.price);
}

function renderChips() {
  const brands = [...new Set(products.map((product) => product.brand))];
  brandChips.replaceChildren();
  const all = document.createElement("button");
  all.type = "button";
  all.className = "chip";
  all.textContent = "All";
  all.setAttribute("aria-pressed", activeBrand ? "false" : "true");
  all.addEventListener("click", () => {
    activeBrand = "";
    render();
  });
  brandChips.append(all);

  brands.forEach((brand) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip";
    chip.textContent = brand;
    chip.setAttribute("aria-pressed", activeBrand === brand ? "true" : "false");
    chip.addEventListener("click", () => {
      activeBrand = brand;
      render();
    });
    brandChips.append(chip);
  });
}

function renderGrid() {
  const shown = visibleProducts();
  grid.replaceChildren();
  if (!products.length) {
    setStatus("The floor is empty. Add pairs from the stockroom.");
    return;
  }
  if (!shown.length) {
    setStatus("Nothing on the floor matches that.");
    return;
  }
  setStatus(`${shown.length} ${shown.length === 1 ? "pair" : "pairs"} on the floor.`);

  shown.forEach((product) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "card";

    const visual = document.createElement("div");
    visual.className = "card-visual";
    visual.style.background = toneFor(product.id);
    if (product.image_url.startsWith("http://") || product.image_url.startsWith("https://")) {
      const image = document.createElement("img");
      image.src = product.image_url;
      image.alt = "";
      visual.append(image);
    } else {
      visual.textContent = initials(product.name);
    }

    const body = document.createElement("div");
    body.className = "card-body";
    const brand = document.createElement("p");
    brand.className = "card-brand";
    brand.textContent = product.brand;
    const name = document.createElement("p");
    name.className = "card-name";
    name.textContent = product.name;
    const meta = document.createElement("p");
    meta.className = "card-meta";
    const price = document.createElement("span");
    price.textContent = money(product.price);
    const stock = document.createElement("span");
    stock.textContent = product.stock > 0 ? `${product.stock} in stock` : "Sold out";
    if (product.stock === 0) stock.className = "sold-out";
    meta.append(price, stock);
    body.append(brand, name, meta);
    card.append(visual, body);
    card.addEventListener("click", () => openProduct(product));
    grid.append(card);
  });
}

function sizeOptions(product) {
  const listed = product.sizes.split(",").map((part) => part.trim()).filter(Boolean);
  return listed.length ? listed : ["One size"];
}

function openProduct(product) {
  activeProduct = product;
  document.querySelector("#dialog-brand").textContent = product.brand;
  document.querySelector("#dialog-name").textContent = product.name;
  document.querySelector("#dialog-price").textContent = money(product.price);
  document.querySelector("#dialog-description").textContent = product.description || "No notes yet.";
  document.querySelector("#dialog-sizes").textContent = product.sizes || "Not listed";
  document.querySelector("#dialog-stock").textContent = product.stock > 0 ? String(product.stock) : "Sold out";
  document.querySelector("#dialog-status").textContent = "";

  const select = document.querySelector("#dialog-size");
  select.replaceChildren();
  sizeOptions(product).forEach((size) => {
    const option = document.createElement("option");
    option.value = size;
    option.textContent = size;
    select.append(option);
  });

  const addButton = document.querySelector("#add-to-bag");
  addButton.disabled = product.stock <= 0;
  addButton.textContent = product.stock > 0 ? "Add to bag" : "Sold out";
  dialog.showModal();
}

function readCart() {
  try {
    const parsed = JSON.parse(localStorage.getItem(CART_KEY) || "[]");
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item) => item && Number.isInteger(item.productId) && item.size && item.quantity > 0);
  } catch (_error) {
    return [];
  }
}

function writeCart(items) {
  localStorage.setItem(CART_KEY, JSON.stringify(items));
  renderBagCount();
}

function renderBagCount() {
  const count = readCart().reduce((sum, item) => sum + item.quantity, 0);
  bagCount.textContent = String(count);
}

function addToBag() {
  if (!activeProduct || activeProduct.stock <= 0) return;
  const size = document.querySelector("#dialog-size").value;
  const items = readCart();
  const existing = items.find((item) => item.productId === activeProduct.id && item.size === size);
  const inBag = items
    .filter((item) => item.productId === activeProduct.id)
    .reduce((sum, item) => sum + item.quantity, 0);
  if (inBag + 1 > activeProduct.stock) {
    document.querySelector("#dialog-status").textContent = `Only ${activeProduct.stock} left.`;
    document.querySelector("#dialog-status").classList.add("error");
    return;
  }
  if (existing) existing.quantity += 1;
  else items.push({ productId: activeProduct.id, size, quantity: 1 });
  writeCart(items);
  const note = document.querySelector("#dialog-status");
  note.classList.remove("error");
  note.textContent = `${activeProduct.name}, size ${size}, is in your bag.`;
}

function renderCart() {
  const items = readCart();
  cartLines.replaceChildren();
  let total = 0;
  items.forEach((item, index) => {
    const product = products.find((candidate) => candidate.id === item.productId);
    const line = document.createElement("div");
    line.className = "cart-line";
    const copy = document.createElement("p");
    const name = product ? product.name : "Unavailable pair";
    const price = product ? product.price * item.quantity : 0;
    if (product) total += price;
    copy.textContent = `${name} · size ${item.size} × ${item.quantity}`;
    const side = document.createElement("div");
    const amount = document.createElement("p");
    amount.textContent = product ? money(price) : "";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "cart-remove";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => {
      const next = readCart();
      next.splice(index, 1);
      writeCart(next);
      renderCart();
    });
    side.append(amount, remove);
    line.append(copy, side);
    cartLines.append(line);
  });

  if (!items.length) {
    const empty = document.createElement("p");
    empty.textContent = "Your bag is empty.";
    cartLines.append(empty);
  }
  cartTotal.textContent = money(total);
  checkoutButton.disabled = items.length === 0;
}

function openCart() {
  cartStatus.textContent = "";
  cartStatus.classList.remove("error");
  renderCart();
  cartDialog.showModal();
}

async function checkout(event) {
  event.preventDefault();
  const items = readCart();
  if (!items.length) return;
  checkoutButton.disabled = true;
  cartStatus.classList.remove("error");
  cartStatus.textContent = "Sending you to Stripe…";
  try {
    const response = await fetch("/api/checkout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        customer_name: document.querySelector("#cart-name").value.trim(),
        customer_email: document.querySelector("#cart-email").value.trim(),
        items: items.map((item) => ({
          product_id: item.productId,
          size: item.size,
          quantity: item.quantity,
        })),
      }),
    });
    if (!response.ok) throw new Error(await readError(response, "Checkout could not be started."));
    const body = await response.json();
    if (!body.url) throw new Error("Stripe did not return a checkout page.");
    window.location.assign(body.url);
  } catch (error) {
    cartStatus.textContent = error.message || "Checkout could not be started.";
    cartStatus.classList.add("error");
    checkoutButton.disabled = false;
  }
}

function noteCheckoutResult() {
  const path = window.location.pathname.replace(/\/$/, "") || "/";
  const params = new URLSearchParams(window.location.search);
  const checkoutState = path === "/checkout/success"
    ? "success"
    : path === "/checkout/cancel"
      ? "cancel"
      : params.get("checkout");
  const banner = document.querySelector("#checkout-banner");
  if (checkoutState === "success") {
    writeCart([]);
    banner.hidden = false;
    banner.textContent = "Payment received. The stockroom will see the order once Stripe confirms it.";
    setStatus("Payment received. The stockroom will see the order once Stripe confirms it.");
  } else if (checkoutState === "cancel" || checkoutState === "canceled") {
    banner.hidden = false;
    banner.textContent = "Checkout canceled. Your bag is still here.";
    setStatus("Checkout canceled. Your bag is still here.");
  }
}

function render() {
  renderFeatured();
  renderChips();
  renderGrid();
}

async function loadProducts() {
  setStatus("Loading the floor…");
  try {
    const response = await fetch("/api/products");
    if (!response.ok) throw new Error(await readError(response));
    products = await response.json();
    render();
  } catch (error) {
    products = [];
    grid.replaceChildren();
    setStatus(error.message || "The catalog could not be loaded.", true);
  }
  noteCheckoutResult();
}

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  render();
});

searchInput.addEventListener("input", () => render());
document.querySelector("#add-to-bag").addEventListener("click", addToBag);
document.querySelector("#open-cart").addEventListener("click", openCart);
document.querySelector("#close-cart").addEventListener("click", () => cartDialog.close());
cartForm.addEventListener("submit", checkout);

renderBagCount();
loadProducts();
