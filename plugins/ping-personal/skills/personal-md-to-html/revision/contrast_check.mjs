// Checks text contrast of one HTML page in light and dark mode.
// Under 3:1 fails (white on a light color, dark on a dark color); under the WCAG AA line (4.5:1, 3:1 for large
// text) is listed as weak but does not fail.
// Usage: node contrast_check.mjs <page.html> [--json <out.json>]
//        node contrast_check.mjs --palette   (builds a made-up page with one open note per palette color and checks each
//          note's text, header and chips against its darker gradient stop in light and dark mode; last line CONTRAST PALETTE PASS or FAIL)
//   Playwright must resolve: set NODE_PATH to the node_modules folder that holds it.
//   Example: NODE_PATH=D:/tools/node_modules node contrast_check.mjs docs/guide.v2.html
// Last line: CONTRAST PASS: <n> texts in light and dark (<w> weak), or CONTRAST FAIL: <n> texts under 3:1.
// Revision-mode controls (data-rev-ui) are skipped; text over an image or gradient is counted as not checked.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

// With no NODE_PATH: the global npm node_modules folder, then the copy inside @playwright/cli.
if (!process.env.NODE_PATH) {
  const g = path.dirname(process.execPath) + (process.platform === "win32" ? "/node_modules" : "/../lib/node_modules");
  process.env.NODE_PATH = [g, g + "/@playwright/cli/node_modules"].join(path.delimiter);
}
function loadChromium() {
  for (const d of process.env.NODE_PATH.split(path.delimiter).filter(Boolean)) {
    try { return createRequire(path.join(d, "x.js"))("playwright").chromium; } catch { /* next */ }
  }
  throw new Error("playwright not found");
}
// Playwright's own Chromium first; the installed Edge when that browser is not downloaded.
async function launchChromium(chromium) {
  try { return await chromium.launch(); } catch { return chromium.launch({ channel: "msedge" }); }
}
const args = process.argv.slice(2);
const PALETTE = ["yellow", "pink", "blue", "green", "orange", "purple", "teal", "gray"];
if (args.includes("--palette")) {
  const { spawnSync } = await import("node:child_process");
  const os = await import("node:os");
  const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "rev-palette-"));
  const src = path.join(tmp, "src.html"), built = path.join(tmp, "built.html");
  fs.writeFileSync(src, '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Palette</title></head><body><section id="s">' + PALETTE.map((k) => `<h2>${k}</h2><p>A paragraph for the ${k} note.</p>`).join("") + "</section></body></html>");
  const inj = spawnSync("python", [path.join(here, "revision.py"), "inject", src, "--out", built], { encoding: "utf8" });
  if (inj.status !== 0) { console.log("CONTRAST PALETTE FAIL: inject failed: " + (inj.stderr || inj.stdout)); process.exit(2); }
  let html = fs.readFileSync(built, "utf8");
  const doc = (/data-rev-doc="([^"]+)"/.exec(html) || [])[1] || "palette";
  const ids = [...html.matchAll(/<p data-rev-id="([^"]+)"/g)].map((m) => m[1]);
  const now = "2026-01-01T00:00:00.000Z";
  const items = PALETTE.map((k, i) => ({
    id: "urn:rev:pin-" + (i + 1), type: "Annotation", motivation: "editing", created: now, modified: now,
    body: { type: "TextualBody", format: "text/plain", purpose: "editing", value: "Note in " + k },
    target: { source: "urn:rev:" + doc, selector: [{ type: "CssSelector", value: '[data-rev-id="' + ids[i] + '"]' }, { type: "TextQuoteSelector", exact: "paragraph", prefix: "", suffix: "" }] },
    "rev:kind": "p", "rev:section": "s", "rev:intent": "edit", "rev:state": "open", "rev:status": "new", "rev:n": i + 1, "rev:keep": true, "rev:color": k,
  }));
  const block = '<script type="application/ld+json" id="rev-annotations">' + JSON.stringify({ "@context": "http://www.w3.org/ns/anno.jsonld", type: "AnnotationPage", "rev:doc": doc, items }).replace(/</g, "\\u003c") + "</script>\n";
  const at = html.lastIndexOf("</body>");
  fs.writeFileSync(built, html.slice(0, at) + block + html.slice(at));
  let chromium;
  try { chromium = loadChromium(); } catch {
    console.log("CONTRAST PALETTE FAIL: Playwright not found; set NODE_PATH to the node_modules folder that holds it");
    process.exit(2);
  }
  const measureNotes = () => {
    const rgb = (t) => [...t.matchAll(/rgba?\(([^)]+)\)|color\(srgb ([^)]+)\)/g)].map((m) => { const p = (m[1] || m[2]).split(/[ ,/]+/).filter(Boolean).map(Number); return m[2] ? p.slice(0, 3).map((v) => v * 255) : p.slice(0, 3); });
    const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
    return [...document.querySelectorAll("#rev-layer .rev-note")].map((n) => {
      const bot = rgb(getComputedStyle(n).backgroundImage).pop();
      const part = (sel) => [...n.querySelectorAll(sel)].map((e) => ({ what: sel, ratio: bot ? ratio(rgb(getComputedStyle(e).color)[0], bot) : 0 }));
      return { label: n.getAttribute("aria-label"), key: n.getAttribute("data-rev-color"), parts: [...part(".rev-note-text"), ...part(".rev-note-head"), ...part(".rev-chip"), ...part(".rev-note-btn")] };
    });
  };
  const bad = [];
  const browser = await launchChromium(chromium);
  try {
    for (const mode of ["light", "dark"]) {
      const ctx = await browser.newContext({ colorScheme: mode, reducedMotion: "reduce" });
      const tab = await ctx.newPage();
      await tab.goto("file:///" + built.replace(/\\/g, "/"));
      await tab.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 });
      if (mode === "dark") await tab.evaluate(() => document.documentElement.setAttribute("data-rev-theme", "night"));
      await tab.waitForTimeout(500);
      // Notes start folded; click each pin (by its target block) so every palette note is open.
      for (const id of ids.slice(0, PALETTE.length)) await tab.locator('#rev-layer button.rev-pin[data-rev-target="' + id + '"]').first().evaluate((e) => e.click());
      await tab.waitForTimeout(500);
      const notes = await tab.evaluate(measureNotes);
      if (notes.length !== PALETTE.length) bad.push(`${mode}: ${notes.length} notes open, expected ${PALETTE.length}`);
      PALETTE.forEach((k, i) => {
        const n = notes[i];
        if (!n) return;
        if (n.key !== k) bad.push(`${mode}: note ${i + 1} has data-rev-color "${n.key}", expected "${k}"`);
        for (const p of n.parts) if (p.ratio < 4.5) bad.push(`${mode}: ${k} ${p.what} ${p.ratio.toFixed(2)}:1, needs 4.5:1`);
      });
      await ctx.close();
    }
  } finally {
    await browser.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  for (const b of bad) console.log(b);
  console.log(bad.length ? `CONTRAST PALETTE FAIL: ${bad.length} problems` : `CONTRAST PALETTE PASS: ${PALETTE.length} colors in light and dark`);
  process.exit(bad.length ? 1 : 0);
}
const page = args[0];
const jsonAt = args.indexOf("--json") >= 0 ? args[args.indexOf("--json") + 1] : null;
if (!page || !fs.existsSync(page)) {
  console.log("CONTRAST FAIL: page not found: " + page);
  process.exit(2);
}
let chromium;
try { chromium = loadChromium(); } catch {
  console.log("CONTRAST FAIL: Playwright not found; set NODE_PATH to the node_modules folder that holds it");
  process.exit(2);
}

