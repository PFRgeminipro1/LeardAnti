const state = {
  samples: {},
  novelSegments: [],
  ttsStopRequested: false,
  comicPages: [],
  currentPageIdx: 0,
  showingTranslatedComic: true,
};

const $ = (id) => document.getElementById(id);

// --- Tab Navigation ---
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $(btn.dataset.tab).classList.add("active");
  });
});

// --- Telemetry & Samples Bootstrap ---
async function refreshStats() {
  try {
    const res = await fetch("/api/stats");
    const data = await res.json();
    const m = data.metrics;
    const q = data.quota;
    const p = data.providers;

    $("statCacheHits").textContent = `${m.cache_hits} ครั้ง (${m.cached_unique_segments} ย่อหน้าในแคช)`;
    $("statTokensUsed").textContent = `${(m.input_tokens_used + m.output_tokens_used).toLocaleString()}`;
    const totalSaved = m.tokens_saved_by_cache + m.tokens_saved_by_batching;
    $("statTokensSaved").textContent = `${totalSaved.toLocaleString()} (${m.savings_percentage}%)`;
    $("statRpm").textContent = `${q.current_rpm} / ${q.max_rpm}${q.circuit_open ? " [พักคิว]" : ""}`;

    const badges = [];
    badges.push(p.gemini_configured ? "Gemini: พร้อม" : "Gemini: ไม่ได้ใส่คีย์");
    badges.push(p.ollama_reachable ? "Ollama: ออนไลน์" : "Ollama: ออฟไลน์");
    badges.push(p.easyocr_installed ? "EasyOCR: พร้อม" : "OCR: Sample/Fallback");
    $("statProviders").textContent = badges.join(" • ");
  } catch (err) {
    console.error("Failed to fetch stats:", err);
  }
}

async function loadInitialSamplesAndGlossary() {
  const res = await fetch("/api/samples");
  const data = await res.json();
  state.samples = data.novels || {};
  $("allowlistDomainsBox").innerHTML =
    `<strong>โดเมนสาธารณะใน OPEN_CONTENT_ALLOWLIST:</strong> ` +
    (data.allowlisted_domains || []).map((d) => `<code>${d}</code>`).join(", ");

  await refreshGlossary();
  await refreshStats();
}

// --- Novel Studio ---
$("loadNovelSampleBtn").addEventListener("click", () => {
  const lang = $("srcLangSelect").value;
  const sample = state.samples[lang];
  if (sample) {
    $("novelInputText").value = sample.content;
    $("novelRunSummary").textContent = `โหลดตัวอย่าง: ${sample.title}`;
  }
});

$("novelFileInput").addEventListener("change", async (ev) => {
  const file = ev.target.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  $("novelRunSummary").textContent = "กำลังอ่านไฟล์...";
  try {
    const res = await fetch("/api/novel/upload", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "อัปโหลดไม่สำเร็จ");
    $("novelInputText").value = (data.paragraphs || []).join("\n\n");
    $("novelRunSummary").textContent = `นำเข้า "${data.title}" (${data.paragraphs.length} ย่อหน้า)`;
  } catch (err) {
    alert(err.message);
    $("novelRunSummary").textContent = "";
  }
  ev.target.value = "";
});

$("fetchOpenUrlBtn").addEventListener("click", async () => {
  const url = $("openUrlInput").value.trim();
  if (!url) return alert("กรุณาวาง URL จากแหล่งข้อมูลเปิดใน Allowlist");
  $("novelRunSummary").textContent = "กำลังตรวจสอบ robots.txt และดึงข้อมูล...";
  try {
    const res = await fetch("/api/novel/fetch-open-url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "ดึงข้อมูลไม่สำเร็จ");
    $("novelInputText").value = (data.paragraphs || []).slice(0, 40).join("\n\n");
    $("novelRunSummary").textContent = `ดึง "${data.title}" สำเร็จ (${data.cached ? "จาก HTTP Cache" : "ดึงสดตามกติกา robots.txt"})`;
  } catch (err) {
    alert(err.message);
    $("novelRunSummary").textContent = "";
  }
});

$("translateNovelBtn").addEventListener("click", async () => {
  const text = $("novelInputText").value.trim();
  if (!text) return alert("กรุณาใส่ข้อความนิยายหรือกดปุ่มโหลดตัวอย่างก่อนครับ");

  const btn = $("translateNovelBtn");
  btn.disabled = true;
  $("novelRunSummary").textContent = "กำลังจัด Batch + เช็ก SQLite Cache + แปลภาษา...";

  try {
    const res = await fetch("/api/novel/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        src_lang: $("srcLangSelect").value,
        provider: $("providerSelect").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "แปลไม่สำเร็จ");

    state.novelSegments = data.segments || [];
    renderNovelSegments();
    $("playAllTtsBtn").disabled = state.novelSegments.length === 0;

    const s = data.summary;
    $("novelRunSummary").textContent =
      `โหมด: ${s.provider_used} | ทั้งหมด ${s.total_segments} ย่อหน้า | ` +
      `Cache Hit: ${s.cache_hits} | ส่ง API เพียง ${s.api_batches_sent} Batch | ` +
      `Glossary ที่คัดใช้: ${s.matched_glossary_terms}/${s.total_glossary_terms} คำ`;
    await refreshStats();
  } catch (err) {
    alert(err.message);
    $("novelRunSummary").textContent = "";
  } finally {
    btn.disabled = false;
  }
});

function renderNovelSegments() {
  const container = $("novelSegmentsList");
  container.innerHTML = "";
  state.novelSegments.forEach((seg, idx) => {
    const div = document.createElement("div");
    div.className = "segment-item";
    div.id = `novel-seg-${idx}`;

    const badgeClass = seg.cached ? "tag-cache" : "tag-live";
    const badgeText = seg.cached ? `⚡ 0 Tokens (${seg.provider})` : `✨ แปลใหม่ (${seg.provider})`;

    div.innerHTML = `
      <div class="segment-meta">
        <span>ย่อหน้าที่ #${idx + 1} • <span class="${badgeClass}">${escapeHtml(badgeText)}</span></span>
        <button class="btn secondary speak-seg-btn" data-idx="${idx}">🔊 ฟังย่อหน้านี้</button>
      </div>
      <div class="segment-src">${escapeHtml(seg.source)}</div>
      <div class="segment-th">${escapeHtml(seg.translated)}</div>
    `;
    container.appendChild(div);
  });

  container.querySelectorAll(".speak-seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.ttsStopRequested = false;
      const idx = Number(btn.dataset.idx);
      speakSingleText(state.novelSegments[idx].translated, `novel-seg-${idx}`);
    });
  });
}

