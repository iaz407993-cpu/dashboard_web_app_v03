// Варіант № 03. Завдання 4. Логіка дашборду (чистий JavaScript + fetch)
const API = "/api";
const $ = (id) => document.getElementById(id);
const SEV_COLORS = ["", "var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)"];

const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function getJSON(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function filterQuery() {
  const p = new URLSearchParams();
  if ($("f-server").value) p.set("server", $("f-server").value);
  if ($("f-type").value) p.set("type_id", $("f-type").value);
  if ($("f-sev").value) p.set("min_severity", $("f-sev").value);
  return p.toString();
}

// ---------- Довідники для фільтрів і форми ----------
async function loadDictionaries() {
  const [types, servers] = await Promise.all([getJSON(`${API}/types`), getJSON(`${API}/servers`)]);
  const typeOpts = types.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("");
  const currentType = $("f-type").value;
  $("f-type").innerHTML = '<option value="">Усі типи подій</option>' + typeOpts;
  $("f-type").value = currentType;
  $("a-type").innerHTML = typeOpts;
  const current = $("f-server").value;
  $("f-server").innerHTML = '<option value="">Усі сервери</option>' +
    servers.map((s) => `<option>${esc(s)}</option>`).join("");
  $("f-server").value = current;
  $("server-list").innerHTML = servers.map((s) => `<option value="${esc(s)}">`).join("");
}

async function loadHealth() {
  try { $("engine").textContent = (await getJSON(`${API}/health`)).engine; }
  catch { $("engine").textContent = "недоступна"; }
}

// ---------- Візуалізації ----------
function renderHBars(el, rows, withCritical = false) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  el.innerHTML = rows.length ? rows.map((r) => {
    const crit = withCritical ? r.critical : 0;
    return `<div class="row"><span>${esc(r.label)}</span>
      <div class="track">
        <div class="bar" style="width:${((r.value - crit) / max) * 100}%"></div>
        ${withCritical ? `<div class="bar crit" style="width:${(crit / max) * 100}%"></div>` : ""}
      </div><span class="num">${r.value}</span></div>`;
  }).join("") : '<div class="muted">Немає даних</div>';
}

function renderSeverity(el, rows) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  el.innerHTML = rows.map((r) => `<div class="col"><span class="val">${r.value}</span>
      <div class="bar" style="height:${(r.value / max) * 85}%;background:${SEV_COLORS[r.label]}"></div></div>`).join("");
  el.nextElementSibling?.classList.contains("vbars-axis") && el.nextElementSibling.remove();
  el.insertAdjacentHTML("afterend",
    `<div class="vbars-axis">${rows.map((r) => `<span>${r.label}</span>`).join("")}</div>`);
}

function renderLine(svg, rows) {
  const W = 520, H = 170, L = 28, B = 22, T = 10, R = 8;
  const max = Math.max(1, ...rows.map((r) => r.value));
  const x = (i) => L + (i * (W - L - R)) / (rows.length - 1);
  const y = (v) => H - B - (v / max) * (H - B - T);
  const pts = rows.map((r, i) => `${x(i)},${y(r.value)}`).join(" ");
  let g = `<line class="axis" x1="${L}" y1="${H - B}" x2="${W - R}" y2="${H - B}"/>`;
  g += `<polygon class="area" points="${x(0)},${H - B} ${pts} ${x(rows.length - 1)},${H - B}"/>`;
  g += `<polyline class="line" points="${pts}"/>`;
  rows.forEach((r, i) => { if (i % 3 === 0) g += `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${r.label}:00</text>`; });
  g += `<text x="2" y="${T + 8}">${max}</text><text x="2" y="${H - B}">0</text>`;
  svg.innerHTML = g;
}

const fmtTime = (t) => new Date(t).toLocaleString("uk-UA", { dateStyle: "short", timeStyle: "short" });

function renderTable(rows) {
  $("events").innerHTML = rows.length ? rows.map((e) => `<tr>
      <td>${e.id}</td><td>${esc(e.server_name)}</td><td>${esc(e.type_name)}</td>
      <td><span class="sev sev-${e.severity}">${e.severity}</span></td>
      <td>${fmtTime(e.event_time)}</td>
      <td><button class="del" title="Видалити подію" data-id="${e.id}">×</button></td>
    </tr>`).join("") : '<tr><td colspan="6" class="muted">Подій не знайдено</td></tr>';
}

// ---------- Оновлення дашборду ----------
async function refresh() {
  const q = filterQuery();
  try {
    const [stats, events] = await Promise.all([
      getJSON(`${API}/stats?${q}`), getJSON(`${API}/events?${q}&limit=15`)]);
    $("k-total").textContent = stats.kpi.total;
    $("k-critical").textContent = stats.kpi.critical;
    $("k-servers").textContent = stats.kpi.servers;
    $("k-avg").textContent = stats.kpi.avg_severity.toFixed(1);
    $("k-share").textContent = stats.kpi.total
      ? `${Math.round((stats.kpi.critical / stats.kpi.total) * 100)}% від усіх подій` : "";
    renderHBars($("c-type"), stats.by_type);
    renderSeverity($("c-sev"), stats.by_severity);
    renderLine($("c-hour"), stats.by_hour);
    renderHBars($("c-server"), stats.by_server, true);
    renderTable(events);
    $("updated").textContent = new Date().toLocaleString("uk-UA");
  } catch (err) {
    $("updated").textContent = "помилка зв'язку з API: " + err.message;
  }
}

$("filters").addEventListener("submit", (e) => { e.preventDefault(); refresh(); });
["f-server", "f-type", "f-sev"].forEach((id) => $(id).addEventListener("change", refresh));

$("add").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const res = await getJSON(`${API}/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        server_name: $("a-server").value,
        type_id: Number($("a-type").value),
        severity: Number($("a-sev").value),
      }),
    });
    $("a-msg").textContent = `Подію №${res.id} збережено`;
    $("a-server").value = "";
    await loadDictionaries();
    refresh();
  } catch (err) {
    $("a-msg").textContent = "Не вдалося зберегти: " + err.message;
  }
});

// видалення події з журналу
$("events").addEventListener("click", async (e) => {
  const btn = e.target.closest(".del");
  if (!btn) return;
  try {
    await getJSON(`${API}/events/${btn.dataset.id}`, { method: "DELETE" });
    refresh();
  } catch (err) {
    $("updated").textContent = "не вдалося видалити: " + err.message;
  }
});

$("reset").addEventListener("click", () => {
  ["f-server", "f-type", "f-sev"].forEach((id) => ($(id).value = ""));
  refresh();
});

// експорт відфільтрованих подій у CSV (BOM — щоб Excel коректно показав кирилицю)
$("export").addEventListener("click", async () => {
  const rows = await getJSON(`${API}/events?${filterQuery()}&limit=1000`);
  const q = (v) => `"${String(v).replace(/"/g, '""')}"`;
  const csv = ["id;server_name;event_type;severity;event_time",
    ...rows.map((r) => [r.id, r.server_name, r.type_name, r.severity, r.event_time].map(q).join(";"))].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" }));
  a.download = "server_events.csv";
  a.click();
  URL.revokeObjectURL(a.href);
});

loadHealth();
loadDictionaries().then(refresh);
setInterval(refresh, 30000); // автооновлення кожні 30 с
