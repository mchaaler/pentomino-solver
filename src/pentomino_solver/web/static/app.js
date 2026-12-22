"use strict";
// Pentomino Solver web UI: no framework, no external dependency.
// Cells use the same column-first numbering as the Python code: bit = c * 5 + r.

const H = 5;
const PLACE = 0, REMOVE = 1, PRUNE = 2, SOLUTION = 3;
const CHECKPOINT = 2048;  // trace snapshot interval, for fast seeking
const COLORS = {
  F: "#fe4f75", I: "#4b9bcf", L: "#fb6c2b", N: "#79d7d3", P: "#58a936", T: "#f2bb3b",
  U: "#8a80a0", V: "#fcc1b6", W: "#928564", X: "#dbf09b", Y: "#f07bfb", Z: "#c9ccff",
};

const $ = (id) => document.getElementById(id);
const canvas = $("board");
const ctx = canvas.getContext("2d");

const S = {
  meta: null,
  problem: { width: 5, fixed: [], allowed: null },
  title: "",
  mode: "view",           // "view" | "edit"
  shown: [],              // placements displayed on top of the fixed pieces
  lastCells: null,        // cells of the last placed piece (trace)
  highlight: null,        // cells highlighted in red (pruning)
  solutionFlash: false,
  run: null,              // last /api/solve response
  trace: null,
  pos: 0, stack: [], counts: [0, 0, 0, 0],
  playing: false,
  selectedSolution: -1,
  editor: { piece: null, orient: 0, hover: null },
  generated: [],
  cell: 48,
};

// ------------------------------------------------------------------ helpers
async function api(path, body) {
  const opt = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const r = await fetch(path, opt);
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    let msg = data && data.detail;
    if (Array.isArray(msg)) msg = msg.map((d) => (d.loc ? d.loc.slice(-1)[0] + " : " : "") + d.msg).join(" ; ");
    throw new Error(msg || r.statusText);
  }
  return data;
}

function setStatus(text, cls = "") {
  const el = $("status");
  el.textContent = text;
  el.className = "status " + cls;
}

async function busy(label, fn) {
  setStatus(label, "busy");
  document.body.style.cursor = "progress";
  try {
    const r = await fn();
    setStatus("");
    return r;
  } catch (e) {
    setStatus(e.message, "error");
    return null;
  } finally {
    document.body.style.cursor = "";
  }
}

const fmt = (n) => Number(n).toLocaleString("fr-FR");
const fmtTime = (s) => (s < 0.001 ? Math.round(s * 1e6) + " µs" : s < 1 ? (s * 1000).toFixed(1) + " ms" : s.toFixed(2) + " s");
const bitRC = (b) => [b % H, Math.floor(b / H)];
const rcBit = (r, c) => c * H + r;
const el = (tag, attrs = {}, ...children) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== false && v !== null && v !== undefined) e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children) e.append(c);
  return e;
};

function describeProblem(p) {
  const pool = p.allowed === null ? "libre" : p.allowed.join("");
  return "Plateau 5×" + p.width + " — " + p.fixed.length + " pièce(s) posée(s), " +
    (p.width - p.fixed.length) + " à placer — réserve : " + pool;
}

// ------------------------------------------------------------------ tabs
function setupTabs() {
  document.querySelectorAll("nav.tabs").forEach((nav) => {
    const group = nav.dataset.group;
    nav.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => {
        nav.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll('.tab-body[data-group="' + group + '"]').forEach((body) => {
          body.classList.toggle("hidden", body.dataset.tab !== btn.dataset.tab);
        });
        if (group === "source") onSourceTab(btn.dataset.tab);
      });
    });
  });
}

function onSourceTab(tab) {
  if (tab === "editor") enterEditor();
  else if (S.mode === "edit") leaveEditor();
  if (tab === "cards") loadCardsList();
}

// ------------------------------------------------------------------ board
function resizeBoard() {
  const wrap = $("board-wrap");
  const w = S.problem.width;
  S.cell = Math.max(18, Math.min(64, Math.floor((wrap.clientWidth - 8) / w)));
  const dpr = window.devicePixelRatio || 1;
  const cw = w * S.cell + 4, ch = H * S.cell + 4;
  canvas.width = cw * dpr; canvas.height = ch * dpr;
  canvas.style.width = cw + "px"; canvas.style.height = ch + "px";
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  drawBoard();
}

