const $ = id => document.getElementById(id);
const rupees = n => '₹' + n.toLocaleString('en-IN');
const esc = text => String(text).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

async function api(path, body) {
  const response = await fetch('/api/' + path, body && {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    throw Object.assign(new Error(`${path}: ${response.status}`), { detail: typeof detail === 'string' ? detail : '' });
  }
  return response.json();
}
function problem(error) {
  console.error(error);
  $('problem').textContent = 'The store could not load. Check that the server is running, then refresh the page.';
  $('problem').hidden = false;
}

// ---------- Saved state (location, name and cart stay in this browser) ----------
const store = {
  get(key, fallback) { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; } },
  set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ } }
};
let cart = store.get('cart', {});          // { productId: quantity }
let userName = store.get('name', '');
let place = store.get('place', '');
let categories = [], offers = [];

// ---------- Product cards ----------
const picture = key => `<svg viewBox="0 0 120 120" aria-hidden="true">${ART[key] || ''}</svg>`;
const TAGS = { christmas: ['x', p => `Christmas ${p}% off`], newyear: ['n', p => `New Year extra ${p}%`] };

function card(p) {
  const tags = p.offers.map(o => { const [css, text] = TAGS[o.id] || ['n', n => `${esc(o.name)} ${n}%`]; return `<li class="${css}">${text(o.percent)}</li>`; }).join('');
  return `<article class="card">
    <div class="pic" style="background:${p.tint}">${picture(p.art)}${p.percent_off ? `<span class="off">${p.percent_off}% off</span>` : ''}</div>
    <div><h3>${esc(p.name)}</h3>${p.details ? `<p class="details">${esc(p.details)}</p>` : ''}</div>
    ${tags && `<ul class="tags">${tags}</ul>`}
    <p class="price"><b>${rupees(p.final_price)}</b> ${p.percent_off ? `<s aria-label="Regular price ${rupees(p.price)}">${rupees(p.price)}</s>` : ''}</p>
    <button class="add" data-add="${p.id}" aria-label="Add ${esc(p.name)} to cart">Add to cart</button>
  </article>`;
}

// ---------- Home page ----------
const FIRST = 12;
let showAll = false, listRequest = 0;

async function renderList() {
  const request = ++listRequest;
  const query = $('search').value.trim();
  const list = await api('products?' + new URLSearchParams({ q: query, sort: $('sort').value }));
  if (request !== listRequest) return;     // a newer search has started
  const shown = query || showAll ? list : list.slice(0, FIRST);
  $('listTitle').textContent = query ? `Results for “${query}”` : 'All products';
  $('clear').hidden = !query;
  $('home').hidden = Boolean(query);       // put results at the top while searching
  $('grid').innerHTML = shown.length ? shown.map(card).join('')
    : '<p class="empty">No products match. Try a shorter word, such as “drill” or “motor”.</p>';
  $('more').hidden = shown.length === list.length;
  $('more').textContent = `Show all ${list.length} products`;
}

async function homePage() {
  document.title = `${BRAND}: Christmas and New Year offers`;
  $('homePage').hidden = false;
  if (offers.length === 2) {
    const [xmas, ny] = offers;
    $('maxX').textContent = xmas.max_percent;
    $('maxN').textContent = `${ny.min_percent}–${ny.max_percent}`;
    $('hero').hidden = false;
  }
  $('cats').innerHTML = categories.filter(c => c.group === 'everyday')
    .map(c => `<a href="/category/${c.id}" style="--tint:${c.tint}">${picture(c.art)}<span>${esc(c.name)}</span></a>`).join('');
  $('depts').innerHTML = categories.filter(c => c.group === 'industrial').map(c => `<div class="dept" style="--tint:${c.tint}">
      ${picture(c.art)}
      <h3><a href="/category/${c.id}">${esc(c.name)}</a></h3>
      <ul>${c.children.map(s => `<li><a href="/category/${s.id}">${esc(s.name)}</a></li>`).join('')}</ul>
    </div>`).join('');
  $('search').value = new URLSearchParams(location.search).get('q') || '';
  const [trending] = await Promise.all([api('products?trending=true'), renderList()]);
  $('trending').innerHTML = trending.map(card).join('');
}

