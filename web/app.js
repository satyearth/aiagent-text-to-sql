"use strict";
const $ = id => document.getElementById(id);

/* Crisp Lucide outline icons (24px viewBox, 1.5px stroke) matching FigCraft Suite */
const ICONS = {
  panel: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/>',
  pen: '<path d="M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.375 2.625a2.121 2.121 0 1 1 3 3L12 15l-4 1 1-4Z"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
  key: '<circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/>',
  sliders: '<line x1="4" x2="4" y1="21" y2="14"/><line x1="4" x2="4" y1="10" y2="3"/><line x1="12" x2="12" y1="21" y2="12"/><line x1="12" x2="12" y1="8" y2="3"/><line x1="20" x2="20" y1="21" y2="16"/><line x1="20" x2="20" y1="12" y2="3"/><line x1="2" x2="6" y1="14" y2="14"/><line x1="10" x2="14" y1="8" y2="8"/><line x1="18" x2="22" y1="16" y2="16"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
  back: '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
  "chevron-down": '<path d="m6 9 6 6 6-6"/>',
  "chevron-right": '<path d="m9 18 6-6-6-6"/>',
  "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  "arrow-up": '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  table: '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/>',
  chart: '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
  code: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
  more: '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
  edit: '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>',
  trash: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
  copy: '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
  play: '<polygon points="6 3 20 12 6 21 6 3"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>',
  file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  error: '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
  eye: '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
  "eye-off": '<path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><line x1="2" x2="22" y1="2" y2="22"/>',
  plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  trend: '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>'
};