let hatch = null;
function hatchPattern() {
  if (hatch) return hatch;
  const c = document.createElement("canvas");
  c.width = c.height = 8;
  const g = c.getContext("2d");
  g.strokeStyle = "rgba(0,0,0,0.28)";
  g.lineWidth = 1.5;
  g.beginPath(); g.moveTo(0, 8); g.lineTo(8, 0); g.moveTo(-2, 2); g.lineTo(2, -2); g.moveTo(6, 10); g.lineTo(10, 6); g.stroke();
  hatch = ctx.createPattern(c, "repeat");
  return hatch;
}

function boardPieces() {
  const pieces = S.problem.fixed.map((p) => ({ ...p, fixed: true }));
  for (const p of S.shown) pieces.push({ ...p, fixed: false });
  return pieces;
}

function drawBoard() {
  const w = S.problem.width, s = S.cell, o = 2;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const owner = new Array(w * H).fill(-1);
  const pieces = boardPieces();
  pieces.forEach((p, i) => p.cells.forEach((b) => { if (b < owner.length) owner[b] = i; }));

  // empty cells
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(o, o, w * s, H * s);
  ctx.strokeStyle = "#e7e4de";
  ctx.lineWidth = 1;
  for (let c = 0; c <= w; c++) { ctx.beginPath(); ctx.moveTo(o + c * s, o); ctx.lineTo(o + c * s, o + H * s); ctx.stroke(); }
  for (let r = 0; r <= H; r++) { ctx.beginPath(); ctx.moveTo(o, o + r * s); ctx.lineTo(o + w * s, o + r * s); ctx.stroke(); }

  // red overlay of a pruned region (drawn under the pieces: it only covers empty cells)
  if (S.highlight) {
    ctx.fillStyle = "rgba(192, 57, 43, 0.6)";
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 2;
    for (const b of S.highlight) {
      const [r, c] = bitRC(b), x = o + c * s, y = o + r * s, m = s * 0.3;
      ctx.fillRect(x, y, s, s);
      ctx.beginPath(); ctx.moveTo(x + m, y + m); ctx.lineTo(x + s - m, y + s - m);
      ctx.moveTo(x + s - m, y + m); ctx.lineTo(x + m, y + s - m); ctx.stroke();
    }
  }

  // pieces
  pieces.forEach((p) => {
    for (const b of p.cells) {
      const [r, c] = bitRC(b);
      ctx.fillStyle = COLORS[p.piece];
      ctx.fillRect(o + c * s, o + r * s, s, s);
      if (p.fixed) { ctx.fillStyle = hatchPattern(); ctx.fillRect(o + c * s, o + r * s, s, s); }
    }
  });

  // editor preview
  const prev = S.mode === "edit" ? editorPreview() : null;
  if (prev) {
    for (const [r, c] of prev.cells) {
      if (r < 0 || r >= H || c < 0 || c >= w) continue;
      ctx.fillStyle = prev.valid ? COLORS[S.editor.piece] + "aa" : "rgba(192,57,43,0.45)";
      ctx.fillRect(o + c * s, o + r * s, s, s);
    }
  }

  // piece borders: thick line between cells of different pieces
  ctx.strokeStyle = "#2b2b2b";
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let c = 0; c < w; c++) {
    for (let r = 0; r < H; r++) {
      const me = owner[rcBit(r, c)];
      if (me < 0) continue;
      const x = o + c * s, y = o + r * s;
      if (r === 0 || owner[rcBit(r - 1, c)] !== me) { ctx.moveTo(x, y); ctx.lineTo(x + s, y); }
      if (r === H - 1 || owner[rcBit(r + 1, c)] !== me) { ctx.moveTo(x, y + s); ctx.lineTo(x + s, y + s); }
      if (c === 0 || owner[rcBit(r, c - 1)] !== me) { ctx.moveTo(x, y); ctx.lineTo(x, y + s); }
      if (c === w - 1 || owner[rcBit(r, c + 1)] !== me) { ctx.moveTo(x + s, y); ctx.lineTo(x + s, y + s); }
    }
  }
  ctx.stroke();

  // letters, at the cell nearest to each piece's centre
  ctx.fillStyle = "#1d1d1d";
  ctx.font = "600 " + Math.round(s * 0.42) + "px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (const p of pieces) {
    const rc = p.cells.map(bitRC);
    const mr = rc.reduce((a, x) => a + x[0], 0) / rc.length, mc = rc.reduce((a, x) => a + x[1], 0) / rc.length;
    let best = rc[0], bd = Infinity;
    for (const x of rc) { const d = (x[0] - mr) ** 2 + (x[1] - mc) ** 2; if (d < bd) { bd = d; best = x; } }
    ctx.fillText(p.fixed ? p.piece.toLowerCase() : p.piece, o + best[1] * s + s / 2, o + best[0] * s + s / 2 + 1);
  }

  // last placed piece
  if (S.lastCells) {
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 3;
    for (const b of S.lastCells) { const [r, c] = bitRC(b); ctx.strokeRect(o + c * s + 3, o + r * s + 3, s - 6, s - 6); }
  }

  // board outline (green when a solution is shown)
  ctx.strokeStyle = S.solutionFlash ? "#2e8b57" : "#2b2b2b";
  ctx.lineWidth = S.solutionFlash ? 4 : 2;
  ctx.strokeRect(o, o, w * s, H * s);
}

