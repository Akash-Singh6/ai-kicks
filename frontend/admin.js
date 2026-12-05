const gate = document.querySelector("#gate");
const dashboard = document.querySelector("#dashboard");
const sessionEmail = document.querySelector("#session-email");
const signOutButton = document.querySelector("#sign-out");
const productsTab = document.querySelector("#tab-products");
const ordersTab = document.querySelector("#tab-orders");
const productsPanel = document.querySelector("#panel-products");
const ordersPanel = document.querySelector("#panel-orders");

const form = document.querySelector("#product-form");
const formTitle = document.querySelector("#form-title");
const formStatus = document.querySelector("#form-status");
const listStatus = document.querySelector("#list-status");
const inventoryBody = document.querySelector("#inventory-body");
const saveButton = document.querySelector("#save-button");
const resetButton = document.querySelector("#reset-button");
const productId = document.querySelector("#product-id");
const imageInput = document.querySelector("#image");
const imagePreview = document.querySelector("#image-preview");

const ordersStatus = document.querySelector("#orders-status");
const ordersBody = document.querySelector("#orders-body");

const fields = ["name", "brand", "price", "stock", "sizes", "description"];
const IMAGE_TYPES = {
  "image/jpeg": "jpg",
  "image/png": "png",
  "image/webp": "webp",
  "image/gif": "gif",
};
const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

let client = null;
let storageBucket = "product-images";
let currentImageUrl = "";
let previewUrl = "";

function money(value) {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(value);
}

function when(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function setStatus(element, message, isError = false) {
  element.textContent = message;
  element.classList.toggle("error", isError);
}

function goToLogin() {
  window.location.replace("/admin/login");
}

async function readError(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail.length) {
      return body.detail.map((item) => item.msg).join(" ");
    }
  } catch (_error) {
    /* The body was not JSON. */
  }
  if (response.status === 401) return "Sign in required.";
  return `Request failed (${response.status}).`;
}

async function authHeaders() {
  const { data, error } = await client.auth.getUser();
  if (error || !data.user) {
    goToLogin();
    throw new Error("Sign in required.");
  }
  const { data: sessionData } = await client.auth.getSession();
  const token = sessionData.session?.access_token;
  if (!token) {
    goToLogin();
    throw new Error("Sign in required.");
  }
  return {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };
}

function selectTab(name) {
  const products = name === "products";
  productsTab.setAttribute("aria-selected", products ? "true" : "false");
  ordersTab.setAttribute("aria-selected", products ? "false" : "true");
  productsTab.tabIndex = products ? 0 : -1;
  ordersTab.tabIndex = products ? -1 : 0;
  productsPanel.hidden = !products;
  ordersPanel.hidden = products;
}

function revokePreview() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = "";
}

function showPreview(src) {
  if (!src) {
    imagePreview.hidden = true;
    imagePreview.removeAttribute("src");
    return;
  }
  imagePreview.src = src;
  imagePreview.hidden = false;
}

function clearForm() {
  form.reset();
  productId.value = "";
  form.stock.value = "0";
  currentImageUrl = "";
  revokePreview();
  showPreview("");
  formTitle.textContent = "New pair";
  saveButton.textContent = "Add to floor";
  setStatus(formStatus, "");
}

function fillForm(product) {
  productId.value = String(product.id);
  fields.forEach((field) => {
    form.elements[field].value = product[field] ?? "";
  });
  currentImageUrl = product.image_url || "";
  imageInput.value = "";
  revokePreview();
  showPreview(currentImageUrl);
  formTitle.textContent = "Edit pair";
  saveButton.textContent = "Save changes";
  setStatus(formStatus, `Editing ${product.name}. Change the price, stock, or photo, then save.`);
  form.price.focus();
}

