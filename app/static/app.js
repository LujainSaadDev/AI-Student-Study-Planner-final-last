/* AI Student Study Planner - web frontend (no build step, no framework).
   Talks to the FastAPI backend on the same origin. Screens: today, tasks, courses, time. */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const WEIGHTS = { urgency: 0.30, importance: 0.25, weakness: 0.15, pressure: 0.30 }; // same as app/config.py
const FACTOR_AR = { urgency: "قرب الموعد", importance: "الأهمية", weakness: "مستواك في المادة", pressure: "ضغط الوقت" };
const FACTOR_COLOR = { urgency: "var(--f1)", importance: "var(--f2)", weakness: "var(--f3)", pressure: "var(--f4)" };
const TYPE_AR = { exam: "اختبار", quiz: "كويز", assignment: "واجب", project: "مشروع", reading: "مراجعة" };
const WEEK_ORDER = [6, 0, 1, 2, 3, 4, 5]; // Sunday first; numbers use Python's Monday=0
const DAY_AR = { 6: "الأحد", 0: "الاثنين", 1: "الثلاثاء", 2: "الأربعاء", 3: "الخميس", 4: "الجمعة", 5: "السبت" };
const COLORS = ["#3A6FD8", "#2F7D74", "#8A4FB0", "#C9771A", "#C2457A", "#4F8F2F", "#1F8FB3", "#7A6A58"];

const state = { me: null, courses: [], ai: { enabled: false } };

/* ---------------- helpers ---------------- */
const token = {
  get: () => { try { return localStorage.getItem("sp_token"); } catch { return null; } },
  set: (t) => { try { localStorage.setItem("sp_token", t); } catch {} },
  clear: () => { try { localStorage.removeItem("sp_token"); } catch {} },
};

async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const t = token.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : form });
  if (res.status === 401 && path !== "/api/auth/login") { logout(); throw new Error("انتهت الجلسة، سجّل الدخول من جديد."); }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(errorText(data, res.status));
  return data;
}

function errorText(data, status) {
  const d = data?.detail;
  const known = {
    "Incorrect email or password": "البريد أو كلمة المرور غير صحيحة.",
    "Student with this email or student_id already exists": "يوجد حساب بهذا البريد أو الرقم الجامعي.",
    "Cannot plan a day in the past": "لا يمكن التخطيط ليوم مضى.",
  };
  if (typeof d === "string") return known[d] || d;
  if (Array.isArray(d) && d.length) {
    const f = d[0].loc?.at(-1);
    const names = { password: "كلمة المرور", email: "البريد", full_name: "الاسم", score: "الدرجة" };
    return `تحقق من حقل ${names[f] || f}: ${d[0].msg}`;
  }
  return `حدث خطأ في الخادم (${status}).`;
}

let toastTimer;
function toast(msg, isError = false) {
  const el = $("#toast");
  el.textContent = msg;
  el.className = "show" + (isError ? " error" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.className = ""), 3200);
}

function fmtMin(m) {
  m = Math.round(m);
  if (m < 60) return `${m} د`;
  const h = Math.floor(m / 60), r = m % 60;
  const hp = h === 1 ? "ساعة" : h === 2 ? "ساعتان" : h <= 10 ? `${h} ساعات` : `${h} ساعة`;
  return r ? `${hp} و${r} د` : hp;
}

const dfDay = new Intl.DateTimeFormat("ar-SA-u-ca-gregory-nu-latn", { weekday: "long", day: "numeric", month: "long" });
const dfShort = new Intl.DateTimeFormat("ar-SA-u-ca-gregory-nu-latn", { weekday: "short", day: "numeric", month: "short" });
const dfHijri = new Intl.DateTimeFormat("ar-SA-u-ca-islamic-umalqura-nu-latn", { day: "numeric", month: "long", year: "numeric" });
const tf = new Intl.DateTimeFormat("ar-SA-u-nu-latn", { hour: "numeric", minute: "2-digit" });
const parseLocal = (iso) => new Date(iso.length === 10 ? iso + "T00:00" : iso);
const pyWeekday = (d = new Date()) => (d.getDay() + 6) % 7;

