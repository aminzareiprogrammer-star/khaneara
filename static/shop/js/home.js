/* صفحه اصلی: فقط کنترل دکمه‌های پیمایش ریل‌ها؛ نمایش داده‌ها با قالب Django انجام می‌شود. */
"use strict";
document.addEventListener("click", event => {
  const button = event.target.closest(".arrows button");
  if (!button) return;
  const rail = document.getElementById(button.parentElement.dataset.rail);
  if (!rail) return;
  const direction = button === button.parentElement.firstElementChild ? 1 : -1;
  rail.scrollBy({left: direction * 300, behavior: "smooth"});
});


// نمایش زنده مبلغ بودجه هنگام حرکت دادن اسلایدر
const budgetRange = document.querySelector('input[name="budget"]');
const budgetValue = document.getElementById("budgetValue");
if (budgetRange && budgetValue) {
  const formatBudget = value => `${new Intl.NumberFormat("fa-IR").format(Number(value))} تومان`;
  budgetRange.addEventListener("input", () => {
    budgetValue.textContent = formatBudget(budgetRange.value);
  });
}


// انتخاب سبک، فضا و رنگ با AJAX؛ فقط پیشنهادها عوض می‌شوند و صفحه رفرش نمی‌شود.
const planner = document.getElementById("planner");
if (planner) {
  let plannerRequest = null;

  function markPlannerChoices(params) {
    document.querySelectorAll("[data-planner-key]").forEach(link => {
      const key = link.dataset.plannerKey;
      const value = link.dataset.plannerValue || "";
      link.setAttribute("aria-pressed", (params.get(key) || "") === value ? "true" : "false");
    });
    const range = planner.querySelector('input[name="budget"]');
    const output = document.getElementById("budgetValue");
    if (range) range.value = params.get("budget") || range.defaultValue;
    if (range && output) output.textContent = `${new Intl.NumberFormat("fa-IR").format(Number(range.value))} تومان`;
  }

  async function updatePlanner(url, push = true) {
    if (plannerRequest) plannerRequest.abort();
    plannerRequest = new AbortController();
    const results = document.getElementById("plannerResults");
    results?.setAttribute("aria-busy", "true");
    planner.classList.add("loading");

    try {
      const response = await fetch(url, {
        method: "GET",
        headers: {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
        credentials: "same-origin",
        signal: plannerRequest.signal
      });
      if (!response.ok) throw new Error("در دریافت پیشنهادها خطایی رخ داد.");
      const data = await response.json();
      if (!data.ok) throw new Error(data.message || "امکان دریافت پیشنهادها وجود ندارد.");

      // بروزرسانی پیشنهادها
const currentResults = document.getElementById("plannerResults");
if (currentResults) {
    currentResults.outerHTML = data.html;
}

// بروزرسانی محصولات
const currentProducts = document.getElementById("prodRail");

if (currentProducts && data.products_html) {
    const wrapper = document.createElement("div");
    wrapper.innerHTML = data.products_html;

    const newProducts = wrapper.querySelector("#prodRail");

    if (newProducts) {
        currentProducts.replaceWith(newProducts);
    }
}
      const parsed = new URL(url, window.location.href);
      markPlannerChoices(parsed.searchParams);
      if (push) history.pushState({planner: true}, "", parsed.pathname + parsed.search + parsed.hash);
    } catch (error) {
      if (error.name !== "AbortError") {
        const currentResults = document.getElementById("plannerResults");
        if (currentResults) currentResults.setAttribute("aria-busy", "false");
        const toastBox = document.getElementById("toast");
        if (toastBox) {
          toastBox.textContent = error.message || "ارتباط با سرور برقرار نشد.";
          toastBox.classList.add("on");
          setTimeout(() => toastBox.classList.remove("on"), 2200);
        }
      }
    } finally {
      planner.classList.remove("loading");
      plannerRequest = null;
    }
  }

  document.addEventListener("click", event => {
    const link = event.target.closest("a[data-planner-link]");
    if (!link) return;
    event.preventDefault();
    const params = new URLSearchParams(window.location.search);
    const key = link.dataset.plannerKey;
    const value = link.dataset.plannerValue || "";
    if (value) params.set(key, value); else params.delete(key);
    updatePlanner(`${window.location.pathname}?${params.toString()}`);
  });

  planner.addEventListener("submit", event => {
    const form = event.target.closest("form[data-planner-form]");
    if (!form) return;
    event.preventDefault();
    const params = new URLSearchParams(window.location.search);
    new FormData(form).forEach((value, key) => params.set(key, value));
    updatePlanner(`${window.location.pathname}?${params.toString()}`);
  });

  planner.addEventListener("input", event => {
    if (event.target.matches('input[name="budget"]')) {
      const output = document.getElementById("budgetValue");
      if (output) output.textContent = `${new Intl.NumberFormat("fa-IR").format(Number(event.target.value))} تومان`;
    }
  });

  window.addEventListener("popstate", () => updatePlanner(window.location.href, false));
  markPlannerChoices(new URLSearchParams(window.location.search));
}


// نظرات محصول: پنجره‌ی نظرها با درخواست AJAX (خواندن با GET، ثبت با POST)
(() => {
  const dlg = document.getElementById("cdlg");
  if (!dlg) return;
  const list = document.getElementById("cdList");
  const form = document.getElementById("cdForm");
  const text = document.getElementById("cdText");
  const login = document.getElementById("cdLogin");
  let productId = null;

  const render = comments => {
    list.innerHTML = comments.length
      ? comments.map(c => `<div class="cd-item"><div class="cd-top"><b>${esc(c.author)}</b><span class="meta">${esc(c.date)}</span></div><p>${esc(c.text)}</p></div>`).join("")
      : `<p class="empty">هنوز نظری ثبت نشده است. اولین نفر باشید.</p>`;
  };

  const apply = d => {
    render(d.comments);
    form.hidden = !d.authenticated;
    login.hidden = d.authenticated;
    document.querySelectorAll(`[data-comments-for="${productId}"]`).forEach(el => { el.textContent = fa(d.count); });
  };

  async function openComments(id, name) {
    productId = id;
    document.getElementById("cdTitle").textContent = `نظرات: ${name}`;
    list.innerHTML = `<p class="empty">در حال بارگذاری…</p>`;
    form.hidden = true; login.hidden = true; text.value = "";
    dlg.showModal();
    try {
      const r = await fetch(`/api/comments/?product_id=${id}`, {credentials: "same-origin"});
      const d = await r.json();
      if (!r.ok || !d.ok) throw new Error(d.message);
      apply(d);
    } catch (e) {
      list.innerHTML = `<p class="empty">${esc(e.message || "دریافت نظرها ممکن نشد.")}</p>`;
    }
  }

  document.addEventListener("click", e => {
    const b = e.target.closest("[data-c]");
    if (b) openComments(+b.dataset.c, b.dataset.cname || "");
  });
  document.getElementById("cdClose").onclick = () => dlg.close();
  dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });

  form.addEventListener("submit", async e => {
    e.preventDefault();
    const btn = form.querySelector("button");
    btn.disabled = true;
    const r = await api("/api/comments/", {product_id: productId, text: text.value});
    btn.disabled = false;
    if (r.ok) { text.value = ""; apply(r); toast("نظر شما ثبت شد."); }
    else if (r.status === 401) { form.hidden = true; login.hidden = false; toast(r.message); }
    else toast(r.message || "ثبت نظر ممکن نشد.");
  });
})();