function setCaption(text, cls = "") {
  const c = $("board-caption");
  c.textContent = text;
  c.className = "caption " + cls;
}

// ------------------------------------------------------------------ problem
function setProblem(problem, title) {
  stopPlaying();
  S.problem = { width: problem.width, fixed: problem.fixed.map((p) => ({ piece: p.piece, cells: [...p.cells] })), allowed: problem.allowed ? [...problem.allowed] : null };
  S.title = title;
  clearRun();
  $("problem-title").textContent = title;
  resizeBoard();
  setCaption(describeProblem(S.problem));
}

function clearRun() {
  S.run = null; S.trace = null; S.shown = []; S.lastCells = null; S.highlight = null; S.solutionFlash = false;
  S.selectedSolution = -1;
  $("player").classList.add("hidden");
  $("result").innerHTML = "";
  $("solutions").innerHTML = "";
}

// ------------------------------------------------------------------ free board tab
function pieceChecks(container, idPrefix, checked, onChange) {
  container.innerHTML = "";
  for (const n of S.meta.pieces) {
    const cb = el("input", { type: "checkbox", id: idPrefix + n, value: n });
    cb.checked = checked(n);
    if (onChange) cb.addEventListener("change", onChange);
    container.append(el("label", { for: idPrefix + n }, cb, el("span", { class: "swatch", style: "background:" + COLORS[n] }), n));
  }
}
const checkedPieces = (container) => [...container.querySelectorAll("input:checked")].map((i) => i.value);

function setupFree() {
  const sel = $("free-width");
  for (let w = 1; w <= S.meta.max_width; w++) sel.append(el("option", { value: w }, String(w)));
  sel.value = 5;
  pieceChecks($("free-pool"), "fp-", () => true);
  $("free-all").onclick = () => $("free-pool").querySelectorAll("input").forEach((i) => (i.checked = true));
  $("free-none").onclick = () => $("free-pool").querySelectorAll("input").forEach((i) => (i.checked = false));
  $("free-load").onclick = () => {
    const width = Number(sel.value);
    const chosen = checkedPieces($("free-pool"));
    if (chosen.length < width) {
      setStatus("La réserve doit contenir au moins " + width + " pièces pour un plateau 5×" + width + ".", "error");
      return;
    }
    const allowed = chosen.length === S.meta.pieces.length ? null : chosen;
    setStatus("");
    setProblem({ width, fixed: [], allowed }, "Plateau libre 5×" + width);
  };
}

// ------------------------------------------------------------------ cards tab
async function loadCardsList() {
  const files = await busy("Lecture des cartes…", () => api("/api/cards"));
  if (!files) return;
  const list = $("cards-list");
  list.innerHTML = "";
  if (!files.length) list.append(el("p", { class: "hint" }, "Aucun fichier .txt dans " + S.meta.cards_dir + "/"));
  for (const f of files) {
    list.append(el("h3", {}, f.file));
    if (f.error) list.append(el("p", { class: "hint" }, "Erreur : " + f.error));
    for (const c of f.cards) {
      const btn = el("button", { class: "item" }, c.name, el("small", {}, describeProblem(c.problem)));
      btn.onclick = () => {
        list.querySelectorAll(".item").forEach((b) => b.classList.toggle("selected", b === btn));
        setProblem(c.problem, f.file + " › " + c.name);
      };
      list.append(btn);
    }
  }
}

// ------------------------------------------------------------------ editor tab
function orientKey(cells) {
  return cells.map(([r, c]) => r + "," + c).sort().join(";");
}
function normalize(cells) {
  const r0 = Math.min(...cells.map((x) => x[0])), c0 = Math.min(...cells.map((x) => x[1]));
  return cells.map(([r, c]) => [r - r0, c - c0]);
}
function transformOrient(fn) {
  const ed = S.editor;
  if (!ed.piece) return;
  const list = S.meta.orientations[ed.piece];
  const key = orientKey(normalize(list[ed.orient].map(fn)));
  const idx = list.findIndex((o) => orientKey(o) === key);
  if (idx >= 0) ed.orient = idx;
  renderPalette();
  drawBoard();
}
const rotate = () => transformOrient(([r, c]) => [c, -r]);
const flip = () => transformOrient(([r, c]) => [r, -c]);

