/* ورود و ثبت‌نام: اعتبارسنجی سمت کاربر مثل فرانت اصلی + ارسال به API جنگو */
const box = $("#auth"), NEXT = box.dataset.next;
const dig = s => s.replace(/[۰-۹]/g, d => "۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d));
const mob = v => /^09\d{9}$/.test(v), mail = v => /^\S+@\S+\.\S+$/.test(v);

function validate(fm, rules) {
  let ok = true;
  for (const [n, t, m] of rules) {
    const el = fm.elements[n];
    const raw = el.type === "checkbox" ? el.checked : el.value;
    const v = el.type === "checkbox" ? raw : (n.startsWith("pw") ? raw : dig(raw.trim()));
    const bad = !t(v, fm);
    fm.querySelector(`[data-e="${n}"]`).textContent = bad ? m : "";
    if (bad) ok = false;
  }
  return ok;
}
function mode(m) {
  $("#fLogin").hidden = m !== "login"; $("#fSign").hidden = m !== "sign";
  $("#aL").setAttribute("aria-pressed", m === "login"); $("#aS").setAttribute("aria-pressed", m === "sign");
}
$("#aL").onclick = () => mode("login"); $("#aS").onclick = () => mode("sign");
mode(box.dataset.mode || "login");

async function send(fm, url, payload) {
  const btn = fm.querySelector('button[type="submit"]'); btn.disabled = true;
  fm.querySelectorAll(".err").forEach(e => e.textContent = "");
  const r = await api(url, {...payload, next: NEXT});
  btn.disabled = false;
  if (r.ok) {
    fm.querySelector("[data-ok]").textContent = r.message;
    setTimeout(() => { location.href = r.redirect || "/"; }, 900);
  } else {
    const errs = r.errors || {__all__: r.message || "خطایی رخ داد."};
    for (const [k, v] of Object.entries(errs)) { const el = fm.querySelector(`[data-e="${k}"]`) || fm.querySelector('[data-e="__all__"]'); if (el) el.textContent = v; }
  }
}
$("#fLogin").onsubmit = e => {
  e.preventDefault(); const fm = e.target;
  if (validate(fm, [["id", v => mob(v) || mail(v) || /^[\w.@-]{3,}$/.test(v), "ایمیل یا شماره موبایل معتبر وارد کنید"], ["pw", v => v.length >= 6, "رمز عبور حداقل ۶ نویسه است"]]))
    send(fm, "/api/auth/login/", {id: dig(fm.elements.id.value.trim()), pw: fm.elements.pw.value, rem: fm.elements.rem.checked});
};
$("#fSign").onsubmit = e => {
  e.preventDefault(); const fm = e.target;
  if (validate(fm, [
    ["name", v => v.length >= 3, "نام کامل را وارد کنید"],
    ["mobile", mob, "شماره موبایل را به شکل ۰۹۱۲۳۴۵۶۷۸۹ وارد کنید"],
    ["email", v => !v || mail(v), "ایمیل معتبر نیست"],
    ["pw", v => v.length >= 8, "رمز عبور حداقل ۸ نویسه باشد"],
    ["pw2", (v, f) => v === f.elements.pw.value, "تکرار رمز با رمز عبور یکسان نیست"],
    ["terms", v => v, "پذیرش قوانین الزامی است"]]))
    send(fm, "/api/auth/register/", {name: fm.elements.name.value.trim(), mobile: dig(fm.elements.mobile.value.trim()),
      email: fm.elements.email.value.trim(), pw: fm.elements.pw.value, pw2: fm.elements.pw2.value, terms: fm.elements.terms.checked});
};