function renderInventory(products) {
  inventoryBody.replaceChildren();
  if (!products.length) {
    setStatus(listStatus, "No pairs in the catalog yet.");
    return;
  }
  setStatus(listStatus, `${products.length} ${products.length === 1 ? "pair" : "pairs"} in the catalog.`);

  products.forEach((product) => {
    const row = document.createElement("tr");

    const pair = document.createElement("td");
    const wrap = document.createElement("div");
    wrap.className = "pair-cell";
    if (product.image_url) {
      const thumb = document.createElement("img");
      thumb.className = "thumb";
      thumb.alt = "";
      thumb.src = product.image_url;
      wrap.append(thumb);
    }
    const copy = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = product.name;
    const brand = document.createElement("span");
    brand.className = "pair-brand";
    brand.textContent = product.brand;
    copy.append(name, brand);
    wrap.append(copy);
    pair.append(wrap);

    const price = document.createElement("td");
    price.textContent = money(product.price);

    const stock = document.createElement("td");
    stock.textContent = String(product.stock);

    const actions = document.createElement("td");
    actions.className = "row-actions";
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "text-button";
    edit.textContent = "Edit";
    edit.addEventListener("click", () => {
      selectTab("products");
      fillForm(product);
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "text-button";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => removeProduct(product));
    actions.append(edit, remove);

    row.append(pair, price, stock, actions);
    inventoryBody.append(row);
  });
}

async function loadInventory() {
  setStatus(listStatus, "Loading inventory…");
  try {
    const response = await fetch("/api/products");
    if (!response.ok) throw new Error(await readError(response));
    renderInventory(await response.json());
  } catch (error) {
    inventoryBody.replaceChildren();
    setStatus(listStatus, error.message, true);
  }
}

async function removeProduct(product) {
  const confirmed = window.confirm(`Remove ${product.name} from the floor?`);
  if (!confirmed) return;
  const response = await fetch(`/api/products/${product.id}`, {
    method: "DELETE",
    headers: await authHeaders(),
  });
  if (!response.ok) {
    setStatus(listStatus, await readError(response), true);
    return;
  }
  if (productId.value === String(product.id)) clearForm();
  setStatus(formStatus, `${product.name} removed.`);
  await loadInventory();
}

async function uploadImage(file) {
  const extension = IMAGE_TYPES[file.type];
  if (!extension) throw new Error("Use a JPEG, PNG, WebP, or GIF.");
  if (file.size > MAX_IMAGE_BYTES) throw new Error("Image must be 5 MB or smaller.");
  const path = `${crypto.randomUUID()}.${extension}`;
  const { error } = await client.storage.from(storageBucket).upload(path, file, {
    contentType: file.type,
    cacheControl: "3600",
    upsert: false,
  });
  if (error) throw new Error(error.message);
  const { data } = client.storage.from(storageBucket).getPublicUrl(path);
  if (!data?.publicUrl) throw new Error("The photo uploaded, but no public URL came back.");
  return data.publicUrl;
}

function formPayload(imageUrl) {
  return {
    name: form.name.value.trim(),
    brand: form.brand.value.trim(),
    description: form.description.value.trim(),
    price: Number(form.price.value),
    sizes: form.sizes.value.trim(),
    image_url: imageUrl,
    stock: Number(form.stock.value),
  };
}

function renderOrders(orders) {
  ordersBody.replaceChildren();
  if (!orders.length) {
    setStatus(ordersStatus, "No orders yet.");
    return;
  }
  setStatus(ordersStatus, `${orders.length} ${orders.length === 1 ? "order" : "orders"}.`);

  orders.forEach((order) => {
    const row = document.createElement("tr");

    const identity = document.createElement("td");
    const number = document.createElement("strong");
    number.textContent = `#${order.id}`;
    const placed = document.createElement("span");
    placed.className = "pair-brand";
    placed.textContent = when(order.created_at);
    identity.append(number, placed);

    const customer = document.createElement("td");
    const name = document.createElement("strong");
    name.textContent = order.customer_name;
    const email = document.createElement("span");
    email.className = "pair-brand";
    email.textContent = order.customer_email;
    customer.append(name, email);

    const items = document.createElement("td");
    items.textContent = order.items;

    const total = document.createElement("td");
    total.textContent = money(order.total);

    const statusCell = document.createElement("td");
    const select = document.createElement("select");
    select.className = "status-select";
    select.setAttribute("aria-label", `Status for order ${order.id}`);
    ["Paid", "Shipped"].forEach((status) => {
      const option = document.createElement("option");
      option.value = status;
      option.textContent = status;
      select.append(option);
    });
    select.value = order.status === "Shipped" ? "Shipped" : "Paid";
    select.addEventListener("change", () => updateOrderStatus(order, select));
    statusCell.append(select);

    row.append(identity, customer, items, total, statusCell);
    ordersBody.append(row);
  });
}

async function loadOrders() {
  setStatus(ordersStatus, "Loading orders…");
  try {
    const response = await fetch("/api/orders", { headers: await authHeaders() });
    if (!response.ok) throw new Error(await readError(response));
    renderOrders(await response.json());
  } catch (error) {
    if (error.message === "Sign in required.") return;
    ordersBody.replaceChildren();
    setStatus(ordersStatus, error.message, true);
  }
}

async function updateOrderStatus(order, select) {
  const previous = order.status;
  const next = select.value;
  if (next === previous) return;
  select.disabled = true;
  setStatus(ordersStatus, `Updating order ${order.id}…`);
  try {
    const response = await fetch(`/api/orders/${order.id}`, {
      method: "PATCH",
      headers: await authHeaders(),
      body: JSON.stringify({ status: next }),
    });
    if (!response.ok) throw new Error(await readError(response));
    const saved = await response.json();
    order.status = saved.status;
    select.value = saved.status;
    setStatus(ordersStatus, `Order ${order.id} marked ${saved.status}.`);
  } catch (error) {
    select.value = previous === "Shipped" ? "Shipped" : "Paid";
    setStatus(ordersStatus, error.message, true);
  } finally {
    select.disabled = false;
  }
}

productsTab.addEventListener("click", () => selectTab("products"));
ordersTab.addEventListener("click", () => selectTab("orders"));

imageInput.addEventListener("change", () => {
  const file = imageInput.files?.[0];
  revokePreview();
  if (!file) {
    showPreview(currentImageUrl);
    return;
  }
  previewUrl = URL.createObjectURL(file);
  showPreview(previewUrl);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = productId.value;
  const editing = Boolean(id);
  const file = imageInput.files?.[0];
  saveButton.disabled = true;
  try {
    const headers = await authHeaders();
    let imageUrl = currentImageUrl;
    if (file) {
      setStatus(formStatus, "Uploading photo…");
      imageUrl = await uploadImage(file);
    }
    setStatus(formStatus, editing ? "Saving…" : "Adding…");
    const response = await fetch(editing ? `/api/products/${id}` : "/api/products", {
      method: editing ? "PUT" : "POST",
      headers,
      body: JSON.stringify(formPayload(imageUrl)),
    });
    if (!response.ok) throw new Error(await readError(response));
    const saved = await response.json();
    clearForm();
    setStatus(formStatus, `${saved.name} ${editing ? "updated" : "added"}.`);
    await loadInventory();
  } catch (error) {
    if (error.message === "Sign in required.") return;
    setStatus(formStatus, error.message, true);
  } finally {
    saveButton.disabled = false;
  }
});

resetButton.addEventListener("click", clearForm);

signOutButton.addEventListener("click", async () => {
  signOutButton.disabled = true;
  await client.auth.signOut();
  goToLogin();
});

async function boot() {
  try {
    const config = await loadKickzConfig();
    storageBucket = config.storageBucket || storageBucket;
    client = createKickzClient(config);
    const { data, error } = await client.auth.getUser();
    if (error || !data.user) {
      goToLogin();
      return;
    }
    sessionEmail.textContent = data.user.email || "Signed in";
    gate.hidden = true;
    dashboard.hidden = false;
    await Promise.all([loadInventory(), loadOrders()]);
  } catch (error) {
    if (error.code === "missing-config") {
      goToLogin();
      return;
    }
    setStatus(gate, error.message || "The stockroom could not be opened.", true);
  }
}

boot();
