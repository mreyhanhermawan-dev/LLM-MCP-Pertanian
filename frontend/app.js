/* Dashboard Asisten Pertanian Cerdas — vanilla JS, tanpa build step. */
const API = location.origin;
let currentThreadId = null;
let activeZone = 1;

// ------------------------------------------------------------- util
async function api(path, opts) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" }, ...opts,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

function el(tag, cls, html) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html;
  return e;
}

// ------------------------------------------------------------- zona
async function loadZones() {
  try {
    const data = await api("/api/zones");
    const wrap = document.getElementById("zones");
    wrap.innerHTML = "";
    data.zones.forEach((z) => {
      const card = el("div", `zone-card st-${z.status}`);
      card.dataset.zone = z.zone_id;
      if (z.zone_id === activeZone) card.classList.add("active");
      card.innerHTML = `
        <span class="moisture-val">${z.moisture_pct}%</span>
        <h3>Zona ${z.zone_id} — ${z.name}</h3>
        <div class="meta">${z.crop} (${z.variety}) · ${z.area_m2} m²
             · status: ${z.status.replaceAll("_", " ")}</div>
        <div class="bar"><div></div></div>`;
      card.onclick = () => selectZone(z.zone_id);
      wrap.appendChild(card);
    });
    document.getElementById("conn-badge").textContent = "terhubung";
    document.getElementById("conn-badge").style.background = "#aed581";
  } catch (e) {
    document.getElementById("conn-badge").textContent = "API offline";
  }
}

function selectZone(zid) {
  activeZone = zid;
  document.querySelectorAll(".zone-card").forEach((c) =>
    c.classList.toggle("active", +c.dataset.zone === zid));
  document.getElementById("hist-zone-label").textContent =
    `— Zona ${zid}`;
  loadHistory(zid);
}

async function loadHistory(zoneId) {
  const data = await api(`/api/zones/${zoneId}/history?days=14`);
  const tb = document.querySelector("#history-table tbody");
  tb.innerHTML = "";
  data.events.slice(0, 10).forEach((ev) => {
    tb.appendChild(el("tr", "", `
      <td>${ev.tanggal}</td>
      <td>${ev.aksi}</td>
      <td>${ev.durasi_menit ?? "-"}</td>
      <td>${ev.volume_liter ? ev.volume_liter + " L" : "-"}</td>`));
  });
  if (!data.events.length)
    tb.appendChild(el("tr", "",
      '<td colspan="4">Belum ada riwayat.</td>'));
}

// ------------------------------------------------------------- konsultasi
const logBox = () => document.getElementById("log");

function addBubble(cls, text) {
  logBox().querySelector(".hint")?.remove();
  const b = el("div", `bubble ${cls}`, text);
  logBox().appendChild(b);
  b.scrollIntoView({ behavior: "smooth", block: "end" });
  return b;
}

document.getElementById("query-form").onsubmit = async (ev) => {
  ev.preventDefault();
  const input = document.getElementById("query-input");
  const q = input.value.trim();
  if (!q) return;
  input.value = "";
  addBubble("user", q);
  const wait = addBubble("spinner", "Agent berpikir… mengumpulkan data via MCP tools.");
  document.getElementById("btn-ask").disabled = true;

  try {
    const resp = await api("/api/query", {
      method: "POST",
      body: JSON.stringify({ query: q }),
    });
    wait.remove();
    if (resp.status === "menunggu_persetujuan") {
      currentThreadId = resp.thread_id;
      renderReview(resp.review, resp.routed_to);
    } else {
      renderAnswer(resp.result ?? {}, null, resp.routed_to);
    }

  } catch (e) {
    wait.remove();
    addBubble("agent", `⚠️ ${e.message}`);
  } finally {
    document.getElementById("btn-ask").disabled = false;
  }
};

// ------------------------------------------------------------- multi-agent badges
const AGENT_INFO = {
  irrigation: { label: "🌾 Irrigation Specialist", class: "agent-irrigation" },
  disease: { label: "🦠 Plant Disease Specialist", class: "agent-disease" },
  fertilizer: { label: "🧪 Fertilizer Specialist", class: "agent-fertilizer" },
  general: { label: "🌐 General Assistant", class: "agent-general" },
};

function getAgentBadge(agentKey) {
  const key = (agentKey || "general").toLowerCase();
  const info = AGENT_INFO[key] || AGENT_INFO.general;
  return `<span class="agent-tag ${info.class}">${info.label}</span>`;
}