function editorPreview() {
  const ed = S.editor;
  if (!ed.piece || !ed.hover) return null;
  const o = S.meta.orientations[ed.piece][ed.orient];
  const h = Math.max(...o.map((x) => x[0])) + 1, w = Math.max(...o.map((x) => x[1])) + 1;
  const dr = ed.hover[0] - Math.floor((h - 1) / 2), dc = ed.hover[1] - Math.floor((w - 1) / 2);
  const cells = o.map(([r, c]) => [r + dr, c + dc]);
  const occupied = new Set(S.problem.fixed.flatMap((p) => p.cells));
  const valid = cells.every(([r, c]) => r >= 0 && r < H && c >= 0 && c < S.problem.width && !occupied.has(rcBit(r, c)));
  return { cells, valid };
}

function drawMini(cv, cells, color) {
  const g = cv.getContext("2d"), s = 8;
  g.clearRect(0, 0, cv.width, cv.height);
  const h = Math.max(...cells.map((x) => x[0])) + 1, w = Math.max(...cells.map((x) => x[1])) + 1;
  const ox = (cv.width - w * s) / 2, oy = (cv.height - h * s) / 2;
  g.fillStyle = color;
  g.strokeStyle = "#333";
  for (const [r, c] of cells) { g.fillRect(ox + c * s, oy + r * s, s, s); g.strokeRect(ox + c * s + 0.5, oy + r * s + 0.5, s - 1, s - 1); }
}

function renderPalette() {
  const pal = $("ed-palette");
  pal.innerHTML = "";
  const used = new Set(S.problem.fixed.map((p) => p.piece));
  for (const n of S.meta.pieces) {
    const cv = el("canvas", { width: 40, height: 40 });
    const orient = S.editor.piece === n ? S.editor.orient : 0;
    drawMini(cv, S.meta.orientations[n][orient], COLORS[n]);
    const btn = el("button", { class: (S.editor.piece === n ? "selected " : "") + (used.has(n) ? "used" : ""), title: n }, cv, n);
    btn.disabled = used.has(n);
    btn.onclick = () => { S.editor.piece = S.editor.piece === n ? null : n; S.editor.orient = 0; renderPalette(); };
    pal.append(btn);
  }
}

function renderEditorPool() {
  const placed = new Set(S.problem.fixed.map((p) => p.piece));
  const prev = S.problem.allowed ? new Set(S.problem.allowed) : null;
  pieceChecks($("ed-pool"), "ep-", (n) => !placed.has(n) && (prev ? prev.has(n) : true), editorChanged);
  $("ed-pool").querySelectorAll("input").forEach((i) => (i.disabled = placed.has(i.value)));
}

function editorAllowed() {
  const exact = document.querySelector('input[name="ed-pool"]:checked').value === "exact";
  if (!exact) return null;
  const placed = new Set(S.problem.fixed.map((p) => p.piece));
  return checkedPieces($("ed-pool")).filter((n) => !placed.has(n));
}

let formatTimer = null;
function editorChanged() {
  S.problem.allowed = editorAllowed();
  clearRun();
  $("problem-title").textContent = S.title = "Éditeur : " + $("ed-name").value;
  setCaption(describeProblem(S.problem));
  drawBoard();
  clearTimeout(formatTimer);
  formatTimer = setTimeout(async () => {
    try {
      const r = await api("/api/cards/format", { name: $("ed-name").value || "carte", problem: S.problem });
      $("ed-text").textContent = r.text;
    } catch (e) {
      $("ed-text").textContent = "⚠ " + e.message;
    }
  }, 150);
}

function enterEditor() {
  S.mode = "edit";
  stopPlaying();
  $("ed-width").value = S.problem.width;
  document.querySelector('input[name="ed-pool"][value="' + (S.problem.allowed ? "exact" : "free") + '"]').checked = true;
  renderPalette();
  renderEditorPool();
  editorChanged();
}

function leaveEditor() {
  S.mode = "view";
  S.editor.hover = null;
  drawBoard();
}