// ---------- Category pages: a main heading, or one of its sub-categories ----------
async function categoryPage(id) {
  const main = categories.find(c => c.id === id || c.children.some(s => s.id === id));
  const page = $('categoryPage');
  page.hidden = false;
  if (!main) {
    document.title = `Category not found: ${BRAND}`;
    page.innerHTML = '<h1>Category not found</h1><p><a href="/">Go to the home page</a></p>';
    return;
  }
  const sub = main.children.find(s => s.id === id);
  const title = (sub || main).name;
  document.title = `${title}: ${BRAND}`;
  const products = await api('products?category=' + encodeURIComponent(id));
  const grid = list => `<div class="grid">${list.map(card).join('')}</div>`;
  const tabs = main.children.length ? `<nav class="tabs" aria-label="${esc(main.name)}">
      <a href="/category/${main.id}" ${sub ? '' : 'aria-current="page"'}>All</a>
      ${main.children.map(s => `<a href="/category/${s.id}" ${s === sub ? 'aria-current="page"' : ''}>${esc(s.name)}</a>`).join('')}</nav>` : '';
  const band = offers.length ? `<div class="band">${offers.map(o => `<p class="${(TAGS[o.id] || ['n'])[0]}">${esc(o.name)} on every product</p>`).join('')}<p class="n">Ends in <b data-count></b></p></div>` : '';
  page.innerHTML = `
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / ${sub ? `<a href="/category/${main.id}">${esc(main.name)}</a> / ` : ''}<span aria-current="page">${esc(title)}</span></nav>
    <h1>${esc(title)}</h1>${band}${tabs}
    ${sub || !main.children.length ? grid(products) : `<div class="groups">` + main.children.map(s => `<section>
      <h2><a href="/category/${s.id}">${esc(s.name)}</a></h2>${grid(products.filter(p => p.category_id === s.id))}</section>`).join("") + "</div>"}`;
  tick();
}

// ---------- Cart: the backend works out every price ----------
let cartRequest = 0, cartTotal = 0;
async function renderCart() {
  const request = ++cartRequest;
  const items = Object.entries(cart).map(([id, quantity]) => ({ id: Number(id), quantity }));
  $('cartCount').textContent = items.reduce((n, i) => n + i.quantity, 0);
  if (!items.length) { $('cartBody').innerHTML = '<p>Your cart is empty. Add a product to see both offers applied.</p>'; return; }
  let c;
  try { c = await api('cart/price', { items }); }
  catch (error) { console.error(error); $('cartBody').innerHTML = '<p>The cart could not load. Check that the server is running, then refresh the page.</p>'; return; }
  if (request !== cartRequest) return;
  $('cartCount').textContent = c.count;
  $('cartBody').innerHTML = c.lines.map(l => `<div class="line">
      <span>${esc(l.name)}</span>
      <span class="qty"><button data-qty="-1" data-id="${l.id}" aria-label="Remove one ${esc(l.name)}">−</button>${l.quantity}<button data-qty="1" data-id="${l.id}" aria-label="Add one ${esc(l.name)}">+</button></span>
      <b>${rupees(l.total)}</b></div>`).join('') +
    `<dl class="facts">
      <div><dt>Regular price</dt><dd>${rupees(c.regular)}</dd></div>
      ${c.savings.map(s => `<div><dt>${esc(s.name)}</dt><dd class="save">−${rupees(s.amount)}</dd></div>`).join('')}
      <div class="total"><dt>Total</dt><dd>${rupees(c.total)}</dd></div>
    </dl>${c.can_order ? '<button class="cta wide" id="checkout">Checkout</button>' : '<p class="note">Online ordering is not open yet.</p>'}`;
  cartTotal = c.total;
}
function changeCart(id, by) {
  cart[id] = Math.min(99, (cart[id] || 0) + by);
  if (cart[id] < 1) delete cart[id];
  store.set('cart', cart);
  return renderCart();
}

// ---------- Checkout, orders and payments ----------
const METHOD = { cod: 'Cash on delivery', upi: 'UPI', card: 'Card', netbanking: 'Net banking' };
const PAYMENT = { due_on_delivery: 'Pay on delivery', pending: 'Waiting for payment', paid: 'Paid', failed: 'Failed' };
let requestId = '';

async function openCheckout() {
  let methods;
  try { methods = await api('payment-methods'); } catch { return toast('Checkout could not load. Try again.'); }
  $('methods').innerHTML = '<legend>Payment method</legend>' + methods.map((m, i) =>
    `<label><input type="radio" name="method" value="${m.id}" ${i ? '' : 'checked'}>${METHOD[m.id]}${m.test ? ' <small>test only, no money is taken</small>' : ''}</label>`).join('');
  requestId = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');
  $('coName').value ||= userName;
  if (/^[1-9][0-9]{5}$/.test(place)) $('coPin').value ||= place;
  $('checkoutError').textContent = '';
  $('placeOrder').textContent = `Place order for ${rupees(cartTotal)}`;
  $('cartDialog').close();
  $('checkoutDialog').showModal();
}