function measure() {
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const over = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 });
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  function background(el) {
    const layers = [];
    for (let n = el; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.backgroundImage && s.backgroundImage !== "none") return null;
      const c = parse(s.backgroundColor);
      if (c && c.a > 0) { layers.push(c); if (c.a >= 1) break; }
    }
    let bg = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
    return bg;
  }
  const bad = [], seen = { checked: 0, skipped: 0 };
  for (const el of document.body.querySelectorAll("*")) {
    if (el.closest("[data-rev-ui], script, style, svg, noscript")) continue;
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").trim();
    if (!own) continue;
    const s = getComputedStyle(el), box = el.getBoundingClientRect();
    if (s.visibility === "hidden" || s.display === "none" || +s.opacity === 0 || box.width === 0 || box.height === 0) continue;
    const bg = background(el), fg = parse(s.color);
    if (!bg || !fg) { seen.skipped++; continue; }
    const text = over(fg, bg), l1 = lum(text), l2 = lum(bg);
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    const size = parseFloat(s.fontSize), large = size >= 24 || (size >= 18.66 && +s.fontWeight >= 700);
    const need = large ? 3 : 4.5;
    seen.checked++;
    if (ratio < need) bad.push({ hard: ratio < 3, text: own.slice(0, 60), ratio: Math.round(ratio * 100) / 100, need, id: el.closest("[data-rev-id]")?.getAttribute("data-rev-id") || "" });
  }
  return { bad, ...seen };
}

const browser = await launchChromium(chromium);
const report = {};
try {
  for (const mode of ["light", "dark"]) {
    const ctx = await browser.newContext({ colorScheme: mode, reducedMotion: "reduce" });
    const tab = await ctx.newPage();
    await tab.goto("file:///" + path.resolve(page).replace(/\\/g, "/"));
    await tab.evaluate((m) => document.documentElement.setAttribute("data-theme", m), mode);
    await tab.waitForTimeout(400);
    // Measure at 0, 25, 50, 75 and 100 percent scroll so text that shows only after scrolling is checked too.
    const merged = { bad: [], checked: 0, skipped: 0 }, keys = new Set();
    for (const pct of [0, 25, 50, 75, 100]) {
      await tab.evaluate((p) => window.scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * p / 100), pct);
      await tab.waitForTimeout(250);
      const r = await tab.evaluate(measure);
      merged.checked = Math.max(merged.checked, r.checked);
      merged.skipped = Math.max(merged.skipped, r.skipped);
      for (const b of r.bad) {
        const k = [b.id, b.text, b.ratio, b.need].join("|");
        if (!keys.has(k)) { keys.add(k); merged.bad.push(b); }
      }
    }
    report[mode] = merged;
    await ctx.close();
  }
} finally {
  await browser.close();
}
let failed = 0, weak = 0;
for (const mode of ["light", "dark"]) {
  for (const b of report[mode].bad) console.log(`${b.hard ? "unreadable" : "weak"} (${mode}): ${b.ratio}:1, needs ${b.need}:1, ${b.id || "no id"}: "${b.text}"`);
  failed += report[mode].bad.filter((b) => b.hard).length;
  weak += report[mode].bad.filter((b) => !b.hard).length;
  console.log(`${mode}: ${report[mode].checked} texts checked, ${report[mode].skipped} over an image or gradient not checked`);
}
if (jsonAt) fs.writeFileSync(jsonAt, JSON.stringify(report, null, 1));
const checked = report.light.checked + report.dark.checked;
console.log(failed ? `CONTRAST FAIL: ${failed} texts under 3:1` : `CONTRAST PASS: ${checked} texts in light and dark (${weak} weak)`);
process.exit(failed ? 1 : 0);
