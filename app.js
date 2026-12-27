/* ==========================================================================
   Antigravity Project Dashboard v1.5 — Interactive Client Logic
   ========================================================================== */

(function () {
  "use strict";

  const STATUS_META = {
    pending_on_me: { label: "Pending on Me", short: "Pending", marker: "!", markerClass: "marker-pending" },
    active: { label: "Active", short: "Active", marker: "●", markerClass: "marker-active" },
    blocked: { label: "Blocked", short: "Blocked", marker: "✕", markerClass: "marker-blocked" },
    paused: { label: "Paused", short: "Paused", marker: "Zzz", markerClass: "marker-paused" },
    done: { label: "Done", short: "Done", marker: "★", markerClass: "marker-done" },
  };

  const PRIORITY_RANK = { high: 0, medium: 1, low: 2 };
  const STATUS_RANK = { pending_on_me: 0, blocked: 1, active: 2, paused: 3, done: 4 };
  const ACCENT_SWATCHES = ["#8b5cf6", "#22d3ee", "#f59e0b", "#10b981", "#fb7185", "#60a5fa", "#f472b6", "#a3e635"];

  const GEMINI_PROMPT = [
    "During my morning update, check my Google Doc titled \"Antigravity Projects — Live Status\" ",
    "(and optionally https://robjay424.github.io/project-dashboard/briefing.md). ",
    "Summarize any Antigravity projects currently marked \"Pending on Me\" first with the exact action needed and how long they have been waiting, ",
    "then give a brief 1-line status recap for the remaining projects."
  ].join("");

  const state = {
    manifest: null,
    filter: "all",
    search: "",
    sort: "priority",
    view: "cards",
    expandedHistory: new Set(),
    toastTimer: null,
    sfxEnabled: false,
    audioCtx: null,
    questDraft: {
      name: "",
      slug: "",
      slugTouched: false,
      tagline: "",
      status: "pending_on_me",
      priority: "medium",
      action_needed: "",
      progress: 20,
      tags: "",
      summary: "",
      url: "",
      accent: "#8b5cf6",
      avatar: "assets/avatars/gallery/coffee-mug.png",
    },
  };

  const els = {
    faviconLink: document.getElementById("favicon-link"),
    statPending: document.getElementById("stat-pending-val"),
    statActive: document.getElementById("stat-active-val"),
    statTotal: document.getElementById("stat-total-val"),
    chipPendingBtn: document.getElementById("chip-pending-btn"),
    chipActiveBtn: document.getElementById("chip-active-btn"),
    chipTotalBtn: document.getElementById("chip-total-btn"),
    lastUpdated: document.getElementById("last-updated"),
    newQuestBtn: document.getElementById("new-quest-btn"),
    briefingBtn: document.getElementById("briefing-btn"),
    copyGeminiBtn: document.getElementById("copy-gemini-btn"),
    syncGithubBtn: document.getElementById("sync-github-btn"),
    githubSyncStatus: document.getElementById("github-sync-status"),
    spriteBoxBtn: document.getElementById("sprite-box-btn"),
    sfxToggle: document.getElementById("sfx-toggle"),
    sfxIcon: document.getElementById("sfx-icon"),
    themeToggle: document.getElementById("theme-toggle"),
    themeIcon: document.getElementById("theme-icon"),
    spotlight: document.getElementById("pending-spotlight"),
    spotlightCount: document.getElementById("spotlight-count"),
    spotlightList: document.getElementById("spotlight-list"),
    partyRoster: document.getElementById("party-roster"),
    controlsBar: document.getElementById("controls-bar"),
    filterPills: document.getElementById("filter-pills"),
    viewCardsBtn: document.getElementById("view-cards-btn"),
    viewActivityBtn: document.getElementById("view-activity-btn"),
    searchInput: document.getElementById("search-input"),
    sortWrap: document.getElementById("sort-wrap"),
    sortSelect: document.getElementById("sort-select"),
    cardsSection: document.getElementById("cards-section"),
    projectsGrid: document.getElementById("projects-grid"),
    activitySection: document.getElementById("activity-section"),
    activityCount: document.getElementById("activity-count"),
    activityList: document.getElementById("activity-list"),
    emptyState: document.getElementById("empty-state"),
    resetFiltersBtn: document.getElementById("reset-filters-btn"),
    spriteModal: document.getElementById("sprite-modal"),
    closeSpriteModal: document.getElementById("close-sprite-modal"),
    spriteGrid: document.getElementById("sprite-grid"),
    briefingModal: document.getElementById("briefing-modal"),
    closeBriefingModal: document.getElementById("close-briefing-modal"),
    briefingPreview: document.getElementById("briefing-preview"),
    copyBriefingTextBtn: document.getElementById("copy-briefing-text-btn"),
    copyGeminiModalBtn: document.getElementById("copy-gemini-modal-btn"),
    newQuestModal: document.getElementById("new-quest-modal"),
    closeNewQuestModal: document.getElementById("close-new-quest-modal"),
    qfName: document.getElementById("qf-name"),
    qfSlug: document.getElementById("qf-slug"),
    qfTagline: document.getElementById("qf-tagline"),
    qfStatus: document.getElementById("qf-status"),
    qfPriorityWrap: document.getElementById("qf-priority-wrap"),
    qfPriority: document.getElementById("qf-priority"),
    qfActionWrap: document.getElementById("qf-action-wrap"),
    qfAction: document.getElementById("qf-action"),
    qfProgress: document.getElementById("qf-progress"),
    qfProgressVal: document.getElementById("qf-progress-val"),
    qfTags: document.getElementById("qf-tags"),
    qfSummary: document.getElementById("qf-summary"),
    qfUrl: document.getElementById("qf-url"),
    qfSwatches: document.getElementById("qf-swatches"),
    qfSpritePicker: document.getElementById("qf-sprite-picker"),
    qfLivePreview: document.getElementById("qf-live-preview"),
    qfCopyPromptBtn: document.getElementById("qf-copy-prompt-btn"),
    qfCopyJsonBtn: document.getElementById("qf-copy-json-btn"),
    qfDownloadJsonBtn: document.getElementById("qf-download-json-btn"),
    qfGithubNewLink: document.getElementById("qf-github-new-link"),
    toast: document.getElementById("toast"),
  };

  /* --------------------------------------------------------------------------
     Utilities
     -------------------------------------------------------------------------- */

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.entries(attrs).forEach(([key, val]) => {
        if (val === undefined || val === null) return;
        if (key === "className") {
          node.className = val;
        } else if (key === "textContent") {
          node.textContent = val;
        } else if (key.startsWith("on") && typeof val === "function") {
          node.addEventListener(key.slice(2).toLowerCase(), val);
        } else {
          node.setAttribute(key, String(val));
        }
      });
    }
    if (Array.isArray(children)) {
      children.forEach((child) => {
        if (child === null || child === undefined) return;
        node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
      });
    }
    return node;
  }

  function hexToRgba(hex, alpha) {
    const clean = String(hex || "#8b5cf6").replace("#", "");
    const full = clean.length === 3 ? clean.split("").map((c) => c + c).join("") : clean;
    if (!/^[0-9a-fA-F]{6}$/.test(full)) return `rgba(139, 92, 246, ${alpha})`;
    const r = parseInt(full.slice(0, 2), 16);
    const g = parseInt(full.slice(2, 4), 16);
    const b = parseInt(full.slice(4, 6), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  function slugify(text) {
    return String(text || "")
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48);
  }

  function todayLocalIso() {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  }

  // Parse YYYY-MM-DD strictly as local calendar date to avoid timezone off-by-one
  function computeDaysSince(dateStr, fallbackDays) {
    if (!dateStr) return fallbackDays ?? null;
    const match = String(dateStr).trim().match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!match) return fallbackDays ?? null;
    const start = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return Math.max(0, Math.round((today.getTime() - start.getTime()) / 86400000));
  }

  function getLiveDaysPending(project) {
    const pend = project.pending_on_me || {};
    if (!pend.is_pending) return null;
    return computeDaysSince(pend.since, pend.days_pending);
  }

  function formatRelativeDate(isoStr) {
    if (!isoStr) return "unknown";
    const match = String(isoStr).match(/^(\d{4})-(\d{2})-(\d{2})$/);
    let diffDays;
    if (match) {
      diffDays = computeDaysSince(isoStr, 0);
    } else {
      const dt = new Date(isoStr);
      if (Number.isNaN(dt.getTime())) return String(isoStr).slice(0, 10);
      diffDays = Math.max(0, Math.floor((Date.now() - dt.getTime()) / 86400000));
    }
    if (diffDays <= 0) return "today";
    if (diffDays === 1) return "1d ago";
    if (diffDays < 30) return `${diffDays}d ago`;
    if (diffDays < 365) return `${Math.floor(diffDays / 30)}mo ago`;
    const years = Math.floor(diffDays / 365);
    return years === 1 ? "1y ago" : `${years}y ago`;
  }

  function formatWaiting(days) {
    if (days === null || days === undefined) return "";
    if (days === 0) return "since today";
    if (days === 1) return "waiting 1 day";
    return `waiting ${days} days`;
  }

  function playChime(type) {
    if (!state.sfxEnabled) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!state.audioCtx) state.audioCtx = new AudioCtx();
      const ctx = state.audioCtx;
      if (ctx.state === "suspended") ctx.resume();

      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "square";

      const notes =
        type === "copy" ? [523.25, 659.25] :
        type === "open" ? [392.0, 523.25] :
        [440.0];

      gain.gain.setValueAtTime(0.03, now);
      osc.frequency.setValueAtTime(notes[0], now);
      if (notes[1]) osc.frequency.setValueAtTime(notes[1], now + 0.055);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.14);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.15);
    } catch {}
  }

  function showToast(message) {
    els.toast.textContent = message;
    els.toast.hidden = false;
    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => {
      els.toast.hidden = true;
    }, 2600);
  }

  async function copyText(text, successMsg) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      playChime("copy");
      showToast(successMsg);
    } catch {
      showToast("Copy unavailable — select text manually.");
    }
  }

  /* --------------------------------------------------------------------------
     Theme, SFX & Dynamic Favicon Badge
     -------------------------------------------------------------------------- */

  function syncThemeIcon() {
    const theme = document.documentElement.getAttribute("data-theme") || "dark";
    els.themeIcon.textContent = theme === "dark" ? "☀" : "☾";
    els.themeToggle.title = theme === "dark" ? "Switch to Cozy Daylight (T)" : "Switch to Dark Arcade (T)";
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("ag-dashboard-theme", next);
    } catch {}
    syncThemeIcon();
    playChime("click");
  }

  function syncSfxUi() {
    els.sfxIcon.textContent = state.sfxEnabled ? "🔊" : "🔇";
    els.sfxToggle.setAttribute("aria-pressed", state.sfxEnabled ? "true" : "false");
    els.sfxToggle.classList.toggle("sfx-on", state.sfxEnabled);
    els.sfxToggle.title = state.sfxEnabled ? "Mute chiptune SFX" : "Enable chiptune SFX";
  }

  function toggleSfx() {
    state.sfxEnabled = !state.sfxEnabled;
    try {
      localStorage.setItem("ag-dashboard-sfx", state.sfxEnabled ? "on" : "off");
    } catch {}
    syncSfxUi();
    if (state.sfxEnabled) {
      playChime("copy");
      showToast("Retro SFX enabled!");
    } else {
      showToast("Retro SFX muted.");
    }
  }

  function updateFaviconBadge(pendingCount) {
    if (!pendingCount || pendingCount <= 0 || !els.faviconLink) return;
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      try {
        const canvas = document.createElement("canvas");
        canvas.width = 32;
        canvas.height = 32;
        const ctx = canvas.getContext("2d");
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(img, 0, 0, 32, 32);
        // Amber pixel badge in top-right corner
        ctx.fillStyle = "#161103";
        ctx.fillRect(19, 0, 13, 13);
        ctx.fillStyle = "#f59e0b";
        ctx.fillRect(20, 1, 11, 11);
        ctx.fillStyle = "#161103";
        ctx.fillRect(24, 2, 3, 5);
        ctx.fillRect(24, 8, 3, 3);
        els.faviconLink.href = canvas.toDataURL("image/png");
      } catch {}
    };
    img.src = "assets/avatars/project-dashboard.png";
  }

  /* --------------------------------------------------------------------------
     Navigation & Filtering
     -------------------------------------------------------------------------- */

  function setView(viewName) {
    state.view = viewName === "activity" ? "activity" : "cards";
    const isCards = state.view === "cards";
    els.viewCardsBtn.classList.toggle("active", isCards);
    els.viewCardsBtn.setAttribute("aria-pressed", String(isCards));
    els.viewActivityBtn.classList.toggle("active", !isCards);
    els.viewActivityBtn.setAttribute("aria-pressed", String(!isCards));
    els.sortWrap.hidden = !isCards;
    els.cardsSection.hidden = !isCards;
    els.activitySection.hidden = isCards;
    if (isCards) {
      renderProjectsGrid();
    } else {
      renderActivityLog();
    }
  }

  function applyQuickFilter(filterKey) {
    state.filter = filterKey;
    state.search = "";
    els.searchInput.value = "";
    renderFilterPills();
    setView("cards");
    playChime("click");
    els.controlsBar.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function jumpToProject(projectId) {
    const targetExists = (state.manifest.projects || []).some((p) => p.id === projectId);
    if (!targetExists) return;
    if (state.filter !== "all" || state.search.trim() !== "") {
      state.filter = "all";
      state.search = "";
      els.searchInput.value = "";
      renderFilterPills();
    }
    if (state.view !== "cards") {
      setView("cards");
    } else {
      renderProjectsGrid();
    }
    try {
      history.replaceState(null, "", `#project=${encodeURIComponent(projectId)}`);
    } catch {}
    const card = document.getElementById(`project-card-${projectId}`);
    if (!card) return;
    card.scrollIntoView({ behavior: "smooth", block: "center" });
    card.classList.remove("pulse-highlight");
    void card.offsetWidth;
    card.classList.add("pulse-highlight");
    playChime("click");
  }

  function checkDeepLinkHash() {
    const raw = window.location.hash || "";
    const match = raw.match(/^#project=([a-zA-Z0-9\-_]+)$/);
    if (match && state.manifest) {
      setTimeout(() => jumpToProject(decodeURIComponent(match[1])), 80);
    }
  }

  function matchesFilterAndSearch(p) {
    if (state.filter === "pending_on_me") {
      if (!p.pending_on_me || !p.pending_on_me.is_pending) return false;
    } else if (state.filter !== "all" && p.status !== state.filter) {
      return false;
    }
    const q = state.search.trim().toLowerCase().replace(/^#/, "");
    if (!q) return true;
    const haystack = [
      p.name,
      p.tagline,
      p.summary,
      ...(p.tags || []).map((t) => `#${t} ${t}`),
      p.pending_on_me ? p.pending_on_me.action_needed : "",
      ...(p.history || []).map((h) => `${h.date} ${h.title} ${h.note}`),
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(q);
  }

  function getFilteredAndSortedProjects() {
    const filtered = (state.manifest.projects || []).filter(matchesFilterAndSearch);
    filtered.sort((a, b) => {
      if (state.sort === "name") return a.name.localeCompare(b.name);
      if (state.sort === "updated") return String(b.updated_at).localeCompare(String(a.updated_at));
      if (state.sort === "progress") return (b.progress ?? -1) - (a.progress ?? -1);
      // Default: Priority / Pending (live days waiting tie-breaker)
      const ap = a.pending_on_me && a.pending_on_me.is_pending ? 0 : 1;
      const bp = b.pending_on_me && b.pending_on_me.is_pending ? 0 : 1;
      if (ap !== bp) return ap - bp;
      const as = STATUS_RANK[a.status] ?? 9;
      const bs = STATUS_RANK[b.status] ?? 9;
      if (as !== bs) return as - bs;
      if (ap === 0) {
        const apr = PRIORITY_RANK[a.pending_on_me.priority] ?? 9;
        const bpr = PRIORITY_RANK[b.pending_on_me.priority] ?? 9;
        if (apr !== bpr) return apr - bpr;
        return (getLiveDaysPending(b) ?? 0) - (getLiveDaysPending(a) ?? 0);
      }
      return String(b.updated_at).localeCompare(String(a.updated_at));
    });
    return filtered;
  }

  /* --------------------------------------------------------------------------
     Renderers
     -------------------------------------------------------------------------- */

  function renderHeader() {
    const counts = state.manifest.counts || {};
    els.statPending.textContent = counts.pending_on_me ?? 0;
    els.statActive.textContent = counts.active ?? 0;
    els.statTotal.textContent = counts.total ?? 0;
    updateFaviconBadge(counts.pending_on_me ?? 0);

    const genDate = state.manifest.generated_at ? new Date(state.manifest.generated_at) : null;
    if (genDate && !Number.isNaN(genDate.getTime())) {
      const dateStr = state.manifest.generated_at.slice(0, 10);
      els.lastUpdated.textContent = `Last synced: ${dateStr} (${formatRelativeDate(state.manifest.generated_at)})`;
    } else {
      els.lastUpdated.textContent = "Last synced: just now";
    }
  }

  function renderSpotlight() {
    const pending = (state.manifest.projects || []).filter(
      (p) => p.pending_on_me && p.pending_on_me.is_pending
    );
    if (pending.length === 0) {
      els.spotlight.hidden = true;
      return;
    }

    pending.sort((a, b) => {
      const apr = PRIORITY_RANK[a.pending_on_me.priority] ?? 9;
      const bpr = PRIORITY_RANK[b.pending_on_me.priority] ?? 9;
      if (apr !== bpr) return apr - bpr;
      return (getLiveDaysPending(b) ?? 0) - (getLiveDaysPending(a) ?? 0);
    });

    els.spotlight.hidden = false;
    els.spotlightCount.textContent = `${pending.length} WAITING`;
    els.spotlightList.innerHTML = "";

    pending.forEach((p) => {
      const pend = p.pending_on_me;
      const prio = (pend.priority || "low").toLowerCase();
      const waitingTxt = formatWaiting(getLiveDaysPending(p));

      const item = el(
        "button",
        {
          type: "button",
          className: "spotlight-item",
          onClick: () => jumpToProject(p.id),
        },
        [
          el("span", { className: "spotlight-sprite-wrap" }, [
            el("img", {
              src: p.avatar,
              alt: `${p.name} pixel avatar`,
              className: "pixel-art spotlight-sprite",
              width: 44,
              height: 44,
            }),
          ]),
          el("span", { className: "spotlight-copy" }, [
            el("span", { className: "spotlight-item-top" }, [
              el("span", { className: "spotlight-name", textContent: p.name }),
              el("span", { className: `prio-badge prio-${prio}`, textContent: prio }),
              waitingTxt ? el("span", { className: "spotlight-waiting", textContent: waitingTxt }) : null,
            ]),
            el("p", {
              className: "spotlight-action",
              textContent: pend.action_needed || "Needs your review or next decision.",
            }),
          ]),
        ]
      );
      els.spotlightList.appendChild(item);
    });
  }

  function renderRoster() {
    els.partyRoster.innerHTML = "";
    (state.manifest.projects || []).forEach((p) => {
      const meta = STATUS_META[p.status] || STATUS_META.active;
      const isPending = p.pending_on_me && p.pending_on_me.is_pending;
      const markerText = isPending ? "!" : meta.marker;
      const markerClass = isPending ? "marker-pending" : meta.markerClass;

      const tile = el(
        "button",
        {
          type: "button",
          className: `roster-tile status-${p.status}`,
          role: "listitem",
          title: `${p.name} — ${meta.label}`,
          onClick: () => jumpToProject(p.id),
        },
        [
          el("span", { className: "roster-avatar-frame" }, [
            el("span", {
              className: `status-marker ${markerClass}`,
              textContent: markerText,
              "aria-hidden": "true",
            }),
            el("img", {
              src: p.avatar,
              alt: `${p.name} avatar`,
              className: "pixel-art roster-sprite",
              width: 60,
              height: 60,
            }),
          ]),
          el("span", { className: "roster-name", textContent: p.name }),
        ]
      );
      tile.style.setProperty("--tile-accent", p.accent || "#8b5cf6");
      els.partyRoster.appendChild(tile);
    });
  }

  function renderFilterPills() {
    const counts = state.manifest.counts || {};
    const specs = [
      { key: "all", label: "All", count: counts.total ?? 0 },
      { key: "pending_on_me", label: "! Pending on Me", count: counts.pending_on_me ?? 0 },
      { key: "active", label: "Active", count: counts.active ?? 0 },
      { key: "blocked", label: "Blocked", count: counts.blocked ?? 0 },
      { key: "paused", label: "Paused", count: counts.paused ?? 0 },
      { key: "done", label: "Done", count: counts.done ?? 0 },
    ];

    els.filterPills.innerHTML = "";
    specs.forEach((spec) => {
      const btn = el(
        "button",
        {
          type: "button",
          className: `filter-pill${state.filter === spec.key ? " active" : ""}`,
          "data-filter": spec.key,
          "aria-pressed": state.filter === spec.key ? "true" : "false",
          onClick: () => {
            state.filter = spec.key;
            renderFilterPills();
            if (state.view === "cards") renderProjectsGrid();
            else renderActivityLog();
            playChime("click");
          },
        },
        [
          el("span", { textContent: spec.label }),
          el("span", { className: "pill-count", textContent: String(spec.count) }),
        ]
      );
      els.filterPills.appendChild(btn);
    });
  }

  function buildProgressBar(progress) {
    if (progress === null || progress === undefined) return null;
    const clamped = Math.max(0, Math.min(100, Math.round(progress)));
    const filledBlocks = Math.round(clamped / 10);
    const segs = [];
    for (let i = 0; i < 10; i++) {
      segs.push(el("span", { className: `pixel-seg${i < filledBlocks ? " filled" : ""}` }));
    }
    return el("div", { className: "progress-row", "aria-label": `Progress ${clamped}%` }, [
      el("div", { className: "pixel-bar" }, segs),
      el("span", { className: "progress-label", textContent: `${clamped}%` }),
    ]);
  }

  function buildProjectCard(p, options) {
    const opts = options || {};
    const isPreview = Boolean(opts.preview);
    const meta = STATUS_META[p.status] || STATUS_META.active;
    const pend = p.pending_on_me || {};
    const isPending = Boolean(pend.is_pending);
    const history = Array.isArray(p.history) ? p.history : [];
    const isExpanded = state.expandedHistory.has(p.id);
    const visibleHistory = isExpanded ? history : history.slice(0, 2);
    const hiddenCount = history.length - visibleHistory.length;

    const markerText = isPending ? "!" : meta.marker;
    const markerClass = isPending ? "marker-pending" : meta.markerClass;

    const cardChildren = [
      el("div", { className: "card-top" }, [
        el("div", { className: "mascot-stage" }, [
          el("span", { className: `status-marker ${markerClass}`, textContent: markerText, "aria-hidden": "true" }),
          el("img", {
            src: p.avatar,
            alt: `${p.name} 32-bit pixel avatar`,
            className: "pixel-art mascot-sprite",
            width: 92,
            height: 92,
          }),
          el("span", { className: "mascot-pedestal", "aria-hidden": "true" }),
        ]),
        el("div", { className: "card-meta" }, [
          el("div", { className: "card-badges" }, [
            el("span", { className: `status-pill pill-${p.status}`, textContent: meta.label }),
            el("span", {
              className: "updated-rel",
              title: `Updated ${p.updated_at || todayLocalIso()}`,
              textContent: isPreview ? "preview" : formatRelativeDate(p.updated_at),
            }),
          ]),
          el("h3", { className: "card-title", textContent: p.name || "Untitled Quest" }),
          p.tagline ? el("p", { className: "card-tagline", textContent: p.tagline }) : null,
          buildProgressBar(p.progress),
        ]),
      ]),
    ];

    if (isPending) {
      const waitStr = isPreview ? "since today" : formatWaiting(getLiveDaysPending(p));
      cardChildren.push(
        el("div", { className: "your-turn-box" }, [
          el("div", { className: "your-turn-head" }, [
            el("span", { className: "your-turn-label", textContent: "! YOUR TURN" }),
            waitStr ? el("span", { className: "your-turn-wait", textContent: waitStr }) : null,
          ]),
          el("p", {
            className: "your-turn-text",
            textContent: pend.action_needed || "Waiting on your next decision.",
          }),
        ])
      );
    }

    cardChildren.push(el("p", { className: "card-summary", textContent: p.summary || "Describe what this quest is about." }));

    if (Array.isArray(p.tags) && p.tags.length > 0) {
      cardChildren.push(
        el(
          "div",
          { className: "tag-row" },
          p.tags.map((tag) =>
            el("button", {
              type: "button",
              className: "tag-pill",
              textContent: `#${tag}`,
              title: isPreview ? `#${tag}` : `Filter by #${tag}`,
              onClick: isPreview
                ? null
                : () => {
                    state.search = `#${tag}`;
                    els.searchInput.value = `#${tag}`;
                    renderProjectsGrid();
                    playChime("click");
                  },
            })
          )
        )
      );
    }

    if (!isPreview) {
      const linkEls = (p.links || []).map((lk) =>
        el(
          "a",
          { className: "link-btn", href: lk.url, target: "_blank", rel: "noopener" },
          [el("span", { textContent: lk.label }), el("span", { textContent: "↗", "aria-hidden": "true" })]
        )
      );
      linkEls.push(
        el("button", {
          type: "button",
          className: "link-btn link-btn-muted",
          textContent: "✎ Copy Update Prompt",
          title: `Copy an Antigravity prompt to update ${p.name}`,
          onClick: () => {
            const prompt =
              `Update "${p.name}" (file: data/projects/${p.id}.json) on my Antigravity Project Dashboard ` +
              `(RobJay424/project-dashboard, follow docs/skills/update-project-dashboard/SKILL.md): ` +
              `update status/progress/history, rebuild with python3 scripts/build.py, merge PR, ` +
              `and run python3 scripts/sync_gdoc.py --find-by-title.`;
            copyText(prompt, `Copied update prompt for ${p.name}!`);
          },
        })
      );
      cardChildren.push(el("div", { className: "card-links" }, linkEls));

      const historyChildren = [
        el("div", { className: "history-header" }, [
          el("span", { className: "history-label", textContent: `HISTORY (${history.length})` }),
        ]),
      ];

      if (visibleHistory.length > 0) {
        historyChildren.push(
          el(
            "ul",
            { className: "timeline" },
            visibleHistory.map((h) =>
              el("li", { className: "timeline-item" }, [
                el("div", { className: "timeline-top" }, [
                  el("span", { className: "timeline-date", textContent: h.date }),
                  h._live ? el("span", { className: "live-badge pixel-font", textContent: "LIVE" }) : null,
                  el("span", { className: "timeline-title", textContent: h.title }),
                ]),
                h.note ? el("p", { className: "timeline-note", textContent: h.note }) : null,
              ])
            )
          )
        );
      } else {
        historyChildren.push(el("p", { className: "timeline-note", textContent: "No history entries yet." }));
      }

      if (history.length > 2) {
        historyChildren.push(
          el("button", {
            type: "button",
            className: "history-toggle",
            textContent: isExpanded ? "Hide older updates" : `Show ${hiddenCount} older update${hiddenCount === 1 ? "" : "s"}`,
            onClick: () => {
              if (state.expandedHistory.has(p.id)) state.expandedHistory.delete(p.id);
              else state.expandedHistory.add(p.id);
              renderProjectsGrid();
              playChime("click");
            },
          })
        );
      }

      cardChildren.push(el("div", { className: "history-block" }, historyChildren));
    }

    const card = el(
      isPreview ? "div" : "article",
      {
        id: isPreview ? undefined : `project-card-${p.id}`,
        className: `project-card pixel-panel status-${p.status}${isPending ? " is-pending" : ""}`,
      },
      cardChildren
    );
    card.style.setProperty("--card-accent", p.accent || "#8b5cf6");
    card.style.setProperty("--card-accent-soft", hexToRgba(p.accent || "#8b5cf6", 0.30));
    return card;
  }

  function renderProjectsGrid() {
    const items = getFilteredAndSortedProjects();
    els.projectsGrid.innerHTML = "";
    if (items.length === 0) {
      els.emptyState.hidden = false;
      return;
    }
    els.emptyState.hidden = true;
    items.forEach((p) => els.projectsGrid.appendChild(buildProjectCard(p)));
  }

  function renderActivityLog() {
    const projectsById = new Map((state.manifest.projects || []).map((p) => [p.id, p]));
    let events = Array.isArray(state.manifest.activity_log) ? state.manifest.activity_log : [];
    if (events.length === 0) {
      events = [];
      (state.manifest.projects || []).forEach((p) => {
        (p.history || []).forEach((h) => {
          events.push({
            date: h.date,
            title: h.title,
            note: h.note,
            project_id: p.id,
            project_name: p.name,
            project_avatar: p.avatar,
            project_accent: p.accent,
            project_status: p.status,
          });
        });
      });
      events.sort((a, b) => String(b.date).localeCompare(String(a.date)));
    }

    const q = state.search.trim().toLowerCase().replace(/^#/, "");
    const filtered = events.filter((ev) => {
      const p = projectsById.get(ev.project_id);
      if (state.filter === "pending_on_me") {
        if (!p || !p.pending_on_me || !p.pending_on_me.is_pending) return false;
      } else if (state.filter !== "all" && ev.project_status !== state.filter) {
        return false;
      }
      if (!q) return true;
      const hay = [ev.date, ev.title, ev.note, ev.project_name, ...(p ? p.tags || [] : [])]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });

    els.activityCount.textContent = `${filtered.length} EVENT${filtered.length === 1 ? "" : "S"}`;
    els.activityList.innerHTML = "";
    if (filtered.length === 0) {
      els.emptyState.hidden = false;
      return;
    }
    els.emptyState.hidden = true;

    filtered.forEach((ev) => {
      const row = el(
        "button",
        {
          type: "button",
          className: "activity-item",
          title: `Jump to ${ev.project_name}`,
          onClick: () => jumpToProject(ev.project_id),
        },
        [
          el("img", {
            src: ev.project_avatar,
            alt: `${ev.project_name} avatar`,
            className: "pixel-art activity-sprite",
            width: 40,
            height: 40,
          }),
          el("div", { className: "activity-copy" }, [
            el("div", { className: "activity-top" }, [
              el("span", { className: "activity-project", textContent: ev.project_name }),
              el("span", { className: "activity-date", textContent: ev.date }),
            ]),
            el("p", { className: "activity-title" }, [
              ev._live ? el("span", { className: "live-badge pixel-font", textContent: "LIVE" }) : null,
              ev._live ? document.createTextNode(" ") : null,
              document.createTextNode(ev.title),
            ]),
            ev.note ? el("p", { className: "activity-note", textContent: ev.note }) : null,
          ]),
        ]
      );
      row.style.setProperty("--event-accent", ev.project_accent || "#8b5cf6");
      els.activityList.appendChild(el("li", null, [row]));
    });
  }

  /* --------------------------------------------------------------------------
     Sprite Box Modal
     -------------------------------------------------------------------------- */

  function renderSpriteGallery() {
    const gallery = state.manifest.avatar_gallery || [];
    els.spriteGrid.innerHTML = "";
    gallery.forEach((sprite) => {
      const usedBy = Array.isArray(sprite.used_by) ? sprite.used_by : [];
      const inUse = sprite.in_use !== undefined ? sprite.in_use : sprite.category === "active";
      const tagLabel = inUse ? `IN USE · ${usedBy[0] || "Assigned"}` : "AVAILABLE";

      els.spriteGrid.appendChild(
        el("div", { className: "sprite-card" }, [
          el(
            "button",
            {
              type: "button",
              className: "sprite-pick-btn",
              title: `Click to copy ${sprite.path}`,
              onClick: () => copyText(sprite.path, `Copied ${sprite.path}`),
            },
            [
              el("img", {
                src: sprite.path,
                alt: `${sprite.name} 32x32 pixel avatar`,
                className: "pixel-art",
                width: 90,
                height: 90,
              }),
              el("span", { className: "sprite-card-name", textContent: sprite.name }),
              el("span", { className: `sprite-card-tag${inUse ? " is-used" : ""}`, textContent: tagLabel }),
              el("span", { className: "sprite-card-path", textContent: sprite.path }),
            ]
          ),
          el("button", {
            type: "button",
            className: "sprite-use-btn",
            textContent: "+ Use in New Quest",
            onClick: () => {
              state.questDraft.avatar = sprite.path;
              closeAllModals(true);
              openNewQuestModal();
            },
          }),
        ])
      );
    });
  }

  /* --------------------------------------------------------------------------
     Morning Briefing Modal
     -------------------------------------------------------------------------- */

  function buildBriefingPlainText() {
    const projects = state.manifest.projects || [];
    const pending = projects.filter((p) => p.pending_on_me && p.pending_on_me.is_pending);
    const lines = [
      `Antigravity Project Dashboard — Morning Briefing (${todayLocalIso()})`,
      `Total: ${projects.length} | Pending on You: ${pending.length}`,
      "",
      "PENDING ON YOU:",
    ];
    if (pending.length === 0) {
      lines.push("- All clear! Nothing pending on you.");
    } else {
      pending.forEach((p) => {
        const w = formatWaiting(getLiveDaysPending(p));
        lines.push(`- [${(p.pending_on_me.priority || "low").toUpperCase()}] ${p.name} (${w}): ${p.pending_on_me.action_needed}`);
      });
    }
    lines.push("", "PROJECT RECAP:");
    projects.forEach((p) => {
      const prog = p.progress !== null && p.progress !== undefined ? ` · ${p.progress}%` : "";
      lines.push(`- ${p.name} (${p.status_label}${prog}): ${p.summary}`);
    });
    return lines.join("\n");
  }

  function renderBriefingModal() {
    const projects = state.manifest.projects || [];
    const pending = projects.filter((p) => p.pending_on_me && p.pending_on_me.is_pending);
    els.briefingPreview.innerHTML = "";

    const pendingUl = pending.length
      ? el(
          "ul",
          null,
          pending.map((p) => {
            const w = formatWaiting(getLiveDaysPending(p));
            return el("li", null, [
              el("strong", { textContent: `[${(p.pending_on_me.priority || "low").toUpperCase()}] ${p.name} (${w}): ` }),
              document.createTextNode(p.pending_on_me.action_needed || "Review project status."),
            ]);
          })
        )
      : el("p", { className: "timeline-note", textContent: "All clear! Nothing is currently pending on you." });

    const recapUl = el(
      "ul",
      null,
      projects.map((p) => {
        const prog = p.progress !== null && p.progress !== undefined ? ` · ${p.progress}%` : "";
        return el("li", null, [
          el("strong", { textContent: `${p.name} (${p.status_label}${prog}): ` }),
          document.createTextNode(p.summary),
        ]);
      })
    );

    els.briefingPreview.appendChild(
      el("div", { className: "briefing-block" }, [
        el("h3", { textContent: `Pending on You (${pending.length})` }),
        pendingUl,
      ])
    );
    els.briefingPreview.appendChild(
      el("div", { className: "briefing-block" }, [
        el("h3", { textContent: `All Quests Recap (${projects.length})` }),
        recapUl,
      ])
    );
  }

  /* --------------------------------------------------------------------------
     New Quest Builder Modal
     -------------------------------------------------------------------------- */

  function buildDraftProjectJson() {
    const d = state.questDraft;
    const slug = slugify(d.slug || d.name) || "new-quest";
    const isPending = d.status === "pending_on_me";
    const tags = String(d.tags || "")
      .split(",")
      .map((t) => slugify(t))
      .filter(Boolean);
    const links = d.url.trim() ? [{ label: "GitHub Repo", url: d.url.trim() }] : [];
    const today = todayLocalIso();

    return {
      id: slug,
      name: d.name.trim() || "New Quest",
      tagline: d.tagline.trim() || "A new Antigravity quest",
      avatar: d.avatar || "assets/avatars/gallery/coffee-mug.png",
      accent: d.accent || "#8b5cf6",
      status: d.status,
      progress: Number(d.progress),
      tags,
      pending_on_me: {
        is_pending: isPending,
        action_needed: isPending ? d.action_needed.trim() || "Define the first milestone" : "",
        since: isPending ? today : null,
        priority: isPending ? d.priority : "low",
      },
      summary: d.summary.trim() || "Project initialized and ready to track.",
      links,
      history: [
        {
          date: today,
          title: "Quest added to dashboard",
          note: "Created via the dashboard Quest Forge builder.",
        },
      ],
      updated_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    };
  }

  function renderQuestForgePickers() {
    els.qfSwatches.innerHTML = "";
    ACCENT_SWATCHES.forEach((hex) => {
      const btn = el("button", {
        type: "button",
        className: `swatch-btn${state.questDraft.accent === hex ? " selected" : ""}`,
        title: hex,
        "aria-label": `Accent color ${hex}`,
        onClick: () => {
          state.questDraft.accent = hex;
          renderQuestForgePickers();
          renderQuestLivePreview();
          playChime("click");
        },
      });
      btn.style.background = hex;
      els.qfSwatches.appendChild(btn);
    });

    els.qfSpritePicker.innerHTML = "";
    (state.manifest.avatar_gallery || []).forEach((sp) => {
      els.qfSpritePicker.appendChild(
        el(
          "button",
          {
            type: "button",
            className: `picker-sprite${state.questDraft.avatar === sp.path ? " selected" : ""}`,
            title: sp.name,
            "aria-label": `Pick sprite ${sp.name}`,
            onClick: () => {
              state.questDraft.avatar = sp.path;
              renderQuestForgePickers();
              renderQuestLivePreview();
              playChime("click");
            },
          },
          [
            el("img", {
              src: sp.path,
              alt: sp.name,
              className: "pixel-art",
              width: 44,
              height: 44,
            }),
          ]
        )
      );
    });
  }

  function syncQuestPendingVisibility() {
    const isPending = state.questDraft.status === "pending_on_me";
    els.qfPriorityWrap.style.opacity = isPending ? "1" : "0.45";
    els.qfPriority.disabled = !isPending;
    els.qfActionWrap.style.display = isPending ? "flex" : "none";
  }

  function renderQuestLivePreview() {
    const draftObj = buildDraftProjectJson();
    els.qfLivePreview.innerHTML = "";
    els.qfLivePreview.appendChild(buildProjectCard(draftObj, { preview: true }));
    els.qfGithubNewLink.href =
      `https://github.com/RobJay424/project-dashboard/new/main/data/projects?filename=${encodeURIComponent(draftObj.id + ".json")}`;
  }

  function openNewQuestModal() {
    els.qfName.value = state.questDraft.name;
    els.qfSlug.value = state.questDraft.slug;
    els.qfTagline.value = state.questDraft.tagline;
    els.qfStatus.value = state.questDraft.status;
    els.qfPriority.value = state.questDraft.priority;
    els.qfAction.value = state.questDraft.action_needed;
    els.qfProgress.value = String(state.questDraft.progress);
    els.qfProgressVal.textContent = `${state.questDraft.progress}%`;
    els.qfTags.value = state.questDraft.tags;
    els.qfSummary.value = state.questDraft.summary;
    els.qfUrl.value = state.questDraft.url;
    syncQuestPendingVisibility();
    renderQuestForgePickers();
    renderQuestLivePreview();
    els.newQuestModal.hidden = false;
    els.qfName.focus();
    playChime("open");
  }

  function openSpriteModal() {
    renderSpriteGallery();
    els.spriteModal.hidden = false;
    els.closeSpriteModal.focus();
    playChime("open");
  }

  function openBriefingModal() {
    renderBriefingModal();
    els.briefingModal.hidden = false;
    els.closeBriefingModal.focus();
    playChime("open");
  }

  function closeAllModals(silent) {
    els.spriteModal.hidden = true;
    els.briefingModal.hidden = true;
    els.newQuestModal.hidden = true;
    if (!silent) playChime("click");
  }

  function downloadDraftJson() {
    const obj = buildDraftProjectJson();
    const blob = new Blob([JSON.stringify(obj, null, 2) + "\n"], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${obj.id}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    playChime("copy");
    showToast(`Downloaded ${obj.id}.json`);
  }

  /* --------------------------------------------------------------------------
     Event Wiring
     -------------------------------------------------------------------------- */

  function bindEvents() {
    els.chipPendingBtn.addEventListener("click", () => applyQuickFilter("pending_on_me"));
    els.chipActiveBtn.addEventListener("click", () => applyQuickFilter("active"));
    els.chipTotalBtn.addEventListener("click", () => applyQuickFilter("all"));

    els.newQuestBtn.addEventListener("click", openNewQuestModal);
    els.briefingBtn.addEventListener("click", openBriefingModal);
    els.spriteBoxBtn.addEventListener("click", openSpriteModal);
    els.copyGeminiBtn.addEventListener("click", () => copyText(GEMINI_PROMPT, "Gemini morning prompt copied!"));
    els.syncGithubBtn.addEventListener("click", () => syncLiveGitHub(true));
    els.copyGeminiModalBtn.addEventListener("click", () => copyText(GEMINI_PROMPT, "Gemini morning prompt copied!"));
    els.copyBriefingTextBtn.addEventListener("click", () => copyText(buildBriefingPlainText(), "Morning briefing copied!"));
    els.sfxToggle.addEventListener("click", toggleSfx);
    els.themeToggle.addEventListener("click", toggleTheme);

    els.closeSpriteModal.addEventListener("click", () => closeAllModals());
    els.closeBriefingModal.addEventListener("click", () => closeAllModals());
    els.closeNewQuestModal.addEventListener("click", () => closeAllModals());

    [els.spriteModal, els.briefingModal, els.newQuestModal].forEach((backdrop) => {
      backdrop.addEventListener("click", (ev) => {
        if (ev.target === backdrop) closeAllModals();
      });
    });

    els.viewCardsBtn.addEventListener("click", () => {
      setView("cards");
      playChime("click");
    });
    els.viewActivityBtn.addEventListener("click", () => {
      setView("activity");
      playChime("click");
    });

    els.searchInput.addEventListener("input", (ev) => {
      state.search = ev.target.value;
      if (state.view === "cards") renderProjectsGrid();
      else renderActivityLog();
    });
    els.sortSelect.addEventListener("change", (ev) => {
      state.sort = ev.target.value;
      renderProjectsGrid();
    });
    els.resetFiltersBtn.addEventListener("click", () => applyQuickFilter("all"));

    // New Quest Forge live inputs
    els.qfName.addEventListener("input", (ev) => {
      state.questDraft.name = ev.target.value;
      if (!state.questDraft.slugTouched) {
        state.questDraft.slug = slugify(ev.target.value);
        els.qfSlug.value = state.questDraft.slug;
      }
      renderQuestLivePreview();
    });
    els.qfSlug.addEventListener("input", (ev) => {
      state.questDraft.slugTouched = ev.target.value.trim().length > 0;
      state.questDraft.slug = slugify(ev.target.value);
      renderQuestLivePreview();
    });
    els.qfTagline.addEventListener("input", (ev) => {
      state.questDraft.tagline = ev.target.value;
      renderQuestLivePreview();
    });
    els.qfStatus.addEventListener("change", (ev) => {
      state.questDraft.status = ev.target.value;
      syncQuestPendingVisibility();
      renderQuestLivePreview();
    });
    els.qfPriority.addEventListener("change", (ev) => {
      state.questDraft.priority = ev.target.value;
      renderQuestLivePreview();
    });
    els.qfAction.addEventListener("input", (ev) => {
      state.questDraft.action_needed = ev.target.value;
      renderQuestLivePreview();
    });
    els.qfProgress.addEventListener("input", (ev) => {
      state.questDraft.progress = Number(ev.target.value);
      els.qfProgressVal.textContent = `${state.questDraft.progress}%`;
      renderQuestLivePreview();
    });
    els.qfTags.addEventListener("input", (ev) => {
      state.questDraft.tags = ev.target.value;
      renderQuestLivePreview();
    });
    els.qfSummary.addEventListener("input", (ev) => {
      state.questDraft.summary = ev.target.value;
      renderQuestLivePreview();
    });
    els.qfUrl.addEventListener("input", (ev) => {
      state.questDraft.url = ev.target.value;
      renderQuestLivePreview();
    });

    els.qfCopyJsonBtn.addEventListener("click", () => {
      const obj = buildDraftProjectJson();
      copyText(JSON.stringify(obj, null, 2) + "\n", `Copied JSON for ${obj.id}.json!`);
    });
    els.qfCopyPromptBtn.addEventListener("click", () => {
      const obj = buildDraftProjectJson();
      const prompt =
        `Add this project to my Antigravity Project Dashboard (RobJay424/project-dashboard, ` +
        `follow docs/skills/update-project-dashboard/SKILL.md) as data/projects/${obj.id}.json, ` +
        `rebuild with python3 scripts/build.py, open and merge a PR, and sync my Google Doc ` +
        `with python3 scripts/sync_gdoc.py --find-by-title:\n\n\`\`\`json\n` +
        JSON.stringify(obj, null, 2) + `\n\`\`\``;
      copyText(prompt, "Antigravity prompt copied!");
    });
    els.qfDownloadJsonBtn.addEventListener("click", downloadDraftJson);

    // Keyboard shortcuts
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        if (!els.spriteModal.hidden || !els.briefingModal.hidden || !els.newQuestModal.hidden) {
          closeAllModals();
        }
        return;
      }
      const tag = (ev.target && ev.target.tagName) || "";
      const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (ev.target && ev.target.isContentEditable);
      if (typing || ev.metaKey || ev.ctrlKey || ev.altKey) return;

      if (ev.key === "/") {
        ev.preventDefault();
        els.searchInput.focus();
      } else if (ev.key.toLowerCase() === "t") {
        toggleTheme();
      } else if (ev.key.toLowerCase() === "n") {
        ev.preventDefault();
        openNewQuestModal();
      } else if (ev.key.toLowerCase() === "b") {
        ev.preventDefault();
        openBriefingModal();
      }
    });

    window.addEventListener("hashchange", checkDeepLinkHash);
  }

  async function loadManifest() {
    try {
      const resp = await fetch(`data/manifest.json?_=${Date.now()}`, { cache: "no-store" });
      if (resp.ok) return await resp.json();
    } catch {}
    if (window.__DASHBOARD_MANIFEST__) return window.__DASHBOARD_MANIFEST__;
    throw new Error("Could not load data/manifest.json or inline snapshot.");
  }

  function inferGithubRepo(project) {
    if (project.github_repo && /^[^/\s]+\/[^/\s]+$/.test(project.github_repo)) {
      return project.github_repo;
    }
    for (const lk of project.links || []) {
      const m = String(lk.url || "").trim().match(/^https?:\/\/github\.com\/([^/]+\/[^/#?]+?)(?:\.git)?\/?$/i);
      if (m) return m[1];
    }
    return null;
  }

  function historyContainsSha(history, sha7) {
    const low = String(sha7 || "").toLowerCase();
    if (!low) return false;
    return (history || []).some((h) => `${h.title || ""} ${h.note || ""}`.toLowerCase().includes(low));
  }

  async function fetchRepoCommitsLive(fullRepo, forceRefresh) {
    const cacheKey = `ag-gh-cache-v1:${fullRepo}`;
    const ttlMs = 5 * 60 * 1000;
    if (!forceRefresh) {
      try {
        const cached = JSON.parse(sessionStorage.getItem(cacheKey) || "null");
        if (cached && Date.now() - cached.ts < ttlMs && Array.isArray(cached.commits)) {
          return cached.commits;
        }
      } catch {}
    }
    const resp = await fetch(`https://api.github.com/repos/${fullRepo}/commits?per_page=8`, {
      headers: { Accept: "application/vnd.github+json" },
      cache: "no-store",
    });
    if (!resp.ok) return null;
    const commits = await resp.json();
    if (!Array.isArray(commits)) return null;
    try {
      sessionStorage.setItem(cacheKey, JSON.stringify({ ts: Date.now(), commits }));
    } catch {}
    return commits;
  }

  function setSyncStatus(text, isError) {
    if (!els.githubSyncStatus) return;
    if (!text) {
      els.githubSyncStatus.hidden = true;
      return;
    }
    els.githubSyncStatus.textContent = text;
    els.githubSyncStatus.classList.toggle("is-error", Boolean(isError));
    els.githubSyncStatus.hidden = false;
  }

  async function syncLiveGitHub(forceRefresh) {
    if (!state.manifest || !Array.isArray(state.manifest.projects)) return;
    if (els.syncGithubBtn) {
      els.syncGithubBtn.classList.add("is-syncing");
      els.syncGithubBtn.disabled = true;
    }

    let addedTotal = 0;
    let checkedRepos = 0;
    let hadError = false;

    try {
      const results = await Promise.all(
        state.manifest.projects.map(async (p) => {
          const repo = inferGithubRepo(p);
          if (!repo) return { p, repo: null, commits: null };
          checkedRepos += 1;
          try {
            const commits = await fetchRepoCommitsLive(repo, forceRefresh);
            return { p, repo, commits };
          } catch {
            hadError = true;
            return { p, repo, commits: null };
          }
        })
      );

      if (!Array.isArray(state.manifest.activity_log)) {
        state.manifest.activity_log = [];
      }

      results.forEach(({ p, repo, commits }) => {
        if (!repo || !Array.isArray(commits) || commits.length === 0) return;
        const baselineIso = String(p.updated_at || "");
        const baselineMs = baselineIso ? Date.parse(baselineIso) : 0;
        const history = Array.isArray(p.history) ? p.history : [];
        const newEntries = [];
        let newestIso = baselineIso;
        let newestMs = Number.isNaN(baselineMs) ? 0 : baselineMs;

        commits.forEach((c) => {
          const sha7 = String(c.sha || "").slice(0, 7);
          const dateIso = String((c.commit && c.commit.author && c.commit.author.date) || "");
          const commitMs = dateIso ? Date.parse(dateIso) : 0;
          if (!sha7 || historyContainsSha(history, sha7)) return;
          if (baselineMs && !Number.isNaN(commitMs) && commitMs <= baselineMs) return;

          const author = (c.commit && c.commit.author && c.commit.author.name) || (c.author && c.author.login) || "GitHub";
          const subject = String((c.commit && c.commit.message) || "Commit").trim().split(/\r?\n/)[0].slice(0, 90);
          const entry = {
            date: dateIso.slice(0, 10) || todayLocalIso(),
            title: subject.includes(sha7) ? subject : `${subject} (${sha7})`,
            note: `Commit by ${author} on ${repo}.`,
            _live: true,
          };
          newEntries.push(entry);
          if (!Number.isNaN(commitMs) && commitMs > newestMs) {
            newestMs = commitMs;
            newestIso = dateIso;
          }
        });

        if (newEntries.length > 0) {
          p.history = [...newEntries, ...history].slice(0, 20);
          p.updated_at = newestIso;
          p.updated_date = newestIso.slice(0, 10);
          addedTotal += newEntries.length;

          newEntries.forEach((e) => {
            state.manifest.activity_log.unshift({
              date: e.date,
              title: e.title,
              note: e.note,
              project_id: p.id,
              project_name: p.name,
              project_avatar: p.avatar,
              project_accent: p.accent,
              project_status: p.status,
              _live: true,
            });
          });
        }
      });

      if (addedTotal > 0) {
        state.manifest.activity_log.sort((a, b) => String(b.date).localeCompare(String(a.date)));
        renderHeader();
        renderSpotlight();
        if (state.view === "cards") renderProjectsGrid();
        else renderActivityLog();
        setSyncStatus(`Live: +${addedTotal} new commit${addedTotal === 1 ? "" : "s"}`, false);
        if (forceRefresh) {
          playChime("copy");
          showToast(`Synced GitHub: +${addedTotal} new commit${addedTotal === 1 ? "" : "s"}!`);
        }
      } else if (hadError && checkedRepos > 0) {
        setSyncStatus("GitHub sync paused (offline/limit)", true);
        if (forceRefresh) showToast("Could not reach GitHub API right now.");
      } else if (checkedRepos > 0) {
        setSyncStatus("GitHub live · up to date", false);
        if (forceRefresh) {
          playChime("click");
          showToast("GitHub up to date — no newer commits found.");
        }
      }
    } catch {
      setSyncStatus("GitHub sync unavailable", true);
      if (forceRefresh) showToast("GitHub sync unavailable right now.");
    } finally {
      if (els.syncGithubBtn) {
        els.syncGithubBtn.classList.remove("is-syncing");
        els.syncGithubBtn.disabled = false;
      }
    }
  }

  async function init() {
    try {
      state.sfxEnabled = localStorage.getItem("ag-dashboard-sfx") === "on";
    } catch {}
    syncThemeIcon();
    syncSfxUi();
    bindEvents();
    try {
      state.manifest = await loadManifest();
      renderHeader();
      renderSpotlight();
      renderRoster();
      renderFilterPills();
      renderProjectsGrid();
      checkDeepLinkHash();
      syncLiveGitHub(false);
    } catch (err) {
      els.projectsGrid.innerHTML = "";
      els.projectsGrid.appendChild(
        el("div", { className: "empty-state pixel-panel" }, [
          el("h3", { textContent: "Failed to load project data" }),
          el("p", { textContent: err.message || "Check data/manifest.json." }),
        ])
      );
    }
  }

  init();
})();
