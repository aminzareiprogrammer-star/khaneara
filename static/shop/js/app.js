/* منطق مشترک همه صفحه‌ها: سبد/علاقه‌مندی (مرتبط با سرور)، کشوی کناری، توست */
"use strict";
const $ = s => document.querySelector(s);
const fa = n => Math.round(n).toLocaleString("fa-IR");
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const ico = n => `<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><use href="#i-${esc(n)}"/></svg>`;
const CSRF = document.querySelector('meta[name="csrf"]').content;
let state = JSON.parse($("#state").textContent), tab = "cart";

async function api(url, body) {
  try {
    const r = await fetch(url, {method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json", "X-CSRFToken": CSRF}, body: JSON.stringify(body || {})});
    const d = await r.json().catch(() => ({}));
    if (!r.ok && !d.message && !d.errors) d.message = "خطایی رخ داد. دوباره تلاش کنید.";
    d.status = r.status;
    return d;
  } catch (e) {
    return {ok: false, message: "ارتباط با سرور برقرار نشد."};
  }
}

function setState(s) { if (!s) return; state = s; upd(); document.dispatchEvent(new CustomEvent("kh:state")); }
const isWished = id => state.wish.includes(id);
function syncHearts() { document.querySelectorAll(".heart[data-w]").forEach(h => h.classList.toggle("on", isWished(+h.dataset.w))); }

async function cartOp(kind, id, payload) {
  const r = await api("/api/cart/", {kind, id, ...payload});
  if (r.state) setState(r.state);
  if (r.message) toast(r.message);
  return r;
}
async function toggleWish(id) {
  const had = isWished(id);

  state.wish = had
    ? state.wish.filter(x => x !== id)
    : [...state.wish, id];

  syncHearts();
  upd();

  const r = await api("/api/wishlist/", {
    product_id: id
  });

  if (r.ok) {
    if (r.state) setState(r.state);

    document.querySelectorAll(
      `[data-likes-for="${id}"]`
    ).forEach(el => {
      el.textContent = fa(r.likes_count);
    });

  } else {
    state.wish = had
      ? [...state.wish, id]
      : state.wish.filter(x => x !== id);

    toast(r.message || "خطا");
    upd();
    syncHearts();
  }
}

function upd() {
  $("#cc").textContent = fa(state.count);
  $("#wc").textContent = fa(state.wish.length);
  drawer();
}
const pic = (p) => p.img ? `<img src="${esc(p.img)}" alt="">` : ico(p.ic);
function drawer() {
  const dl = $("#dl"), ft = $("#dfoot");
  $("#tCart").setAttribute("aria-pressed", tab === "cart");
  $("#tWish").setAttribute("aria-pressed", tab === "wish");
  const row = (p, ctrl, sub) => `<div class="li"><div class="mini" style="background:${esc(p.c)}">${pic(p)}</div><div class="grow"><div>${esc(p.n)}${sub || ""}</div><div class="meta">${fa(p.p)} تومان</div></div>${ctrl}</div>`;
  if (tab === "cart") {
    dl.innerHTML = state.lines.length ? state.lines.map(l => row(l,
      `<div class="qty"><button data-q="${l.kind}:${l.id}" data-d="-1" aria-label="کم">−</button>${fa(l.q)}<button data-q="${l.kind}:${l.id}" data-d="1" aria-label="زیاد">+</button></div>`,
      l.kind === "k" ? ' <small class="meta">(پک)</small>' : "")).join("")
      : `<p class="empty">سبد خرید خالی است. از محصولات یا پک‌ها چیزی اضافه کنید.</p>`;
    const sum = state.lines.reduce((a, l) => a + l.p * l.q, 0);
    ft.innerHTML = state.lines.length ? `<div class="tot"><span>جمع کل</span><span>${fa(sum)} تومان</span></div><a class="btn" href="/checkout/" style="width:100%;justify-content:center">ادامه و پرداخت</a>` : "";
  } else {
    dl.innerHTML = state.wishItems.length ? state.wishItems.map(p => row(p,
      `<div style="display:flex;flex-direction:column;gap:4px;align-items:flex-end">${p.st > 0 ? `<button class="add" data-a="${p.id}">به سبد</button>` : '<small class="meta">ناموجود</small>'}<button class="link" data-w="${p.id}">حذف</button></div>`)).join("")
      : `<p class="empty">هنوز محصولی را نشان‌دار نکرده‌اید. روی قلب هر محصول بزنید.</p>`;
    ft.innerHTML = "";
  }
}
function openD(t) { tab = t; drawer(); $("#drawer").classList.add("open"); $("#scrim").classList.add("open"); }
function closeD() { $("#drawer").classList.remove("open"); $("#scrim").classList.remove("open"); }

document.addEventListener("click", async e => {
  const t = e.target; let b;
  if ((b = t.closest("[data-a]"))) {
    const r = await cartOp("p", +b.dataset.a, {delta: 1});
    if (r.ok && !r.message) { fly(b); b.textContent = "اضافه شد ✓"; setTimeout(() => { if (b.isConnected && !b.closest(".dl")) b.textContent = "افزودن به سبد"; }, 1200); }
  } else if ((b = t.closest(".heart[data-w],.link[data-w]"))) {
    if (b.classList.contains("heart")) { b.classList.add("pop"); setTimeout(() => b.classList.remove("pop"), 450); }
    toggleWish(+b.dataset.w);
  } else if ((b = t.closest("[data-ak]"))) {
    const r = await cartOp("k", +b.dataset.ak, {delta: 1});
    if (r.ok && !r.message) { fly(b); const d = $("#dlg"); if (d && d.open) d.close(); openD("cart"); }
  } else if ((b = t.closest("[data-q]"))) {
    const [k, i] = b.dataset.q.split(":");
    cartOp(k, +i, {delta: +b.dataset.d});
  }
  const um = document.querySelector(".umenu[open]");
  if (um && !um.contains(t)) um.removeAttribute("open");
});
$("#openCart").onclick = () => openD("cart");
$("#openWish").onclick = () => openD("wish");
$("#close").onclick = closeD; $("#scrim").onclick = closeD;
$("#tCart").onclick = () => { tab = "cart"; drawer(); };
$("#tWish").onclick = () => { tab = "wish"; drawer(); };
document.addEventListener("keydown", e => { if (e.key === "Escape") closeD(); });

let tt;
function toast(m) { const e = $("#toast"); e.textContent = m; e.classList.add("on"); clearTimeout(tt); tt = setTimeout(() => e.classList.remove("on"), 1800); }
function bump(el) { el.classList.remove("bump"); void el.offsetWidth; el.classList.add("bump"); }
function fly(b) {
  const a = b.getBoundingClientRect(), c = $("#openCart").getBoundingClientRect();
  toast("به سبد خرید اضافه شد");
  if (matchMedia("(prefers-reduced-motion:reduce)").matches || !a.width) { bump($("#cc")); return; }
  const d = document.createElement("i"); d.className = "fly";
  d.style.left = a.left + a.width / 2 - 9 + "px"; d.style.top = a.top + a.height / 2 - 9 + "px";
  document.body.appendChild(d);
  d.animate([{transform: "translate(0,0) scale(1)", opacity: 1},
    {transform: `translate(${c.left + c.width / 2 - a.left - a.width / 2}px,${c.top + c.height / 2 - a.top - a.height / 2}px) scale(.35)`, opacity: .5}],
    {duration: 700, easing: "cubic-bezier(.45,-.25,.7,.5)"}).onfinish = () => { d.remove(); bump($("#cc")); };
}

const hd = document.querySelector("header");
addEventListener("scroll", () => {
  const h = document.documentElement;
  hd.classList.toggle("sc", scrollY > 8);
  $("#prog").style.transform = `scaleX(${Math.min(1, scrollY / Math.max(1, h.scrollHeight - innerHeight))})`;
}, {passive: true});
upd();