function showOrder(o) {
  const waiting = o.status === 'awaiting_payment', method = o.payments[o.payments.length - 1].method;
  $('orderH').textContent = waiting ? `Pay for order ${o.number}` : `Order ${o.number} is confirmed`;
  $('orderBody').innerHTML = `
    ${o.items.map(i => `<p class="order-line"><span>${esc(i.name)} × ${i.quantity}</span><b>${rupees(i.total)}</b></p>`).join('')}
    <dl class="facts"><div class="total"><dt>Total</dt><dd>${rupees(o.total)}</dd></div></dl>
    <h3>Payment</h3>
    ${o.payments.map(p => `<p class="order-line"><span>${METHOD[p.method]}<small>Reference ${esc(p.reference)}</small></span><b>${PAYMENT[p.status]}</b></p>`).join('')}
    ${waiting ? `<p class="note">This is a test payment. No money is taken and no card or bank details are needed.</p>
      <div class="row pay"><button class="solid" data-pay="true" data-token="${o.token}" data-method="${method}">Complete test payment</button><button class="plain" data-pay="false" data-token="${o.token}" data-method="${method}">Simulate failure</button></div>` : ''}`;
  if (!$('orderDialog').open) $('orderDialog').showModal();
}

async function openOrders() {
  const found = (await Promise.all(store.get('orders', []).map(t => api('orders/' + encodeURIComponent(t)).catch(() => null)))).filter(Boolean);
  $('ordersBody').innerHTML = found.length ? found.reverse().map(o => `<p class="order-line"><span>Order ${o.number}<small>${rupees(o.total)}, ${PAYMENT[o.payments[o.payments.length - 1].status].toLowerCase()}</small></span><button class="link" data-order="${o.token}">View</button></p>`).join('')
    : '<p>Orders placed in this browser will appear here.</p>';
  $('ordersDialog').showModal();
}

$('checkoutForm').onsubmit = async e => {
  e.preventDefault();
  $('placeOrder').disabled = true;
  $('checkoutError').textContent = '';
  try {
    const order = await api('orders', {
      request_id: requestId, expected_total: cartTotal,
      items: Object.entries(cart).map(([id, quantity]) => ({ id: Number(id), quantity })),
      customer_name: $('coName').value, phone: $('coPhone').value, address: $('coAddress').value, pin_code: $('coPin').value,
      method: document.querySelector('[name=method]:checked').value
    });
    store.set('orders', [...store.get('orders', []).filter(t => t !== order.token), order.token]);
    cart = {}; store.set('cart', cart); renderCart();
    $('checkoutDialog').close();
    showOrder(order);
  } catch (error) {
    $('checkoutError').textContent = error.detail || 'The order was not placed. Check the details and try again.';
    renderCart().then(() => { $('placeOrder').textContent = `Place order for ${rupees(cartTotal)}`; });
  } finally { $('placeOrder').disabled = false; }
};

function renderUser() {
  const action = userName ? 'Sign out' : 'Sign in';
  $('signText').textContent = $('menuSign').textContent = action;
  $('signBtn').setAttribute('aria-label', action);
  $('accName').textContent = userName ? `Hello, ${userName}` : 'You are not signed in';
  $('locText').textContent = place || 'Choose location';
  $('accLoc').textContent = place || 'no location yet';
}

let toastTimer;
function toast(message) {
  $('toast').textContent = message;
  $('toast').classList.add('on');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').classList.remove('on'), 2200);
}

// ---------- Location ----------
function setPlace(value) { place = value; store.set('place', value); renderUser(); }

function locate(fromDialog) {
  const say = text => { if (fromDialog) $('locNote').textContent = text; };
  const failed = () => say('Location is blocked or unavailable. Enter your city below.');
  if (!navigator.geolocation) return failed();
  say('Finding your location…');
  navigator.geolocation.getCurrentPosition(async ({ coords }) => {
    try {
      const found = await api('location?' + new URLSearchParams({ lat: coords.latitude, lon: coords.longitude }));
      setPlace(found.name); say('');
      if (fromDialog) $('locDialog').close();
    } catch { failed(); }
  }, failed, { timeout: 10000, maximumAge: 600000 });
}

// ---------- Countdown to the first offer that ends ----------
function tick() {
  if (!offers.length) return;
  const s = Math.max(0, Math.floor((Math.min(...offers.map(o => new Date(o.ends))) - Date.now()) / 1000));
  const two = n => String(n).padStart(2, '0'), days = Math.floor(s / 86400);
  const text = `${days} ${days === 1 ? 'day' : 'days'} ${two(Math.floor(s / 3600) % 24)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`;
  document.querySelectorAll('#count, [data-count]').forEach(el => el.textContent = text);
}