function relDue(iso) {
  const due = parseLocal(iso), now = new Date();
  const startOf = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const days = Math.round((startOf(due) - startOf(now)) / 86400000);
  if (due < now) {
    const late = Math.max(1, Math.ceil((now - due) / 86400000));
    return { text: late === 1 ? "متأخرة يوماً" : `متأخرة ${late} أيام`, soon: true };
  }
  if (days === 0) return { text: `اليوم ${tf.format(due)}`, soon: true };
  if (days === 1) return { text: `غداً ${tf.format(due)}`, soon: true };
  if (days === 2) return { text: "بعد يومين", soon: true };
  if (days <= 10) return { text: `بعد ${days} أيام`, soon: false };
  return { text: dfShort.format(due), soon: false };
}

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "صباح الخير" : "مساء الخير";
}

/* ---------------- auth ---------------- */
function showAuth() {
  $("#app").hidden = true;
  $("#auth").hidden = false;
}

function logout() {
  token.clear();
  state.me = null;
  showAuth();
}

$$("[data-auth-tab]").forEach((b) => b.addEventListener("click", () => {
  const tab = b.dataset.authTab;
  $$("[data-auth-tab]").forEach((x) => x.setAttribute("aria-selected", String(x === b)));
  $("#login-form").hidden = tab !== "login";
  $("#register-form").hidden = tab !== "register";
  $("#auth-error").textContent = "";
}));

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  await doLogin(f.email, f.password, e.submitter);
});

$("#register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  if (!f.major) delete f.major;
  e.submitter.disabled = true;
  try {
    await api("/api/auth/register", { method: "POST", body: f });
    await doLogin(f.email, f.password, e.submitter);
  } catch (err) {
    $("#auth-error").textContent = err.message;
  } finally { e.submitter.disabled = false; }
});

async function doLogin(email, password, btn) {
  if (btn) btn.disabled = true;
  try {
    const r = await api("/api/auth/login", { method: "POST", body: { email, password } });
    token.set(r.access_token);
    await boot();
  } catch (err) {
    $("#auth-error").textContent = err.message;
  } finally { if (btn) btn.disabled = false; }
}

$("#logout").addEventListener("click", logout);

/* ---------------- shell & router ---------------- */
async function boot() {
  if (!token.get()) return showAuth();
  try {
    state.me = await api("/api/auth/me");
  } catch { return showAuth(); }
  [state.courses, state.ai] = await Promise.all([api("/api/courses"), api("/api/ai/status").catch(() => ({ enabled: false }))]);
  $("#me-name").textContent = state.me.full_name;
  $("#auth").hidden = true;
  $("#app").hidden = false;
  route();
}

const routes = { today: renderToday, tasks: renderTasks, courses: renderCourses, time: renderTime };
window.addEventListener("hashchange", route);