// --- Thai TTS Playback (Neural MP3 Cache + Web Speech API Fallback) ---
async function speakSingleText(text, highlightElemId = null) {
  const clean = (text || "").trim();
  if (!clean || /^[\s\*=\-_~0-9]+$/.test(clean)) return;

  document.querySelectorAll(".segment-item.speaking").forEach((el) => el.classList.remove("speaking"));
  const targetEl = highlightElemId ? $(highlightElemId) : null;
  if (targetEl) {
    targetEl.classList.add("speaking");
    targetEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  try {
    const res = await fetch("/api/tts/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: clean,
        voice: $("voiceSelect").value,
      }),
    });
    const data = await res.json();
    if (res.ok && data.status === "ok" && data.audio_url) {
      await playAudioElement(data.audio_url);
      return;
    }
  } catch (_) {
    // Fall back to browser Web Speech API
  }

  await speakWithBrowserFallback(clean);
}

function playAudioElement(url) {
  return new Promise((resolve) => {
    const player = $("ttsAudioPlayer");
    player.src = url;
    player.onended = () => resolve();
    player.onerror = () => resolve();
    player.play().catch(() => resolve());
  });
}

function speakWithBrowserFallback(text) {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window)) return resolve();
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "th-TH";
    utter.onend = () => resolve();
    utter.onerror = () => resolve();
    window.speechSynthesis.speak(utter);
  });
}

$("playAllTtsBtn").addEventListener("click", async () => {
  state.ttsStopRequested = false;
  for (let i = 0; i < state.novelSegments.length; i++) {
    if (state.ttsStopRequested) break;
    await speakSingleText(state.novelSegments[i].translated, `novel-seg-${i}`);
  }
  document.querySelectorAll(".segment-item.speaking").forEach((el) => el.classList.remove("speaking"));
});

$("stopTtsBtn").addEventListener("click", () => {
  state.ttsStopRequested = true;
  const player = $("ttsAudioPlayer");
  player.pause();
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  document.querySelectorAll(".segment-item.speaking").forEach((el) => el.classList.remove("speaking"));
});

// --- Comic Studio ---
$("loadComicSampleBtn").addEventListener("click", async () => {
  const form = new FormData();
  form.append("src_lang", $("srcLangSelect").value);
  form.append("provider", $("providerSelect").value);
  $("comicStatusNote").textContent = "กำลังสร้างภาพคอมิกตัวอย่าง รัน OCR และวางคำแปลภาษาไทย...";

  try {
    const res = await fetch("/api/comic/sample", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "สร้างตัวอย่างไม่สำเร็จ");
    setComicPages(data.pages || []);
    await refreshStats();
  } catch (err) {
    alert(err.message);
  }
});

$("comicFileInput").addEventListener("change", async (ev) => {
  const file = ev.target.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  form.append("src_lang", $("srcLangSelect").value);
  form.append("provider", $("providerSelect").value);
  $("comicStatusNote").textContent = `กำลังประมวลผล "${file.name}" (OCR -> Batch Translate -> Inpaint)...`;

  try {
    const res = await fetch("/api/comic/translate", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "แปลภาพไม่สำเร็จ");
    setComicPages(data.pages || []);
    await refreshStats();
  } catch (err) {
    alert(err.message);
  }
  ev.target.value = "";
});

function setComicPages(pages) {
  state.comicPages = pages;
  state.currentPageIdx = 0;
  state.showingTranslatedComic = true;
  renderComicPagesNav();
  renderActiveComicPage();
}