// ---------- Decoration ----------
function decorate() {
  const colours = ['#f5b83d', '#ff7a6b', '#7fe3b5', '#fff'];
  $('lights').innerHTML = Array.from({ length: 40 }, (_, i) => `<i style="background:${colours[i % 4]};animation-delay:${(i % 5) * .5}s"></i>`).join('');
  const burst = (x, y, r, n, colour) => Array.from({ length: n }, (_, i) => {
    const a = i / n * Math.PI * 2, c = Math.cos(a), s = Math.sin(a);
    return `<path d="M${x + c * r * .35} ${y + s * r * .35}L${x + c * r} ${y + s * r}" stroke="${colour}" stroke-width="3" stroke-linecap="round"/><circle cx="${x + c * r * 1.17}" cy="${y + s * r * 1.17}" r="2.5" fill="${colour}"/>`;
  }).join('');
  $('fire').innerHTML = burst(315, 70, 58, 16, '#f5b83d') + burst(205, 48, 26, 10, '#ff7a6b') + burst(362, 190, 32, 12, '#7fe3b5');
}

// ---------- Events ----------
function toggleMenu(open) {
  $('menu').hidden = !open;
  $('menuBtn').setAttribute('aria-expanded', open);
}
document.addEventListener('click', async e => {
  if (!$('menu').hidden && !e.target.closest('.menu p')) toggleMenu(false);
  else if (e.target.closest('#menuBtn')) toggleMenu(true);
  if (e.target.matches('dialog')) return e.target.close();   // click outside the box
  const button = e.target.closest('button');
  if (!button) return;
  const d = button.dataset;
  if (d.open) $(d.open).showModal();
  if (d.close !== undefined) button.closest('dialog').close();
  if (button.id === 'checkout') openCheckout();
  if (button.id === 'menuOrders') openOrders();
  if (d.order) { $('ordersDialog').close(); api('orders/' + d.order).then(showOrder).catch(() => toast('The order could not load. Try again.')); }
  if (d.pay) {
    button.disabled = true;
    api(`orders/${d.token}/test-payment`, { method: d.method, success: d.pay === 'true' }).then(showOrder)
      .catch(error => { button.disabled = false; toast(error.detail || 'The payment did not go through. Try again.'); });
  }
  if (d.add) { changeCart(d.add, 1); toast('Added to cart'); }
  if (d.qty) {
    await changeCart(d.id, Number(d.qty));
    (document.querySelector(`[data-id="${d.id}"][data-qty="${d.qty}"]`) || document.querySelector('#cartDialog .x-close')).focus();
  }
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !$('menu').hidden) { toggleMenu(false); $('menuBtn').focus(); }
});
$('signBtn').onclick = $('menuSign').onclick = () => {
  if (!userName) return $('signDialog').showModal();
  userName = ''; store.set('name', ''); renderUser(); toast('Signed out');
};
$('signForm').onsubmit = e => {
  e.preventDefault();
  userName = $('nameInput').value.trim();
  if (!userName) return;
  store.set('name', userName); renderUser(); $('signDialog').close(); toast(`Welcome, ${userName}`);
};
$('locForm').onsubmit = e => {
  e.preventDefault();
  const value = $('locInput').value.trim();
  if (value) { setPlace(value); $('locDialog').close(); }
};
$('useLoc').onclick = () => locate(true);

const onHome = !location.pathname.startsWith('/category/');
let typing;
$('search').oninput = () => {
  if (!onHome) return;                     // elsewhere, search when Enter is pressed
  clearTimeout(typing);
  typing = setTimeout(() => renderList().catch(problem), 180);
};
$('searchForm').onsubmit = e => {
  e.preventDefault();
  const query = $('search').value.trim();
  if (!onHome) { if (query) location.href = '/?q=' + encodeURIComponent(query); return; }
  renderList().then(() => $('products').scrollIntoView()).catch(problem);
};
$('sort').onchange = () => renderList().catch(problem);
$('more').onclick = () => { showAll = true; renderList().catch(problem); };
$('clear').onclick = () => { $('search').value = ''; renderList().catch(problem); };

// ---------- Start ----------
async function start() {
  document.querySelectorAll('[data-brand]').forEach(el => el.textContent = BRAND);
  document.querySelectorAll('dialog').forEach(d => d.insertAdjacentHTML('afterbegin', '<button class="x-close" data-close aria-label="Close">×</button>'));
  decorate(); renderUser(); renderCart();
  let cities;
  [categories, offers, cities] = await Promise.all([api('categories'), api('offers'), api('cities')]);
  $('cityList').innerHTML = cities.map(c => `<option value="${esc(c)}">`).join('');
  $('menuLinks').innerHTML = categories.filter(c => c.group === 'industrial').map(c => `<a href="/category/${c.id}">${esc(c.name)}</a>`).join('');
  if (offers.length) $('supEnd').textContent = 'The first offer ends on ' + new Date(Math.min(...offers.map(o => new Date(o.ends))) - 1000)
    .toLocaleString('en-IN', { dateStyle: 'long', timeStyle: 'short' }) + '.';
  tick(); setInterval(tick, 1000);
  if (!place) locate(false);               // the browser asks for permission on the first visit
  await (onHome ? homePage() : categoryPage(decodeURIComponent(location.pathname.split('/')[2] || '')));
}
start().catch(problem);