function setupEditor() {
  const sel = $("ed-width");
  for (let w = 1; w <= S.meta.max_width; w++) sel.append(el("option", { value: w }, String(w)));
  sel.onchange = () => {
    const w = Number(sel.value);
    S.problem.width = w;
    S.problem.fixed = S.problem.fixed.filter((p) => Math.max(...p.cells) < w * H);
    renderPalette(); renderEditorPool(); resizeBoard(); editorChanged();
  };
  $("ed-rotate").onclick = rotate;
  $("ed-flip").onclick = flip;
  $("ed-clear").onclick = () => {
    S.problem.fixed = []; S.problem.allowed = null;
    document.querySelector('input[name="ed-pool"][value="free"]').checked = true;
    renderPalette(); renderEditorPool(); editorChanged();
  };
  document.querySelectorAll('input[name="ed-pool"]').forEach((r) => r.addEventListener("change", editorChanged));
  $("ed-name").addEventListener("input", editorChanged);
  $("ed-save").onclick = async () => {
    const r = await busy("Enregistrement…", () => api("/api/cards/save", {
      name: $("ed-name").value, file: $("ed-file").value, problem: S.problem,
    }));
    if (r) setStatus("Carte enregistrée dans " + S.meta.cards_dir + "/" + r.file);
  };

  canvas.addEventListener("mousemove", (ev) => {
    if (S.mode !== "edit") return;
    const rect = canvas.getBoundingClientRect();
    const c = Math.floor((ev.clientX - rect.left - 2) / S.cell), r = Math.floor((ev.clientY - rect.top - 2) / S.cell);
    const hover = r >= 0 && r < H && c >= 0 && c < S.problem.width ? [r, c] : null;
    if (String(hover) !== String(S.editor.hover)) { S.editor.hover = hover; drawBoard(); }
  });
  canvas.addEventListener("mouseleave", () => { if (S.mode === "edit") { S.editor.hover = null; drawBoard(); } });
  canvas.addEventListener("click", () => {
    if (S.mode !== "edit" || !S.editor.hover) return;
    const b = rcBit(...S.editor.hover);
    const hit = S.problem.fixed.findIndex((p) => p.cells.includes(b));
    if (hit >= 0) {
      S.problem.fixed.splice(hit, 1);
    } else {
      const prev = editorPreview();
      if (!prev || !prev.valid) return;
      S.problem.fixed.push({ piece: S.editor.piece, cells: prev.cells.map(([r, c]) => rcBit(r, c)).sort((a, b) => a - b) });
      S.editor.piece = null;
    }
    renderPalette(); renderEditorPool(); editorChanged();
  });
  document.addEventListener("keydown", (ev) => {
    if (S.mode !== "edit" || ev.target.matches("input, select, textarea")) return;
    if (ev.key === "r" || ev.key === "R") rotate();
    if (ev.key === "f" || ev.key === "F") flip();
  });
}

// ------------------------------------------------------------------ generate tab
function setupGenerate() {
  const [lo, hi] = S.meta.levels;
  for (let l = lo; l <= hi; l++) $("gen-level").append(el("option", { value: l }, String(l)));
  $("gen-level").value = 5;
  const ws = $("gen-width");
  const fillWidths = () => {
    const level = Number($("gen-level").value), prev = ws.value;
    ws.innerHTML = "";
    ws.append(el("option", { value: "" }, "au hasard (" + (level + 1) + " à " + S.meta.max_width + ")"));
    for (let w = level; w <= S.meta.max_width; w++) ws.append(el("option", { value: w }, String(w)));
    ws.value = [...ws.options].some((o) => o.value === prev) ? prev : "";
  };
  $("gen-level").onchange = fillWidths;
  fillWidths();
  $("gen-run").onclick = async () => {
    const seed = $("gen-seed").value;
    const body = {
      level: Number($("gen-level").value), width: ws.value ? Number(ws.value) : null,
      count: Number($("gen-count").value) || 1, seed: seed === "" ? null : Number(seed),
      free_pool: $("gen-free").checked, allow_multiple: $("gen-multi").checked,
    };
    const gen = await busy("Génération…", () => api("/api/generate", body));
    if (!gen) return;
    S.generated = gen;
    const list = $("gen-list");
    list.innerHTML = "";
    gen.forEach((g) => {
      const btn = el("button", { class: "item" }, g.name,
        el("small", {}, "5×" + g.problem.width + " · " + g.solutions + " solution(s) · effort " + fmt(g.nodes) + " " + unitLabel(g.effort_unit)));
      btn.onclick = () => {
        list.querySelectorAll(".item").forEach((b) => b.classList.toggle("selected", b === btn));
        setProblem(g.problem, g.name);
      };
      list.append(btn);
    });
    $("gen-save").disabled = !gen.length;
    if (gen.length) list.firstChild.click();
  };
  $("gen-save").onclick = async () => {
    const file = $("gen-file").value;
    const ok = await busy("Enregistrement…", async () => {
      for (const g of S.generated) await api("/api/cards/save", { name: g.name, file, problem: g.problem });
      return true;
    });
    if (ok) setStatus(S.generated.length + " carte(s) enregistrée(s) dans " + S.meta.cards_dir + "/" + file);
  };
}

