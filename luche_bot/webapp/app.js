/**
 * app.js — LUCHE Web App
 * Каталог, корзина, оформление заказа.
 * Использует Telegram Web App API для интеграции с ботом.
 */

"use strict";

// ── Telegram Web App инициализация ──────────────────────────
const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
}

// ── Состояние приложения ────────────────────────────────────
const state = {
  products: [],           // Все товары (загружены с сервера)
  filtered: [],           // Отфильтрованные (для отображения)
  cart: {},               // { product_id: {product, quantity} }
  currentProduct: null,   // Открытый товар
  activeCategory: "",     // Активная категория
};

// ── API URL (меняем при деплое) ─────────────────────────────
// В development можно использовать mock данные
const API_BASE = window.location.origin;

// ══════════════════════════════════════════════════════════════
//  ЗАГРУЗКА ДАННЫХ
// ══════════════════════════════════════════════════════════════

async function loadProducts() {
  try {
    const res = await fetch(`${API_BASE}/api/products`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.products = data.products || [];
  } catch (err) {
    console.warn("API недоступен, используем mock данные:", err.message);
    state.products = getMockProducts();
  }

  buildCategories();
  filterProducts();
}

// Mock данные на случай, если API ещё не настроен
function getMockProducts() {
  return [
    { id: "1", name: "Футболка LUCHE Classic", price: 3500, description: "Базовая хлопковая футболка свободного кроя. Состав: 100% хлопок.", image_url: "", category: "Футболки", in_stock: 1 },
    { id: "2", name: "Худи Oversize Black", price: 7800, description: "Тёплое худи oversize с вышитым лого. Состав: 80% хлопок, 20% полиэстер.", image_url: "", category: "Худи", in_stock: 1 },
    { id: "3", name: "Джоггеры Premium", price: 5500, description: "Спортивные брюки с зауженным низом. Удобные боковые карманы.", image_url: "", category: "Брюки", in_stock: 1 },
    { id: "4", name: "Куртка Coach Jacket", price: 12000, description: "Лёгкая ветровка с подкладкой. Идеальна для межсезонья.", image_url: "", category: "Верхняя одежда", in_stock: 1 },
    { id: "5", name: "Лонгслив Minimal", price: 4200, description: "Лонгслив с минималистичным принтом. Состав: 95% хлопок, 5% эластан.", image_url: "", category: "Лонгсливы", in_stock: 0 },
    { id: "6", name: "Шорты Sport", price: 3200, description: "Лёгкие шорты с сеткой. Состав: 100% полиэстер.", image_url: "", category: "Шорты", in_stock: 1 },
  ];
}

// ══════════════════════════════════════════════════════════════
//  КАТЕГОРИИ
// ══════════════════════════════════════════════════════════════

function buildCategories() {
  const nav = document.getElementById("categoriesNav");
  // Собираем уникальные категории
  const cats = [...new Set(state.products.map(p => p.category).filter(Boolean))];

  // Очищаем и добавляем кнопки
  nav.innerHTML = `<button class="cat-btn active" data-cat="" onclick="setCategory(this,'')">Все</button>`;
  cats.forEach(cat => {
    nav.innerHTML += `<button class="cat-btn" data-cat="${cat}" onclick="setCategory(this,'${cat}')">${cat}</button>`;
  });
}

function setCategory(btn, cat) {
  document.querySelectorAll(".cat-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  state.activeCategory = cat;
  filterProducts();
}

// ══════════════════════════════════════════════════════════════
//  ФИЛЬТРАЦИЯ
// ══════════════════════════════════════════════════════════════

function filterProducts() {
  const q = document.getElementById("searchInput").value.toLowerCase().trim();

  state.filtered = state.products.filter(p => {
    const matchCat = !state.activeCategory || p.category === state.activeCategory;
    const matchQ   = !q || p.name.toLowerCase().includes(q) || (p.description || "").toLowerCase().includes(q);
    return matchCat && matchQ;
  });

  renderProducts();
}

// ══════════════════════════════════════════════════════════════
//  РЕНДЕР КАТАЛОГА
// ══════════════════════════════════════════════════════════════

function renderProducts() {
  const grid = document.getElementById("productsGrid");
  const empty = document.getElementById("emptyState");

  if (!state.filtered.length) {
    grid.innerHTML = "";
    empty.style.display = "block";
    return;
  }
  empty.style.display = "none";

  grid.innerHTML = state.filtered.map(p => `
    <div class="product-card" onclick="showProduct('${p.id}')">
      <div class="product-card__img-wrap">
        ${p.image_url
          ? `<img src="${escHtml(p.image_url)}" alt="${escHtml(p.name)}" loading="lazy" onerror="this.parentElement.innerHTML='<div class=product-card__img-placeholder>👕</div>'" />`
          : `<div class="product-card__img-placeholder">👕</div>`
        }
      </div>
      <div class="product-card__body">
        <div class="product-card__name">${escHtml(p.name)}</div>
        <div class="product-card__price">${fmtPrice(p.price)}</div>
        <span class="product-card__badge ${p.in_stock ? 'badge-in' : 'badge-out'}">
          ${p.in_stock ? 'В наличии' : 'Нет в наличии'}
        </span>
      </div>
    </div>
  `).join("");
}

// ══════════════════════════════════════════════════════════════
//  ЭКРАН ТОВАРА
// ══════════════════════════════════════════════════════════════

function showProduct(productId) {
  const product = state.products.find(p => p.id === productId);
  if (!product) return;

  state.currentProduct = product;
  const inCart = state.cart[productId];
  const qty = inCart ? inCart.quantity : 1;

  document.getElementById("productDetail").innerHTML = `
    ${product.image_url
      ? `<img class="product-detail__img" src="${escHtml(product.image_url)}" alt="${escHtml(product.name)}" onerror="this.outerHTML='<div class=product-detail__img-placeholder>👕</div>'" />`
      : `<div class="product-detail__img-placeholder">👕</div>`
    }
    <div class="product-detail__name">${escHtml(product.name)}</div>
    <div class="product-detail__price">${fmtPrice(product.price)}</div>
    ${product.description ? `<div class="product-detail__desc">${escHtml(product.description)}</div>` : ""}
    ${product.in_stock ? `
      <div class="product-detail__actions">
        <div class="qty-control">
          <button class="qty-btn" onclick="changeDetailQty(-1)">−</button>
          <span class="qty-value" id="detailQty">${qty}</span>
          <button class="qty-btn" onclick="changeDetailQty(1)">+</button>
        </div>
        <button class="btn-primary" style="flex:1" onclick="addCurrentToCart()">
          В корзину
        </button>
      </div>
    ` : `<div class="product-card__badge badge-out" style="font-size:14px;padding:8px 16px">Нет в наличии</div>`}
  `;

  switchScreen("screenProduct");
}

function changeDetailQty(delta) {
  const el = document.getElementById("detailQty");
  let qty = parseInt(el.textContent) + delta;
  if (qty < 1) qty = 1;
  if (qty > 99) qty = 99;
  el.textContent = qty;
}

function addCurrentToCart() {
  if (!state.currentProduct) return;
  const qty = parseInt(document.getElementById("detailQty").textContent);
  addToCart(state.currentProduct, qty);
  showToast(`✅ Добавлено в корзину`);
  updateCartBadge();
}

// ══════════════════════════════════════════════════════════════
//  КОРЗИНА
// ══════════════════════════════════════════════════════════════

function addToCart(product, qty = 1) {
  if (state.cart[product.id]) {
    state.cart[product.id].quantity += qty;
  } else {
    state.cart[product.id] = { product, quantity: qty };
  }
  saveCart();
  updateCartBadge();
}

function updateCartItem(productId, qty) {
  if (qty <= 0) {
    delete state.cart[productId];
  } else {
    if (state.cart[productId]) state.cart[productId].quantity = qty;
  }
  saveCart();
  updateCartBadge();
  renderCart();
}

function removeFromCart(productId) {
  delete state.cart[productId];
  saveCart();
  updateCartBadge();
  renderCart();
}

function clearCart() {
  state.cart = {};
  saveCart();
  updateCartBadge();
  renderCart();
}

function cartTotal() {
  return Object.values(state.cart).reduce(
    (sum, { product, quantity }) => sum + product.price * quantity, 0
  );
}

function cartCount() {
  return Object.values(state.cart).reduce((n, { quantity }) => n + quantity, 0);
}

function updateCartBadge() {
  const n = cartCount();
  const badge = document.getElementById("cartCount");
  badge.textContent = n;
  badge.style.display = n > 0 ? "flex" : "none";
}

function saveCart() {
  try {
    localStorage.setItem("luche_cart", JSON.stringify(state.cart));
  } catch {}
}

function loadCart() {
  try {
    const saved = localStorage.getItem("luche_cart");
    if (saved) state.cart = JSON.parse(saved);
  } catch {}
  updateCartBadge();
}

function showCart() {
  renderCart();
  switchScreen("screenCart");
}

function renderCart() {
  const items = Object.values(state.cart);
  const container = document.getElementById("cartItems");
  const totalEl = document.getElementById("cartTotal");
  const emptyEl = document.getElementById("cartEmpty");
  const totalSum = document.getElementById("cartTotalSum");

  if (!items.length) {
    container.innerHTML = "";
    totalEl.style.display = "none";
    emptyEl.style.display = "block";
    return;
  }

  emptyEl.style.display = "none";
  totalEl.style.display = "block";
  totalSum.textContent = fmtPrice(cartTotal());

  container.innerHTML = items.map(({ product, quantity }) => `
    <div class="cart-item">
      <div style="width:72px;height:72px;border-radius:8px;background:var(--tg-secondary);flex-shrink:0;overflow:hidden">
        ${product.image_url
          ? `<img class="cart-item__img" src="${escHtml(product.image_url)}" alt="${escHtml(product.name)}" style="width:100%;height:100%;object-fit:cover" onerror="this.outerHTML='<div style=width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:28px>👕</div>'" />`
          : `<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:28px">👕</div>`
        }
      </div>
      <div class="cart-item__body">
        <div class="cart-item__name">${escHtml(product.name)}</div>
        <div class="cart-item__price">${fmtPrice(product.price)} / шт.</div>
        <div class="cart-item__row">
          <div class="qty-control" style="padding:4px 10px;gap:8px">
            <button class="qty-btn" style="width:26px;height:26px;font-size:16px"
                    onclick="updateCartItem('${product.id}', ${quantity - 1})">−</button>
            <span class="qty-value" style="font-size:15px">${quantity}</span>
            <button class="qty-btn" style="width:26px;height:26px;font-size:16px"
                    onclick="updateCartItem('${product.id}', ${quantity + 1})">+</button>
          </div>
          <div class="cart-item__total">${fmtPrice(product.price * quantity)}</div>
          <button class="cart-item__delete" onclick="removeFromCart('${product.id}')">🗑️</button>
        </div>
      </div>
    </div>
  `).join("");
}

// ══════════════════════════════════════════════════════════════
//  ОФОРМЛЕНИЕ ЗАКАЗА — отправка данных в бот
// ══════════════════════════════════════════════════════════════

function checkout() {
  const items = Object.values(state.cart);
  if (!items.length) {
    showToast("Корзина пуста");
    return;
  }

  const payload = {
    action: "checkout",
    total: cartTotal(),
    items: items.map(({ product, quantity }) => ({
      id:       product.id,
      name:     product.name,
      price:    product.price,
      quantity: quantity,
    }))
  };

  if (tg) {
    // Отправляем данные в Telegram-бот через Web App API
    tg.sendData(JSON.stringify(payload));
  } else {
    // Fallback для браузера (тестирование вне Telegram)
    console.log("Данные заказа:", payload);
    alert("В тестовом режиме. Данные отправлены в консоль.");
  }
}

// ══════════════════════════════════════════════════════════════
//  НАВИГАЦИЯ МЕЖДУ ЭКРАНАМИ
// ══════════════════════════════════════════════════════════════

function switchScreen(screenId) {
  ["screenCatalog", "screenProduct", "screenCart"].forEach(id => {
    document.getElementById(id).style.display = id === screenId ? "block" : "none";
  });
  // Скрываем категории и поиск на не-каталожных экранах
  const hideMeta = screenId !== "screenCatalog";
  document.getElementById("categoriesNav").style.display = hideMeta ? "none" : "flex";
  document.querySelector(".search-wrap").style.display = hideMeta ? "none" : "block";

  window.scrollTo({ top: 0, behavior: "instant" });
}

function showCatalog() {
  switchScreen("screenCatalog");
}

// ══════════════════════════════════════════════════════════════
//  УТИЛИТЫ
// ══════════════════════════════════════════════════════════════

function fmtPrice(n) {
  return Number(n).toLocaleString("ru-RU") + " ₽";
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

let toastTimer;
function showToast(msg, duration = 2000) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), duration);
}

// ══════════════════════════════════════════════════════════════
//  ИНИЦИАЛИЗАЦИЯ
// ══════════════════════════════════════════════════════════════

(async function init() {
  // Применяем тему Telegram
  if (tg) {
    document.documentElement.style.setProperty(
      "--tg-bg", tg.themeParams.bg_color || "#ffffff"
    );
    document.documentElement.style.setProperty(
      "--tg-text", tg.themeParams.text_color || "#1c1c1e"
    );
    // Кнопка "Назад" в шапке Telegram
    tg.BackButton.onClick(() => {
      const current = ["screenProduct","screenCart"].find(
        id => document.getElementById(id).style.display !== "none"
      );
      if (current) showCatalog();
      else tg.close();
    });
  }

  loadCart();
  await loadProducts();
})();
