/* ==========================================================================
   Antigravity Project Dashboard — Interactive Client Logic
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
    expandedHistory: new Set(),
    toastTimer: null,
  };

  const els = {
    statPending: document.getElementById("stat-pending-val"),
    statActive: document.getElementById("stat-active-val"),
    statTotal: document.getElementById("stat-total-val"),
    lastUpdated: document.getElementById("last-updated"),
    copyGeminiBtn: document.getElementById("copy-gemini-btn"),
    spriteBoxBtn: document.getElementById("sprite-box-btn"),
    closeSpriteModal: document.getElementById("close-sprite-modal"),
    spriteModal: document.getElementById("sprite-modal"),
    spriteGrid: document.getElementById("sprite-grid"),
    themeToggle: document.getElementById("theme-toggle"),
    themeIcon: document.getElementById("theme-icon"),
    spotlight: document.getElementById("pending-spotlight"),
    spotlightCount: document.getElementById("spotlight-count"),
    spotlightList: document.getElementById("spotlight-list"),
    partyRoster: document.getElementById("party-roster"),
    filterPills: document.getElementById("filter-pills"),
    searchInput: document.getElementById("search-input"),
    sortSelect: document.getElementById("sort-select"),
    projectsGrid: document.getElementById("projects-grid"),
    emptyState: document.getElementById("empty-state"),
    resetFiltersBtn: document.getElementById("reset-filters-btn"),
    toast: document.getElementById("toast"),
  };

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

  function formatRelativeDate(isoStr) {
    if (!isoStr) return "unknown";
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return String(isoStr).slice(0, 10);
    const diffDays = Math.floor((Date.now() - dt.getTime()) / 86400000);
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
      showToast(successMsg);
    } catch {
      showToast("Copy unavailable — select text manually.");
    }
  }

  function syncThemeIcon() {
    const theme = document.documentElement.getAttribute("data-theme") || "dark";
    els.themeIcon.textContent = theme === "dark" ? "☀" : "☾";
    els.themeToggle.title = theme === "dark" ? "Switch to Cozy Daylight" : "Switch to Dark Arcade";
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("ag-dashboard-theme", next);
    } catch {}
    syncThemeIcon();
  }

  function jumpToProject(projectId) {
    // Ensure the card is visible even if filtered out
    const targetExists = (state.manifest.projects || []).some((p) => p.id === projectId);
    if (!targetExists) return;
    if (state.filter !== "all" || state.search.trim() !== "") {
      state.filter = "all";
      state.search = "";
      els.searchInput.value = "";
      renderFilterPills();
      renderProjectsGrid();
    }
    const card = document.getElementById(`project-card-${projectId}`);
    if (!card) return;
    card.scrollIntoView({ behavior: "smooth", block: "center" });
    card.classList.remove("pulse-highlight");
    void card.offsetWidth;
    card.classList.add("pulse-highlight");
  }

  function getFilteredAndSortedProjects() {
    const projects = state.manifest.projects || [];
    const q = state.search.trim().toLowerCase();

    const filtered = projects.filter((p) => {
      if (state.filter === "pending_on_me") {
        if (!p.pending_on_me || !p.pending_on_me.is_pending) return false;
      } else if (state.filter !== "all" && p.status !== state.filter) {
        return false;
      }

      if (!q) return true;
      const haystack = [
        p.name,
        p.tagline,
        p.summary,
        p.pending_on_me ? p.pending_on_me.action_needed : "",
        ...(p.history || []).map((h) => `${h.date} ${h.title} ${h.note}`),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });

    filtered.sort((a, b) => {
      if (state.sort === "name") {
        return a.name.localeCompare(b.name);
      }
      if (state.sort === "updated") {
        return String(b.updated_at).localeCompare(String(a.updated_at));
      }
      // Default: Priority / Pending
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
        return String(a.pending_on_me.since || "9999").localeCompare(String(b.pending_on_me.since || "9999"));
      }
      return String(b.updated_at).localeCompare(String(a.updated_at));
    });

    return filtered;
  }

  function renderHeader() {
    const counts = state.manifest.counts || {};
    els.statPending.textContent = counts.pending_on_me ?? 0;
    els.statActive.textContent = counts.active ?? 0;
    els.statTotal.textContent = counts.total ?? 0;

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

    els.spotlight.hidden = false;
    els.spotlightCount.textContent = `${pending.length} WAITING`;
    els.spotlightList.innerHTML = "";

    pending.forEach((p) => {
      const pend = p.pending_on_me;
      const prio = (pend.priority || "low").toLowerCase();
      const waitingTxt = formatWaiting(pend.days_pending);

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
            renderProjectsGrid();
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

  function renderProjectsGrid() {
    const items = getFilteredAndSortedProjects();
    els.projectsGrid.innerHTML = "";

    if (items.length === 0) {
      els.emptyState.hidden = false;
      return;
    }
    els.emptyState.hidden = true;

    items.forEach((p) => {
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
            el("span", {
              className: `status-marker ${markerClass}`,
              textContent: markerText,
              "aria-hidden": "true",
            }),
            el("img", {
              src: p.avatar,
              alt: `${p.name} 32-bit pixel avatar`,
              className: "pixel-art mascot-sprite",
              width: 96,
              height: 96,
            }),
            el("span", { className: "mascot-pedestal", "aria-hidden": "true" }),
          ]),
          el("div", { className: "card-meta" }, [
            el("div", { className: "card-badges" }, [
              el("span", { className: `status-pill pill-${p.status}`, textContent: meta.label }),
              el("span", {
                className: "updated-rel",
                title: `Updated ${p.updated_at}`,
                textContent: formatRelativeDate(p.updated_at),
              }),
            ]),
            el("h3", { className: "card-title", textContent: p.name }),
            p.tagline ? el("p", { className: "card-tagline", textContent: p.tagline }) : null,
          ]),
        ]),
      ];

      if (isPending) {
        const waitStr = formatWaiting(pend.days_pending);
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

      cardChildren.push(el("p", { className: "card-summary", textContent: p.summary }));

      if (Array.isArray(p.links) && p.links.length > 0) {
        cardChildren.push(
          el(
            "div",
            { className: "card-links" },
            p.links.map((lk) =>
              el(
                "a",
                {
                  className: "link-btn",
                  href: lk.url,
                  target: "_blank",
                  rel: "noopener",
                },
                [el("span", { textContent: lk.label }), el("span", { textContent: "↗", "aria-hidden": "true" })]
              )
            )
          )
        );
      }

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
                  el("span", { className: "timeline-title", textContent: h.title }),
                ]),
                h.note ? el("p", { className: "timeline-note", textContent: h.note }) : null,
              ])
            )
          )
        );
      } else {
        historyChildren.push(
          el("p", { className: "timeline-note", textContent: "No history entries yet." })
        );
      }

      if (history.length > 2) {
        historyChildren.push(
          el("button", {
            type: "button",
            className: "history-toggle",
            textContent: isExpanded ? "Hide older updates" : `Show ${hiddenCount} older update${hiddenCount === 1 ? "" : "s"}`,
            onClick: () => {
              if (state.expandedHistory.has(p.id)) {
                state.expandedHistory.delete(p.id);
              } else {
                state.expandedHistory.add(p.id);
              }
              renderProjectsGrid();
            },
          })
        );
      }

      cardChildren.push(el("div", { className: "history-block" }, historyChildren));

      const card = el(
        "article",
        {
          id: `project-card-${p.id}`,
          className: `project-card pixel-panel status-${p.status}${isPending ? " is-pending" : ""}`,
        },
        cardChildren
      );
      card.style.setProperty("--card-accent", p.accent || "#8b5cf6");
      card.style.setProperty("--card-accent-soft", hexToRgba(p.accent || "#8b5cf6", 0.30));

      els.projectsGrid.appendChild(card);
    });
  }

  function renderSpriteGallery() {
    const gallery = state.manifest.avatar_gallery || [];
    els.spriteGrid.innerHTML = "";
    gallery.forEach((sprite) => {
      const card = el(
        "button",
        {
          type: "button",
          className: "sprite-card",
          title: `Click to copy ${sprite.path}`,
          onClick: () => copyText(sprite.path, `Copied ${sprite.path}`),
        },
        [
          el("img", {
            src: sprite.path,
            alt: `${sprite.name} 32x32 pixel avatar`,
            className: "pixel-art",
            width: 96,
            height: 96,
          }),
          el("span", { className: "sprite-card-name", textContent: sprite.name }),
          el("span", {
            className: "sprite-card-tag",
            textContent: sprite.category === "active" ? "IN USE" : "READY",
          }),
          el("span", { className: "sprite-card-path", textContent: sprite.path }),
        ]
      );
      els.spriteGrid.appendChild(card);
    });
  }

  function openSpriteModal() {
    renderSpriteGallery();
    els.spriteModal.hidden = false;
    els.closeSpriteModal.focus();
  }

  function closeSpriteModal() {
    els.spriteModal.hidden = true;
    els.spriteBoxBtn.focus();
  }

  function bindEvents() {
    els.copyGeminiBtn.addEventListener("click", () => {
      copyText(GEMINI_PROMPT, "Gemini morning prompt copied!");
    });
    els.themeToggle.addEventListener("click", toggleTheme);
    els.spriteBoxBtn.addEventListener("click", openSpriteModal);
    els.closeSpriteModal.addEventListener("click", closeSpriteModal);
    els.spriteModal.addEventListener("click", (ev) => {
      if (ev.target === els.spriteModal) closeSpriteModal();
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && !els.spriteModal.hidden) closeSpriteModal();
    });
    els.searchInput.addEventListener("input", (ev) => {
      state.search = ev.target.value;
      renderProjectsGrid();
    });
    els.sortSelect.addEventListener("change", (ev) => {
      state.sort = ev.target.value;
      renderProjectsGrid();
    });
    els.resetFiltersBtn.addEventListener("click", () => {
      state.filter = "all";
      state.search = "";
      els.searchInput.value = "";
      renderFilterPills();
      renderProjectsGrid();
    });
  }

  async function loadManifest() {
    try {
      const resp = await fetch(`data/manifest.json?_=${Date.now()}`, { cache: "no-store" });
      if (resp.ok) {
        return await resp.json();
      }
    } catch {}
    if (window.__DASHBOARD_MANIFEST__) {
      return window.__DASHBOARD_MANIFEST__;
    }
    throw new Error("Could not load data/manifest.json or inline snapshot.");
  }

  async function init() {
    syncThemeIcon();
    bindEvents();
    try {
      state.manifest = await loadManifest();
      renderHeader();
      renderSpotlight();
      renderRoster();
      renderFilterPills();
      renderProjectsGrid();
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