// ------------------------------------------------------------------ solve
// Efforts are counted in the unit each solver declares; only efforts of one unit are comparable.
function unitLabel(unit) {
  return S.meta.effort_units[unit] || unit;
}

function currentSolver() {
  return S.meta.solvers.find((s) => s.name === $("solver").value);
}

function setupSolve() {
  const sel = $("solver");
  for (const s of S.meta.solvers) {
    const label = s.name + (s.supports_trace ? "  (avec trace)" : "  (sans trace)") + (s.available ? "" : "  — indisponible");
    const opt = el("option", { value: s.name }, label);
    opt.disabled = !s.available;
    sel.append(opt);
  }
  sel.value = "bitmask-prune";
  const onSolver = () => {
    const s = currentSolver();
    $("solver-desc").textContent = s.description + (s.available ? "" : " — " + s.reason);
    $("max-nodes-unit").textContent = s.effort_label;
    const py = s.kind === "python";
    $("max-nodes").value = py ? S.meta.default_python_max_nodes : "";
    $("want-trace").disabled = !s.supports_trace;
    $("want-trace").checked = s.supports_trace;
    $("max-events").disabled = !s.supports_trace;
  };
  sel.onchange = onSolver;
  $("max-events").value = S.meta.default_max_events;
  onSolver();
  $("solve").onclick = solve;
}

async function solve() {
  stopPlaying();
  const s = currentSolver();
  const body = {
    problem: S.problem, solver: s.name,
    limit: Number($("limit").value) || 0,
    max_nodes: $("max-nodes").value ? Number($("max-nodes").value) : null,
    trace: s.supports_trace && $("want-trace").checked,
    max_events: Number($("max-events").value) || S.meta.default_max_events,
  };
  const r = await busy("Résolution avec " + s.name + "…", () => api("/api/solve", body));
  if (!r) return;
  clearRun();
  S.run = r;
  showResult(r, body.limit);
  if (r.trace) loadTrace(r.trace);
  else if (r.solutions.length) showSolution(0);
  else { drawBoard(); setCaption(r.result.exhausted ? "Aucune solution." : "Aucune solution trouvée avant le plafond.", "prune"); }
}

function showResult(r, limit) {
  const res = r.result;
  let status;
  if (res.exhausted) status = "recherche complète";
  else if (limit && res.count >= limit) status = "arrêt après " + limit + " solution(s)";
  else status = "<span class=warn>plafond d'effort atteint</span>";
  const rows = [
    ["Solutions", fmt(res.count) + (res.exhausted ? "" : " (au moins)")],
    ["Effort", fmt(res.nodes) + " " + unitLabel(res.effort_unit)],
    ["Temps", fmtTime(res.seconds)],
    ["État", status],
  ];
  if (r.trace) {
    rows.push(["Trace", fmt(r.trace.events.length) + " événements" +
      (r.trace.truncated ? " <span class=warn>(tronquée)</span>" : "")]);
  }
  $("result").innerHTML = "<table>" + rows.map(([k, v]) => "<tr><td>" + k + "</td><td>" + v + "</td></tr>").join("") + "</table>";
  const sols = $("solutions");
  sols.innerHTML = "";
  if (res.count > r.solutions.length) sols.append(el("p", { class: "hint" }, r.solutions.length + " premières solutions affichées."));
  r.solutions.forEach((_, i) => {
    const btn = el("button", { class: "small" }, "n° " + (i + 1));
    btn.onclick = () => (S.trace ? jumpToSolution(i) : showSolution(i));
    sols.append(btn);
  });
}

function markSolutionButton(i) {
  S.selectedSolution = i;
  $("solutions").querySelectorAll("button").forEach((b, k) => b.classList.toggle("selected", k === i));
}

function showSolution(i) {
  const fixed = new Set(S.problem.fixed.map((p) => p.piece));
  S.shown = S.run.solutions[i].filter((p) => !fixed.has(p.piece));
  S.lastCells = null; S.highlight = null; S.solutionFlash = true;
  markSolutionButton(i);
  drawBoard();
  setCaption("Solution n° " + (i + 1), "solution");
}