function renderComicPagesNav() {
  const nav = $("comicPagesNav");
  nav.innerHTML = "";
  if (state.comicPages.length <= 1) return;
  state.comicPages.forEach((p, idx) => {
    const btn = document.createElement("button");
    btn.className = `btn secondary ${idx === state.currentPageIdx ? "active-toggle" : ""}`;
    btn.textContent = `หน้า ${idx + 1}: ${p.filename}`;
    btn.addEventListener("click", () => {
      state.currentPageIdx = idx;
      renderComicPagesNav();
      renderActiveComicPage();
    });
    nav.appendChild(btn);
  });
}

function renderActiveComicPage() {
  const page = state.comicPages[state.currentPageIdx];
  if (!page) return;

  const img = $("comicPreviewImg");
  img.style.display = "block";
  img.src = state.showingTranslatedComic
    ? page.translated_image_data_url
    : page.original_image_data_url;

  $("downloadComicLink").href = page.translated_image_data_url;
  $("downloadComicLink").download = `thai_${page.filename || "comic.png"}`;
  $("comicStatusNote").textContent =
    `ไฟล์: ${page.filename} | OCR: ${page.ocr_engine} | พบบอลลูน ${page.bubbles.length} ช่อง`;

  const list = $("comicBubblesList");
  list.innerHTML = "";
  page.bubbles.forEach((b, bIdx) => {
    const card = document.createElement("div");
    card.className = "bubble-card";
    card.innerHTML = `
      <div class="bubble-card-head">
        <span>บอลลูน #${b.id} ${b.cached ? "• ⚡ Cache" : ""}</span>
        <button class="btn secondary speak-bubble-btn" data-bidx="${bIdx}">🔊 ฟังเสียงไทย</button>
      </div>
      <div class="segment-src">${escapeHtml(b.source_text)}</div>
      <textarea rows="2" data-bidx="${bIdx}" class="bubble-edit-input">${escapeHtml(b.translated_text)}</textarea>
    `;
    list.appendChild(card);
  });

  list.querySelectorAll(".speak-bubble-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const bIdx = Number(btn.dataset.bidx);
      speakSingleText(page.bubbles[bIdx].translated_text);
    });
  });

  list.querySelectorAll(".bubble-edit-input").forEach((ta) => {
    ta.addEventListener("input", () => {
      const bIdx = Number(ta.dataset.bidx);
      page.bubbles[bIdx].translated_text = ta.value;
    });
  });

  $("rerenderComicBtn").disabled = page.bubbles.length === 0;
}

$("viewTranslatedBtn").addEventListener("click", () => {
  state.showingTranslatedComic = true;
  $("viewTranslatedBtn").classList.add("active-toggle");
  $("viewOriginalBtn").classList.remove("active-toggle");
  renderActiveComicPage();
});

$("viewOriginalBtn").addEventListener("click", () => {
  state.showingTranslatedComic = false;
  $("viewOriginalBtn").classList.add("active-toggle");
  $("viewTranslatedBtn").classList.remove("active-toggle");
  renderActiveComicPage();
});

$("rerenderComicBtn").addEventListener("click", async () => {
  const page = state.comicPages[state.currentPageIdx];
  if (!page) return;
  const res = await fetch("/api/comic/rerender", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      original_image_data_url: page.original_image_data_url,
      bubbles: page.bubbles,
    }),
  });
  const data = await res.json();
  if (res.ok && data.translated_image_data_url) {
    page.translated_image_data_url = data.translated_image_data_url;
    state.showingTranslatedComic = true;
    renderActiveComicPage();
  }
});

// --- Dynamic Glossary CRUD ---
async function refreshGlossary() {
  const res = await fetch("/api/glossary");
  const data = await res.json();
  const wrap = $("glossaryTableWrap");
  wrap.innerHTML = "";
  (data.items || []).forEach((item) => {
    const row = document.createElement("div");
    row.className = "glossary-row";
    row.innerHTML = `
      <div>
        <strong>${escapeHtml(item.source_term)}</strong> → <span style="color:#4ade80">${escapeHtml(item.thai_term)}</span>
        ${item.notes ? `<span class="muted-note">(${escapeHtml(item.notes)})</span>` : ""}
      </div>
      <button class="btn secondary del-gloss-btn" data-id="${item.id}">ลบ</button>
    `;
    wrap.appendChild(row);
  });

  wrap.querySelectorAll(".del-gloss-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await fetch(`/api/glossary/${btn.dataset.id}`, { method: "DELETE" });
      await refreshGlossary();
    });
  });
}

$("glossaryForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const res = await fetch("/api/glossary", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      source_term: $("glossSourceInput").value,
      thai_term: $("glossThaiInput").value,
      notes: $("glossNotesInput").value,
    }),
  });
  if (res.ok) {
    $("glossSourceInput").value = "";
    $("glossThaiInput").value = "";
    $("glossNotesInput").value = "";
    await refreshGlossary();
  }
});

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

loadInitialSamplesAndGlossary();