function route() {
  if (!state.me) return;
  const name = (location.hash.replace("#/", "") || "today").split("?")[0];
  const fn = routes[name] || renderToday;
  $$(".nav a").forEach((a) => {
    if (a.dataset.route === name) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  fn().catch((err) => toast(err.message, true));
}

/* ================= TODAY ================= */
const today = { minutes: null, useAi: true, plan: null };

async function renderToday() {
  const view = $("#view");
  const [plan, prios, summary, week] = await Promise.all([
    api("/api/planning/today"), api("/api/planning/priorities"),
    api("/api/performance/summary"), api("/api/planning/availability"),
  ]);
  today.plan = plan;
  const weekMap = Object.fromEntries(week.days.map((d) => [d.weekday, d.minutes]));
  if (today.minutes === null) today.minutes = plan?.available_minutes ?? weekMap[pyWeekday()] ?? 120;
  today.useAi = today.useAi && state.ai.enabled !== false;

  const now = new Date();
  view.innerHTML = `
    <header class="today-head">
      <div>
        <h1>${greeting()} يا ${esc(state.me.full_name.split(" ")[0])}</h1>
        <p class="date"><b>${dfDay.format(now)}</b>، الموافق ${dfHijri.format(now)}</p>
      </div>
      <div class="controls">
        <div class="minutes-ctl" aria-label="الوقت المتاح اليوم">
          <button type="button" data-step="15" aria-label="زيادة ربع ساعة">+</button>
          <output id="mins-out">${fmtMin(today.minutes)}</output>
          <button type="button" data-step="-15" aria-label="إنقاص ربع ساعة">−</button>
        </div>
        <label class="switch" title="${state.ai.enabled ? "" : "أضف GEMINI_API_KEY في ملف .env لتفعيله"}">
          <input type="checkbox" id="use-ai" ${today.useAi ? "checked" : ""} ${state.ai.enabled ? "" : "disabled"}>
          الذكاء الاصطناعي
        </label>
        <button class="btn primary big" id="gen">${plan ? "أعد بناء الخطة" : "ابنِ خطة اليوم"}</button>
      </div>
    </header>

    <section id="plan-area">${planHtml(plan)}</section>

    <div class="today-grid">
      <section id="plan-list-area">${planListHtml(plan, prios)}</section>
      <aside>
        <div class="section-title"><h2>لماذا هذا الترتيب؟</h2></div>
        <div class="legend">${Object.keys(WEIGHTS).map((k) => `<span><i style="background:${FACTOR_COLOR[k]}"></i>${FACTOR_AR[k]}</span>`).join("")}</div>
        ${priosHtml(prios)}
        ${statsHtml(summary)}
      </aside>
    </div>`;

  $$("[data-step]", view).forEach((b) => b.addEventListener("click", () => {
    today.minutes = Math.max(15, Math.min(960, today.minutes + Number(b.dataset.step)));
    $("#mins-out").textContent = fmtMin(today.minutes);
  }));
  $("#use-ai").addEventListener("change", (e) => (today.useAi = e.target.checked));
  $("#gen").addEventListener("click", generate);
  bindPlanChecks();
}

function planHtml(plan) {
  if (!plan || !plan.items.length) {
    const total = plan?.available_minutes ?? today.minutes;
    return `
      <div class="ruler">
        <div class="ruler-track"><div class="ruler-free">${plan ? esc(plan.summary) : `${fmtMin(total)} متاحة اليوم. اضغط «ابنِ خطة اليوم» لتوزيعها.`}</div></div>
        <div class="ruler-ticks" style="--hours:${Math.max(total, 15) / 60}"></div>
      </div>`;
  }
  const total = Math.max(plan.available_minutes, plan.planned_minutes);
  const nextId = plan.items.find((i) => !i.completed)?.id;
  const blocks = plan.items.map((i) => `
    <div class="block ${i.completed ? "done" : ""} ${i.id === nextId ? "now" : ""}" style="--c:${i.course_color}; flex-basis:${(i.minutes / total) * 100}%"
         title="${esc(i.task_title)} - ${fmtMin(i.minutes)}">
      <b>${esc(i.task_title)}</b><span>${fmtMin(i.minutes)}</span>
    </div>`).join("");
  const free = total - plan.planned_minutes;
  return `
    <div class="ruler">
      <div class="ruler-track">${blocks}${free >= 15 ? `<div class="ruler-free" style="flex-basis:${(free / total) * 100}%">${fmtMin(free)} حرة</div>` : ""}</div>
      <div class="ruler-ticks" style="--hours:${total / 60}"></div>
    </div>
    <div class="plan-meta">
      <span>المخطط <b>${fmtMin(plan.planned_minutes)}</b> من ${fmtMin(plan.available_minutes)}</span>
      <span>أنجزت <b>${plan.items.filter((i) => i.completed).length}</b> من ${plan.items.length}</span>
      <span class="source-tag ${plan.source}">${plan.source === "ai" ? "بناها الذكاء الاصطناعي" : "بنتها خوارزمية الأولويات"}</span>
    </div>`;
}

function planListHtml(plan, prios) {
  if (!state.courses.length) {
    return `<div class="empty"><h2>ابدأ بإضافة موادك</h2><p>المخطط يحتاج موادك ومهامك ومواعيدها ليحسب الأولويات ويبني خطتك.</p><a class="btn primary" href="#/courses">أضف مادة</a></div>`;
  }
  if (!prios.length && !plan?.items.length) {
    return `<div class="empty"><h2>لا توجد مهام مفتوحة</h2><p>أضف اختباراتك وواجباتك القادمة ومواعيدها النهائية.</p><button class="btn primary" onclick="openTask()">أضف مهمة</button></div>`;
  }
  if (!plan) {
    return `<div class="empty"><h2>خطة اليوم لم تُبنَ بعد</h2><p>حدد وقتك المتاح في الأعلى ثم اضغط «ابنِ خطة اليوم». سترى بجانبك ترتيب مهامك وسبب كل أولوية.</p></div>`;
  }
  return `
    <div class="section-title"><h2>خطة اليوم</h2><p>علّم الجلسة عند إنهائها ليتحدث تقدمك</p></div>
    ${plan.notice ? `<p class="notice">${esc(plan.notice)}</p>` : ""}
    ${plan.summary ? `<p class="summary">${esc(plan.summary)}</p>` : ""}
    <ol class="plan-list">
      ${plan.items.map((i) => `
        <li class="plan-item ${i.completed ? "done" : ""}" style="--c:${i.course_color}">
          <input type="checkbox" class="check" data-item="${i.id}" ${i.completed ? "checked" : ""} aria-label="أنهيت ${esc(i.task_title)}">
          <div>
            <div class="title">${esc(i.task_title)}</div>
            <div class="pi-course">${esc(i.course_name)}، ${TYPE_AR[i.task_type] || ""}</div>
            ${i.reason ? `<p class="reason">${esc(i.reason)}</p>` : ""}
          </div>
          <div class="mins">${fmtMin(i.minutes)}</div>
        </li>`).join("")}
    </ol>
    ${plan.tips?.length ? `<div class="tips"><h3>نصائح لجلسات اليوم</h3><ul>${plan.tips.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>` : ""}`;
}

function priosHtml(prios) {
  if (!prios.length) return `<p class="muted">لا توجد مهام مفتوحة.</p>`;
  return `<ol class="prio">${prios.slice(0, 8).map((p) => `
    <li>
      <div class="top">
        <span class="name">${esc(p.title)}${p.overdue ? `<span class="flag late">متأخرة</span>` : p.at_risk ? `<span class="flag risk">الوقت لا يكفي</span>` : ""}</span>
        <span class="score" title="درجة الأولوية من 100">${Math.round(p.score)}</span>
      </div>
      <p class="why">${esc(p.course_name)}، ${esc(p.explanation)}</p>
      <div class="bar" aria-label="تفصيل درجة الأولوية">
        ${Object.keys(WEIGHTS).map((k) => `<span style="width:${WEIGHTS[k] * p.breakdown[k] * 100}%; background:${FACTOR_COLOR[k]}" title="${FACTOR_AR[k]}: ${Math.round(p.breakdown[k] * 100)}%"></span>`).join("")}
      </div>
    </li>`).join("")}</ol>`;
}

function statsHtml(s) {
  const rate = s.completion_rate_7d === null ? "—" : `${Math.round(s.completion_rate_7d * 100)}%`;
  return `<div class="stats">
    <div><b>${s.streak_days}</b><span>أيام متتالية</span></div>
    <div><b>${rate}</b><span>التزامك بالخطط (7 أيام)</span></div>
    <div><b>${fmtMin(s.minutes_done_7d)}</b><span>ذاكرت هذا الأسبوع</span></div>
  </div>`;
}

async function generate() {
  const btn = $("#gen");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span>${today.useAi ? "الذكاء الاصطناعي يرتب يومك…" : "جاري البناء…"}`;
  $("#plan-area").classList.add("thinking");
  try {
    const plan = await api("/api/planning/generate", { method: "POST", body: { available_minutes: today.minutes, use_ai: today.useAi } });
    await renderToday();
    if (plan.notice) toast(plan.notice);
    else toast(plan.source === "ai" ? "جاهزة. بنى الذكاء الاصطناعي خطة اليوم." : "جاهزة. خطة اليوم مبنية.");
  } catch (err) {
    toast(err.message, true);
    btn.disabled = false;
    btn.textContent = "ابنِ خطة اليوم";
    $("#plan-area").classList.remove("thinking");
  }
}

function bindPlanChecks() {
  $$("[data-item]").forEach((c) => c.addEventListener("change", async () => {
    c.disabled = true;
    try {
      await api(`/api/planning/items/${c.dataset.item}`, { method: "PATCH", body: { completed: c.checked } });
      if (c.checked) toast("أحسنت! تقدّمك في المهمة تحدّث.");
      await renderToday();
    } catch (err) { toast(err.message, true); c.checked = !c.checked; c.disabled = false; }
  }));
}

/* ================= TASKS ================= */
const taskFilter = { status: "open", course: null };

async function renderTasks() {
  const tasks = await api("/api/tasks");
  state.courses = await api("/api/courses");
  const view = $("#view");
  const shown = tasks.filter((t) =>
    (taskFilter.status === "all" || (taskFilter.status === "open" ? t.status !== "done" : t.status === "done")) &&
    (taskFilter.course === null || t.course_id === taskFilter.course));

  const now = new Date();
  const groups = [
    ["متأخرة", (t) => t.status !== "done" && parseLocal(t.due_date) < now],
    ["خلال 3 أيام", (t) => t.status !== "done" && parseLocal(t.due_date) >= now && parseLocal(t.due_date) - now <= 3 * 864e5],
    ["خلال أسبوعين", (t) => t.status !== "done" && parseLocal(t.due_date) - now > 3 * 864e5 && parseLocal(t.due_date) - now <= 14 * 864e5],
    ["لاحقاً", (t) => t.status !== "done" && parseLocal(t.due_date) - now > 14 * 864e5],
    ["منجزة", (t) => t.status === "done"],
  ];

  view.innerHTML = `
    <header class="page-head">
      <div><h1>المهام</h1><p>كل اختبار وكويز وواجب ومشروع، بموعده ووزنه.</p></div>
      <button class="btn primary" id="add-task" ${state.courses.length ? "" : "disabled title='أضف مادة أولاً'"}>أضف مهمة</button>
    </header>
    <div class="filters" role="group" aria-label="تصفية">
      ${[["open", "المفتوحة"], ["done", "المنجزة"], ["all", "الكل"]].map(([k, l]) => `<button class="chip" data-status="${k}" aria-pressed="${taskFilter.status === k}">${l}</button>`).join("")}
      <span style="width:.75rem"></span>
      <button class="chip" data-course="" aria-pressed="${taskFilter.course === null}">كل المواد</button>
      ${state.courses.map((c) => `<button class="chip" data-course="${c.id}" aria-pressed="${taskFilter.course === c.id}">${esc(c.name)}</button>`).join("")}
    </div>
    ${!state.courses.length ? `<div class="empty"><h2>أضف موادك أولاً</h2><p>كل مهمة ترتبط بمادة، حتى يعرف المخطط صعوبتها ومستواك فيها.</p><a class="btn primary" href="#/courses">أضف مادة</a></div>` :
      !shown.length ? `<div class="empty"><h2>لا توجد مهام هنا</h2><p>أضف مهامك القادمة ليحسب المخطط أولوياتها.</p></div>` :
      groups.map(([title, test]) => {
        const list = shown.filter(test);
        if (!list.length) return "";
        return `<section class="group"><h3>${title} (${list.length})</h3>${list.map(taskRowHtml).join("")}</section>`;
      }).join("")}`;

  $("#add-task")?.addEventListener("click", () => openTask());
  $$("[data-status]", view).forEach((b) => b.addEventListener("click", () => { taskFilter.status = b.dataset.status; renderTasks(); }));
  $$("[data-course]", view).forEach((b) => b.addEventListener("click", () => { taskFilter.course = b.dataset.course ? Number(b.dataset.course) : null; renderTasks(); }));
  $$("[data-task]", view).forEach((b) => b.addEventListener("click", () => openTask(tasks.find((t) => t.id === Number(b.dataset.task)))));
}

function taskRowHtml(t) {
  const due = relDue(t.due_date);
  return `
    <button class="task-row ${t.status === "done" ? "done" : ""}" data-task="${t.id}" style="--c:${t.course_color}">
      <span class="edge"></span>
      <span>
        <span class="t">${esc(t.title)}</span><br>
        <span class="sub">${esc(t.course_name)}، ${TYPE_AR[t.task_type]}${t.weight ? `، ${t.weight}% من الدرجة` : ""}، ${fmtMin(t.estimated_minutes)}</span>
      </span>
      <span class="progress"><span>${t.progress}%</span><span class="bar"><span style="width:${t.progress}%"></span></span></span>
      <span class="due ${due.soon && t.status !== "done" ? "soon" : ""}">${due.text}</span>
    </button>`;
}

let editingTask = null;
function openTask(task = null) {
  editingTask = task;
  const d = $("#task-dialog"), f = $("#task-form");
  f.reset();
  f.course_id.innerHTML = state.courses.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join("");
  $("#task-dialog-title").textContent = task ? "تعديل المهمة" : "مهمة جديدة";
  $("#task-delete").hidden = !task;
  if (task) {
    f.title.value = task.title;
    f.course_id.value = task.course_id;
    f.task_type.value = task.task_type;
    f.due_date.value = task.due_date.slice(0, 16);
    f.weight.value = task.weight ?? "";
    f.estimated_hours.value = +(task.estimated_minutes / 60).toFixed(2);
    f.progress.value = task.progress;
    f.notes.value = task.notes ?? "";
  } else {
    const t = new Date(Date.now() + 3 * 864e5); t.setHours(23, 59, 0, 0);
    f.due_date.value = new Date(t - t.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
    if (taskFilter.course) f.course_id.value = taskFilter.course;
  }
  f.progress_out.value = `${f.progress.value}%`;
  d.returnValue = "";
  d.showModal();
}
$("#task-form").progress.addEventListener("input", (e) => ($("#task-form").progress_out.value = `${e.target.value}%`));

$("#task-dialog").addEventListener("close", async () => {
  if ($("#task-dialog").returnValue !== "save") return;
  const f = $("#task-form");
  const body = {
    title: f.title.value.trim(), course_id: Number(f.course_id.value), task_type: f.task_type.value,
    due_date: f.due_date.value, weight: f.weight.value === "" ? null : Number(f.weight.value),
    estimated_minutes: Math.max(10, Math.round(Number(f.estimated_hours.value) * 60)),
    progress: Number(f.progress.value), notes: f.notes.value.trim() || null,
  };
  try {
    if (editingTask) await api(`/api/tasks/${editingTask.id}`, { method: "PUT", body });
    else await api("/api/tasks", { method: "POST", body });
    toast(editingTask ? "حُفظت المهمة." : "أُضيفت المهمة.");
    route();
  } catch (err) { toast(err.message, true); }
});

$("#task-delete").addEventListener("click", async () => {
  if (!editingTask || !confirm(`حذف «${editingTask.title}»؟`)) return;
  try {
    await api(`/api/tasks/${editingTask.id}`, { method: "DELETE" });
    $("#task-dialog").close("deleted");
    toast("حُذفت المهمة.");
    route();
  } catch (err) { toast(err.message, true); }
});

/* ================= COURSES & GRADES ================= */
async function renderCourses() {
  const [courses, summary, grades] = await Promise.all([api("/api/courses"), api("/api/performance/summary"), api("/api/performance/grades")]);
  state.courses = courses;
  const perf = Object.fromEntries(summary.courses.map((c) => [c.course_id, c]));
  const view = $("#view");
  const DIFF = ["", "سهلة جداً", "سهلة", "متوسطة", "صعبة", "صعبة جداً"];
  view.innerHTML = `
    <header class="page-head">
      <div><h1>المواد والدرجات</h1><p>درجاتك السابقة تجعل المخطط يعطي المواد الأضعف وقتاً أكثر.</p></div>
      <button class="btn primary" id="add-course">أضف مادة</button>
    </header>
    ${!courses.length ? `<div class="empty"><h2>لا توجد مواد بعد</h2><p>أضف مواد هذا الفصل مع صعوبة كل مادة عليك.</p></div>` : `
    <div class="courses">${courses.map((c) => {
      const p = perf[c.id] || {};
      const g = grades.filter((x) => x.course_id === c.id);
      return `
      <article class="course" style="--c:${c.color}">
        <div class="head"><h2>${esc(c.name)}</h2><span class="code">${esc(c.code || "")}</span></div>
        <div class="avg">${p.average_percent ?? "—"}${p.average_percent != null ? "<small>%</small>" : ""} <small>المعدل</small></div>
        <p class="facts">${DIFF[c.difficulty]}، ${c.credit_hours} ساعات، ${p.open_tasks ?? 0} مهام مفتوحة، ${p.minutes_done_7d ? `ذاكرت ${fmtMin(p.minutes_done_7d)} هذا الأسبوع` : "لم تذاكرها هذا الأسبوع"}</p>
        ${g.length ? `<ul class="grades">${g.map((x) => `<li><span>${esc(x.title)}</span><span><b dir="ltr">${x.score} / ${x.max_score}</b><button data-del-grade="${x.id}" aria-label="حذف ${esc(x.title)}">×</button></span></li>`).join("")}</ul>` : `<p class="muted" style="font-size:.85rem">لا توجد درجات. أضف درجات الكويزات والواجبات ليعرف المخطط مستواك.</p>`}
        <div class="actions">
          <button class="btn" data-add-grade="${c.id}">أضف درجة</button>
          <button class="btn ghost" data-edit-course="${c.id}">تعديل</button>
        </div>
      </article>`;
    }).join("")}</div>`}`;

  $("#add-course").addEventListener("click", () => openCourse());
  $$("[data-edit-course]").forEach((b) => b.addEventListener("click", () => openCourse(courses.find((c) => c.id === Number(b.dataset.editCourse)))));
  $$("[data-add-grade]").forEach((b) => b.addEventListener("click", () => openGrade(courses.find((c) => c.id === Number(b.dataset.addGrade)))));
  $$("[data-del-grade]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("حذف هذه الدرجة؟")) return;
    try { await api(`/api/performance/grades/${b.dataset.delGrade}`, { method: "DELETE" }); toast("حُذفت الدرجة."); renderCourses(); }
    catch (err) { toast(err.message, true); }
  }));
}

let editingCourse = null;
function openCourse(course = null) {
  editingCourse = course;
  const f = $("#course-form");
  f.reset();
  const used = new Set(state.courses.map((c) => c.color));
  const pick = course?.color || COLORS.find((c) => !used.has(c)) || COLORS[0];
  $(".swatches", f).innerHTML = `<legend>اللون</legend>` + COLORS.map((c) =>
    `<label style="--c:${c}" title="${c}"><input type="radio" name="color" value="${c}" ${c === pick ? "checked" : ""} aria-label="لون ${c}"></label>`).join("");
  $("#course-dialog-title").textContent = course ? "تعديل المادة" : "مادة جديدة";
  $("#course-delete").hidden = !course;
  if (course) {
    f.name.value = course.name;
    f.code.value = course.code ?? "";
    f.credit_hours.value = course.credit_hours;
    f.querySelector(`[name=difficulty][value="${course.difficulty}"]`).checked = true;
  }
  $("#course-dialog").returnValue = "";
  $("#course-dialog").showModal();
}

$("#course-dialog").addEventListener("close", async () => {
  if ($("#course-dialog").returnValue !== "save") return;
  const f = $("#course-form");
  const body = {
    name: f.name.value.trim(), code: f.code.value.trim() || null, credit_hours: Number(f.credit_hours.value || 3),
    difficulty: Number(f.difficulty.value), color: f.color.value,
  };
  try {
    if (editingCourse) await api(`/api/courses/${editingCourse.id}`, { method: "PUT", body });
    else await api("/api/courses", { method: "POST", body });
    toast(editingCourse ? "حُفظت المادة." : "أُضيفت المادة.");
    state.courses = await api("/api/courses");
    route();
  } catch (err) { toast(err.message, true); }
});

$("#course-delete").addEventListener("click", async () => {
  if (!editingCourse || !confirm(`حذف «${editingCourse.name}» مع كل مهامها ودرجاتها؟`)) return;
  try {
    await api(`/api/courses/${editingCourse.id}`, { method: "DELETE" });
    $("#course-dialog").close("deleted");
    toast("حُذفت المادة.");
    state.courses = await api("/api/courses");
    route();
  } catch (err) { toast(err.message, true); }
});

let gradeCourse = null;
function openGrade(course) {
  gradeCourse = course;
  const f = $("#grade-form");
  f.reset();
  $("#grade-course-name").textContent = course.name;
  f.taken_on.value = new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
  $("#grade-dialog").returnValue = "";
  $("#grade-dialog").showModal();
}

$("#grade-dialog").addEventListener("close", async () => {
  if ($("#grade-dialog").returnValue !== "save") return;
  const f = $("#grade-form");
  const body = { course_id: gradeCourse.id, title: f.title.value.trim(), score: Number(f.score.value), max_score: Number(f.max_score.value), taken_on: f.taken_on.value || null };
  if (body.score > body.max_score) return toast("الدرجة أكبر من الدرجة الكاملة.", true);
  try { await api("/api/performance/grades", { method: "POST", body }); toast("أُضيفت الدرجة."); renderCourses(); }
  catch (err) { toast(err.message, true); }
});

/* ================= TIME ================= */
async function renderTime() {
  const week = await api("/api/planning/availability");
  const m = Object.fromEntries(week.days.map((d) => [d.weekday, d.minutes]));
  const todayWd = pyWeekday();
  const view = $("#view");
  view.innerHTML = `
    <header class="page-head">
      <div><h1>وقتي</h1><p>كم تستطيع أن تذاكر في كل يوم من الأسبوع؟ المخطط يحسب من هذا الوقت هل يكفيك قبل كل موعد.</p></div>
    </header>
    <div class="week">
      ${WEEK_ORDER.map((d) => `
        <div class="day ${d === todayWd ? "today" : ""}">
          <span class="name">${DAY_AR[d]}</span>
          <input type="range" min="0" max="480" step="15" value="${m[d]}" data-day="${d}" aria-label="${DAY_AR[d]}">
          <output data-out="${d}">${m[d] ? fmtMin(m[d]) : "راحة"}</output>
        </div>`).join("")}
    </div>
    <p class="week-total" id="week-total"></p>
    <p style="margin-top:1.5rem"><button class="btn primary" id="save-week">حفظ أوقاتي</button></p>`;

  const total = () => {
    const sum = $$("[data-day]").reduce((a, r) => a + Number(r.value), 0);
    $("#week-total").innerHTML = `المجموع في الأسبوع <b>${fmtMin(sum)}</b>`;
  };
  $$("[data-day]").forEach((r) => r.addEventListener("input", () => {
    $(`[data-out="${r.dataset.day}"]`).textContent = Number(r.value) ? fmtMin(Number(r.value)) : "راحة";
    total();
  }));
  total();
  $("#save-week").addEventListener("click", async () => {
    const days = $$("[data-day]").map((r) => ({ weekday: Number(r.dataset.day), minutes: Number(r.value) }));
    try {
      await api("/api/planning/availability", { method: "PUT", body: { days } });
      today.minutes = null; // so "today" picks up the new value
      toast("حُفظت أوقاتك.");
    } catch (err) { toast(err.message, true); }
  });
}

boot();