// ------------------------------------------------------------------ trace player
function loadTrace(tr) {
  const n = tr.events.length;
  const kinds = new Int8Array(n), values = new Int32Array(n);
  tr.events.forEach(([k, v], i) => { kinds[i] = k; values[i] = v; });
  const checkpoints = [], solutionPos = [];
  const stack = [], counts = [0, 0, 0, 0];
  for (let i = 0; i <= n; i++) {
    if (i % CHECKPOINT === 0) checkpoints.push({ stack: stack.slice(), counts: counts.slice() });
    if (i === n) break;
    const k = kinds[i];
    counts[k]++;
    if (k === PLACE) stack.push(values[i]);
    else if (k === REMOVE) stack.pop();
    else if (k === SOLUTION) solutionPos.push(i + 1);
  }
  S.trace = { placements: tr.placements, kinds, values, n, checkpoints, solutionPos, solver: tr.solver };
  $("player").classList.remove("hidden");
  $("pl-pos").max = n;
  seek(0);
}

function applyForward() {
  const t = S.trace, i = S.pos, k = t.kinds[i];
  S.counts[k]++;
  if (k === PLACE) S.stack.push(t.values[i]);
  else if (k === REMOVE) S.stack.pop();
  S.pos++;
}

function seek(target) {
  const t = S.trace;
  target = Math.max(0, Math.min(t.n, target));
  if (!(target >= S.pos && target - S.pos < CHECKPOINT)) {
    const cp = t.checkpoints[Math.floor(target / CHECKPOINT)];
    S.stack = cp.stack.slice(); S.counts = cp.counts.slice();
    S.pos = Math.floor(target / CHECKPOINT) * CHECKPOINT;
  }
  while (S.pos < target) applyForward();
  renderTraceState();
}

function freeRegion(start) {
  const occupied = new Set(S.problem.fixed.flatMap((p) => p.cells));
  for (const i of S.stack) for (const b of S.trace.placements[i].cells) occupied.add(b);
  const w = S.problem.width, seen = new Set([start]), todo = [start];
  while (todo.length) {
    const b = todo.pop(), [r, c] = bitRC(b);
    for (const [rr, cc] of [[r - 1, c], [r + 1, c], [r, c - 1], [r, c + 1]]) {
      if (rr < 0 || rr >= H || cc < 0 || cc >= w) continue;
      const nb = rcBit(rr, cc);
      if (!occupied.has(nb) && !seen.has(nb)) { seen.add(nb); todo.push(nb); }
    }
  }
  return [...seen];
}

function renderTraceState() {
  const t = S.trace;
  S.shown = S.stack.map((i) => t.placements[i]);
  S.lastCells = null; S.highlight = null; S.solutionFlash = false;
  let caption = "", cls = "";
  if (S.pos > 0) {
    const k = t.kinds[S.pos - 1], v = t.values[S.pos - 1];
    if (k === PLACE) { S.lastCells = t.placements[v].cells; caption = "Pose de " + t.placements[v].piece; }
    else if (k === REMOVE) caption = "Retrait de " + t.placements[v].piece;
    else if (k === PRUNE) {
      const region = freeRegion(v);
      S.highlight = region.length % 5 ? region : [v];
      caption = region.length % 5
        ? "Élagage : région isolée de " + region.length + " case(s), pas un multiple de 5"
        : "Impasse : aucune pièce ne peut couvrir la case marquée";
      cls = "prune";
    } else if (k === SOLUTION) {
      S.solutionFlash = true;
      caption = "Solution n° " + S.counts[SOLUTION];
      cls = "solution";
      markSolutionButton(S.counts[SOLUTION] - 1);
    }
  } else caption = "Début de la recherche — " + describeProblem(S.problem);
  if (S.pos === t.n && t.n > 0) caption += " — fin de la trace";
  drawBoard();
  setCaption(caption, cls);
  $("pl-pos").value = S.pos;
  const c = S.counts;
  $("pl-counters").innerHTML = [
    ["Événement", fmt(S.pos) + " / " + fmt(t.n)], ["Profondeur", S.stack.length], ["Poses", fmt(c[PLACE])],
    ["Retraits", fmt(c[REMOVE])], ["Élagages", fmt(c[PRUNE])], ["Solutions", fmt(c[SOLUTION])],
  ].map(([k, v]) => "<div><span>" + k + " :</span> " + v + "</div>").join("");
}

function jumpToSolution(i) {
  const pos = S.trace.solutionPos[i];
  if (pos === undefined) { setStatus("Cette solution est au-delà de la trace enregistrée (tronquée).", "error"); return; }
  stopPlaying();
  seek(pos);
}

function speedValue() {
  return Math.round(10 ** (Number($("pl-speed").value) / 20));  // 1 .. 100 000 events/s
}