function icon(name) {
  const span = document.createElement("span");
  span.dataset.icon = name;
  span.setAttribute("aria-hidden", "true");
  span.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ""}</svg>`;
  return span;
}

function el(tag, cls = "", text = null) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== null && text !== undefined) node.textContent = String(text);
  return node;
}

function button(label, handler, kind = "secondary", glyph = null) {
  const b = el("button", `btn ${kind}`);
  b.type = "button";
  if (glyph) b.append(icon(glyph));
  b.append(document.createTextNode(label));
  b.onclick = handler;
  return b;
}

function iconButton(name, label, handler, extraClass = "") {
  const b = el("button", `icon-btn ${extraClass}`.trim());
  b.type = "button";
  b.title = label;
  b.setAttribute("aria-label", label);
  b.append(icon(name));
  b.onclick = handler;
  return b;
}

function mountIcons(root = document) {
  root.querySelectorAll("[data-icon]:empty").forEach(n => {
    n.append(...icon(n.dataset.icon).childNodes);
  });
}

async function api(path, body, method = "POST") {
  const opts = body === undefined ? {} : { method, headers: { "X-Local-App": "1" }, body };
  if (body !== undefined && !(body instanceof FormData)) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(`/api/${path}`, opts);
  const data = await res.json();
  if (!res.ok) {
    throw Error(typeof data.detail === "string" ? data.detail : "Request failed. Please check your input.");
  }
  return data;
}

/* ==================== APP STATE ==================== */
let state = null;
let mode = "Auto";
let pollTimer = null;
let busy = false;
let activeMenu = null;
let toastTimer = null;
let plotlyPromise = null;
let searchIndex = 0;
let searchItems = [];
const resultUI = new Map();
const DESKTOP_BREAKPOINT = 1024;
const isNarrow = () => matchMedia(`(max-width:${DESKTOP_BREAKPOINT}px)`).matches;

function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 4000);
}

function feedback(text = "", kind = "") {
  const f = $("dialog-feedback");
  f.hidden = !text;
  f.textContent = text;
  f.className = "feedback" + (kind ? ` ${kind}` : "");
}

function showError(error) {
  if ($("modal").open) feedback(error.message, "error");
  else toast(error.message);
}

async function mutate(path, body, { scroll = false } = {}) {
  try {
    state = await api(path, body);
    render(scroll);
    return true;
  } catch (e) {
    showError(e);
    return false;
  }
}

/* ==================== SIDEBAR & NAVIGATION ==================== */
function setSidebar(open) {
  const shell = $("app-shell");
  if (isNarrow()) {
    shell.classList.toggle("mobile-open", open);
    $("scrim").hidden = !open;
  } else {
    shell.classList.toggle("collapsed", !open);
    try { localStorage.setItem("sql_sidebar_open", open ? "1" : "0"); } catch {}
  }
}

function closeMobile() {
  if (isNarrow()) setSidebar(false);
}

function initSidebarState() {
  if (isNarrow()) return;
  try {
    const saved = localStorage.getItem("sql_sidebar_open");
    if (saved === "0") $("app-shell").classList.add("collapsed");
  } catch {}
}

function hasData() {
  return Object.keys(state?.data.tables || {}).length > 0;
}

function providerReady() {
  const p = state?.provider;
  return !!p?.model && (!p.requires_key || p.has_key);
}

function formatNum(v) {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") return v.toLocaleString(undefined, { maximumFractionDigits: 8 });
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

/* ==================== MENUS & CONFIRM DIALOG ==================== */
function closeMenu() {
  if (activeMenu) {
    activeMenu.remove();
    activeMenu = null;
    $("mode-button").setAttribute("aria-expanded", "false");
  }
}

function positionMenu(menu, anchor, alignRight = false) {
  document.body.append(menu);
  const r = anchor.getBoundingClientRect();
  const m = menu.getBoundingClientRect();
  let left = alignRight ? r.right - m.width : r.left;
  left = Math.max(8, Math.min(left, innerWidth - m.width - 8));
  let top = r.bottom + 6;
  if (top + m.height > innerHeight - 8) top = Math.max(8, r.top - m.height - 6);
  menu.style.left = `${left}px`;
  menu.style.top = `${top}px`;
}

function openModeMenu(anchor) {
  if (activeMenu?.dataset.kind === "mode") { closeMenu(); return; }
  closeMenu();
  const menu = el("div", "menu");
  menu.dataset.kind = "mode";
  menu.setAttribute("role", "listbox");
  const options = [
    ["Auto", "Generate SQL and execute automatically"],
    ["Generate SQL", "Review validated SQL before running"]
  ];
  for (const [val, desc] of options) {
    const b = el("button");
    b.type = "button";
    b.setAttribute("role", "option");
    b.setAttribute("aria-selected", String(mode === val));
    if (mode === val) b.className = "is-selected";
    const copy = el("div");
    copy.append(el("div", "", val));
    const sub = el("small", "", desc);
    sub.style.cssText = "display:block;font-size:11px;font-weight:400;color:var(--muted)";
    copy.append(sub);
    b.style.cssText = "padding:8px 10px;align-items:flex-start;";
    b.append(mode === val ? icon("check") : el("span", "", ""), copy);
    if (mode !== val) b.firstChild.style.width = "16px";
    b.onclick = () => {
      mode = val;
      $("mode-label").textContent = mode;
      closeMenu();
      $("question").focus();
    };
    menu.append(b);
  }
  positionMenu(menu, anchor, true);
  anchor.setAttribute("aria-expanded", "true");
  activeMenu = menu;
  menu.querySelector("button")?.focus();
}

function openChatMenu(anchor, c) {
  closeMenu();
  const menu = el("div", "menu");
  menu.dataset.kind = "chat";
  const renameBtn = el("button");
  renameBtn.type = "button";
  renameBtn.append(icon("edit"), el("span", "", "Rename"));
  renameBtn.onclick = () => {
    closeMenu();
    confirmDialog("Rename chat", "Choose a concise name for this conversation.", c.title, "Save", v => chatAction("rename", c.id, v));
  };
  const delBtn = el("button", "is-danger");
  delBtn.type = "button";
  delBtn.append(icon("trash"), el("span", "", "Delete"));
  delBtn.onclick = () => {
    closeMenu();
    confirmDialog("Delete conversation?", "This conversation will be removed from local history.", null, "Delete", () => chatAction("delete", c.id));
  };
  menu.append(renameBtn, delBtn);
  positionMenu(menu, anchor, false);
  activeMenu = menu;
  renameBtn.focus();
}

function confirmDialog(title, text, value, action, fn) {
  $("confirm-title").textContent = title;
  $("confirm-text").textContent = text;
  $("confirm-input").replaceChildren();
  let input = null;
  if (value !== null) {
    const wrap = el("label", "field");
    input = el("input");
    input.value = value;
    input.maxLength = 100;
    input.setAttribute("aria-label", title);
    wrap.append(input);
    $("confirm-input").append(wrap);
  }
  const ok = $("confirm-ok");
  ok.textContent = action;
  const destructive = /delete|remove|disconnect/i.test(action);
  ok.className = `btn ${destructive ? "danger" : "primary"}`;
  ok.onclick = async () => {
    const v = input?.value;
    if (input && !v.trim()) { input.focus(); return; }
    $("confirm").close();
    await fn(v);
  };
  $("confirm").showModal();
  if (input) { input.focus(); input.select(); }
}

function chatAction(action, id, title) {
  closeMenu();
  return mutate("chat", { action, id, title }, { scroll: true });
}

/* ==================== SEARCH DIALOG (Ctrl+K) ==================== */
function openSearchDialog() {
  if (busy || !state) return;
  closeMobile();
  $("search-input").value = "";
  searchIndex = 0;
  renderSearchResults();
  $("search-dialog").showModal();
  $("search-input").focus();
}

function renderSearchResults() {
  const q = $("search-input").value.toLowerCase().trim();
  const list = $("search-results");
  list.replaceChildren();
  searchItems = state.chats.filter(c => c.title.toLowerCase().includes(q));
  if (!searchItems.length) {
    list.append(el("p", "empty-result", q ? "No matching conversations." : "No conversations yet."));
    return;
  }
  searchIndex = Math.min(searchIndex, searchItems.length - 1);
  searchItems.forEach((c, idx) => {
    const item = el("button", "search-result-item" + (idx === searchIndex ? " is-selected" : ""));
    item.type = "button";
    item.setAttribute("role", "option");
    item.setAttribute("aria-selected", String(idx === searchIndex));
    item.append(el("span", "truncate", c.title), el("small", "", c.group || ""));
    item.onclick = async () => {
      $("search-dialog").close();
      await chatAction("open", c.id);
    };
    list.append(item);
  });
}

/* ==================== RENDER SHELL & HISTORY ==================== */
function renderHistory() {
  const area = $("history");
  area.replaceChildren();
  let group = "";
  for (const c of state.chats) {
    if (c.group !== group) {
      group = c.group;
      area.append(el("div", "history-group", group));
    }
    const row = el("div", "history-row" + (c.id === state.active.id ? " active" : ""));
    const open = el("button", "chat-link", c.title);
    open.type = "button";
    open.title = c.title;
    open.disabled = busy;
    if (c.id === state.active.id) open.setAttribute("aria-current", "page");
    open.onclick = async () => { await chatAction("open", c.id); closeMobile(); };
    const more = iconButton("more", "Chat options", e => {
      e.stopPropagation();
      openChatMenu(e.currentTarget, c);
    }, "row-more");
    more.disabled = busy;
    row.append(open, more);
    area.append(row);
  }
  if (!area.children.length) {
    area.append(el("p", "history-empty", "No conversations yet."));
  }
}

function placeComposer(hasChat) {
  const dock = $("composer-dock");
  const slot = $("welcome-composer-slot");
  const body = $("workspace-body");
  const footer = body.querySelector(".workspace-footer");
  if (!hasChat) {
    if (dock.parentElement !== slot) slot.append(dock);
  } else {
    if (dock.parentElement !== body) body.insertBefore(dock, footer);
  }
}

function renderShell() {
  const dark = state.theme === "dark";
  document.documentElement.dataset.theme = state.theme;
  const themeBtn = $("theme-toggle");
  themeBtn.replaceChildren(icon(dark ? "sun" : "moon"));
  themeBtn.title = dark ? "Switch to light mode" : "Switch to dark mode";
  themeBtn.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");

  const hasChat = state.active.messages.length > 0 || busy;
  $("back-home").hidden = !hasChat;
  $("topbar-brand").hidden = hasChat;
  $("chat-title").hidden = !hasChat;
  $("chat-title").textContent = state.active.title;
  $("chat-title").title = state.active.title;

  const modelLabel = state.provider.model ? state.provider.model.split("/").pop() : "Configure model";
  $("model-name").textContent = modelLabel;
  $("model-provider").textContent = state.provider.name;
  $("model-button").title = state.provider.model ? `${state.provider.name} · ${state.provider.model}` : "Configure AI provider";
  $("model-button").querySelector(".status-dot").classList.toggle("off", !providerReady());
  $("workspace-provider").textContent = providerReady() ? `${state.provider.name} · Ready` : "Configure AI provider";

  const tables = Object.keys(state.data.tables);
  const count = tables.length;
  $("data-top").hidden = count === 0;
  $("source-count").hidden = count === 0;
  $("source-count").textContent = String(count);
  const srcList = $("sidebar-sources");
  srcList.hidden = count === 0;
  srcList.replaceChildren();
  for (const t of tables.slice(0, 6)) {
    const row = el("button", "source-item");
    row.type = "button";
    row.title = t;
    row.disabled = busy;
    row.append(icon("table"), el("span", "truncate", t));
    row.onclick = () => openSources("Connected", t);
    srcList.append(row);
  }
  if (count > 6) {
    const moreBtn = el("button", "source-item");
    moreBtn.type = "button";
    moreBtn.append(icon("chevron-right"), el("span", "", `View all ${count} tables`));
    moreBtn.onclick = () => openSources("Connected");
    srcList.append(moreBtn);
  }

  const pill = $("composer-source");
  pill.hidden = count === 0;
  pill.textContent = count === 1 ? tables[0] : `${count} tables`;
  pill.title = tables.join(", ");

  $("mode-label").textContent = mode;
  $("question").placeholder = hasChat ? "Ask a follow-up…" : "Ask a question in plain language…";

  for (const id of ["new-chat", "search-trigger", "data-nav", "data-top", "settings-nav", "workspace-settings", "theme-toggle", "model-button", "provider-top", "connect-welcome", "attach", "mode-button", "question", "back-home"]) {
    const node = $(id);
    if (node) node.disabled = busy;
  }

  renderHistory();
  updateSend();
}

function updateSend() {
  $("send").disabled = busy || !$("question").value.trim();
}

function render(scroll = false) {
  busy = !!state.job;
  const hasChat = state.active.messages.length > 0 || busy;
  $("workspace-body").classList.toggle("has-chat", hasChat);
  $("workspace-body").setAttribute("aria-busy", String(busy));
  $("welcome").hidden = hasChat;
  $("messages").hidden = !hasChat;
  placeComposer(hasChat);
  renderShell();

  $("connect-banner").hidden = hasData();
  $("suggestions").hidden = !hasData();
  if (hasData() && !hasChat) {
    const sg = $("suggestions");
    sg.replaceChildren();
    const prompts = [
      ["Explore tables", "table", "Show the connected tables and row counts."],
      ["Summarize metrics", "chart", "Summarize the key totals and counts in the dataset."],
      ["Find insights", "trend", "Give me actionable insights using SQL queries."]
    ];
    for (const [label, glyph, q] of prompts) {
      const b = el("button", "suggestion");
      b.type = "button";
      const chev = icon("chevron-right");
      chev.classList.add("suggestion-chevron");
      b.append(icon(glyph), el("span", "", label), chev);
      b.onclick = () => {
        $("question").value = q;
        resizeQuestion();
        submit();
      };
      sg.append(b);
    }
  }

  renderMessages();
  if (scroll) requestAnimationFrame(() => { $("scroll-area").scrollTop = $("scroll-area").scrollHeight; });
  if (busy) schedulePoll();
  else clearTimeout(pollTimer);
}

/* ==================== SAFE PROSE, TABLE, SQL & CHART ==================== */
function prose(text) {
  const div = el("div", "prose");
  for (const line of String(text || "").split(/\n/)) {
    if (!line.trim()) continue;
    const p = el("p");
    const content = line.replace(/^#{1,6}\s+/, "");
    const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
    let from = 0;
    for (const m of content.matchAll(re)) {
      p.append(document.createTextNode(content.slice(from, m.index)));
      const raw = m[0];
      p.append(el(raw.startsWith("**") ? "strong" : "code", "", raw.startsWith("**") ? raw.slice(2, -2) : raw.slice(1, -1)));
      from = m.index + raw.length;
    }
    p.append(document.createTextNode(content.slice(from)));
    div.append(p);
  }
  return div;
}

function tableView(data, includeFooter = true) {
  if (!data || !data.columns?.length) return el("div", "empty-result", "No rows to display.");
  const wrap = el("div", "surface-card");
  const scroll = el("div", "table-scroll");
  const table = el("table");
  const thead = el("thead");
  const head = el("tr");
  const tbody = el("tbody");
  const numCols = data.columns.map((_, idx) => {
    const vals = (data.data || []).map(r => r[idx]).filter(v => v !== null && v !== undefined);
    return vals.length > 0 && vals.every(v => typeof v === "number");
  });
  data.columns.forEach((col, idx) => {
    const th = el("th", numCols[idx] ? "num" : "", col);
    th.scope = "col";
    head.append(th);
  });
  thead.append(head);
  table.append(thead);
  for (const row of data.data || []) {
    const tr = el("tr");
    row.forEach((v, idx) => {
      const txt = formatNum(v);
      const td = el("td", numCols[idx] || typeof v === "number" ? "num" : "", txt);
      td.title = txt;
      tr.append(td);
    });
    tbody.append(tr);
  }
  table.append(tbody);
  scroll.append(table);
  wrap.append(scroll);
  if (includeFooter) {
    const nRows = data.data?.length || 0;
    const nCols = data.columns.length;
    wrap.append(el("div", "table-foot", `${nRows.toLocaleString()} ${nRows === 1 ? "row" : "rows"} · ${nCols} ${nCols === 1 ? "column" : "columns"}`));
  }
  return wrap;
}

const SQL_TOKEN_RE = /(--[^\n]*|\/\*[\s\S]*?\*\/|'(?:''|[^'])*'|"(?:""|[^"])*"|\b(?:SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|OUTER|CROSS|FULL|ON|AS|AND|OR|NOT|IN|IS|NULL|LIKE|ILIKE|BETWEEN|CASE|WHEN|THEN|ELSE|END|GROUP|BY|HAVING|ORDER|ASC|DESC|LIMIT|OFFSET|TOP|DISTINCT|UNION|INTERSECT|EXCEPT|ALL|WITH|RECURSIVE|OVER|PARTITION|ROWS|RANGE|UNBOUNDED|PRECEDING|FOLLOWING|CURRENT|ROW|CAST|COALESCE|NULLIF|ROUND|COUNT|SUM|AVG|MIN|MAX|EXTRACT|DATE_TRUNC|TRUE|FALSE|EXISTS)\b|\b\d+(?:\.\d+)?\b)/gi;

function appendHighlightedSQL(container, lineText) {
  let last = 0;
  SQL_TOKEN_RE.lastIndex = 0;
  for (const m of lineText.matchAll(SQL_TOKEN_RE)) {
    if (m.index > last) container.append(document.createTextNode(lineText.slice(last, m.index)));
    const tok = m[0];
    const cls = tok.startsWith("--") || tok.startsWith("/*") ? "tok-com"
      : tok.startsWith("'") ? "tok-str"
      : /^\d/.test(tok) ? "tok-num"
      : tok.startsWith('"') ? ""
      : "tok-kw";
    container.append(cls ? el("span", cls, tok) : document.createTextNode(tok));
    last = m.index + tok.length;
  }
  if (last < lineText.length) container.append(document.createTextNode(lineText.slice(last)));
}

function sqlBlock(sql, { subtitle = "", errorLine = null, onCopy = null, onDownload = null } = {}) {
  const card = el("div", "sql-card");
  const header = el("div", "sql-header");
  const title = el("div", "sql-title");
  title.append(icon("code"), el("strong", "", "SQL"));
  if (subtitle) title.append(el("span", "", subtitle));
  const actions = el("div", "sql-header-actions");
  if (onCopy) actions.append(iconButton("copy", "Copy SQL", onCopy));
  if (onDownload) actions.append(iconButton("download", "Download SQL file", onDownload));
  header.append(title, actions);

  const body = el("div", "sql-body");
  const lines = String(sql || "").replace(/\r\n/g, "\n").split("\n");
  lines.forEach((line, idx) => {
    const row = el("div", "sql-line" + (errorLine === idx + 1 ? " is-error" : ""));
    row.append(el("span", "sql-num", String(idx + 1)));
    const code = el("span", "sql-code");
    appendHighlightedSQL(code, line);
    row.append(code);
    body.append(row);
  });

  card.append(header, body);
  return card;
}

function details(title, body) {
  const d = el("details", "details");
  d.append(el("summary", "", title), body);
  return d;
}

function copy(text) {
  navigator.clipboard.writeText(text).then(
    () => toast("Copied to clipboard."),
    () => toast("Clipboard unavailable. Select and copy the text manually.")
  );
}

function loadPlotly() {
  if (window.Plotly) return Promise.resolve(window.Plotly);
  if (!plotlyPromise) {
    plotlyPromise = new Promise((resolve, reject) => {
      const s = el("script");
      s.src = "/plotly.js";
      s.onload = () => resolve(window.Plotly);
      s.onerror = () => { plotlyPromise = null; reject(Error("Chart library unavailable.")); };
      document.head.append(s);
    });
  }
  return plotlyPromise;
}

async function drawChart(host, cid, idx, kind) {
  try {
    const [plotly, fig] = await Promise.all([
      loadPlotly(),
      api(`result/${encodeURIComponent(cid)}/${idx}/chart?kind=${encodeURIComponent(kind)}`)
    ]);
    if (!host.isConnected) return;
    host.replaceChildren();
    if (!fig) {
      host.append(el("div", "chart-error", "No compatible chart for this result."));
      return;
    }
    fig.layout = { ...fig.layout, autosize: true, height: undefined, width: undefined };
    await plotly.react(host, fig.data, fig.layout, { responsive: true, displaylogo: false, scrollZoom: false });
  } catch {
    if (host.isConnected) host.replaceChildren(el("div", "chart-error", "Chart unavailable. Result table is still available."));
  }
}

function download(cid, idx, format, kind = "Auto") {
  const a = el("a");
  a.href = `/api/result/${encodeURIComponent(cid)}/${idx}/export?format=${encodeURIComponent(format)}&kind=${encodeURIComponent(kind)}`;
  a.download = "";
  document.body.append(a);
  a.click();
  a.remove();
}

function resultPanel(m, cid, idx) {
  const panel = el("div", "result-panel");
  const key = `${cid}:${idx}`;
  const scalarOnly = !!(m.kpis?.length && m.table?.data?.length === 1 && m.sql);
  const prefs = resultUI.get(key) || {
    tab: m.table ? "Table" : "SQL",
    kind: m.chart_types?.includes(m.chart_hint) ? m.chart_hint : "Auto"
  };
  if (scalarOnly && !resultUI.has(key)) prefs.tab = "SQL";
  resultUI.set(key, prefs);

  if (m.kpis?.length) {
    const kpis = el("div", "kpis");
    for (const k of m.kpis) {
      const card = el("div", "kpi");
      const valStr = String(k.value ?? "");
      const isNum = /^[-+$€£₹]?\d[\d,.\s]*%?$/.test(valStr.trim());
      card.append(el("div", "kpi-label", k.label), el("div", "kpi-value" + (isNum ? "" : " kpi-value--text"), valStr));
      kpis.append(card);
    }
    panel.append(kpis);
  }

  const available = [];
  if (m.table) available.push("Table");
  if (m.table && m.chart_types?.length > 1) available.push("Chart");
  if (m.sql) available.push("SQL");
  if (!available.length) return panel;
  if (!available.includes(prefs.tab)) prefs.tab = available[0];

  const toolbar = el("div", "result-toolbar");
  const tabs = el("div", "segmented");
  tabs.setAttribute("role", "tablist");
  const right = el("div", "result-actions");
  const body = el("div");
  toolbar.append(tabs, right);
  panel.append(toolbar, body);

  function select(tab) {
    prefs.tab = tab;
    tabs.replaceChildren();
    right.replaceChildren();
    body.querySelectorAll(".js-plotly-plot").forEach(n => window.Plotly?.purge(n));
    body.replaceChildren();

    for (const t of available) {
      const b = el("button", t === tab ? "active" : "", t);
      b.type = "button";
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", String(t === tab));
      b.onclick = () => select(t);
      tabs.append(b);
    }

    if (tab === "Table") {
      body.append(tableView(m.table));
      if (m.table?.data?.length) {
        right.append(
          button("CSV", () => download(cid, idx, "csv"), "secondary small", "download"),
          button("Excel", () => download(cid, idx, "xlsx"), "secondary small", "download")
        );
      }
    } else if (tab === "Chart") {
      const chooser = el("select", "select-small");
      chooser.setAttribute("aria-label", "Chart type");
      for (const t of m.chart_types) {
        const o = el("option", "", t);
        o.value = t;
        chooser.append(o);
      }
      chooser.value = prefs.kind;
      const card = el("div", "surface-card chart-card");
      const host = el("div", "chart-host");
      host.append(el("div", "chart-error", "Loading chart…"));
      card.append(host);
      body.append(card);
      chooser.onchange = () => {
        prefs.kind = chooser.value;
        drawChart(host, cid, idx, prefs.kind);
      };
      right.append(chooser, button("HTML", () => download(cid, idx, "html", prefs.kind), "secondary small", "download"));
      requestAnimationFrame(() => drawChart(host, cid, idx, prefs.kind));
    } else if (tab === "SQL") {
      const tables = Object.keys(state.data.tables);
      const sub = tables.length === 1 ? tables[0] : (state.data.dialect || "").toUpperCase();
      body.append(sqlBlock(m.sql, { subtitle: sub }));
      right.append(
        button("Copy SQL", () => copy(m.sql), "secondary small", "copy"),
        button("SQL file", () => download(cid, idx, "sql"), "secondary small", "download")
      );
    }
  }

  select(prefs.tab);
  return panel;
}

function assistantFrame() {
  const wrap = el("article", "message assistant-message");
  const head = el("div", "assistant-header");
  const badge = el("span", "assistant-badge");
  badge.append(icon("database"));
  head.append(badge, el("span", "", "Text-to-SQL Agent"));
  const body = el("div", "assistant-body");
  wrap.append(head, body);
  return [wrap, body];
}

function parseErrorLine(msg) {
  const match = String(msg || "").match(/\bline\s+(\d+)\b/i);
  return match ? Number(match[1]) : null;
}

function renderMessages() {
  const area = $("messages");
  area.querySelectorAll(".js-plotly-plot").forEach(n => window.Plotly?.purge(n));
  area.replaceChildren();
  if (area.hidden) return;

  const cid = state.active.id;
  const messages = state.active.messages;

  if (state.active.dataset_names?.length && !hasData()) {
    const note = el("div", "source-banner");
    note.append(icon("info"), el("span", "", "Previous data source is disconnected. Reconnect it to run new queries."));
    area.append(note);
  }

  messages.forEach((m, idx) => {
    if (m.role === "user") {
      const row = el("div", "message user-message");
      row.append(el("div", "user-bubble", m.content));
      area.append(row);
      return;
    }

    const [wrap, body] = assistantFrame();
    if (m.error) {
      const alert = el("div", "alert-box");
      alert.append(icon("error"), el("span", "", m.error));
      body.append(alert);
      if (m.sql) {
        body.append(sqlBlock(m.sql, {
          subtitle: "Last attempted",
          errorLine: parseErrorLine(m.error),
          onCopy: () => copy(m.sql)
        }));
      }
      if (idx === messages.length - 1 && !busy) {
        const actions = el("div", "inline-actions");
        actions.append(button("Try again", () => submit(true), "secondary small", "refresh"));
        body.append(actions);
      }
    } else {
      const scalar = m.kpis?.length && m.table?.data?.length === 1;
      if (m.insight && !scalar) body.append(prose(m.insight));
      if (m.table || m.sql || m.kpis?.length) body.append(resultPanel(m, cid, idx));
      if (scalar && m.insight) {
        const clean = m.insight.replace(/\*\*/g, "");
        if (!m.kpis.every(k => clean.includes(k.value))) body.append(prose(m.insight));
      }
      if (m.queries?.length) {
        for (const q of m.queries) {
          const inner = el("div", "details-body");
          inner.append(sqlBlock(q.sql, { onCopy: () => copy(q.sql) }));
          if (q.table) inner.append(tableView(q.table));
          body.append(details(q.title, inner));
        }
      }
      if (!m.executed && m.sql) {
        const active = m.source_id === state.data.source_id;
        const bar = el("div", "pending-sql-bar");
        const runBtn = button("Run SQL", async () => {
          runBtn.disabled = true;
          runBtn.textContent = "Running…";
          await mutate(`result/${encodeURIComponent(cid)}/${idx}/run`, {});
        }, "primary small", "play");
        runBtn.disabled = busy || !active;
        bar.append(
          el("span", "", active ? "Review the validated read-only SQL before running. Press Ctrl + Enter to execute." : "Reconnect and regenerate this query for the active data source."),
          runBtn
        );
        body.append(bar);
      }

      const meta = [];
      if (m.row_count !== null && m.row_count !== undefined) {
        const rc = Number(m.row_count);
        meta.push(`${formatNum(m.row_count)}${m.truncated ? "+" : ""} ${rc === 1 && !m.truncated ? "row" : "rows"}`);
      }
      if (m.cached) meta.push("Cached");
      else if (m.exec_ms !== null && m.exec_ms !== undefined) meta.push(`${formatNum(m.exec_ms)} ms`);
      if (m.retries) meta.push(`${m.retries} ${m.retries === 1 ? "correction" : "corrections"}`);
      if (meta.length) {
        const mr = el("div", "result-meta");
        meta.forEach((item, i) => {
          if (i > 0) mr.append(el("span", "meta-sep", "/"));
          mr.append(el("span", "", item));
        });
        body.append(mr);
      }
      if (!m.insight && !m.sql && !m.table && !m.queries?.length) {
        body.append(prose("No rows or explanation were returned."));
      }
    }

    const notes = [
      ...(m.warnings || []).map(n => `Warning: ${n}`),
      ...(m.assumptions || []).map(n => `Assumption: ${n}`),
      ...(m.verification?.notes || []),
      ...(m.steps || []),
      ...(m.attempts || []).map(a => `Attempt ${a.attempt}: ${a.error}`)
    ];
    if (m.ai_calls) notes.push(`AI calls: ${m.ai_calls} · Tokens: ${m.token_usage?.total_tokens || 0}`);
    if (notes.length || m.plan_notes) {
      const inner = el("div", "details-body");
      for (const item of notes) inner.append(el("p", "", item));
      if (m.plan_notes) inner.append(sqlBlock(m.plan_notes, { subtitle: "Plan notes" }));
      body.append(details("Details & validation", inner));
    }
    area.append(wrap);
  });

  if (busy) {
    const [wrap, body] = assistantFrame();
    const card = el("div", "loading-card");
    const statusLine = el("div", "loading-label");
    const statusText = el("span", "", state.job.status);
    statusText.id = "job-status";
    statusLine.append(statusText);
    const track = el("div", "progress-track");
    track.append(el("div", "progress-fill"));
    const skel = el("div", "skeleton-group");
    skel.append(el("div", "skeleton-bar skeleton-bar--1"), el("div", "skeleton-bar skeleton-bar--2"), el("div", "skeleton-bar skeleton-bar--3"));
    card.append(statusLine, track, skel);
    body.append(card);
    area.append(wrap);
  } else if (messages.at(-1)?.role === "user") {
    const [wrap, body] = assistantFrame();
    const alert = el("div", "alert-box");
    alert.append(icon("error"), el("span", "", "No assistant response was recorded for this question."));
    body.append(alert, el("div", "inline-actions"));
    body.lastChild.append(button("Run question", () => submit(true), "secondary small", "play"));
    area.append(wrap);
  }
}

/* ==================== POLLING & SUBMIT ==================== */
function schedulePoll() {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(async () => {
    try {
      const d = await api("status");
      if (d.job) {
        state.job = d.job;
        if ($("job-status")) $("job-status").textContent = d.job.status;
        schedulePoll();
      } else {
        state = await api("state");
        render(true);
        $("question").focus();
      }
    } catch {
      if ($("job-status")) $("job-status").textContent = "Connection interrupted. Reconnecting…";
      schedulePoll();
    }
  }, 900);
}

async function submit(retry = false) {
  if (busy) return;
  if (!hasData()) {
    openSources("Upload files");
    return;
  }
  const q = $("question").value.trim();
  if (!retry && !q) return;
  busy = true;
  renderShell();
  try {
    state = await api("ask", { question: q, mode, retry });
    if (!retry) {
      $("question").value = "";
      resizeQuestion();
    }
    render(true);
  } catch (e) {
    busy = false;
    renderShell();
    toast(e.message);
  }
}

function runLatestPendingSQL() {
  if (busy || !state?.active?.messages?.length) return false;
  const messages = state.active.messages;
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i];
    if (m.role === "assistant" && !m.executed && m.sql && m.source_id === state.data.source_id) {
      mutate(`result/${encodeURIComponent(state.active.id)}/${i}/run`, {});
      return true;
    }
  }
  return false;
}

function resizeQuestion() {
  const q = $("question");
  q.style.height = "auto";
  q.style.height = `${Math.min(q.scrollHeight, 192)}px`;
  updateSend();
}

/* ==================== DIALOG HELPERS ==================== */
function openDialog(title, subtitle, tabs, selected, renderer) {
  $("dialog-title").textContent = title;
  $("dialog-subtitle").textContent = subtitle;
  feedback();
  const wrap = el("div", "dialog-tabs-wrap");
  const nav = el("div", "segmented");
  nav.setAttribute("role", "tablist");
  wrap.append(nav);
  const panel = el("div", "dialog-panel");
  $("dialog-content").replaceChildren(wrap, panel);

  function show(tab) {
    feedback();
    nav.replaceChildren();
    for (const t of tabs) {
      const b = el("button", t === tab ? "active" : "", t);
      b.type = "button";
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", String(t === tab));
      b.onclick = () => show(t);
      nav.append(b);
    }
    panel.replaceChildren();
    renderer(tab, panel);
  }

  show(selected);
  if (!$("modal").open) $("modal").showModal();
}

function field(label, value = "", opts = {}) {
  const l = el("label", "field");
  l.append(el("span", "field-label", label));
  const control = el("div", "field-control" + (opts.reveal ? " has-toggle" : ""));
  const input = el(opts.type === "select" ? "select" : opts.type === "textarea" ? "textarea" : "input");
  if (opts.type === "select") {
    for (const entry of opts.options || []) {
      const [id, txt] = Array.isArray(entry) ? entry : [entry, entry];
      const o = el("option", "", txt);
      o.value = id;
      input.append(o);
    }
  } else if (opts.type !== "textarea") {
    input.type = opts.type || "text";
  }
  if (opts.placeholder) input.placeholder = opts.placeholder;
  if (opts.min !== undefined) input.min = opts.min;
  if (opts.max !== undefined) input.max = opts.max;
  if (opts.autocomplete) input.autocomplete = opts.autocomplete;
  input.value = value ?? "";
  control.append(input);

  if (opts.reveal) {
    const toggle = iconButton("eye", "Show API key", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      toggle.replaceChildren(icon(show ? "eye-off" : "eye"));
      toggle.setAttribute("aria-label", show ? "Hide API key" : "Show API key");
      toggle.title = show ? "Hide API key" : "Show API key";
    }, "field-eye-btn");
    control.append(toggle);
  }

  l.append(control);
  if (opts.help) l.append(el("small", "", opts.help));
  return [l, input];
}

function check(label, description, value) {
  const l = el("label", "check-row");
  const i = el("input");
  i.type = "checkbox";
  i.checked = !!value;
  const d = el("div");
  d.append(el("strong", "", label));
  if (description) d.append(el("p", "", description));
  l.append(i, d);
  return [l, i];
}

async function modalWork(panel, label, fn) {
  const controls = Array.from(panel.querySelectorAll("button,input,select,textarea"));
  const initial = controls.map(n => n.disabled);
  controls.forEach(n => { n.disabled = true; });
  feedback(label);
  try {
    await fn();
  } catch (e) {
    feedback(e.message, "error");
  } finally {
    controls.forEach((n, i) => { n.disabled = initial[i]; });
  }
}

/* ==================== DATA SOURCES DIALOG ==================== */
function openSources(tab = "Connected", preview = null) {
  if (busy) return;
  closeMobile();
  openDialog("Datasets", "Upload files or connect a read-only database to query.", ["Connected", "Upload files", "Connect database"], tab, (t, panel) => {
    if (t === "Upload files") uploadPanel(panel);
    else if (t === "Connect database") databasePanel(panel);
    else connectedPanel(panel, preview);
  });
}

function uploadPanel(panel) {
  const wrap = el("div", "form");
  const drop = el("label", "drop-area");
  const input = el("input");
  input.type = "file";
  input.multiple = true;
  input.accept = ".csv,.tsv,.xlsx,.xls,.json,.parquet";
  input.setAttribute("aria-label", "Choose dataset files");

  const chip = el("span", "drop-icon-chip");
  chip.append(icon("upload"));
  const text = el("div", "drop-text");
  text.append(el("strong", "", "Drop your dataset here"), el("span", "", "CSV, TSV, Excel, JSON or Parquet · 100 MB per file"));
  const browse = el("span", "btn primary small", "Browse files");
  drop.append(chip, text, browse, input);

  const list = el("div", "file-list");
  let files = [];
  const [replace, rep] = check("Replace current data", "Add to existing uploaded files when unchecked. Database connections are always replaced.", false);
  const load = button("Load files", () => modalWork(panel, "Loading files…", async () => {
    const data = new FormData();
    files.forEach(f => data.append("files", f));
    data.append("replace", String(rep.checked));
    state = await api("upload", data);
    render();
    openSources("Connected");
    feedback("Data loaded successfully.", "success");
  }), "primary", "upload");
  load.disabled = true;

  function showFiles() {
    list.replaceChildren();
    for (const f of files) {
      const row = el("div", "file-chip");
      row.append(icon("file"), el("span", "truncate", f.name), el("span", "muted-text", `${(f.size / 1024).toFixed(1)} KB`));
      list.append(row);
    }
    load.disabled = !files.length;
  }

  input.onchange = () => { files = Array.from(input.files); showFiles(); };
  drop.ondragover = e => { e.preventDefault(); drop.classList.add("drag"); };
  drop.ondragleave = () => drop.classList.remove("drag");
  drop.ondrop = e => { e.preventDefault(); drop.classList.remove("drag"); files = Array.from(e.dataTransfer.files); showFiles(); };

  const actions = el("div", "form-actions");
  actions.append(load);
  wrap.append(drop, list, replace, actions);
  panel.append(wrap);
}

function connectedPanel(panel, preview) {
  const names = Object.keys(state.data.tables);
  if (!names.length) {
    panel.append(el("h3", "", "No datasets yet"), el("p", "muted-text", "Upload a CSV, TSV, Excel, JSON or Parquet file, or connect a read-only database."));
    const a = el("div", "inline-actions");
    a.append(
      button("Upload dataset", () => openSources("Upload files"), "primary", "upload"),
      button("Connect database", () => openSources("Connect database"), "secondary", "database")
    );
    panel.append(a);
    return;
  }

  const head = el("div");
  head.append(
    el("h3", "", `${state.data.label} · ${state.data.dialect.toUpperCase()}`),
    el("p", "muted-text", `${names.length} ${names.length === 1 ? "table" : "tables"} connected · Read-only queries`)
  );

  const list = el("div", "table-list");
  const detail = el("div", "table-preview-section");

  async function inspect(t) {
    detail.replaceChildren(el("h3", "", t), el("p", "muted-text", "Loading preview…"));
    try {
      const d = await api(`preview?table=${encodeURIComponent(t)}`);
      detail.replaceChildren(el("h3", "", `Schema · ${t}`));
      detail.append(tableView({
        columns: ["Field", "SQL type", "Key"],
        data: state.data.tables[t].map(c => [c.column, c.type, c.primary_key ? "Primary" : "—"])
      }, false));
      detail.append(el("h3", "", "Preview (first 25 rows)"), tableView(d));
    } catch (e) {
      const alert = el("div", "alert-box");
      alert.append(icon("error"), el("span", "", e.message));
      detail.replaceChildren(alert);
    }
  }

  for (const t of names) {
    const row = el("div", "table-item");
    const info = el("div", "table-item-info");
    const rc = state.data.counts[t] !== undefined ? `${formatNum(state.data.counts[t])} rows · ` : "";
    info.append(el("strong", "", t), el("small", "", `${rc}${state.data.tables[t].length} columns`));
    row.append(icon("table"), info, button("Inspect", () => inspect(t), "secondary small"));
    if (!state.data.database) {
      row.append(iconButton("trash", `Remove ${t}`, () => {
        confirmDialog("Remove dataset?", `The uploaded table "${t}" will be disconnected.`, null, "Remove", async () => {
          if (await mutate("source/remove", { table: t })) openSources("Connected");
        });
      }));
    }
    list.append(row);
  }

  const actions = el("div", "form-actions");
  actions.append(
    button("Disconnect all", () => {
      confirmDialog("Disconnect all data?", "Conversation history remains saved locally.", null, "Disconnect", async () => {
        if (await mutate("source/remove", {})) openSources("Connected");
      });
    }, "secondary"),
    button("Add data", () => openSources("Upload files"), "primary", "plus")
  );

  panel.append(head, list, actions);
  if (state.data.relationships.length) {
    const relBody = el("div", "details-body");
    for (const r of state.data.relationships) {
      relBody.append(el("p", "", `${r.from_table}.${r.from_column} = ${r.to_table}.${r.to_column} · ${r.kind}`));
    }
    panel.append(details(`Relationships (${state.data.relationships.length})`, relBody));
  }
  panel.append(detail);
  if (preview && names.includes(preview)) inspect(preview);
}

function databasePanel(panel) {
  const form = el("div", "form");
  const [typeField, select] = field("Database", "sqlite", {
    type: "select",
    options: [["sqlite", "SQLite"], ["duckdb", "DuckDB"], ["postgresql", "PostgreSQL"], ["mysql", "MySQL"], ["mssql", "SQL Server"]]
  });
  const fields = el("div", "form");
  form.append(typeField, fields);
  let config = {};

  function draw() {
    fields.replaceChildren();
    config = {};
    const add = (label, key, value = "", opts = {}, container = fields) => {
      const [l, i] = field(label, value, opts);
      container.append(l);
      config[key] = i;
    };
    if (["sqlite", "duckdb"].includes(select.value)) {
      add("Local database file path", "path", "", { placeholder: "C:/data/sales.db" });
    } else {
      const row = el("div", "field-row");
      fields.append(row);
      add("Host", "host", "localhost", {}, row);
      add("Port", "port", { postgresql: 5432, mysql: 3306, mssql: 1433 }[select.value], { type: "number" }, row);
      add("Database name", "database");
      const creds = el("div", "field-row");
      fields.append(creds);
      add("Read-only username", "username", "", {}, creds);
      add("Password", "password", "", { type: "password", autocomplete: "new-password", reveal: true }, creds);
      if (select.value === "mssql") add("ODBC driver", "odbc_driver", "ODBC Driver 17 for SQL Server");
    }
  }

  select.onchange = draw;
  draw();
  const actions = el("div", "form-actions");
  actions.append(button("Test & connect", () => modalWork(panel, "Connecting to database…", async () => {
    state = await api("database", {
      type: select.value,
      config: Object.fromEntries(Object.entries(config).map(([k, i]) => [k, i.value]))
    });
    render();
    openSources("Connected");
    feedback("Database connected.", "success");
  }), "primary", "check"));
  form.append(el("p", "muted-text", "Use read-only credentials. Database passwords are not written to disk."), actions);
  panel.append(form);
}

/* ==================== SETTINGS DIALOG ==================== */
function openSettings(tab = "AI providers") {
  if (busy) return;
  closeMobile();
  openDialog("Settings", "Providers, privacy, and local workspace preferences.", ["AI providers", "Privacy", "Appearance", "Glossary", "Advanced"], tab, (t, panel) => {
    if (t === "AI providers") providerPanel(panel);
    else if (t === "Privacy") privacyPanel(panel);
    else if (t === "Appearance") appearancePanel(panel);
    else if (t === "Glossary") glossaryPanel(panel);
    else advancedPanel(panel);
  });
}

function providerPanel(panel) {
  const summary = el("div", "settings-summary");
  const statusBadge = el("span", "status-badge" + (providerReady() ? " ok" : ""), providerReady() ? "Ready" : "Needs setup");
  const makeRow = (glyph, title, subtitle, trailing) => {
    const r = el("div", "settings-row");
    const info = el("div", "settings-row-info");
    info.append(el("strong", "", title), el("span", "", subtitle));
    r.append(icon(glyph), info);
    if (trailing) r.append(trailing);
    return r;
  };
  summary.append(
    makeRow("database", "Active provider", `${state.provider.name}${state.provider.local ? " (Local)" : ""}`, statusBadge),
    makeRow("code", "Model", state.provider.model || "No model selected", null)
  );
  panel.append(summary);

  const form = el("div", "form");
  const [pLabel, pick] = field("AI provider", state.provider.id, {
    type: "select",
    options: state.providers.map(p => [p.id, p.name])
  });
  const body = el("div", "form");
  form.append(pLabel, body);
  panel.append(form);

  let generation = 0;
  function populate(cfg) {
    body.replaceChildren();
    const [keyLabel, key] = field(cfg.requires_key ? "API key" : "API key (optional)", "", {
      type: "password",
      autocomplete: "new-password",
      reveal: true,
      placeholder: cfg.has_key ? "Saved locally — leave blank to keep" : "Enter your API key",
      help: "Stored locally in .env. Saved keys are never returned to the browser."
    });
    const [urlLabel, url] = field("Base URL", cfg.base_url, { placeholder: "https://your-endpoint/v1" });
    const [modelLabel, model] = field("Model ID", cfg.model, { placeholder: "Select or enter a model ID" });
    const [discoverLabel, discover] = field("Available models", "", {
      type: "select",
      options: [["", "Choose a discovered model"], ...(cfg.models || []).map(x => [x, x])]
    });
    discover.onchange = () => { if (discover.value) model.value = discover.value; };

    const payload = action => ({ id: cfg.id, action, key: key.value, base_url: url.value, model: model.value });
    const tools = el("div", "inline-actions");
    tools.append(
      button("Refresh models", () => modalWork(panel, "Fetching available models…", async () => {
        const res = await api("provider", payload("discover"));
        discover.replaceChildren(el("option", "", "Choose a discovered model"));
        discover.firstChild.value = "";
        for (const m of res.models) {
          const o = el("option", "", m);
          o.value = m;
          discover.append(o);
        }
        if (!model.value && res.models.length) {
          model.value = res.models[0];
          discover.value = res.models[0];
        }
        feedback(`${res.models.length} models found.`, "success");
      }), "secondary small", "refresh"),
      button("Test connection", () => modalWork(panel, "Checking connection…", async () => {
        const r = await api("provider", payload("test"));
        feedback(r.message, r.ok ? "success" : "error");
      }), "secondary small", "play")
    );

    const footer = el("div", "form-actions");
    const remove = button("Remove key", () => {
      confirmDialog("Remove API key?", `${cfg.name} requests will stop working until you add another key.`, null, "Remove", () => modalWork(panel, "Removing key…", async () => {
        const r = await api("provider", payload("remove"));
        key.value = "";
        state = await api("state");
        render();
        populate(r);
        feedback("Saved key removed.", "success");
      }));
    }, "danger-ghost");
    remove.disabled = !cfg.has_key;

    footer.append(remove, el("span", "spacer"), button("Save configuration", () => modalWork(panel, "Saving configuration…", async () => {
      state = await api("provider", payload("save"));
      render();
      openSettings("AI providers");
      feedback("Configuration saved locally.", "success");
    }), "primary", "check"));

    body.append(keyLabel, urlLabel, modelLabel, discoverLabel, tools, footer);
  }

  pick.onchange = async () => {
    const n = ++generation;
    body.replaceChildren(el("p", "muted-text", "Loading provider…"));
    try {
      const cfg = await api(`provider/${encodeURIComponent(pick.value)}`);
      if (n === generation) populate(cfg);
    } catch (e) {
      feedback(e.message, "error");
    }
  };
  populate(state.provider);
}

function privacyPanel(panel) {
  panel.append(el("p", "muted-text", "Cloud AI receives your questions and enabled context. Uploaded files and raw results remain local unless sharing is enabled."));
  const group = el("div");
  const checks = {};
  const opts = [
    ["share_schema", "Share schema metadata", "Send table names, column names, types, and keys to generate accurate SQL."],
    ["share_samples", "Share sample values", "Send up to three sample values per column to improve filter conditions."],
    ["share_results", "Share query results", "Allow the AI provider to summarize returned rows. Otherwise summaries run locally."]
  ];
  for (const [k, title, desc] of opts) {
    const [l, i] = check(title, desc, state.privacy[k]);
    group.append(l);
    checks[k] = i;
  }
  const actions = el("div", "form-actions");
  actions.append(
    button("Clear chat history", () => {
      confirmDialog("Delete all conversations?", "All saved conversations will be removed from this device.", null, "Delete", async () => {
        if (await chatAction("clear")) feedback("Chat history cleared.", "success");
      });
    }, "danger-ghost"),
    el("span", "spacer"),
    button("Save preferences", () => modalWork(panel, "Saving…", async () => {
      state = await api("preferences", {
        privacy: Object.fromEntries(Object.entries(checks).map(([k, i]) => [k, i.checked]))
      });
      render();
      feedback("Privacy preferences saved.", "success");
    }), "primary", "check")
  );
  panel.append(group, actions);
}

function appearancePanel(panel) {
  panel.append(el("p", "muted-text", "Choose the workspace appearance. Your preference is saved locally."));
  const grid = el("div", "theme-grid");
  for (const [val, label] of [["light", "Light"], ["dark", "Dark"]]) {
    const card = el("button", "theme-card" + (state.theme === val ? " active" : ""));
    card.type = "button";
    card.setAttribute("aria-pressed", String(state.theme === val));
    const prev = el("div", `theme-preview theme-preview--${val}`);
    const side = el("div", "tp-side");
    const main = el("div", "tp-main");
    main.append(el("div", "tp-pill"), el("div", "tp-bar"), el("div", "tp-bar"));
    prev.append(side, main);
    const lbl = el("div", "theme-card-label");
    lbl.append(el("span", "", label));
    if (state.theme === val) lbl.append(icon("check"));
    card.append(prev, lbl);
    card.onclick = async () => {
      if (await mutate("preferences", { theme: val })) {
        openSettings("Appearance");
        feedback(`${label} mode enabled.`, "success");
      }
    };
    grid.append(card);
  }
  panel.append(grid);
}

function glossaryPanel(panel) {
  if (!hasData()) {
    panel.append(el("p", "muted-text", "Connect a dataset or database before adding business definitions."));
    return;
  }
  panel.append(el("p", "muted-text", "Define business terms for this data source. SQL expressions are validated before use."));
  if (state.glossary.length) {
    const list = el("div", "table-list");
    for (const [i, g] of state.glossary.entries()) {
      const row = el("div", "table-item");
      const info = el("div", "table-item-info");
      info.append(el("strong", "", g.term), el("small", "", g.expression || g.description || "Business term"));
      row.append(info, iconButton("trash", `Remove ${g.term}`, async () => {
        if (await mutate("glossary", { action: "remove", index: i })) openSettings("Glossary");
      }));
      list.append(row);
    }
    panel.append(list);
  }
  const form = el("div", "form");
  const inputs = {};
  for (const [label, k, ph] of [
    ["Business term", "term", "e.g., Net revenue"],
    ["SQL expression (optional)", "expression", "SUM(revenue - discount)"],
    ["Preferred date column (optional)", "preferred_date_col", "order_date"],
    ["Description (optional)", "description", "Revenue after discounts"]
  ]) {
    const [l, i] = field(label, "", { placeholder: ph });
    form.append(l);
    inputs[k] = i;
  }
  const actions = el("div", "form-actions");
  actions.append(button("Add definition", () => modalWork(panel, "Validating…", async () => {
    state = await api("glossary", Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value])));
    render();
    openSettings("Glossary");
    feedback("Definition added.", "success");
  }), "primary", "plus"));
  form.append(actions);
  panel.append(form);
}

function advancedPanel(panel) {
  const form = el("div", "form");
  const [a, cache] = check("Enable local query cache", "Cache repeated read-only queries on DuckDB and SQLite.", state.query_settings.enable_cache);
  const [b, plan] = check("Inspect complex query plans", "Run a non-executing EXPLAIN plan when appropriate.", state.query_settings.run_explain);
  const row = el("div", "field-row");
  const [c, ttl] = field("Remote cache TTL (seconds)", state.query_settings.remote_cache_ttl, { type: "number", min: 0, max: 300 });
  const [d, max] = field("Max linked schema tables", state.query_settings.max_schema_tables, { type: "number", min: 3, max: 30 });
  row.append(c, d);
  const actions = el("div", "form-actions");
  actions.append(
    button("Clear caches", async () => {
      if (await mutate("preferences", { clear_cache: true })) feedback("Local caches cleared.", "success");
    }, "secondary"),
    button("Save settings", () => modalWork(panel, "Saving…", async () => {
      state = await api("preferences", {
        query_settings: {
          enable_cache: cache.checked,
          run_explain: plan.checked,
          remote_cache_ttl: Number(ttl.value),
          max_schema_tables: Number(max.value)
        }
      });
      render();
      feedback("Query settings saved.", "success");
    }), "primary", "check")
  );
  form.append(a, b, row, actions);
  panel.append(form);
}

/* ==================== BOOT & EVENTS ==================== */
mountIcons();
initSidebarState();

$("question").addEventListener("input", resizeQuestion);
$("question").addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !e.ctrlKey && !e.metaKey) {
    e.preventDefault();
    submit();
  }
});
$("composer").onsubmit = e => { e.preventDefault(); submit(); };
$("mode-button").onclick = e => openModeMenu(e.currentTarget);
$("search-trigger").onclick = openSearchDialog;
$("search-input").addEventListener("input", () => { searchIndex = 0; renderSearchResults(); });
$("search-input").addEventListener("keydown", async e => {
  if (e.key === "ArrowDown" && searchItems.length) {
    e.preventDefault();
    searchIndex = (searchIndex + 1) % searchItems.length;
    renderSearchResults();
  } else if (e.key === "ArrowUp" && searchItems.length) {
    e.preventDefault();
    searchIndex = (searchIndex - 1 + searchItems.length) % searchItems.length;
    renderSearchResults();
  } else if (e.key === "Enter" && searchItems[searchIndex]) {
    e.preventDefault();
    const target = searchItems[searchIndex];
    $("search-dialog").close();
    await chatAction("open", target.id);
  }
});

$("new-chat").onclick = async () => { await chatAction("new"); closeMobile(); $("question").focus(); };
$("brand-home").onclick = async e => { e.preventDefault(); if (!busy) { await chatAction("new"); closeMobile(); $("question").focus(); } };
$("back-home").onclick = async () => { await chatAction("new"); $("question").focus(); };
$("theme-toggle").onclick = () => mutate("preferences", { theme: state.theme === "dark" ? "light" : "dark" });
$("settings-nav").onclick = () => openSettings("AI providers");
$("workspace-settings").onclick = () => openSettings("AI providers");
$("model-button").onclick = () => openSettings("AI providers");
$("provider-top").onclick = () => openSettings("AI providers");
$("data-nav").onclick = () => openSources();
$("data-top").onclick = () => openSources("Connected");
$("attach").onclick = () => openSources("Upload files");
$("connect-welcome").onclick = () => openSources("Upload files");
$("open-sidebar").onclick = () => setSidebar(true);
$("collapse-sidebar").onclick = () => setSidebar(false);
$("scrim").onclick = () => setSidebar(false);
$("close-modal").onclick = () => $("modal").close();
$("close-search").onclick = () => $("search-dialog").close();
$("confirm-cancel").onclick = () => $("confirm").close();
$("confirm-close").onclick = () => $("confirm").close();

document.addEventListener("click", e => {
  if (activeMenu && !activeMenu.contains(e.target) && !e.target.closest("#mode-button") && !e.target.closest('[aria-label="Chat options"]')) {
    closeMenu();
  }
});

document.addEventListener("keydown", e => {
  if (e.key === "Escape") closeMenu();
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && !busy && state) {
    e.preventDefault();
    openSearchDialog();
  }
  if (e.altKey && e.key.toLowerCase() === "n" && !busy && state) {
    e.preventDefault();
    chatAction("new");
  }
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !$("modal").open && !$("confirm").open) {
    if (runLatestPendingSQL()) e.preventDefault();
  }
});

window.addEventListener("resize", () => {
  if (!isNarrow()) {
    $("app-shell").classList.remove("mobile-open");
    $("scrim").hidden = true;
  }
});

(async () => {
  try {
    state = await api("state");
    render(true);
  } catch {
    toast("Could not reach the local app. Restart the Python server and reload.");
    $("workspace-body").setAttribute("aria-busy", "false");
  }
})();
