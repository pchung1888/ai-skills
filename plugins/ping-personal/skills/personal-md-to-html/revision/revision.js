/* Revision mode runtime: one IIFE, no dependency. Core: toolbar, theme, ids, storage, event bus.
   Sections below: keyboard, placement, pins, panel, export (all attach to window.__rev). Never touches .sc-* / .nw-* or their storage keys. */
(function () {
  "use strict";
  if (window.__rev) return;
  var doc = document, root = doc.documentElement;
  var STORE_PREFIX = "rev:1:", WRITE_DELAY_MS = 300, MAX_SLUG = 32, SMALL_SVG = 48, NARROW_PX = 900;

  /* ---------- kind table (same rules as revision.py KIND_TABLE, tag rules only) ---------- */
  var INLINE = "span a em strong b i u code small sub sup mark kbd abbr label time br".split(" ");
  var NON_TEXT_BLOCK = ("html head body title meta link base noscript caption thead tbody tfoot tr td th colgroup col ul ol dl " +
    "select option optgroup textarea summary script style template section article main").split(" ");
  var CLOSED_TAGS = "script style template nav head svg canvas noscript select textarea picture".split(" ");
  var CLOSED_KINDS = ["h", "btn", "code", "img", "dia"];
  var KINDS = [
    ["fig", { tags: ["figure"], classes: ["fig"] }],
    ["tbl", { tags: ["table"] }],
    ["row", { tags: ["tr"], notUnder: ["thead", "tfoot"] }],
    ["code", { tags: ["pre"] }],
    ["dia", { tags: ["canvas", "doc-flow", "svg"], classes: ["mermaid"] }],
    ["img", { tags: ["img", "picture"] }],
    ["btn", { tags: ["button"], tagClasses: [["a", "btn"]], roles: ["button"], inputTypes: ["button", "submit"] }],
    ["box", { tags: ["aside", "doc-note", "doc-ask", "doc-claim", "doc-pin"], classes: ["callout", "say", "why", "why2"], tagClasses: [["div", "note"], ["div", "analogy"]], tagsWithoutClass: [["details", "lvl"]] }],
    ["h", { tags: ["h1", "h2", "h3", "h4", "h5", "h6"], parentClassTags: [["summary", "lvl"]] }],
    ["li", { tags: ["li"] }],
    ["def", { tags: ["dt", "dd"] }],
    ["p", { tags: ["p", "blockquote"] }]
  ];
  var KIND_SPEC = {};
  KINDS.forEach(function (k) { KIND_SPEC[k[0]] = k[1]; });

  function has(list, v) { return list.indexOf(v) >= 0; }
  function tagOf(el) { return el.localName; }
  function classesOf(el) { return (el.getAttribute("class") || "").split(/\s+/).filter(Boolean); }
  function anyClass(el, names) { var c = classesOf(el); return (names || []).some(function (n) { return has(c, n); }); }

  function matchesRule(el, parent, spec) {
    var tag = tagOf(el), classes = classesOf(el), i, r;
    if (has(spec.tags || [], tag) || (spec.classes || []).some(function (n) { return has(classes, n); })) return true;
    for (i = 0, r = spec.tagClasses || []; i < r.length; i++) if (tag === r[i][0] && has(classes, r[i][1])) return true;
    for (i = 0, r = spec.tagsWithoutClass || []; i < r.length; i++) if (tag === r[i][0] && !has(classes, r[i][1])) return true;
    if (parent) for (i = 0, r = spec.parentClassTags || []; i < r.length; i++) if (tag === r[i][0] && anyClass(parent, [r[i][1]])) return true;
    if (has(spec.roles || [], el.getAttribute("role") || "")) return true;
    return tag === "input" && has(spec.inputTypes || [], el.getAttribute("type") || "");
  }

  function isUiOrHidden(el) {
    var style = (el.getAttribute("style") || "").replace(/\s+/g, "").toLowerCase();
    return el.hasAttribute("data-rev-ui") || el.hasAttribute("hidden") || style.indexOf("display:none") >= 0 ||
      anyClass(el, ["bar", "nw-bar"]) || classesOf(el).some(function (n) { return n.indexOf("sc-") === 0 || n.indexOf("nw-") === 0; });
  }

  // True when a non-blank text node belongs to el directly or through inline children.
  function hasOwnText(el) {
    for (var n = el.firstChild; n; n = n.nextSibling) {
      if (n.nodeType === 3 && n.nodeValue.trim()) return true;
      if (n.nodeType === 1 && has(INLINE, tagOf(n)) && hasOwnText(n)) return true;
    }
    return false;
  }

  // Kind code of one element, or null. Does not apply the closed-subtree or figure rules (see stampIds).
  function kindOf(el) {
    var tag = tagOf(el), parent = el.parentElement;
    if (isUiOrHidden(el) || (has(CLOSED_TAGS, tag) && !has(["svg", "canvas", "picture"], tag))) return null;
    if (has(INLINE, tag) && !matchesRule(el, parent, KIND_SPEC.btn)) return null;
    for (var i = 0; i < KINDS.length; i++) {
      var kind = KINDS[i][0], spec = KINDS[i][1];
      if (!matchesRule(el, parent, spec)) continue;
      if (spec.notUnder) for (var a = parent; a; a = a.parentElement) if (has(spec.notUnder, tagOf(a))) return null;
      if (kind === "dia" && tag === "svg" && /^\d+$/.test((el.getAttribute("width") || "").trim()) && parseInt(el.getAttribute("width"), 10) < SMALL_SVG) return null;
      return kind;
    }
    if (hasOwnText(el) && !has(NON_TEXT_BLOCK, tag) && tag.indexOf("-") < 0) return "p";
    return null;
  }

  function slugify(text) {
    return text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, MAX_SLUG).replace(/^-+|-+$/g, "");
  }
  // Slug of a section element (section or details.lvl with an id, [data-sec], .sec), or "" when el is not one.
  function secSlug(a) {
    var tag = tagOf(a);
    var isSec = (tag === "section" && a.getAttribute("id")) || (tag === "details" && anyClass(a, ["lvl"]) && a.getAttribute("id")) ||
      a.hasAttribute("data-sec") || anyClass(a, ["sec"]);
    return isSec ? slugify(a.getAttribute("id") || a.getAttribute("data-sec") || "") : "";
  }
  function sectionOf(el) {
    for (var a = el.parentElement; a; a = a.parentElement) { var s = secSlug(a); if (s) return s; }
    return null;
  }
  // Nearest enclosing section element of el, with its section pin id ("<slug>-sec-1", same rule as revision.py plan_ids).
  function sectionElOf(el) {
    for (var a = el && el.parentElement; a && a !== doc.body; a = a.parentElement) {
      var s = secSlug(a);
      if (s) { if (!a.hasAttribute("data-rev-id")) a.setAttribute("data-rev-id", s + "-sec-1"); return a; }
    }
    return null;
  }

  // Stamps data-rev-id on every meaningful element that has none, with the same rules as revision.py plan_ids.
  function stampIds(r) {
    var d = r ? r.ownerDocument : doc, top = r || root;
    var highest = {}, headingCounts = {}, currentHeading = null, stamped = 0;
    var ID_RE = /^(.+)-([a-z]+)-(\d+)$/;
    [].forEach.call(d.querySelectorAll("[data-rev-id]"), function (e) {
      var m = ID_RE.exec(e.getAttribute("data-rev-id"));
      if (m) { var key = m[1] + "\n" + m[2]; highest[key] = Math.max(highest[key] || 0, parseInt(m[3], 10)); }
    });
    function walk(el) {
      var tag = tagOf(el);
      if (/^h[123]$/.test(tag)) {
        var base = slugify((el.textContent || "").split(/\s+/).filter(Boolean).join(" "));
        if (base) {
          headingCounts[base] = (headingCounts[base] || 0) + 1;
          currentHeading = headingCounts[base] === 1 ? base : base + "-" + headingCounts[base];
        }
      }
      var sec = secSlug(el);
      if (sec && !el.hasAttribute("data-rev-id") && !d.querySelector('[data-rev-id="' + sec + '-sec-1"]')) { el.setAttribute("data-rev-id", sec + "-sec-1"); stamped++; }
      var kind = kindOf(el);
      var closed = has(CLOSED_TAGS, tag) || tag.indexOf("-") >= 0 || has(CLOSED_KINDS, kind) || isUiOrHidden(el);
      if ((kind === "img" || kind === "dia")) {
        for (var a = el.parentElement; a; a = a.parentElement) if (matchesRule(a, null, KIND_SPEC.fig)) { kind = null; break; }
      }
      if (kind && !el.hasAttribute("data-rev-id")) {
        var section = sectionOf(el) || currentHeading || "s1", key = section + "\n" + kind;
        highest[key] = (highest[key] || 0) + 1;
        el.setAttribute("data-rev-id", section + "-" + kind + "-" + highest[key]);
        stamped++;
      }
      if (closed) return;
      for (var c = el.firstElementChild; c; c = c.nextElementSibling) walk(c);
    }
    walk(top);
    return stamped;
  }

  /* ---------- event bus ---------- */
  var rev = window.__rev = {
    kindOf: kindOf, hasOwnText: hasOwnText, matchesRule: matchesRule, stampIds: stampIds, KIND_SPEC: KIND_SPEC,
    emit: function (name, detail) { doc.dispatchEvent(new CustomEvent("rev:" + name, { detail: detail })); },
    on: function (name, fn) { doc.addEventListener("rev:" + name, fn); },
    state: null, ui: {}
  };
  if (root.hasAttribute("data-rev-kit")) return;

  /* ---------- storage: rev:1:<docId>, 300 ms write, memory fallback ---------- */
  var docId = root.getAttribute("data-rev-doc") || ("page-" + (location.pathname.split("/").pop() || "index"));
  var storeKey = STORE_PREFIX + docId, memoryOnly = false, writeTimer = 0, warned = false, started = false;
  var defaultMode = root.getAttribute("data-rev-default") === "on" ? "on" : "off";
  // Round of this page and the family shared by every round of one document (both stamped by revision.py on a rebuild).
  var pageRound = parseInt(root.getAttribute("data-rev-round"), 10) || 1, family = root.getAttribute("data-rev-family") || docId;
  var HIST_WORD = { done: "fixed", kept: "kept", orphaned: "not found" };
  var archiveItems = Array.isArray(pageBlock()["rev:archive"]) ? pageBlock()["rev:archive"] : [];   // closed pins ride through every save, never drawn
  // Note colors: eight fixed keys. pin.color holds a key; an old free hex maps to the nearest key by squared RGB distance.
  var PALETTE = { yellow: "#F2C94C", pink: "#E255A1", blue: "#4F8EE8", green: "#4CAF6A", orange: "#F2994A", purple: "#9B6FD6", teal: "#2FB5A8", gray: "#8A8A8A" };
  var PALETTE_KEYS = ["yellow", "pink", "blue", "green", "orange", "purple", "teal", "gray"];
  function normColor(c) {
    if (!c) return "";
    if (PALETTE[c]) return c;
    var m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(c); if (!m) return "";
    var rgb = [parseInt(m[1], 16), parseInt(m[2], 16), parseInt(m[3], 16)], best = "", bd = 1e9;
    PALETTE_KEYS.forEach(function (k) {
      var h = PALETTE[k], d = 0; for (var i = 0; i < 3; i++) { var x = rgb[i] - parseInt(h.substr(1 + 2 * i, 2), 16); d += x * x; }
      if (d < bd) { bd = d; best = k; }
    });
    return best;
  }

  function loadState() {
    var s = null;
    try { s = JSON.parse(localStorage.getItem(storeKey) || "null"); } catch (e) { memoryOnly = true; }
    if (!s || typeof s !== "object" || s.v !== 1) s = { v: 1, mode: defaultMode, panel: false, pins: [] };
    if (s.mode !== "on" && s.mode !== "off") s.mode = defaultMode;
    s.panel = false;   // the pin list always starts closed after a reload
    if (!Array.isArray(s.pins)) s.pins = [];
    // merge pins from a saved copy's embedded annotations by id; the newer "modified" wins
    if (!Array.isArray(s.deleted)) s.deleted = [];
    embeddedPins().forEach(function (e) {
      if (s.deleted.indexOf(e.id) >= 0) return;   // the user deleted this embedded pin earlier
      for (var i = 0; i < s.pins.length; i++) if (s.pins[i].id === e.id) { if ((e.modified || "") > (s.pins[i].modified || "")) { if (typeof e.n !== "number") e.n = s.pins[i].n; s.pins[i] = e; } return; }
      s.pins.push(e);
    });
    s.pins.forEach(function (p) { p.color = normColor(p.color); });
    // saved post-its load folded to their pins unless this tab had them open (the old rev:keep flag is read and ignored)
    var sess = []; try { sess = JSON.parse(sessionStorage.getItem(storeKey + ":open") || "[]"); } catch (e) { sess = []; }
    s.pins = s.pins.filter(function (p) { return p.state !== "editing" || (p.text || "").trim(); });   // an untouched draft is not kept
    s.pins.forEach(function (p) { if ((p.state === "open" || p.state === "editing") && sess.indexOf(p.id) < 0) p.state = "hidden"; });
    // a pin keeps the number it got first; pins from older pages get numbers in created order, and a number is never reused
    var top = typeof s.nextN === "number" ? s.nextN - 1 : 0, fromPage = pageBlock()["rev:nextN"];
    if (typeof fromPage === "number" && fromPage - 1 > top) top = fromPage - 1;   // a pin number retired in an earlier round is never reused
    s.pins.forEach(function (p) { if (typeof p.n === "number" && p.n > top) top = p.n; });
    s.pins.map(function (p, i) { return { p: p, i: i }; }).filter(function (x) { return typeof x.p.n !== "number"; })
      .sort(function (a, b) { return (a.p.created || "") < (b.p.created || "") ? -1 : (a.p.created || "") > (b.p.created || "") ? 1 : a.i - b.i; })
      .forEach(function (x) { x.p.n = ++top; });
    s.nextN = top + 1;
    return s;
  }
  function pageBlock() {
    var tag = doc.getElementById("rev-annotations");
    try { return JSON.parse(tag ? tag.textContent : "null") || {}; } catch (e) { return {}; }
  }
  function cleanHistory(h) {
    return (Array.isArray(h) ? h : []).filter(function (x) { return x && typeof x.round === "number"; })
      .map(function (x) { return { round: x.round, verdict: String(x.verdict || ""), reason: String(x.reason || ""), was: String(x.was || "") }; }).slice(-10);
  }
  function embeddedPins() {
    var page = pageBlock();
    return (page && Array.isArray(page.items) ? page.items : []).map(function (a) {
      var sel = {}; ((a.target || {}).selector || []).forEach(function (x) { sel[x.type] = x; });
      var m = /data-rev-id="([^"]+)"/.exec((sel.CssSelector || {}).value || ""), q = sel.TextQuoteSelector || {};
      return { id: a.id, target: m ? m[1] : "", kind: a["rev:kind"] || "", section: a["rev:section"] || "", intent: a["rev:intent"] || "",
        text: (a.body || {}).value || "", title: (a.body || {}).title || "", color: a["rev:color"] || "", state: a["rev:state"] || "hidden", status: a["rev:status"] || "new", n: typeof a["rev:n"] === "number" ? a["rev:n"] : undefined, size: typeof a["rev:size"] === "number" ? a["rev:size"] : 0, born: typeof a["rev:born"] === "number" ? a["rev:born"] : 1, history: cleanHistory(a["rev:history"]), created: a.created, modified: a.modified,
        quote: { exact: q.exact || "", prefix: q.prefix || "", suffix: q.suffix || "" } };
    }).filter(function (p) { return p.id && p.target; });
  }
  // Ids of pins saved in this tab; sessionStorage is per tab, so a new tab or a fresh context folds them again.
  function sessionOpen(id, on) {
    try {
      var k = storeKey + ":open", a = JSON.parse(sessionStorage.getItem(k) || "[]"), i = a.indexOf(id);
      if (on && i < 0) a.push(id); else if (!on && i >= 0) a.splice(i, 1); else return;
      sessionStorage.setItem(k, JSON.stringify(a));
    } catch (e) { /* sessionStorage unavailable: the note folds on reload */ }
  }
  function writeNow() {
    writeTimer = 0;
    try { if (!memoryOnly) { localStorage.setItem(storeKey, JSON.stringify(rev.state)); return; } }
    catch (e) { memoryOnly = true; }
    // Storage is blocked: say so once, when the reader first changes a pin, not while the page loads.
    if (started && !warned) { warned = true; rev.toast("Pins are not saved in this browser - use Save revisions"); }
  }
  rev.save = function () { if (writeTimer) clearTimeout(writeTimer); writeTimer = setTimeout(writeNow, WRITE_DELAY_MS); rev.emit("changed", {}); };
  rev.flush = function () { if (writeTimer) { clearTimeout(writeTimer); writeNow(); } };
  rev.memoryOnly = function () { return memoryOnly; };
  rev.docId = docId;
  window.addEventListener("pagehide", rev.flush);

  /* ---------- toast ---------- */
  var toastTimer = 0;
  // closable adds an X button (aria-label "Dismiss") so the reader can remove the message before ms runs out.
  rev.toast = function (text, actionLabel, onAction, ms, closable) {
    var t = rev.ui.toast;
    if (!t) return;
    t.textContent = "";
    var span = doc.createElement("span"); span.textContent = text; t.appendChild(span);
    if (actionLabel) {
      var b = doc.createElement("button"); b.type = "button"; b.textContent = actionLabel;
      b.addEventListener("click", function () { t.removeAttribute("data-on"); if (onAction) onAction(); });
      t.appendChild(b);
    }
    if (closable) {
      var x = doc.createElement("button"); x.type = "button"; x.className = "rev-toast-x"; x.textContent = "\u00d7"; x.setAttribute("aria-label", "Dismiss");
      x.addEventListener("click", function () { clearTimeout(toastTimer); t.removeAttribute("data-on"); });
      t.appendChild(x);
    }
    t.setAttribute("data-on", "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.removeAttribute("data-on"); }, ms || 4000);
  };

  /* ---------- theme: data-rev-theme, Day/Night proxy ---------- */
  function luminanceNight() {
    var els = [doc.body, root];
    for (var i = 0; i < els.length; i++) {
      var m = /rgba?\(([^)]+)\)/.exec(getComputedStyle(els[i]).backgroundColor || "");
      if (!m) continue;
      var p = m[1].split(",").map(function (x) { return parseFloat(x); });
      if (p.length > 3 && p[3] === 0) continue;
      return (0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]) < 128;
    }
    return !!(window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches && root.getAttribute("data-theme") !== "light");
  }
  function currentTheme() {
    var t = (root.getAttribute("data-theme") || "").toLowerCase();
    if (t === "dark" || t === "night") return "night";
    if (t === "light" || t === "day") return "day";
    if (root.classList.contains("night") || (doc.body && doc.body.classList.contains("night"))) return "night";
    return luminanceNight() ? "night" : "day";
  }
  function applyTheme() {
    var t = currentTheme();
    if (root.getAttribute("data-rev-theme") !== t) root.setAttribute("data-rev-theme", t);
  }
  function flipTheme() {
    var night = currentTheme() === "night", btn;
    if ((btn = doc.querySelector(".theme-btn"))) btn.click();
    else if (doc.querySelector("[data-t]")) { (btn = doc.querySelector('[data-t="' + (night ? "light" : "dark") + '"]')) && btn.click(); }
    else if ((btn = doc.getElementById("themebtn"))) btn.click();
    else root.setAttribute("data-theme", night ? "light" : "dark");
    applyTheme();
  }

  /* ---------- toolbar ---------- */
  var ICONS = {
    daynight: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    toggle: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/>',
    pinsource: '<path d="M12 21s-6-5.6-6-10a6 6 0 0 1 12 0c0 4.4-6 10-6 10z"/><circle cx="12" cy="11" r="2"/>',
    list: '<path d="M8 6h12M8 12h12M8 18h12"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/>',
    hideall: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    save: '<path d="M12 4v11"/><path d="M7 11l5 5 5-5"/><path d="M5 20h14"/>',
    tab: '<path d="M9 5l7 7-7 7"/>'
  };
  var BUTTONS = [
    ["daynight", "Day or Night", false], ["toggle", "Revision mode (R)", false],
    ["pinsource", "Drag a pin onto the page", true],
    ["list", "Pin list (L)", true], ["hideall", "Hide all post-its", true], ["save", "Save revisions", true]
  ];
  function makeButton(act, label, onlyOn) {
    var b = doc.createElement("button");
    b.type = "button"; b.className = "rev-btn"; b.setAttribute("data-rev-act", act);
    b.setAttribute("aria-label", label);
    if (onlyOn) b.setAttribute("data-rev-only", "on");
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' + ICONS[act] + '</svg><span class="rev-tip" role="tooltip"></span>';
    b.lastChild.textContent = label;
    return b;
  }
  function buildUi() {
    var layer = doc.createElement("div"); layer.id = "rev-layer"; layer.setAttribute("data-rev-ui", "");
    layer.style.cssText = "position:absolute;left:0;top:0;width:0;height:0;pointer-events:none";
    var tb = doc.createElement("div"); tb.id = "rev-toolbar"; tb.className = "rev-toolbar"; tb.setAttribute("data-rev-ui", "");
    tb.setAttribute("role", "toolbar"); tb.setAttribute("aria-label", "Revision tools");
    var tab = makeButton("tab", "Open revision tools", false); tab.classList.add("rev-toolbar-tab"); tab.setAttribute("data-rev-act", "tab");
    tb.appendChild(tab);
    BUTTONS.forEach(function (d) { tb.appendChild(makeButton(d[0], d[1], d[2])); });
    var panel = doc.createElement("aside"); panel.id = "rev-panel"; panel.className = "rev-panel"; panel.setAttribute("data-rev-ui", "");
    panel.setAttribute("aria-label", "Pin list");
    var toast = doc.createElement("div"); toast.id = "rev-toast"; toast.className = "rev-toast"; toast.setAttribute("data-rev-ui", "");
    toast.setAttribute("role", "status");
    [layer, tb, panel, toast].forEach(function (n) { doc.body.appendChild(n); });
    rev.ui = { layer: layer, toolbar: tb, panel: panel, toast: toast };
    tb.addEventListener("click", function (e) {
      var b = e.target.closest("[data-rev-act]");
      if (!b) return;
      var act = b.getAttribute("data-rev-act");
      if (act === "tab") { if (tb.hasAttribute("data-collapsed")) tb.removeAttribute("data-collapsed"); else tb.setAttribute("data-collapsed", ""); }
      else if (act === "daynight") flipTheme();
      else if (act === "toggle") rev.setMode(rev.state.mode === "on" ? "off" : "on");
      else rev.emit("action", { act: act, button: b });
    });
  }

  rev.setMode = function (mode) {
    rev.state.mode = mode;
    root.setAttribute("data-rev-mode", mode);
    var on = mode === "on";
    [].forEach.call(rev.ui.toolbar.querySelectorAll("[data-rev-only]"), function (b) { b.style.display = on ? "" : "none"; });
    var t = rev.ui.toolbar.querySelector('[data-rev-act="toggle"]');
    t.setAttribute("aria-pressed", on ? "true" : "false");
    rev.save();
    rev.emit("mode", { mode: mode });
  };

  /* Moves the toolbar when a fixed or sticky page element sits under it (design D4). */
  function probeCollision() {
    if (tbPos) return;   // a toolbar the reader moved stays put
    var tb = rev.ui.toolbar, spots = ["", "66%", "bottom"], hit;
    function collides() {
      var r = tb.getBoundingClientRect();
      var pts = [[r.left + 4, r.top + 4], [r.right - 4, r.top + 4], [r.left + r.width / 2, r.top + r.height / 2], [r.left + 4, r.bottom - 4], [r.right - 4, r.bottom - 4]];
      return pts.some(function (p) {
        return doc.elementsFromPoint(p[0], p[1]).some(function (el) {
          if (el === root || el === doc.body || tb.contains(el) || el.closest("[data-rev-ui]")) return false;
          for (var a = el; a && a !== doc.body; a = a.parentElement) { var pos = getComputedStyle(a).position; if (pos === "fixed" || pos === "sticky") return true; }
          return false;
        });
      });
    }
    for (var i = 0; i < spots.length; i++) {
      if (i === 1) { tb.style.top = spots[1]; }
      else if (i === 2) {
        var nw = doc.querySelector(".nw-bar"), lift = nw ? nw.getBoundingClientRect().height + 8 : 8;
        tb.style.top = "auto"; tb.style.transform = "none"; tb.style.bottom = lift + "px";
      }
      if (!(hit = collides())) break;
    }
  }

  /* Keeps the toolbar clear of a position:fixed page element at the left edge (a side menu) by sitting just right of it.
     Sticky elements are ignored: they scroll away with the page. Runs at mount, on resize, on html class changes and when a transition ends; never per scroll frame. */
  var clearQueued = false;
  function clearFixedLeft() {
    if (tbPos) { placeToolbar(); return; }   // the reader moved the toolbar: keep it where they put it
    var tb = rev.ui.toolbar; tb.style.left = "";
    var r = tb.getBoundingClientRect(), right = 0;
    for (var k = 0, ys = []; k <= 12; k++) ys.push(r.top + 4 + (r.height - 8) * k / 12);
    ys.forEach(function (y) {
      doc.elementsFromPoint(r.left + 4, y).forEach(function (el) {
        if (el === root || el === doc.body || el.closest("[data-rev-ui]")) return;
        for (var a = el; a && a !== doc.body; a = a.parentElement) {
          var cs = getComputedStyle(a);
          if (cs.position === "fixed") { var b = a.getBoundingClientRect(); if (b.width < window.innerWidth / 2 && b.right > right) right = b.right; return; }
        }
      });
    });
    if (right) tb.style.left = (right + 8) + "px";
    /* Page text must clear the moved toolbar too: widen the body gutter to the toolbar's right edge. */
    doc.documentElement.style.setProperty("--rev-gutter", right ? (right + 8 + 52) + "px" : "");
  }
  /* Post-it move: the grip moves one post-it. The offset from its automatic spot is kept per page in this browser, never in the saved file. */
  var notePos = {}, NP_KEY = "rev-note-pos:" + docId;
  try { notePos = JSON.parse(localStorage.getItem(NP_KEY) || "{}") || {}; } catch (e) { notePos = {}; }
  function saveNotePos() { try { localStorage.setItem(NP_KEY, JSON.stringify(notePos)); } catch (er) {} }
  // Gap from the pin centre to the nearest point of the box (layer coordinates).
  function pinGap(pin, left, top, w, h) {
    var pb = pinEls[pin.id], cx = (parseFloat(pb.style.left) || 0) + 11, cy = (parseFloat(pb.style.top) || 0) + 11;
    var qx = Math.min(Math.max(cx, left), left + w), qy = Math.min(Math.max(cy, top), top + h);
    return { cx: cx, cy: cy, qx: qx, qy: qy, d: Math.hypot(qx - cx, qy - cy) };
  }
  // Keeps the box on the page, then no farther from its pin than max(240 px, its gap at the automatic spot).
  function clampToPin(pin, note, left, top) {
    var o = origin(), w = note.offsetWidth, h = note.offsetHeight, home = note._home || { left: left, top: top };
    left = Math.max(EDGE - o.x, Math.min(left, doc.documentElement.clientWidth - EDGE - o.x - w)); top = Math.max(EDGE - o.y, top);
    if (!pinEls[pin.id]) return { left: left, top: top };
    var limit = Math.max(240, pinGap(pin, home.left, home.top, w, h).d), g = pinGap(pin, left, top, w, h);
    if (g.d > limit) { var k = 1 - limit / g.d; left += (g.cx - g.qx) * k; top += (g.cy - g.qy) * k; }
    return { left: left, top: top };
  }
  function setNoteAt(pin, note, left, top) {
    var c = clampToPin(pin, note, left, top), home = note._home || c;
    note.style.left = c.left + "px"; note.style.top = c.top + "px"; note.setAttribute("data-moved", "");
    notePos[pin.id] = { dx: c.left - home.left, dy: c.top - home.top };
    leaderLine(pin, note);
  }
  /* Leader line: one SVG in the layer; one line per moved, visible post-it, from the pin centre to the nearest point of its box. */
  var leaders = null;
  function leaderLine(pin, note) {
    var pb = pinEls[pin.id];
    if (!leaders || !pb || pb.style.display === "none" || !note.hasAttribute("data-moved")) return;
    var ln = leaders.querySelector('line[data-rev-leader="' + pin.id + '"]');
    if (!ln) { ln = doc.createElementNS("http://www.w3.org/2000/svg", "line"); ln.setAttribute("data-rev-leader", pin.id); leaders.appendChild(ln); }
    var g = pinGap(pin, parseFloat(note.style.left) || 0, parseFloat(note.style.top) || 0, note.offsetWidth, note.offsetHeight);
    ln.setAttribute("x1", g.cx); ln.setAttribute("y1", g.cy); ln.setAttribute("x2", g.qx); ln.setAttribute("y2", g.qy);
  }
  function resetNotePos(pin) { delete notePos[pin.id]; saveNotePos(); sync(); }
  function installNoteMove(pin, note, grip) {
    grip.addEventListener("pointerdown", function (e) {
      if (e.button !== 0) return;
      e.preventDefault(); grip.setPointerCapture(e.pointerId);
      var x0 = e.clientX, y0 = e.clientY, l0 = parseFloat(note.style.left) || 0, t0 = parseFloat(note.style.top) || 0;
      var mv = function (m) { setNoteAt(pin, note, l0 + m.clientX - x0, t0 + m.clientY - y0); };
      var up = function () {
        grip.removeEventListener("pointermove", mv); grip.removeEventListener("pointerup", up); grip.removeEventListener("pointercancel", up);
        if (notePos[pin.id]) saveNotePos();
      };
      grip.addEventListener("pointermove", mv); grip.addEventListener("pointerup", up); grip.addEventListener("pointercancel", up);
    });
    grip.addEventListener("dblclick", function () { resetNotePos(pin); });
    grip.addEventListener("keydown", function (e) {
      var s = e.shiftKey ? 48 : 16, d = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, -s], ArrowDown: [0, s] }[e.key];
      if (!d && e.key !== "Home") return;
      e.preventDefault(); e.stopPropagation();
      if (!d) { resetNotePos(pin); return; }
      setNoteAt(pin, note, (parseFloat(note.style.left) || 0) + d[0], (parseFloat(note.style.top) || 0) + d[1]); saveNotePos();
    });
  }
  /* Toolbar drag: the grip moves the toolbar; its spot is kept per page in this browser; a double-click on the grip puts it back. */
  var tbPos = null, TB_KEY = "rev-toolbar-pos:" + docId;
  try { tbPos = JSON.parse(localStorage.getItem(TB_KEY) || "null"); } catch (e) { tbPos = null; }
  function placeToolbar() {
    var tb = rev.ui.toolbar, w = tb.offsetWidth, h = tb.offsetHeight;
    var x = Math.max(0, Math.min(tbPos.x, doc.documentElement.clientWidth - w)), y = Math.max(0, Math.min(tbPos.y, doc.documentElement.clientHeight - h));
    tb.style.left = x + "px"; tb.style.top = y + "px"; tb.style.bottom = "auto"; tb.style.transform = "none";
  }
  function installToolbarDrag() {
    var tb = rev.ui.toolbar, grip = el_("div", "rev-toolbar-grip");
    grip.title = "Drag to move the toolbar; double-click to put it back"; grip.setAttribute("aria-hidden", "true");
    tb.insertBefore(grip, tb.firstChild);
    grip.addEventListener("pointerdown", function (e) {
      if (e.button !== 0) return;
      e.preventDefault(); grip.setPointerCapture(e.pointerId);
      var r = tb.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
      var mv = function (m) { tbPos = { x: Math.round(m.clientX - dx), y: Math.round(m.clientY - dy) }; placeToolbar(); };
      var up = function () {
        grip.removeEventListener("pointermove", mv); grip.removeEventListener("pointerup", up); grip.removeEventListener("pointercancel", up);
        if (tbPos) try { localStorage.setItem(TB_KEY, JSON.stringify(tbPos)); } catch (er) {}
      };
      grip.addEventListener("pointermove", mv); grip.addEventListener("pointerup", up); grip.addEventListener("pointercancel", up);
    });
    grip.addEventListener("dblclick", function () {
      tbPos = null; try { localStorage.removeItem(TB_KEY); } catch (er) {}
      ["left", "top", "bottom", "transform"].forEach(function (k) { tb.style[k] = ""; });
      probeCollision(); clearFixedLeft();
    });
    if (tbPos) placeToolbar();
  }
  // After an html class change a side menu may slide in; re-measure every frame for 400 ms, then stop.
  function trackMenu() {
    var end = Date.now() + 400;
    (function step() { clearFixedLeft(); if (Date.now() < end) requestAnimationFrame(step); })();
  }
  function queueClear() { if (clearQueued) return; clearQueued = true; requestAnimationFrame(function () { clearQueued = false; clearFixedLeft(); }); }

  function applyNarrow() {
    var tb = rev.ui.toolbar;
    if (window.innerWidth < NARROW_PX) { if (!tb.hasAttribute("data-collapsed") && !tb.hasAttribute("data-user")) tb.setAttribute("data-collapsed", ""); }
    else tb.removeAttribute("data-collapsed");
  }

  /* ---------- keyboard: R toggles revision mode (kept even when mode is off) ---------- */
  doc.addEventListener("keydown", function (e) {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || (e.key !== "r" && e.key !== "R")) return;
    var t = e.target, tag = t && t.localName;
    if (tag === "input" || tag === "textarea" || tag === "select" || (t && t.isContentEditable)) return;
    rev.setMode(rev.state.mode === "on" ? "off" : "on");
  });

  /* ---------- placement: right-click, drag from the toolbar, keyboard (design ## Placement) ---------- */
  var LABEL = { h: "Heading", p: "Paragraph", li: "List item", def: "Term", btn: "Button", img: "Image", fig: "Figure",
    tbl: "Table", row: "Table row", code: "Code block", dia: "Diagram", box: "Callout", sec: "Section" };
  var hiEl = null, hiTarget = null, hoverTimer = 0, lastNode = null, dragging = null, t0 = 0;

  function sizeOk(el) { var r = el.getBoundingClientRect(); return r.width >= 8 && r.height >= 8; }
  // Nearest meaningful ancestor of a node (inclusive), or null. A custom element is pinned as a whole.
  function resolveFrom(node) {
    var a = node && node.nodeType === 1 ? node : node && node.parentElement;
    for (; a && a !== doc.body && a !== root; a = a.parentElement) {
      if (a.hasAttribute("data-rev-ui")) return null;
      var k = kindOf(a);
      if (!k || !sizeOk(a) || (a.parentElement && a.parentElement.closest("svg, canvas, picture"))) continue;   // shapes inside a diagram belong to the diagram
      var best = a;
      for (var up = a.parentElement; up && up !== doc.body; up = up.parentElement) {
        if (up.hasAttribute("data-rev-ui")) return null;
        if ((k === "img" || k === "dia") && matchesRule(up, null, KIND_SPEC.fig)) best = up;
        else if (tagOf(up).indexOf("-") >= 0 && kindOf(up)) best = up;
      }
      return best;
    }
    return null;
  }
  // Event target in the light DOM: the custom element host when the path goes through a shadow root.
  function resolveEvent(e) {
    var path = e.composedPath ? e.composedPath() : [];
    for (var i = 0; i < path.length; i++) if (path[i].nodeType === 1 && path[i].getRootNode() === doc) return resolveFrom(path[i]);
    return resolveFrom(e.target);
  }
  // True when a reader cannot see el: it or an ancestor is transparent, hidden or ignores the pointer.
  function invisible(el) {
    for (var a = el; a && a.nodeType === 1; a = a.parentElement) {
      var cs = getComputedStyle(a);
      if (cs.opacity === "0" || cs.visibility === "hidden" || cs.pointerEvents === "none") return true;
    }
    return false;
  }
  // A bare container the reader sees through: transparent background, no image, no text of its own.
  function seeThrough(el) {
    var cs = getComputedStyle(el);
    if (cs.backgroundImage !== "none" || !/^(transparent|rgba\(0, 0, 0, 0\))$/.test(cs.backgroundColor)) return false;
    for (var n = el.firstChild; n; n = n.nextSibling) if (n.nodeType === 3 && n.nodeValue.trim()) return false;
    return true;
  }
  // resolveEvent, but looks through the toolbar and through invisible overlays (a sticky menu at opacity 0) to the page object underneath.
  function resolveThrough(e) {
    var el = resolveEvent(e), t = e.target;
    if (!el && t && t.closest && (t.closest("#rev-toolbar") || invisible(t) || seeThrough(t))) {
      var under = doc.elementsFromPoint(e.clientX, e.clientY);
      for (var u = 0; u < under.length && !el; u++) if (!under[u].closest("[data-rev-ui]") && !invisible(under[u])) el = resolveFrom(under[u]);
    }
    return el;
  }
  function widen(el) { return el && resolveFrom(el.parentElement); }

  // Document position of the overlay layer's top-left corner; a positioned or padded body moves it away from 0,0.
  function origin() { var o = rev.ui.layer.getBoundingClientRect(); return { x: o.left + scrollX, y: o.top + scrollY }; }

  function showHi(el) {
    hiTarget = el;
    if (!el) { if (hiEl) hiEl.removeAttribute("data-on"); return; }
    if (!hiEl) {
      hiEl = doc.createElement("div"); hiEl.className = "rev-hi"; hiEl.setAttribute("data-rev-ui", "");
      hiEl.appendChild(doc.createElement("span")).className = "rev-hi-tag";
      rev.ui.layer.appendChild(hiEl);
    }
    var r = el.getBoundingClientRect(), o = origin();
    hiEl.style.cssText = "left:" + (r.left + scrollX - o.x) + "px;top:" + (r.top + scrollY - o.y) + "px;width:" + r.width + "px;height:" + r.height + "px";
    hiEl.firstChild.textContent = LABEL[kindOf(el)] || "Item";
    // The tag sits above the outline; with no room above it moves inside, and near the right edge it aligns right.
    hiEl.toggleAttribute("data-flip", r.top < 28);
    hiEl.toggleAttribute("data-right", r.left + 90 > innerWidth);
    hiEl.setAttribute("data-on", "");
  }

  function uuid() {
    var b = crypto.getRandomValues(new Uint8Array(16)), h = [].map.call(b, function (x) { return ("0" + x.toString(16)).slice(-2); }).join("");
    return "urn:uuid:" + h.slice(0, 8) + "-" + h.slice(8, 12) + "-4" + h.slice(13, 16) + "-" + ((b[8] & 3) | 8).toString(16) + h.slice(17, 20) + "-" + h.slice(20);
  }

  /* ---------- pins and post-its (design ## Post-it and pin UI) ---------- */
  var INTENTS = ["Wording", "Look", "Order", "Other"], NOTE_W = 264, NOTE_MAX = 560, EDGE = 12, MAX_DRAWN = 3;
  var fresh = {}, placing = {}, notes = {}, pinEls = {}, openSeq = 0, syncTimer = 0, focusNext = {};

  function targetOf(pin) { return pin.target ? doc.querySelector('[data-rev-id="' + String(pin.target).replace(/["\\]/g, "") + '"]') : null; }
  // A target inside a closed details (outside its summary) is not drawn.
  function inClosedDetails(el) {
    for (var a = el.parentElement, prev = el; a; prev = a, a = a.parentElement)
      if (tagOf(a) === "details" && !a.open && tagOf(prev) !== "summary") return true;
    return false;
  }
  function pinById(id) { for (var i = 0; i < rev.state.pins.length; i++) if (rev.state.pins[i].id === id) return rev.state.pins[i]; return null; }
  function touch(pin) { pin.modified = new Date().toISOString().replace(/\.\d+Z$/, "Z"); }
  function el_(tag, cls, text) { var e = doc.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn_(label, text, cls) { var b = el_("button", cls || "rev-note-btn", text); b.type = "button"; if (label) b.setAttribute("aria-label", label); return b; }

  function removePinQuiet(pin) {
    var i = rev.state.pins.indexOf(pin);
    if (i >= 0) rev.state.pins.splice(i, 1);
    delete fresh[pin.id];
    if (embeddedPins().some(function (e) { return e.id === pin.id; }) && rev.state.deleted.indexOf(pin.id) < 0) rev.state.deleted.push(pin.id);
  }
  function removePin(pin) { removePinQuiet(pin); rev.save(); sync(); }
  // Fixed pins, including Fixed pins whose target is no longer on the page.
  function completedPins() { return rev.state.pins.filter(function (p) { return statusKey(p) === "done"; }); }
  var delAllBtn = null, delAllHost = null, delAllTimer = 0;
  function refreshDelAll() {
    if (!delAllBtn) return;
    var n = completedPins().length;
    if (n && !delAllBtn.parentNode) delAllHost.appendChild(delAllBtn);
    else if (!n && delAllBtn.parentNode) delAllBtn.remove();
    if (!n) { clearTimeout(delAllTimer); delAllTimer = 0; }
    if (!delAllTimer) delAllBtn.textContent = "Delete all completed";
  }
  function deleteAllCompleted() {
    var list = completedPins();
    if (!list.length) return;
    if (!delAllTimer) {
      delAllBtn.textContent = "Delete " + list.length + " completed? Click again";
      delAllTimer = setTimeout(function () { delAllTimer = 0; refreshDelAll(); }, 4000);
      return;
    }
    clearTimeout(delAllTimer); delAllTimer = 0;
    var undo = list.map(function (p) { return { pin: p, index: rev.state.pins.indexOf(p) }; });
    undo.forEach(function (u) { removePinQuiet(u.pin); });
    rev.save(); sync();
    rev.toast(undo.length + (undo.length === 1 ? " pin deleted" : " pins deleted"), "Undo", function () {
      if (!undo) return;
      undo.sort(function (x, y) { return x.index - y.index; }).forEach(function (u) {
        var di = rev.state.deleted.indexOf(u.pin.id); if (di >= 0) rev.state.deleted.splice(di, 1);
        u.pin.state = "hidden"; rev.state.pins.splice(Math.min(u.index, rev.state.pins.length), 0, u.pin);
      });
      undo = null; rev.save(); sync();
    }, 6000);
  }
  function setState(pin, st) {
    if (st === "editing") for (var k in notes) { var o = pinById(k); if (o && o !== pin && o.state === "editing") cancelEdit(o); }
    sessionOpen(pin.id, st !== "hidden");   // a reload in this tab brings back the notes it had open
    pin.state = st; touch(pin); rev.save(); sync();
  }
  function cancelEdit(pin) {
    var had = notes[pin.id] && notes[pin.id].contains(doc.activeElement);
    if (fresh[pin.id] && !(pin.text || "").trim()) {
      removePin(pin);
      if (had) { var tb = rev.ui.toolbar.querySelector('[data-rev-act="toggle"]'); if (tb) tb.focus({ preventScroll: true }); }   // the pin is gone, so focus goes to the tool bar
      return;
    }
    delete fresh[pin.id];
    setState(pin, (pin.text || "").trim() ? "open" : "hidden");
    var b = pinEls[pin.id];
    if (had && b) b.focus({ preventScroll: true });   // focus returns to the pin, so the keyboard user keeps their place
  }
  function saveEdit(pin, note) {
    var text = note.querySelector("textarea").value;
    if (!text.trim()) { if (fresh[pin.id]) removePin(pin); else cancelEdit(pin); return; }
    var chip = note.querySelector('.rev-chip[aria-pressed="true"]');
    pin.text = text.trim(); pin.intent = chip ? chip.textContent : "";
    pin.title = note.querySelector("input.rev-note-title").value.trim();
    if (note._pickColor) pin.color = note._pickColor;
    delete fresh[pin.id];
    note.setAttribute("data-saved", "");
    if (note.contains(doc.activeElement)) focusNext[pin.id] = true;   // keyboard save: keep focus in the note so Esc closes it
    sessionOpen(pin.id, true);   // a reload in this tab still shows the saved note
    setState(pin, "open");
  }
  function hideNote(pin) {
    var n = notes[pin.id];
    sessionOpen(pin.id, false);
    var pb = pinEls[pin.id];
    if (n && pb) { var nr = n.getBoundingClientRect(), pr = pb.getBoundingClientRect(); n.style.transformOrigin = (pr.left + 11 - nr.left) + "px " + (pr.top + 11 - nr.top) + "px"; }   // the note shrinks toward its pin
    if (n) n.setAttribute("data-hiding", "");
    var had = n && n.contains(doc.activeElement);
    setTimeout(function () {
      if (rev.state.pins.indexOf(pin) < 0) return;   // deleted during the 180 ms hide animation
      setState(pin, "hidden");
      var b = pinEls[pin.id];
      if (b && had) b.focus({ preventScroll: true });   // focus returns to the pin, so the keyboard user keeps their place
      if (b) { b.setAttribute("data-pulse", ""); setTimeout(function () { b.removeAttribute("data-pulse"); }, 200); }
    }, n ? 180 : 0);
  }
  function deletePin(pin) {
    var n = notes[pin.id], b = pinEls[pin.id], idx = rev.state.pins.indexOf(pin);
    if (n) n.setAttribute("data-removing", "");
    if (b) b.setAttribute("data-removing", "");
    setTimeout(function () {
      var undoCopy = { pin: pin, index: idx };   // one copy per delete, so two quick deletes undo separately
      removePin(pin);
      if (notePos[pin.id]) { delete notePos[pin.id]; saveNotePos(); }
      rev.toast("Pin deleted", "Undo", function () {
        if (!undoCopy) return;
        var di = rev.state.deleted.indexOf(pin.id); if (di >= 0) rev.state.deleted.splice(di, 1);
        pin.state = "hidden"; rev.state.pins.splice(Math.min(undoCopy.index, rev.state.pins.length), 0, pin);
        undoCopy = null; rev.save(); sync();
      }, 6000);
    }, 200);
  }
  // Moves the pin onto the whole section (step) around its target.
  function widenPin(pin) {
    var el = targetOf(pin), w = el && sectionElOf(el);
    if (!w) { rev.toast("This part of the page is not inside a section"); return; }
    pin.target = w.getAttribute("data-rev-id"); pin.kind = "sec"; pin.section = secSlug(w);
    pin.quote = { exact: (w.textContent || "").replace(/\s+/g, " ").trim().slice(0, 200), prefix: "", suffix: "" };
    touch(pin); rev.save(); sync();
  }

  // What the agent did with this pin in earlier rounds: newest first, at most two lines, plain text only.
  function historyLines(pin) {
    var h = (pin.history || []).slice(-2).reverse();
    if (!h.length) return null;
    var box = el_("div", "rev-history");
    h.forEach(function (x) { box.appendChild(el_("div", "rev-history-line", "Round " + x.round + ": " + (HIST_WORD[x.verdict] || x.verdict) + (x.reason ? " - " + x.reason : ""))); });
    return box;
  }
  function renderNote(pin, note) {
    var editing = pin.state === "editing", pb = pinEls[pin.id];
    note.textContent = "";
    var mvg = el_("div", "rev-note-move");
    mvg.title = "Drag to move the note; double-click to put it back"; mvg.tabIndex = 0; mvg.setAttribute("role", "button");
    mvg.setAttribute("aria-label", "Move note #" + pin.n + ". Arrow keys move it, Home puts it back");
    installNoteMove(pin, note, mvg); note.appendChild(mvg);
    var head = el_("div", "rev-note-head");
    head.appendChild(el_("span", "", "#" + pin.n));
    head.appendChild(el_("span", "rev-note-kind", (LABEL[pin.kind] || "Item") + (!editing && pin.intent ? " - " + pin.intent : "")));
    if (!editing) {
      head.appendChild(statusControl(pin));
      var hd = btn_("Hide note #" + pin.n, "Hide"); hd.addEventListener("click", function () { hideNote(pin); });
      head.appendChild(hd);
    }
    note.appendChild(head);
    var grip = el_("div", "rev-note-grip"); grip.setAttribute("aria-hidden", "true");
    grip.addEventListener("pointerdown", function (e) {
      e.preventDefault(); grip.setPointerCapture(e.pointerId);
      var x0 = e.clientX, w0 = note.offsetWidth;
      var mv = function (m) { pin.size = Math.max(NOTE_W, Math.min(NOTE_MAX, Math.round(w0 + m.clientX - x0))); note.style.width = pin.size + "px"; note.setAttribute("data-sized", ""); };
      var up = function () { grip.removeEventListener("pointermove", mv); grip.removeEventListener("pointerup", up); grip.removeEventListener("pointercancel", up); if (pin.size === NOTE_W) pin.size = 0; rev.save(); sync(); };
      grip.addEventListener("pointermove", mv); grip.addEventListener("pointerup", up); grip.addEventListener("pointercancel", up);
    });
    note.appendChild(grip);
    var foot = el_("div", "rev-note-foot");
    if (editing) {
      var chips = el_("div", "rev-chips");
      INTENTS.forEach(function (name) {
        var c = btn_("", name, "rev-chip"); c.setAttribute("aria-pressed", pin.intent === name ? "true" : "false");
        c.addEventListener("click", function () {
          var on = c.getAttribute("aria-pressed") !== "true";
          [].forEach.call(chips.children, function (x) { x.setAttribute("aria-pressed", "false"); });
          c.setAttribute("aria-pressed", on ? "true" : "false");
        });
        chips.appendChild(c);
      });
      note.appendChild(chips);
      var wb = btn_("Move this pin onto the whole section", "Pin whole section"); wb.addEventListener("click", function () { widenPin(pin); });
      var bg = btn_("Toggle a bigger note", "Bigger note"); bg.addEventListener("click", function () { pin.size = pin.size === NOTE_W * 2 ? 0 : NOTE_W * 2; rev.save(); sync(); });
      var tools = el_("div", "rev-note-tools"); tools.append(bg, wb); note.appendChild(tools);
      var ti = el_("input", "rev-note-title"); ti.type = "text"; ti.value = pin.title || ""; ti.placeholder = "Title (optional)"; ti.setAttribute("aria-label", "Pin title");
      note._pickColor = ""; note.appendChild(ti);
      note.appendChild(swatchRow(colorKey(pin), function (k) { note._pickColor = k; note.setAttribute("data-rev-color", k); }));
      var ta = el_("textarea"); ta.value = pin.text || ""; ta.setAttribute("aria-label", "Revision note"); ta.placeholder = "What should change here?";
      var grow = function () { ta.style.height = "auto"; ta.style.height = Math.min(320, Math.max(72, ta.scrollHeight)) + "px"; };
      ta.addEventListener("input", grow);
      ta.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); saveEdit(pin, note); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cancelEdit(pin); }
      });
      note.appendChild(ta);
      var sv = btn_("", "Save"); sv.title = "Ctrl+Enter"; sv.addEventListener("click", function () { saveEdit(pin, note); });
      var cn = btn_("", "Cancel"); cn.title = "Esc"; cn.addEventListener("click", function () { cancelEdit(pin); });
      foot.appendChild(sv); foot.appendChild(cn);
      ta.addEventListener("focus", function () { var d = placing[pin.id]; if (d && d.t1 == null) { d.t1 = performance.now(); delete placing[pin.id]; } });
      note._focus = function () { ta.focus({ preventScroll: true }); grow(); };
    } else {
      if (pin.title) note.appendChild(el_("b", "rev-note-title-text", pin.title));
      note.appendChild(el_("p", "rev-note-text", pin.text || ""));
      var hl = historyLines(pin); if (hl) note.appendChild(hl);
      var ed = btn_("", "Edit"); ed.title = "E"; ed.addEventListener("click", function () { setState(pin, "editing"); });
      foot.appendChild(ed);
      note._focus = focusNext[pin.id] ? function () { delete focusNext[pin.id]; ed.focus({ preventScroll: true }); } : null;
    }
    var del = btn_("", "Delete");
    del.setAttribute("data-danger", "");
    del.addEventListener("click", function () {
      var yes = btn_("", "Yes"), no = btn_("", "No"), ask = el_("span", "", "Delete?"), timer = 0;
      var restore = function () { clearTimeout(timer); ask.replaceWith(del); yes.remove(); no.remove(); };
      del.replaceWith(ask, yes, no);
      timer = setTimeout(restore, 3000);
      no.addEventListener("click", restore);
      yes.addEventListener("click", function () { clearTimeout(timer); deletePin(pin); });
      yes.focus();
    });
    foot.appendChild(del);
    note.appendChild(foot);
    note._st = pin.state;
    if (note._focus && note.isConnected) note._focus();
  }

  // Order: right gutter (284 px = 8 gap + 264 note + 12 edge, minus the pin list drawer), left margin (a wide target may use it too), above, below, then compact; always 12 px inside the viewport.
  var PANEL_W = 320;   // the pin list drawer's width in px; the page and post-its keep clear of it while it is open
  // True when text, an image or a control sits under the viewport box (x, y, NOTE_W wide, h tall); probes 5 columns every 24 px of height.
  // A probe point outside the viewport cannot be tested, so it counts as covered and the note moves off that gutter,
  // except below the bottom edge when the note starts inside the window: only controls and headings are tested there, so a note near the bottom stays full size when none is under it.
  // ctl true checks controls, links and images only, plus the target box tr (used for the compact note, which may sit over other plain text but never over a control or the text being revised).
  function coversContent(x, y, h, ctl, tr) {
    var pts = [], ys = [4];
    for (var yy = 28; yy < h - 4; yy += 24) ys.push(yy);
    ys.push(Math.max(4, h - 4));
    ys.forEach(function (dy) { pts.push([4, dy], [NOTE_W / 4, dy], [NOTE_W / 2, dy], [NOTE_W * 3 / 4, dy], [NOTE_W - 4, dy]); });
    var vh = doc.documentElement.clientHeight, vwid = doc.documentElement.clientWidth;
    return pts.some(function (d) {
      var px = x + d[0], py = y + d[1];
      if (py >= vh && y < vh && px >= 0 && px < vwid) {   // below the window: only controls and headings can be tested, by their boxes
        return Array.prototype.some.call(doc.querySelectorAll("input,textarea,button,select,a[href],img,svg,canvas,video,h1,h2,h3,h4,h5,h6"), function (e) {
          if (e.closest("[data-rev-ui]")) return false;
          var b = e.getBoundingClientRect();
          return b.width > 0 && px >= b.left && px <= b.right && py >= b.top && py <= b.bottom;
        });
      }
      if (px < 0 || py < 0 || px >= vwid || py >= vh) return true;
      if (ctl && tr && px >= tr.left && px <= tr.right && py >= tr.top && py <= tr.bottom) return true;
      var hit = doc.elementsFromPoint(px, py).filter(function (e) { return !e.closest("[data-rev-ui]"); })[0];
      if (!hit || hit === doc.documentElement || hit === doc.body) return false;
      if (/^(IMG|SVG|CANVAS|INPUT|BUTTON|TEXTAREA|SELECT|VIDEO)$/i.test(hit.tagName)) return true;
      if (hit.closest("a[href]")) return true;
      if (ctl) return false;
      return Array.prototype.some.call(hit.childNodes, function (c) { return c.nodeType === 3 && c.nodeValue.trim(); });
    });
  }
  // Tries right, left, above, then below the target and takes the first spot with no content under it; with none free, opens a compact note below.
  function layoutNote(pin, note, r) {
    var vw = doc.documentElement.clientWidth - (rev.state.panel ? PANEL_W : 0), left, top = r.top + scrollY, o = origin(), ok = false, h, cl;
    note.removeAttribute("data-compact");   // first, so the height below is the full one
    var NOTE_W = pin.size || 264; note.style.width = NOTE_W + "px";   // local on purpose: this note's own width
    h = note.offsetHeight; cl = Math.max(EDGE, Math.min(r.left, vw - NOTE_W - EDGE));   // cl: the clamped left that is probed and used
    if (r.right + 8 + NOTE_W + EDGE <= vw && !coversContent(r.right + 8, r.top, h)) { left = r.right + scrollX + 8; ok = true; }
    else if (r.left - 34 - NOTE_W >= EDGE && !coversContent(r.left - 34 - NOTE_W, r.top, h)) { left = r.left + scrollX - 34 - NOTE_W; ok = true; }
    else if (r.top - 8 - h >= EDGE && !coversContent(cl, r.top - 8 - h, h)) { left = r.left + scrollX; top = r.top + scrollY - 8 - h; ok = true; }
    else if (!coversContent(cl, r.bottom + 8, h)) { left = r.left + scrollX; top = r.bottom + scrollY + 8; ok = true; }
    if (!ok) {   // no free spot: slide the full note down the page, then try a compact note, and never cover a control
      var d, cands = [];
      for (d = 0; d <= 200; d += 40) cands.push(r.bottom + 8 + d);
      var y = cands.filter(function (yy) { return !coversContent(cl, yy, h); })[0];
      if (y === undefined && pin.state === "open") {
        note.setAttribute("data-compact", ""); h = note.offsetHeight;
        y = cands.filter(function (yy) { return !coversContent(cl, yy, h, true, r); })[0];
        if (y === undefined) y = cands.concat([r.top - 8 - h]).filter(function (yy) { return yy >= EDGE && !coversContent(cl, yy, h, true, r); })[0];
      }
      left = cl + scrollX; top = (y === undefined ? r.bottom + 8 : y) + scrollY;
    }
    left = Math.max(scrollX + EDGE, Math.min(left, scrollX + vw - NOTE_W - EDGE));
    top = Math.max(EDGE, top);
    left -= o.x; top -= o.y;
    note.style.left = left + "px"; note.style.top = top + "px";
  }

  // Sets the open animation's origin to the pin; call after the post-it reached its final position.
  function setOrigin(pin, note) {
    var pb = pinEls[pin.id];
    if (pb) note.style.setProperty("--rev-ox", Math.round(parseFloat(pb.style.left) - parseFloat(note.style.left) + 11) + "px " + Math.round(parseFloat(pb.style.top) - parseFloat(note.style.top) + 11) + "px");
  }

  // Moves a post-it just below the post-it it overlaps, plus an 8 px gap, and repeats (at most 40 times)
  // until it clears every post-it laid out earlier in this pass. Never hides a post-it.
  function avoidNotes(note, placed) {
    for (var n = 0; n < 40; n++) {
      var hit = placed.filter(function (q) { return overlaps(note, q); })[0];
      if (!hit) break;
      note.style.top = (noteBox(hit).bottom + 8) + "px";
    }
    placed.push(note);
  }

  // Box from layout size (offsetWidth/offsetHeight) and style left/top, so the scale(.2) open animation does not shrink it.
  function noteBox(n) {
    var l = parseFloat(n.style.left) || 0, t = parseFloat(n.style.top) || 0;
    return { left: l, top: t, right: l + n.offsetWidth, bottom: t + n.offsetHeight };
  }
  function overlaps(a, b) {
    var x = noteBox(a), y = noteBox(b);
    return !(x.right <= y.left || y.right <= x.left || x.bottom <= y.top || y.bottom <= x.top);
  }

  function makePinEl(pin) {
    var b = el_("button", "rev-pin");
    b.type = "button"; b.setAttribute("data-rev-ui", ""); b.setAttribute("data-new", ""); b.setAttribute("data-rev-pin", pin.id);
    b.innerHTML = "<span><b></b></span>";
    b.addEventListener("animationend", function () { b.removeAttribute("data-new"); });
    b.addEventListener("click", function () { if (pin.state === "hidden") setState(pin, (pin.text || "").trim() ? "open" : "editing"); });
    rev.ui.layer.appendChild(b);
    return b;
  }
  var STATUS_WORD = { done: "Fixed", "your-call": "Your call" };
  var STATUS_NAME = { "new": "Open", done: "Fixed", "your-call": "Your call" };
  var STATUS_PICK = [["new", "Open"], ["done", "Fixed"], ["your-call", "Your call"]];
  // Default pin color per status key: new = Open, done = Fixed, your-call = Your call.
  var STATUS_KEY = { "new": "yellow", done: "green", "your-call": "orange" };
  var STATUS_COLOR = {}; for (var sk in STATUS_KEY) STATUS_COLOR[sk] = PALETTE[STATUS_KEY[sk]];
  function statusKey(pin) { return STATUS_COLOR[pin.status] ? pin.status : "new"; }
  // The one status menu on screen: {btn, menu, out}; opening another one closes it.
  var openMenu = null;
  function closeMenu(refocus) {
    var m = openMenu; if (!m) return;
    openMenu = null; m.menu.remove(); m.btn.setAttribute("aria-expanded", "false");
    doc.removeEventListener("click", m.out, true);
    if (refocus) m.btn.focus({ preventScroll: true });
  }
  function setStatus(pin, st) { pin.status = st; touch(pin); rev.save(); sync(); }
  // Status control for a note or a list row: a menu button (Open, Fixed, Your call).
  function statusControl(pin) {
    var wrap = el_("span", "rev-status-wrap"), b = el_("button", "rev-status-btn", STATUS_NAME[statusKey(pin)]);
    b.type = "button"; b.setAttribute("aria-haspopup", "menu"); b.setAttribute("aria-expanded", "false"); b.setAttribute("aria-label", "Status of pin " + pin.n + ": " + STATUS_NAME[statusKey(pin)]);
    b.addEventListener("click", function (e) {
      e.stopPropagation();
      var was = openMenu && openMenu.btn === b; closeMenu(false);
      if (was) return;
      var menu = el_("div", "rev-status-menu"), items = [];
      menu.setAttribute("role", "menu");
      STATUS_PICK.forEach(function (d) {
        var it = el_("button", "rev-status-item", d[1]); it.type = "button"; it.setAttribute("role", "menuitem"); it.tabIndex = -1;
        if (statusKey(pin) === d[0]) it.setAttribute("aria-current", "true");
        it.addEventListener("click", function (ev) { ev.stopPropagation(); closeMenu(true); setStatus(pin, d[0]); });
        items.push(it); menu.appendChild(it);
      });
      menu.addEventListener("keydown", function (ev) {
        var i = items.indexOf(doc.activeElement), k = ev.key;
        if (k === "Escape") closeMenu(true);
        else if (k === "ArrowDown") items[Math.min(items.length - 1, i + 1)].focus();
        else if (k === "ArrowUp") items[Math.max(0, i - 1)].focus();
        else if (k === "Enter" || k === " ") { if (i >= 0) items[i].click(); }
        else if (k !== "Tab") return;
        else { closeMenu(false); return; }
        ev.preventDefault(); ev.stopPropagation();
      });
      var out = function (ev) { if (!menu.contains(ev.target) && ev.target !== b) closeMenu(false); };
      doc.addEventListener("click", out, true);
      wrap.appendChild(menu); b.setAttribute("aria-expanded", "true");
      openMenu = { btn: b, menu: menu, out: out };
      (items.filter(function (x) { return x.hasAttribute("aria-current"); })[0] || items[0]).focus({ preventScroll: true });
    });
    wrap.appendChild(b);
    return wrap;
  }
  function colorKey(pin) { return normColor(pin.color) || STATUS_KEY[statusKey(pin)]; }
  function paintOf(pin) { return PALETTE[colorKey(pin)]; }
  // Eight swatch buttons; pick(key) runs on a click and the pressed one is marked.
  function swatchRow(cur, pick) {
    var w = el_("div", "rev-swatches"); w.setAttribute("role", "group"); w.setAttribute("aria-label", "Pin color");
    PALETTE_KEYS.forEach(function (k) {
      var b = el_("button", "rev-swatch"); b.type = "button"; b.setAttribute("data-rev-swatch", k); b.setAttribute("aria-label", k); b.title = k;
      b.setAttribute("aria-pressed", k === cur ? "true" : "false");
      b.addEventListener("click", function (e) {
        e.stopPropagation();
        [].forEach.call(w.children, function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        pick(k);
      });
      w.appendChild(b);
    });
    return w;
  }
  // Black or white text, whichever reads better on the hex color.
  function inkOn(hex) {
    var m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex || ""); if (!m) return "#1B1B1B";
    return (0.299 * parseInt(m[1], 16) + 0.587 * parseInt(m[2], 16) + 0.114 * parseInt(m[3], 16)) > 150 ? "#1B1B1B" : "#FFFFFF";
  }
  // data-rev-color holds the palette key: the painted one, else the status default.
  function markPainted(el, pin) { el.setAttribute("data-rev-color", colorKey(pin)); }
  function makeNoteEl(pin) {
    var note = el_("div", "rev-note"); note.setAttribute("data-rev-note", pin.id);
    note.setAttribute("data-rev-ui", ""); if (root.hasAttribute("data-rev-mounted")) note.setAttribute("data-new", "");   // a note restored at start-up does not animate
    note.setAttribute("role", "dialog");
    note.addEventListener("animationend", function () { note.removeAttribute("data-new"); note.removeAttribute("data-saved"); });
    note.addEventListener("keydown", function (e) {
      if (pin.state !== "open") return;
      if (e.key === "Escape") { e.stopPropagation(); hideNote(pin); }
      else if ((e.key === "e" || e.key === "E") && !e.target.closest("button")) setState(pin, "editing");
    });
    note._seq = ++openSeq;
    return note;
  }

  // Draws (or removes) the post-it of one pin next to the box r.
  function drawNote(pin, r, placed) {
    var note = notes[pin.id], want = pin.state !== "hidden";
    if (!want) { if (note) { note.remove(); delete notes[pin.id]; } return; }
    var created = !note;
    if (created) { note = notes[pin.id] = makeNoteEl(pin); rev.ui.layer.appendChild(note); }
    if (created || note._st !== pin.state) renderNote(pin, note);
    note.setAttribute("data-state", pin.state);
    note.setAttribute("data-parity", pin.n % 2 ? "odd" : "even");
    if (pin.state === "editing" && note._pickColor) note.setAttribute("data-rev-color", note._pickColor);   // an unsaved swatch pick survives a redraw (Bigger note)
    else markPainted(note, pin);
    var sb = note.querySelector(".rev-status-btn");
    if (sb) { sb.textContent = STATUS_NAME[statusKey(pin)]; sb.setAttribute("aria-label", "Status of pin " + pin.n + ": " + STATUS_NAME[statusKey(pin)]); }
    if (pin.size) note.setAttribute("data-sized", ""); else note.removeAttribute("data-sized");   // a resized note sits straight, so its width is its box width
    note.setAttribute("aria-label", "Post-it for pin " + pin.n);
    layoutNote(pin, note, r);
    note._home = { left: parseFloat(note.style.left) || 0, top: parseFloat(note.style.top) || 0 };
    var np = notePos[pin.id];
    if (np) {   // a moved post-it keeps the reader's spot: it skips the push-down but other post-its still avoid it
      var c = clampToPin(pin, note, note._home.left + np.dx, note._home.top + np.dy);
      note.style.left = c.left + "px"; note.style.top = c.top + "px"; note.setAttribute("data-moved", ""); placed.push(note);
    } else { note.removeAttribute("data-moved"); avoidNotes(note, placed); }
    setOrigin(pin, note);
    leaderLine(pin, note);
  }

  // Redraws every pin and post-it from rev.state.pins; safe to call at any time.
  function sync() {
    syncTimer = 0;
    if (!rev.ui.layer) return;
    var pins = rev.state.pins, live = {}, perTarget = {}, placed = [], pinBoxes = [], o = origin();
    if (!leaders) {
      leaders = doc.createElementNS("http://www.w3.org/2000/svg", "svg");
      leaders.setAttribute("class", "rev-leaders"); leaders.setAttribute("data-rev-ui", ""); leaders.setAttribute("aria-hidden", "true");
      rev.ui.layer.appendChild(leaders);
    }
    while (leaders.firstChild) leaders.removeChild(leaders.firstChild);
    pins.forEach(function (p) { pinEls[p.id] || (pinEls[p.id] = makePinEl(p)); });
    var items = pins.map(function (p, i) { return { pin: p, el: targetOf(p), i: i }; }).filter(function (x) { return x.el && !inClosedDetails(x.el); });
    items.sort(function (a, b) { var c = a.el.compareDocumentPosition(b.el); return c & 4 ? -1 : c & 2 ? 1 : a.i - b.i; });
    items.forEach(function (x, n) {
      var pin = x.pin, r = x.el.getBoundingClientRect(), k = perTarget[pin.target] = (perTarget[pin.target] || 0) + 1, off = (k - 1) * 16;
      live[pin.id] = true;
      var b = pinEls[pin.id] || (pinEls[pin.id] = makePinEl(pin));
      b.setAttribute("data-rev-target", pin.target);
      b.firstChild.firstChild.textContent = pin.n;
      b.setAttribute("aria-label", "Pin " + pin.n + ": " + (pin.text || (pin.quote && pin.quote.exact) || "").slice(0, 60));
      if (pin.status === "done") b.setAttribute("data-done", ""); else b.removeAttribute("data-done");
      var paint = paintOf(pin); markPainted(b, pin); b.style.backgroundColor = paint; b.style.color = inkOn(paint);
      b.style.display = k > MAX_DRAWN ? "none" : "";
      var more = b.querySelector(".rev-pin-more");
      if (k === 1) {
        var total = pins.filter(function (q) { return q.target === pin.target; }).length;
        if (total > MAX_DRAWN) { if (!more) { more = el_("span", "rev-pin-more"); b.appendChild(more); } more.textContent = "+" + (total - MAX_DRAWN); }
        else if (more) more.remove();
      }
      if (r.left < 30) { b.setAttribute("data-corner", ""); b.style.left = (r.right + scrollX - o.x - 22 - off) + "px"; b.style.top = (r.top + scrollY - o.y - 12) + "px"; }   // above the corner, so the badge sits off the text
      else { b.removeAttribute("data-corner"); b.style.left = (r.left + scrollX - o.x - 26 - off) + "px"; b.style.top = (r.top + scrollY - o.y + 2) + "px"; }
      var px = parseFloat(b.style.left), py = parseFloat(b.style.top);
      var minPx = EDGE - o.x, hitsPin = function () { return pinBoxes.some(function (q) { return Math.abs(q[0] - px) < 24 && Math.abs(q[1] - py) < 24; }); };
      px = Math.max(px, minPx);   // a stepped pin never goes past the left edge: it steps down instead
      for (var s = 0; s < 6 && k <= MAX_DRAWN && hitsPin(); s++) { if (px - 24 >= minPx) px -= 24; else py += 24; }
      b.style.left = px + "px"; b.style.top = py + "px";
      if (k <= MAX_DRAWN) pinBoxes.push([px, py]);   // a pin hidden by the per-target cap takes no stacking slot
      drawNote(pin, r, placed);
    });
    // A pin whose target is not on this page still gets a badge, in a row at the top right of the page; its note opens beside the badge.
    pins.filter(function (p) { return !targetOf(p); }).forEach(function (pin, k) {
      var b = pinEls[pin.id] || (pinEls[pin.id] = makePinEl(pin)), paint = paintOf(pin);
      live[pin.id] = true;
      b.setAttribute("data-rev-target", pin.target); b.setAttribute("data-orphan", ""); b.removeAttribute("data-done");
      b.firstChild.firstChild.textContent = pin.n;
      b.setAttribute("aria-label", "Pin " + pin.n + " (not found on this page): " + (pin.text || "").slice(0, 60));
      markPainted(b, pin); b.style.backgroundColor = paint; b.style.color = inkOn(paint);
      b.style.left = (doc.documentElement.clientWidth - (rev.state.panel ? PANEL_W : 0) - 40 - k * 26 + scrollX - o.x) + "px"; b.style.top = (12 + scrollY - o.y) + "px";
      drawNote(pin, b.getBoundingClientRect(), placed);
    });
    for (var pid in pinEls) if (!live[pid]) { pinEls[pid].remove(); delete pinEls[pid]; }
    for (var nid in notes) if (!live[nid]) { notes[nid].remove(); delete notes[nid]; }
    var anyOpen = pins.some(function (p) { return live[p.id] && p.state !== "hidden"; }), ha = rev.ui.toolbar.querySelector('[data-rev-act="hideall"]');
    if (ha) { var lab = anyOpen ? "Hide all post-its" : "Show all post-its"; ha.setAttribute("aria-label", lab); ha.lastChild.textContent = lab; }
  }
  function syncSoon() { clearTimeout(syncTimer); syncTimer = setTimeout(sync, 100); }
  rev.sync = sync;

  function installPins() {
    rev.state.pins = rev.state.pins.filter(function (p) {
      if (p.state === "editing") { if (!(p.text || "").trim()) return false; p.state = "open"; }
      if (p.state !== "open" && p.state !== "hidden") p.state = "hidden";
      return true;
    });
    rev.on("action", function (e) {
      if (e.detail.act !== "hideall") return;
      var shows = function (p) { var t = targetOf(p); return !t || !inClosedDetails(t); };
      var any = rev.state.pins.some(function (p) { return shows(p) && p.state !== "hidden"; });
      rev.state.pins.forEach(function (p) { if (!shows(p)) return; if (any) { p.state = "hidden"; sessionOpen(p.id, false); } else if ((p.text || "").trim()) { p.state = "open"; } });
      rev.save(); sync();
    });
    window.addEventListener("resize", syncSoon);
    doc.addEventListener("toggle", syncSoon, true);
    if (window.ResizeObserver) new ResizeObserver(syncSoon).observe(doc.body);
    // A page edit outside the layer (a block inserted above a pin) moves targets: redraw before the next frame, never for the layer's own changes.
    new MutationObserver(function (recs) { if (recs.some(function (r) { return !rev.ui.layer.contains(r.target) && !(r.target.closest && r.target.closest('[data-rev-ui]')); })) sync(); }).observe(doc.body, { childList: true, subtree: true });
    sync();
  }

  function place(el, method) {
    if (!el.getAttribute("data-rev-id")) stampIds();
    var id = el.getAttribute("data-rev-id");
    if (!id) return null;
    var now = new Date().toISOString().replace(/\.\d+Z$/, "Z"), text = (el.textContent || "").replace(/\s+/g, " ").trim();
    var pin = { id: uuid(), target: id, kind: kindOf(el), section: sectionOf(el) || "", intent: "", text: "", state: "editing", status: "new",
      n: rev.state.nextN++, born: pageRound, created: now, modified: now, quote: { exact: text.slice(0, 200), prefix: "", suffix: "" } };
    rev.state.pins.push(pin);
    fresh[pin.id] = true;
    var detail = { targetId: id, method: method, t0: t0, t1: null, inputs: { contextmenu: 1, click: 1, drag: 2, key: 1 }[method], pin: pin };
    placing[pin.id] = detail;   // the note textarea focus handler fills t1
    rev.save();
    sync();
    if (detail.t1 == null) detail.t1 = performance.now();   // page without focus: no focus event fired
    delete placing[pin.id];
    rev.emit("placed", detail);
    return pin;
  }
  rev.place = place; rev.widen = widen;

  function endDrag(target) {
    var g = dragging; dragging = null;
    if (!g) return;
    showHi(null);
    if (target) { g.remove(); place(target, "drag"); return; }
    var r = rev.ui.toolbar.querySelector('[data-rev-act="pinsource"]').getBoundingClientRect();
    g.setAttribute("data-return", ""); g.style.left = (r.left + r.width / 2) + "px"; g.style.top = (r.top + r.height / 2) + "px";
    setTimeout(function () { g.remove(); }, 180);
  }
  function moveGhost(e) { dragging.style.left = e.clientX + "px"; dragging.style.top = e.clientY + "px"; }

  function installPlacement() {
    // right-click: capture phase, skipped on Shift, mode off, blank space and runtime UI
    doc.addEventListener("contextmenu", function (e) {
      if (rev.state.mode !== "on" || e.shiftKey) return;
      var el = resolveThrough(e);
      if (!el) return;
      e.preventDefault(); t0 = performance.now();
      place(el, "contextmenu");
    }, true);

    rev.on("mode", function (e) { if (e.detail.mode !== "on") showHi(null); });

    // drag a pin from the toolbar: pointer events, ghost follows, highlight under it
    rev.ui.toolbar.addEventListener("pointerdown", function (e) {
      var b = e.target.closest('[data-rev-act="pinsource"]');
      if (!b || e.button !== 0) return;
      e.preventDefault(); t0 = performance.now();
      dragging = doc.createElement("div"); dragging.className = "rev-ghost"; dragging.setAttribute("data-rev-ui", "");
      rev.ui.layer.appendChild(dragging); moveGhost(e);
    });
    doc.addEventListener("pointermove", function (e) {
      if (dragging) { moveGhost(e); showHi(resolveFrom(doc.elementFromPoint(e.clientX, e.clientY))); return; }
      if (rev.state.mode !== "on") return;
      lastNode = e.target;
      clearTimeout(hoverTimer);   // right-click highlight waits 80 ms so fast travel does not flicker
      hoverTimer = setTimeout(function () { showHi(lastNode && lastNode.closest && !lastNode.closest("[data-rev-ui]") ? resolveFrom(lastNode) : null); }, 80);
    }, { passive: true });
    doc.addEventListener("pointerup", function (e) { if (dragging) endDrag(resolveFrom(doc.elementFromPoint(e.clientX, e.clientY))); });

    // keyboard: J K move, Enter pins, L list, Alt+Up/Down widen/narrow, Esc closes the top-most thing
    var trail = [], keyHint = false;
    doc.addEventListener("keydown", function (e) {
      var t = e.target, tag = t && t.localName;
      if (e.ctrlKey || e.metaKey || tag === "input" || tag === "textarea" || tag === "select" || (t && t.isContentEditable)) return;
      var navKey = e.key.toLowerCase() === "j" || e.key.toLowerCase() === "k" || (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown"));
      if (e.key !== "Escape" && t && t.closest && t.closest("[data-rev-ui]") && !(navKey && t.closest(".rev-pin"))) return;   // keys on a revision control belong to that control; a focused pin still lets J/K and Alt+Up/Down through
      if (e.key === "Escape") {
        if (dragging) endDrag(null); else showHi(null);
        return;
      }
      if (rev.state.mode !== "on") return;
      var k = e.key.toLowerCase();
      if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown") && hiTarget) {
        e.preventDefault();
        if (e.key === "ArrowUp") { var w = widen(hiTarget); if (w) { trail.push(hiTarget); showHi(w); } }
        else if (trail.length) showHi(trail.pop());
      } else if (e.altKey) return;
      else if (k === "j" || k === "k") {
        var all = [].filter.call(doc.querySelectorAll("[data-rev-id]"), function (n) { return !n.closest("[data-rev-ui]") && !n.querySelector("[data-rev-id]") && sizeOk(n) && getComputedStyle(n).visibility !== "hidden"; });
        var i = all.indexOf(hiTarget), n2 = all[k === "j" ? i + 1 : (i < 0 ? all.length : i) - 1];
        if (i < 0 && hiTarget) {   // hiTarget is a container (after Alt+Up): continue from its position
          var after = all.filter(function (n) { return hiTarget.compareDocumentPosition(n) & 4 && !hiTarget.contains(n); }), before = all.filter(function (n) { return hiTarget.compareDocumentPosition(n) & 2; });
          n2 = k === "j" ? after[0] : before[before.length - 1];
        }
        if (n2) { trail = []; n2.scrollIntoView({ block: "nearest" }); showHi(n2); if (!keyHint) { keyHint = true; rev.toast("Keys: J/K move, Enter pins, Alt+Up widens, Esc closes", null, null, 6000); } }
      } else if (k === "enter" && hiTarget) { e.preventDefault(); t0 = performance.now(); place(hiTarget, "key"); }
      else if (k === "l") rev.emit("action", { act: "list", button: null });
    });
  }

  /* ---------- list panel and TOC markers (design ## Pin list panel and TOC markers) ---------- */
  var ENTRY_SEL = 'nav a[href^="#"], .toc a[href^="#"], .stepmap [data-go], .steps-list [data-go], details.lvl > summary';
  var panelBody, panelFilter, panelChips, panelStrip, statusFilter = "all", confirming = false, panelTimer = 0, tocTimer = 0;

  function entryTarget(e) {
    var r = e.getAttribute("href") || e.getAttribute("data-go") || "";
    return r.length > 1 && r.charAt(0) === "#" ? doc.getElementById(r.slice(1)) : null;
  }
  function summaryOf(d) { return d.querySelector(":scope > summary"); }
  function groupEl(el) {
    var d = el.closest("details.lvl");
    for (var a = el; !d && a && a !== doc.body; a = a.parentElement) if (a.id) d = a;
    return d;
  }
  function groupLabel(g, pin) {
    var h = g && (summaryOf(g) || g.querySelector("h1,h2,h3,h4"));
    var t = ((h || g || {}).textContent || "").replace(/\s+/g, " ").trim();
    // a heading holding its text twice (split-text screen-reader copy + visible words) prints once; case and spaces ignored
    var s = t.replace(/\s/g, ""), n = s.length / 2;
    if (n >= 3 && n % 1 === 0 && s.slice(0, n).toLowerCase() === s.slice(n).toLowerCase())
      for (var i = 0, c = 0; i < t.length; i++) if (/\S/.test(t[i]) && ++c === n) { t = t.slice(0, i + 1); break; }
    return (t.length > 60 ? t.slice(0, 59).trimEnd() + "..." : t) || "Page";
  }
  function pinsByDocOrder() {
    return rev.state.pins.map((p, i) => { return { pin: p, el: targetOf(p), i: i }; }).sort((a, b) => {
      if (!a.el || !b.el) return (a.el ? 1 : 0) - (b.el ? 1 : 0) || a.i - b.i;
      var c = a.el.compareDocumentPosition(b.el); return c & 4 ? -1 : c & 2 ? 1 : a.i - b.i;
    });
  }

  // Nearest heading with an id that comes before el in document order; el itself does not count.
  var HEAD_SEL = "h1[id],h2[id],h3[id],h4[id]";
  function headingBefore(el) {
    for (var a = el; a && a !== doc.body; a = a.parentElement)
      for (var s = a.previousElementSibling; s; s = s.previousElementSibling) {
        if (s.matches(HEAD_SEL)) return s;
        var q = s.querySelectorAll(HEAD_SEL); if (q.length) return q[q.length - 1];
      }
    return null;
  }
  function badge(b, n) { b.setAttribute("data-n", n); b.setAttribute("aria-label", n + " revision pins"); }
  function paintToc() {
    tocTimer = 0;
    var entries = [].filter.call(doc.querySelectorAll(ENTRY_SEL), e => { return !e.closest("[data-rev-ui]"); }), count = new Map();
    function add(e) { if (e) count.set(e, (count.get(e) || 0) + 1); }
    var links = entries.filter(e => e.matches("a[href]")), mirror = new Map();
    pinsByDocOrder().forEach(x => {
      var hit = null, d = x.el && x.el.closest("details.lvl"), s;
      if (!x.el) return;
      if (d && entries.indexOf(summaryOf(d)) >= 0) hit = summaryOf(d);
      for (var a = x.el; a && !hit; a = a.parentElement)
        if (a.id) entries.forEach(e => { if (!hit && entryTarget(e) === a) hit = e; });
      add(hit);
      var link = null;   // the Contents link also counts: by section id, else (flat page) by the heading above the pin
      for (a = x.el; a && !link; a = a.parentElement) if (a.id) links.forEach(e => { if (!link && entryTarget(e) === a) link = e; });
      for (var h = link ? null : x.el.querySelector(HEAD_SEL) || headingBefore(x.el); h && !link; h = headingBefore(h)) links.forEach(e => { if (!link && entryTarget(e) === h) link = e; });
      if (link && link !== hit) mirror.set(link, (mirror.get(link) || 0) + 1);
      for (var c = x.el.parentElement; c; c = c.parentElement)   // closed details: its summary shows the count
        if (tagOf(c) === "details" && !c.open) { s = summaryOf(c); if (s !== hit) add(s); break; }
    });
    mirror.forEach((n, e) => { if (count.has(e)) { count.set(e, count.get(e) + n); mirror.delete(e); } });   // one badge per link, with the total
    // rev-toc-badge marks the pin's own entry; rev-toc-link-badge repeats that count on the side Contents link
    [["rev-toc-badge", count], ["rev-toc-link-badge", mirror]].forEach(([cls, map]) => {
      [].forEach.call(doc.querySelectorAll("." + cls), b => {
        var n = map.get(b.parentElement); map.delete(b.parentElement);
        if (n) badge(b, n); else b.remove();
      });
      map.forEach((n, e) => { var b = el_("span", cls); b.setAttribute("data-rev-ui", ""); badge(b, n); e.appendChild(b); });
    });
    rev.ui.toolbar.querySelector('[data-rev-act="list"]').setAttribute("data-count", rev.state.pins.length || "");
  }
  function tocSoon() { clearTimeout(tocTimer); tocTimer = setTimeout(paintToc, 100); }

  function locate(pin, edit) {
    var el = targetOf(pin);
    if (!el) {   // a pin whose target is not on this page has no place to scroll to, but its note can still open beside its badge
      if (pin.state === "hidden") setState(pin, (pin.text || "").trim() ? "open" : "editing"); else rev.toast("Pin target not found");
      return;
    }
    for (var a = el.parentElement; a; a = a.parentElement) if (tagOf(a) === "details") a.open = true;
    if (edit) setState(pin, "editing");
    else if (pin.state === "hidden") setState(pin, (pin.text || "").trim() ? "open" : "editing");
    el.scrollIntoView({ block: "center" });
    sync(); syncSoon(); showHi(el); hiEl.setAttribute("data-pulse", "");
    setTimeout(() => { hiEl.removeAttribute("data-pulse"); if (hiTarget === el) showHi(null); }, 950);
  }
  function askIn(btn, question, onYes) {
    var yes = btn_("", "Yes"), no = btn_("", "No"), ask = el_("span", "", question), timer = 0;
    var done = () => { clearTimeout(timer); confirming = false; ask.replaceWith(btn); yes.remove(); no.remove(); };
    confirming = true; btn.replaceWith(ask, yes, no); timer = setTimeout(done, 3000); yes.focus();
    no.addEventListener("click", e => { e.stopPropagation(); done(); });
    yes.addEventListener("click", e => { e.stopPropagation(); done(); onYes(); });
  }
  function copyMarkdown() {
    var text = pinsByDocOrder().map((x, n) => {
      var p = x.pin, g = x.el && groupEl(x.el);
      return p.n + ". " + (x.el ? groupLabel(g, p) : "Not found on this page") + " - " + (LABEL[p.kind] || "Item") + ": " + (p.text || "").replace(/\s+/g, " ").trim();
    }).join("\n");
    var t = el_("textarea"); t.value = text; doc.body.appendChild(t); t.select(); doc.execCommand("copy"); t.remove();
    rev.toast("Copied " + rev.state.pins.length + " pins");
  }

  function x_el(pin) { return targetOf(pin); }
  // Status filter chips with counts (All, Open, Fixed, Your call); they filter list rows only.
  function renderChips() {
    var counts = { all: rev.state.pins.length, newround: rev.state.pins.filter(p => (p.born || 1) === pageRound).length };
    rev.state.pins.forEach(p => { var k = statusKey(p); counts[k] = (counts[k] || 0) + 1; });
    panelChips.textContent = "";
    [["all", "All"], ["new", "Open"], ["done", "Fixed"], ["your-call", "Your call"]].concat(pageRound > 1 ? [["newround", "New this round"]] : []).forEach(d => {
      var text = d[1] + " " + (counts[d[0]] || 0);
      if (!rev.state.panel) { panelChips.appendChild(el_("span", "rev-legend-item", text)); return; }   // a closed list shows plain text, so no hidden button counts as a visible chip
      var c = btn_("", text, "rev-chip");
      c.setAttribute("aria-pressed", statusFilter === d[0] ? "true" : "false");
      c.addEventListener("click", () => { statusFilter = d[0]; renderPanel(); });
      panelChips.appendChild(c);
    });
  }
  // One line at the top of the pin list: the round, what the agent did last round, and how many pins are archived.
  function renderStrip() {
    var c = { done: 0, kept: 0, orphaned: 0 }, any = false;
    rev.state.pins.forEach(p => { var h = (p.history || [])[(p.history || []).length - 1]; if (h && h.round === pageRound - 1 && c[h.verdict] != null) { c[h.verdict]++; any = true; } });
    var t = "Round " + pageRound + ".";
    if (any) t += " Last round: " + [["done", "fixed"], ["kept", "kept"], ["orphaned", "not found"]].filter(d => c[d[0]]).map(d => c[d[0]] + " " + d[1]).join(", ") + ".";
    if (archiveItems.length) t += " Archived: " + archiveItems.length + ".";
    panelStrip.textContent = t;
  }
  function renderPanel() {
    panelTimer = 0;
    if (confirming || !panelBody) return;
    var q = panelFilter.value.trim().toLowerCase(), groups = [], byKey = new Map();
    panelBody.textContent = "";
    refreshDelAll();
    renderChips();
    renderStrip();
    pinsByDocOrder().forEach(x => {
      if (statusFilter === "newround") { if ((x.pin.born || 1) !== pageRound) return; }
      else if (statusFilter !== "all" && statusKey(x.pin) !== statusFilter) return;
      var g = x.el ? groupEl(x.el) : null, key = x.el ? (g || "page") : "orphan", label = x.el ? groupLabel(g, x.pin) : "Not found on this page";
      if (q && (x.pin.text || "").toLowerCase().indexOf(q) < 0 && (x.pin.title || "").toLowerCase().indexOf(q) < 0 && label.toLowerCase().indexOf(q) < 0) return;
      if (!byKey.has(key)) { var grp = { key: key, label: label, rows: [] }; byKey.set(key, grp); if (key === "orphan") groups.unshift(grp); else groups.push(grp); }
      byKey.get(key).rows.push(x.pin);
    });
    if (!groups.length) panelBody.appendChild(el_("p", "rev-panel-empty", "No pins yet. Right-click anything to add one."));
    groups.forEach(grp => {
      var wrap = el_("div", grp.key === "orphan" ? "rev-orphan" : "");
      wrap.append(el_("div", "rev-group rev-panel-group", grp.label));
      grp.rows.forEach(pin => {
        var row = el_("div", "rev-row rev-panel-row"), pb = pinEls[pin.id], head = el_("div", "rev-row-head"), q40 = pin.quote && pin.quote.exact;
        row.tabIndex = 0; row._pin = pin;
        // row: "#n" + intent + status / bold title / what to change / "Pinned on: <kind> - <quote>" / actions
        head.append(el_("b", "rev-row-n", "#" + pin.n));
        if (pin.intent) head.append(el_("span", "rev-chip", pin.intent));
        head.append(statusControl(pin));
        markPainted(row, pin); row.style.borderLeft = "6px solid " + paintOf(pin);
        row.append(head);
        row.append(el_("div", "rev-row-title", pin.title || (pin.text || "").split("\n")[0].slice(0, 60) || "(no title)"));
        row.append(el_("div", "rev-row-text", pin.text || "(no comment yet)"));
        var hl = historyLines(pin); if (hl) row.append(hl);
        var where = "Pinned on: " + (LABEL[pin.kind] || "Item") + (q40 ? ' - "' + (q40.length > 60 ? q40.slice(0, 60).replace(/\s+\S*$/, "") + "..." : q40) + '"' : "");
        row.append(el_("div", "rev-row-where", where));
        var acts = el_("div", "rev-row-acts"), isOpen = pin.state === "open" || pin.state === "editing";
        var op = btn_("", isOpen ? "Hide" : "Show"), ed = btn_("", "Edit"), del = btn_("", "Delete");
        del.classList.add("rev-row-del");
        op.addEventListener("click", e => { e.stopPropagation(); if (isOpen) hideNote(pin); else locate(pin, false); });
        ed.addEventListener("click", e => { e.stopPropagation(); locate(pin, true); });
        del.addEventListener("click", e => { e.stopPropagation(); askIn(del, "Delete?", () => { deletePin(pin); }); });
        var dot = el_("span", "rev-row-dot"); dot.style.backgroundColor = paintOf(pin); dot.setAttribute("aria-hidden", "true"); head.prepend(dot);
        acts.append(op, ed, del); row.append(acts);
        row.addEventListener("click", () => { locate(pin, false); });
        wrap.appendChild(row);
      });
      panelBody.appendChild(wrap);
    });
  }
  function setPanel(on) {
    rev.state.panel = on; rev.ui.panel.toggleAttribute("data-open", on); root.toggleAttribute("data-rev-panel", on);
    rev.ui.toolbar.querySelector('[data-rev-act="list"]').setAttribute("aria-pressed", on);
    if (on) renderPanel(); else renderChips();
    rev.save();
    sync(); syncSoon();   // the page may reflow around the panel: redraw the overlay now and once more after it settles
  }

  /* ---------- Save revisions (design ## Save and export, decision D8) ---------- */
  function annotationPage() {
    var page = { "@context": "http://www.w3.org/ns/anno.jsonld", type: "AnnotationPage", "rev:doc": docId,
      items: rev.state.pins.filter(p => (p.text || "").trim()).map(p => {   // a pin with no comment has nothing to revise
        var item = { id: p.id, type: "Annotation", motivation: "editing", created: p.created, modified: p.modified,
          body: Object.assign({ type: "TextualBody", format: "text/plain", purpose: "editing", value: p.text }, p.title ? { title: p.title } : {}),
          target: { source: "urn:rev:" + docId, selector: [
            { type: "CssSelector", value: '[data-rev-id="' + p.target + '"]' },
            { type: "TextQuoteSelector", exact: (p.quote && p.quote.exact) || p.target, prefix: (p.quote && p.quote.prefix) || "", suffix: (p.quote && p.quote.suffix) || "" }] },
          "rev:kind": p.kind, "rev:section": p.section, "rev:intent": p.intent, "rev:state": p.state, "rev:status": p.status, "rev:n": p.n };
        if (p.color) item["rev:color"] = p.color;
        if (p.size) item["rev:size"] = p.size;
        if (p.born > 1) item["rev:born"] = p.born;
        if (p.history && p.history.length) item["rev:history"] = p.history;
        return item;
      }) };
    if (pageRound > 1) page["rev:round"] = pageRound;
    page["rev:nextN"] = rev.state.nextN;
    if (archiveItems.length) page["rev:archive"] = archiveItems;
    return page;
  }
  function exportHtml() {
    var snap = window.__revSnap, snapEl = doc.querySelector("script[data-rev=snap]");
    if (!snap || !snapEl) return null;
    snap = snap.replace(/<script[^>]*id="rev-annotations"[^>]*>[\s\S]*?<\/script>\n?/g, "");
    var tail = [].filter.call(doc.querySelectorAll("body script"), s => {
      return (snapEl.compareDocumentPosition(s) & 4) && s.id !== "rev-annotations";
    }).map(s => s.outerHTML).join("\n");
    var json = JSON.stringify(annotationPage(), null, 1).replace(/</g, "\\u003c");
    var block = '<script type="application/ld+json" id="rev-' + 'annotations">' + json + "</script>";
    var at = snap.lastIndexOf("</body>");
    return "<!DOCTYPE html>\n" + (at < 0 ? snap + tail + block : snap.slice(0, at) + tail + "\n" + block + "\n" + snap.slice(at));
  }
  function saveRevisions() {
    var html = exportHtml();
    if (html == null) { rev.toast("Save failed: this page has no snapshot - rebuild it with revision.py inject"); return; }
    var d = new Date(), p2 = n => ("0" + n).slice(-2);
    var stem = docId.replace(/-[0-9a-f]{8}$/, "");
    var name = stem + ".rev-" + d.getFullYear() + p2(d.getMonth() + 1) + p2(d.getDate()) + "-" + p2(d.getHours()) + p2(d.getMinutes()) + ".html";
    var btn = rev.ui.toolbar.querySelector('[data-rev-act="save"]');
    function done(msg) { btn.removeAttribute("data-dirty"); rev.toast(msg, null, null, 10000, true); }
    function blobSave() {
      var a = el_("a"); a.download = name;
      a.href = URL.createObjectURL(new Blob([html], { type: "text/html" })); a.setAttribute("data-rev-ui", "");
      doc.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      // a page cannot read the real folder path, so the message names the browser's download folder
      done("Saved " + name + " to your browser's download folder");
    }
    function copySave() {
      // the last way out of a frame that refuses downloads: the reader pastes the page into a new .html file
      if (!navigator.clipboard) { rev.toast("Save failed: no download and no clipboard here", null, null, 10000, true); return; }
      navigator.clipboard.writeText(html).then(
        () => done("Copied the page with your pins. Paste it into a new file named " + name),
        () => rev.toast("Save failed: the browser refused both download and copy", null, null, 10000, true));
    }
    // A claude.ai artifact frame refuses a download the page starts itself, so Save asks the artifact's
    // "downloads" capability first. Outside an artifact window.claude is missing and the normal download runs.
    if (!(window.claude && typeof window.claude.use === "function")) { blobSave(); return; }
    window.claude.use("downloads").then(dl => {
      if (!dl) { copySave(); return; }
      dl.save({ filename: name, data: new Blob([html], { type: "text/html" }) }).then(
        () => done("Saved " + name + " to your download folder"),
        e => { if (e && e.code === "declined") rev.toast("Save cancelled", null, null, 6000, true); else copySave(); });
    }, copySave);
  }
  rev.exportHtml = exportHtml;

  function installPanel() {
    rev.on("action", e => { if (e.detail.act === "save") saveRevisions(); });
    rev.on("changed", () => { rev.ui.toolbar.querySelector('[data-rev-act="save"]').setAttribute("data-dirty", ""); });
    var p = rev.ui.panel;
    panelFilter = el_("input"); panelFilter.type = "search"; panelFilter.placeholder = "Filter pins";

    panelBody = el_("div", "rev-panel-body");
    var foot = el_("div", "rev-panel-foot"), sv = btn_("", "Save revisions"), cp = btn_("", "Copy as Markdown"), cl = btn_("", "Clear all");
    sv.addEventListener("click", () => { rev.emit("action", { act: "save", button: null }); });
    cp.addEventListener("click", copyMarkdown);
    cl.addEventListener("click", () => {
      if (rev.state.pins.length) askIn(cl, "Clear all?", () => { embeddedPins().forEach(function (e) { if (rev.state.deleted.indexOf(e.id) < 0) rev.state.deleted.push(e.id); }); rev.state.pins.length = 0; rev.save(); sync(); rev.toast("All pins cleared"); });
    });
    var hd = el_("div", "rev-panel-head"), x = btn_("Close pin list", "Close", "rev-panel-close");
    x.addEventListener("click", () => { setPanel(false); });
    delAllBtn = btn_("", "Delete all completed"); delAllBtn.addEventListener("click", deleteAllCompleted);
    hd.append(el_("span", "rev-panel-title", "Pin list"), x);
    panelChips = el_("div", "rev-panel-chips"); panelChips.id = "rev-legend"; panelChips.setAttribute("role", "group"); panelChips.setAttribute("aria-label", "Filter pins by status");
    panelStrip = el_("div", "rev-panel-strip");
    delAllHost = el_("div", "rev-panel-bulk rev-panel-foot");
    foot.append(sv, cp, cl); p.append(hd, panelFilter, panelChips, panelStrip, panelBody, delAllHost, foot);
    renderChips();
    panelFilter.addEventListener("input", renderPanel);
    p.addEventListener("keydown", e => {
      var row = e.target.closest(".rev-row"), rows = [...panelBody.querySelectorAll(".rev-row")], i = rows.indexOf(row), k = e.key;
      if (k === "Escape") setPanel(false);
      else if (e.target === panelFilter) { if (k !== "ArrowDown" || !rows[0]) return; rows[0].focus(); }
      else if (!row || e.target.closest("button")) return;
      else if (k === "ArrowDown") (rows[i + 1] || row).focus();
      else if (k === "ArrowUp") (rows[i - 1] || row).focus();
      else if (k === "Enter") locate(row._pin, false);
      else if (k === "e" || k === "E") locate(row._pin, true);
      else if (k === "Delete") row.querySelector(".rev-row-acts .rev-row-del").click();
      else return;
      e.preventDefault(); e.stopPropagation();
    });
    rev.on("action", e => { if (e.detail.act === "list") setPanel(!rev.state.panel); });
    rev.on("changed", () => { tocSoon(); if (rev.state.panel) { clearTimeout(panelTimer); panelTimer = setTimeout(renderPanel, 120); } });
    rev.on("mode", tocSoon); doc.addEventListener("toggle", tocSoon, true);
    new MutationObserver(muts => {   // html-plan builds its TOC at run time
      var own = n => { return n.nodeType === 1 && n.hasAttribute("data-rev-ui"); };
      if (muts.some(m => !m.target.closest("[data-rev-ui]") && ![...m.addedNodes, ...m.removedNodes].every(own))) tocSoon();
    }).observe(doc.body, { childList: true, subtree: true });
    if (rev.state.panel) setPanel(true);
    paintToc();
  }

  // Pages of one family share localStorage["rev-family:<family>"] = the newest round opened in this browser.
  function checkFamily() {
    var key = "rev-family:" + family, seen = 0;
    try { seen = parseInt(localStorage.getItem(key), 10) || 0; if (seen < pageRound) localStorage.setItem(key, String(pageRound)); } catch (e) { return; }
    if (seen <= pageRound) return;
    var b = el_("div", "rev-banner", "A newer version of this page (round " + seen + ") was opened in this browser. Pins added here go to round " + pageRound + ".");
    b.setAttribute("data-rev-ui", ""); b.setAttribute("role", "status"); doc.body.appendChild(b);
  }

  /* ---------- start ---------- */
  function start() {
    rev.state = loadState();
    stampIds();
    buildUi();
    checkFamily();
    installPlacement();
    installPins();
    installPanel();
    applyTheme();
    new MutationObserver(applyTheme).observe(root, { attributes: true, attributeFilter: ["data-theme", "class", "style"] });
    new MutationObserver(applyTheme).observe(doc.body, { attributes: true, attributeFilter: ["class", "style"] });
    if (window.matchMedia) {
      var mq = matchMedia("(prefers-color-scheme: dark)");
      if (mq.addEventListener) mq.addEventListener("change", applyTheme);
    }
    window.addEventListener("resize", applyNarrow);
    rev.setMode(rev.state.mode);
    // start-up mode set is not an edit; restored local pins that differ from the file's embedded pins are unsaved
    var sig = function (p) { return [p.id, p.text, p.intent, p.modified, p.title || "", p.color || ""].join("|"); };
    var local = rev.state.pins.map(sig).sort().join(";"), embedded = embeddedPins().map(sig).sort().join(";");
    var unsaved = local !== embedded || rev.state.deleted.length > 0;
    rev.ui.toolbar.querySelector('[data-rev-act="save"]')[unsaved ? "setAttribute" : "removeAttribute"]("data-dirty", "");
    applyNarrow();
    probeCollision();
    clearFixedLeft();
    installToolbarDrag();
    window.addEventListener("resize", queueClear);
    // a side menu that slides in ends its move with one of these
    doc.addEventListener("transitionend", queueClear, true);
    doc.addEventListener("animationend", queueClear, true);
    new MutationObserver(trackMenu).observe(doc.documentElement, { attributes: true, attributeFilter: ["class"] });
    rev.flush();   // this page owns its storage key from the moment it opens, not 300 ms later
    root.setAttribute("data-rev-mounted", "");
    rev.emit("ready", {});
    setTimeout(function () { started = true; }, WRITE_DELAY_MS + 50);  // writes queued while loading stay quiet
  }
  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", start); else start();
})();