let lastTick = 0, carry = 0;
function tick(ts) {
  if (!S.playing) return;
  const dt = Math.min(0.25, (ts - lastTick) / 1000);
  lastTick = ts;
  carry += dt * speedValue();
  let steps = Math.floor(carry);
  carry -= steps;
  if (steps > 0) {
    let target = Math.min(S.trace.n, S.pos + steps);
    const next = S.trace.solutionPos.find((p) => p > S.pos);
    if (next !== undefined && next <= target) { target = next; stopPlaying(); }
    seek(target);
  }
  if (S.pos >= S.trace.n) stopPlaying();
  if (S.playing) requestAnimationFrame(tick);
}

function startPlaying() {
  if (!S.trace) return;
  if (S.pos >= S.trace.n) seek(0);
  S.playing = true;
  $("pl-play").textContent = "⏸";
  lastTick = performance.now(); carry = 0;
  requestAnimationFrame(tick);
}

function stopPlaying() {
  S.playing = false;
  $("pl-play").textContent = "▶";
}

function setupPlayer() {
  $("pl-play").onclick = () => (S.playing ? stopPlaying() : startPlaying());
  $("pl-start").onclick = () => { stopPlaying(); seek(0); };
  $("pl-end").onclick = () => { stopPlaying(); seek(S.trace.n); };
  $("pl-fwd").onclick = () => { stopPlaying(); seek(S.pos + 1); };
  $("pl-back").onclick = () => { stopPlaying(); seek(S.pos - 1); };
  $("pl-next-sol").onclick = () => {
    const p = S.trace.solutionPos.find((x) => x > S.pos);
    if (p !== undefined) { stopPlaying(); seek(p); }
  };
  $("pl-prev-sol").onclick = () => {
    const p = [...S.trace.solutionPos].reverse().find((x) => x < S.pos);
    if (p !== undefined) { stopPlaying(); seek(p); }
  };
  $("pl-pos").addEventListener("input", (e) => { stopPlaying(); seek(Number(e.target.value)); });
  const showSpeed = () => ($("pl-speed-label").textContent = fmt(speedValue()) + " év./s");
  $("pl-speed").addEventListener("input", showSpeed);
  showSpeed();
  document.addEventListener("keydown", (ev) => {
    if (!S.trace || S.mode === "edit" || ev.target.matches("input, select, textarea")) return;
    if (ev.key === " ") { ev.preventDefault(); $("pl-play").click(); }
    else if (ev.key === "ArrowRight") $("pl-fwd").click();
    else if (ev.key === "ArrowLeft") $("pl-back").click();
  });
}

// ------------------------------------------------------------------ compare
function setupCompare() {
  $("cmp-max-nodes").value = S.meta.default_python_max_nodes;
  $("cmp-run").onclick = async () => {
    const body = {
      problem: S.problem, all_solutions: $("cmp-all").checked,
      max_nodes: $("cmp-max-nodes").value ? Number($("cmp-max-nodes").value) : null,
    };
    const rows = await busy("Comparaison des solveurs…", () => api("/api/bench", body));
    if (!rows) return;
    const best = Math.min(...rows.filter((r) => r.exhausted || !body.all_solutions).map((r) => r.seconds));
    // One block of rows per effort unit: efforts compare within a block, times across all rows.
    const units = [...new Set(rows.map((r) => r.effort_unit))];
    const row = (r) => "<tr><td>" + r.solver + "</td><td class=num>" + fmt(r.count) + "</td><td class=num>" + fmt(r.nodes) +
      "</td><td class=num>" + fmtTime(r.seconds) + "</td><td>" +
      (r.exhausted || !body.all_solutions ? (r.seconds === best ? "★" : "") : "plafond") + "</td></tr>";
    $("cmp-result").innerHTML = "<table><tr><th>Solveur</th><th>Sol.</th><th>Effort</th><th>Temps</th><th></th></tr>" +
      units.map((u) => "<tr class=unit><th colspan=5>Effort en " + unitLabel(u) + "</th></tr>" +
        rows.filter((r) => r.effort_unit === u).map(row).join("")).join("") + "</table>" +
      (units.length > 1 ? "<p class=hint>Les efforts ne se comparent qu'au sein d'un même bloc ; les temps, entre tous.</p>" : "");
  };
}

// ------------------------------------------------------------------ start
async function main() {
  S.meta = await api("/api/meta");
  setupTabs();
  setupFree();
  setupEditor();
  setupGenerate();
  setupSolve();
  setupPlayer();
  setupCompare();
  window.addEventListener("resize", resizeBoard);
  setProblem({ width: 5, fixed: [], allowed: null }, "Plateau libre 5×5");
}

main().catch((e) => setStatus("Erreur au chargement : " + e.message, "error"));