function renderReview(review, routedTo) {
  const rec = review.recommendation || {};
  const tpl = document.getElementById("tpl-review");
  const node = tpl.content.cloneNode(true);
  const agentKey = review.agent_used || routedTo || "irrigation";

  node.querySelector(".card-head").innerHTML = `
    ${getAgentBadge(agentKey)}<br>
    ⏸️ Menunggu Keputusan Anda <small>(Human-in-the-Loop)</small>`;

  const keputusan = (rec.keputusan || "").toUpperCase();
  node.querySelector(".rec-line").innerHTML = `
    <span class="chip ${keputusan.toLowerCase()}">${keputusan || "JAWABAN"}</span>
    ${rec.duration_min && keputusan === "SIRAM"
      ? `<span class="chip siram">${rec.duration_min} menit</span>` : ""}
    <span class="chip jangan_siram" style="background:#f1f3ee;color:#556">
      Zona ${rec.zona ?? "-"}</span>`;
  node.querySelector(".explain").innerHTML =
    `<b>Penjelasan AI:</b><br>${escapeHtml(rec.alasan || review.explanation || "-")}`;
  node.querySelector(".support pre").textContent =
    JSON.stringify(review.supporting_data, null, 2);

  const modifyRow = node.querySelector(".modify-row");
  const btnOk = node.querySelector(".btn.ok");
  const btnEdit = node.querySelector(".btn.edit");
  const btnNo = node.querySelector(".btn.no");

  if (keputusan !== "SIRAM") {
    btnOk.textContent = "✔ Setuju";
    btnEdit.classList.add("hidden");
  }
  btnOk.onclick = () => decide({ action: "approve" }, node);
  btnNo.onclick = () => decide({ action: "reject" }, node);
  btnEdit.onclick = () => {
    modifyRow.classList.toggle("hidden");
    if (!modifyRow.classList.contains("hidden")) {
      modifyRow.querySelector("input").focus();
      btnOk.onclick = () => decide({
        action: "modify",
        modified_params: { duration_min:
          +modifyRow.querySelector("input").value },
      }, node);
      btnOk.textContent = "✔ Setuju dengan Perubahan";
    } else {
      btnOk.onclick = () => decide({ action: "approve" }, node);
      btnOk.textContent = "✔ Setuju & Eksekusi";
    }
  };
  logBox().appendChild(node);
}

async function decide(decision, cardNode) {
  cardNode.querySelectorAll(".btn").forEach((b) => (b.disabled = true));
  try {
    const resp = await api(`/api/approve/${currentThreadId}`, {
      method: "POST",
      body: JSON.stringify(decision),
    });
    renderAnswer(resp.result ?? {}, decision.action, resp.routed_to);
    loadZones();
    loadHistory(activeZone);
  } catch (e) {
    addBubble("agent", `⚠️ ${e.message}`);
  }
}

function renderAnswer(result, decidedAction, routedTo) {
  const rec = result.rekomendasi_awal || {};
  const akhir = result.keputusan_akhir;
  const agentKey = result.agent_used || routedTo || rec.tipe || "general";
  let html = `<div style="margin-bottom:6px">${getAgentBadge(agentKey)}</div>`;

  if (akhir === "dieksekusi") {
    const ex = result.eksekusi || {};
    html += `<b>✅ Irigasi dieksekusi</b> — Zona ${ex.nama_zona ?? ""}, ` +
            `${ex.duration_min ?? "?"} menit ≈ ${ex.volume_liter ?? "?"} L ` +
            `(simulasi, tercatat di database).`;
  } else if (akhir === "dieksekusi_dengan_perubahan") {
    const ex = result.eksekusi || {};
    html += `<b>✏️ Dieksekusi setelah Anda ubah</b> — Zona ${ex.nama_zona ?? ""}, durasi final ` +
            `${ex.duration_min ?? "?"} menit ≈ ${ex.volume_liter ?? "?"} L (tercatat di database).`;
  } else if (akhir === "ditolak_petani") {
    html += `<b>🚫 Rekomendasi ditolak.</b> Tidak ada eksekusi; keputusan ` +
            `Anda tercatat untuk evaluasi override rate.`;
  } else if (rec.jawaban) {
    html += `<b>Jawaban Agent:</b><br>${escapeHtml(rec.jawaban)}`;
    if (rec.saran_aksi)
      html += `<br><br><b>Saran aksi:</b><br>${escapeHtml(rec.saran_aksi)}`;
    if (rec.referensi?.length)
      html += `<br><small>Referensi dokumen: ` +
              `${rec.referensi.map(escapeHtml).join("; ")}</small>`;
  } else {
    html += escapeHtml(JSON.stringify(result).slice(0, 600));
  }

  const card = el("div", "bubble agent", html);
  if (akhir === "dieksekusi") card.classList.add("result-ok");
  if (akhir === "ditolak_petani") card.classList.add("result-no");
  logBox().appendChild(card);
  card.scrollIntoView({ behavior: "smooth", block: "end" });
}


function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;",
              '"': "&quot;", "'": "&#39;" }[c]));
}

// ------------------------------------------------------------- init
loadZones();
selectZone(1);
