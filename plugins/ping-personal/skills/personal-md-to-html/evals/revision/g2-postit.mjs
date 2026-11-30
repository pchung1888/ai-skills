// G2 browser check: movable post-it with a leader line, driven in headless Chromium.
// Usage: node g2-postit.mjs [--proof <dir>]
// Prints "G2 <n> PASS" or "G2 <n> FAIL - why" for 16 steps, then "G2 POSTIT PASS" or "G2 POSTIT FAIL" (exit 1).
// Playwright missing prints "G2 POSTIT NOT-RUN" (exit 2). Playwright comes from NODE_PATH.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { evalDir, fixtures, launch, newPage, urlOf, workDir, cleanup, skillsDir, loadPlaywright } from "./lib/harness.mjs";

if (!process.env.NODE_PATH) process.env.NODE_PATH = (process.execPath.replace(/[\\/][^\\/]+$/, "") + (process.platform === "win32" ? "/node_modules" : "/../lib/node_modules"));
const args = process.argv.slice(2);
const opt = (n) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : undefined; };
const repoRoot = path.resolve(evalDir, "../../../../../..");
const proofDir = opt("--proof") || path.join(repoRoot, "docs/revision-mode-0516/autopilot/proof/g2-postit");

try { loadPlaywright(); } catch (e) { console.log("G2 POSTIT NOT-RUN"); process.exit(2); }
fs.mkdirSync(proofDir, { recursive: true });

const ACT = (a) => `#rev-toolbar [data-rev-act="${a}"]`;
const NOTE = "#rev-layer .rev-note";
const noteSel = (id) => `${NOTE}[data-rev-note="${id}"]`;
const wait = (page, ms) => page.waitForTimeout(ms);
class Wrong extends Error {}
const must = (cond, why) => { if (!cond) throw new Wrong(why); };
const shot = (page, name) => page.screenshot({ path: path.join(proofDir, name + ".png") });

// One measuring function, in screen pixels: pin centre, post-it rect, gap, line end points mapped with getScreenCTM.
const measure = (page, id) => page.evaluate((pid) => {
  const pinEl = document.querySelector(`#rev-layer button.rev-pin[data-rev-pin="${pid}"]`);
  const noteEl = document.querySelector(`#rev-layer .rev-note[data-rev-note="${pid}"]`);
  if (!pinEl || !noteEl) return { missing: (pinEl ? "" : "pin ") + (noteEl ? "" : "note") };
  const pr = pinEl.getBoundingClientRect(), n = noteEl.getBoundingClientRect();
  const pin = { x: pr.left + pr.width / 2, y: pr.top + pr.height / 2 };
  const near = (px, py) => ({ x: Math.min(Math.max(px, n.left), n.right), y: Math.min(Math.max(py, n.top), n.bottom) });
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const q = near(pin.x, pin.y);
  const out = { pin, note: { left: n.left, top: n.top, right: n.right, bottom: n.bottom }, gap: dist(pin, q), line: false };
  const ln = document.querySelector(`#rev-layer svg.rev-leaders line[data-rev-leader="${pid}"]`);
  if (ln) {
    const m = ln.getScreenCTM();
    const map = (x, y) => ({ x: m.a * x + m.c * y + m.e, y: m.b * x + m.d * y + m.f });
    out.line = true;
    out.p1 = map(ln.x1.baseVal.value, ln.y1.baseVal.value);
    out.p2 = map(ln.x2.baseVal.value, ln.y2.baseVal.value);
    out.d1 = dist(out.p1, pin);
    out.d2 = dist(out.p2, near(out.p2.x, out.p2.y));
  }
  return out;
}, id);
const f1 = (n) => Number(n).toFixed(1);
const lineOk = (m, who) => { must(!m.missing, who + " " + m.missing + " missing"); must(m.line, who + " has no line"); must(m.d1 <= 4 && m.d2 <= 4, `${who} line off: d1=${f1(m.d1)} d2=${f1(m.d2)}`); };
const lineCount = (page) => page.locator("#rev-layer svg.rev-leaders line").count();
const lineOf = (page, id) => page.locator(`#rev-layer svg.rev-leaders line[data-rev-leader="${id}"]`).count();
const saved = (page) => page.evaluate(() => { const d = document.documentElement.getAttribute("data-rev-doc"); const v = localStorage.getItem("rev-note-pos:" + d); return v ? JSON.parse(v) : null; });

const gripBox = async (page, id) => { const b = await page.locator(noteSel(id) + " .rev-note-move").boundingBox(); must(b, "no move grip box for " + id); return b; };
// Drag the post-it grip by (dx, dy) in `steps` moves; hold: true keeps the button down.
async function drag(page, id, dx, dy, steps, hold) {
  const b = await gripBox(page, id);
  const x = b.x + b.width / 2, y = b.y + b.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  const tx = Math.max(0, x + dx), ty = Math.max(0, y + dy);
  for (let i = 1; i <= steps; i++) await page.mouse.move(x + (tx - x) * i / steps, y + (ty - y) * i / steps);
  await wait(page, 100);
  if (!hold) { await page.mouse.up(); await wait(page, 200); }
}
async function placeNote(page, domId, text) {
  const loc = page.locator("#" + domId).first();
  await loc.scrollIntoViewIfNeeded();
  const b = await loc.boundingBox();
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2, { button: "right" });
  await wait(page, 300);
  await page.locator(NOTE + '[data-state="editing"] textarea').first().fill(text);
  await page.locator(NOTE + '[data-state="editing"] .rev-note-btn', { hasText: /^Save$/ }).first().click();
  await wait(page, 500);
  const pinId = await page.evaluate((d) => {
    const t = document.getElementById(d).getAttribute("data-rev-id");
    return document.querySelector(`#rev-layer button.rev-pin[data-rev-target="${t}"]`).getAttribute("data-rev-pin");
  }, domId);
  return pinId;
}

const results = [];
async function step(n, fn) {
  try { await fn(); results.push(true); console.log(`G2 ${n} PASS`); }
  catch (e) { results.push(false); console.log(`G2 ${n} FAIL - ${e.message}`); }
}

let browser;
try {
  const out = path.join(workDir(), "g2.html");
  const r = spawnSync("python", [path.join(skillsDir, "personal-md-to-html/revision/revision.py"), "inject", path.join(fixtures, "g2-postit.html"), "--out", out], { encoding: "utf8", timeout: 60000 });
  if (r.status !== 0) throw new Error("inject failed: " + (r.stderr || r.stdout));
  browser = await launch();
  const page = await newPage(browser);
  page.setDefaultTimeout(3000);
  await page.goto(urlOf(out));
  await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 });
  const on = await page.evaluate(() => document.querySelector('#rev-toolbar [data-rev-act="hideall"]').offsetWidth > 0);
  if (!on) { await page.click(ACT("toggle")); await wait(page, 200); }

  let A, B, W, homeA, noteN = {};
  const ctx = {};

  await step(1, async () => {
    A = await placeNote(page, "near-a", "note a");
    B = await placeNote(page, "near-b", "note b");
    for (const id of [A, B]) {
      must(await page.locator(noteSel(id) + " .rev-note-move").count() === 1, `post-it ${id} has no single .rev-note-move`);
      must(await page.locator(noteSel(id) + " .rev-note-grip").count() === 1, `post-it ${id} lost its .rev-note-grip`);
    }
    const st = await page.evaluate((id) => {
      const g = (s) => { const e = document.querySelector(s); const c = getComputedStyle(e); return c.backgroundSize + "|" + c.cursor; };
      return { move: g(`.rev-note[data-rev-note="${id}"] .rev-note-move`), tool: g("#rev-toolbar .rev-toolbar-grip") };
    }, A);
    must(st.move === st.tool, `move grip look ${st.move} differs from toolbar grip ${st.tool}`);
  });

  await step(2, async () => {
    must(A && B, "no pins from step 1");
    const n = await lineCount(page);
    must(n === 0, `${n} line elements before any move`);
    const m = await measure(page, A);
    must(!m.missing, "A " + m.missing + " missing");
    must(m.gap < 240, `home gap of A is ${f1(m.gap)}, expected under 240`);
    homeA = m.note;
    await shot(page, "01-home");
  });

  await step(3, async () => {
    await drag(page, A, 300, 0, 6, true);
    const m = await measure(page, A);
    lineOk(m, "A during drag");
  });

  await step(4, async () => {
    const b = await gripBox(page, A);
    await page.mouse.move(b.x + b.width / 2 + 300, b.y + b.height / 2, { steps: 6 });
    await page.mouse.up(); await wait(page, 200);
    const m = await measure(page, A);
    must(!m.missing, "A " + m.missing + " missing");
    must(m.gap >= 200 && m.gap <= 241, `gap after the drag is ${f1(m.gap)}, expected 200 to 241`);
    must(m.note.left >= 0, `post-it left edge is ${f1(m.note.left)}`);
    lineOk(m, "A after drag");
    await shot(page, "02-clamped");
  });

  await step(5, async () => {
    await drag(page, A, -600, -600, 6, false);
    const m = await measure(page, A);
    must(!m.missing, "A " + m.missing + " missing");
    must(m.gap <= 241, `gap after dragging up and left is ${f1(m.gap)}`);
    await drag(page, A, 600, 600, 6, false);
  });

  await step(6, async () => {
    await drag(page, B, -100, 150, 6, false);
    const a = await measure(page, A), b = await measure(page, B);
    must(await lineCount(page) === 2, `${await lineCount(page)} lines, expected 2`);
    lineOk(a, "A"); lineOk(b, "B");
    const dd = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);
    must(dd(a.p1, b.pin) > 8, "line A starts at pin B");
    must(dd(b.p1, a.pin) > 8, "line B starts at pin A");
    const far = (p, m) => Math.hypot(p.x - Math.min(Math.max(p.x, m.note.left), m.note.right), p.y - Math.min(Math.max(p.y, m.note.top), m.note.bottom));
    must(far(a.p2, b) > 4, "line A ends on post-it B");
    must(far(b.p2, a) > 4, "line B ends on post-it A");
    await shot(page, "03-two-lines");
  });

  await step(7, async () => {
    await page.evaluate(() => window.scrollBy(0, 150)); await wait(page, 300);
    lineOk(await measure(page, A), "A after scroll"); lineOk(await measure(page, B), "B after scroll");
  });

  await step(8, async () => {
    await page.setViewportSize({ width: 1000, height: 700 }); await wait(page, 400);
    const a = await measure(page, A), b = await measure(page, B);
    lineOk(a, "A after resize"); lineOk(b, "B after resize");
    must(a.gap <= 241 && b.gap <= 241, `gap after resize ${f1(a.gap)} and ${f1(b.gap)}`);
    await page.setViewportSize({ width: 1200, height: 900 }); await wait(page, 400);
  });

  await step(9, async () => {
    const rel = async (id) => { const m = await measure(page, id); must(!m.missing, id + " " + m.missing); return { dx: m.note.left - m.pin.x, dy: m.note.top - m.pin.y }; };
    const ra = await rel(A), rb = await rel(B);
    await page.reload();
    await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 });
    for (const id of [A, B]) {
      if (await page.locator(noteSel(id) + '[data-state="open"]').count() === 0) {
        await page.locator(`#rev-layer button.rev-pin[data-rev-pin="${id}"]`).click(); await wait(page, 400);
      }
    }
    const na = await rel(A), nb = await rel(B);
    const bad = (o, n) => Math.abs(o.dx - n.dx) > 2 || Math.abs(o.dy - n.dy) > 2;
    must(!bad(ra, na) && !bad(rb, nb), `offset changed after reload: A ${f1(ra.dx)},${f1(ra.dy)} -> ${f1(na.dx)},${f1(na.dy)}; B ${f1(rb.dx)},${f1(rb.dy)} -> ${f1(nb.dx)},${f1(nb.dy)}`);
    must(await lineOf(page, A) === 1 && await lineOf(page, B) === 1, "a line is missing after reload");
    const s = await saved(page);
    must(s && A in s && B in s, "saved-spot object lacks both pin ids: " + JSON.stringify(s));
    await shot(page, "04-reload");
  });

  await step(10, async () => {
    const g = await gripBox(page, A);
    await page.mouse.dblclick(g.x + g.width / 2, g.y + g.height / 2); await wait(page, 300);
    const m = await measure(page, A);
    must(!m.missing, "A " + m.missing);
    must(Math.abs(m.note.left - homeA.left) <= 2 && Math.abs(m.note.top - homeA.top) <= 2, `A is at ${f1(m.note.left)},${f1(m.note.top)}, home ${f1(homeA.left)},${f1(homeA.top)}`);
    must(await lineOf(page, A) === 0, "line A is still there");
    must(await lineOf(page, B) === 1, "line B is gone");
    const s = await saved(page);
    must(s && B in s && !(A in s), "saved-spot object is wrong: " + JSON.stringify(s));
    await shot(page, "05-reset");
  });

  await step(11, async () => {
    const g = await gripBox(page, A);
    await page.mouse.move(g.x + g.width / 2, g.y + g.height / 2);
    await page.mouse.down(); await page.mouse.up(); await wait(page, 300);
    must(await lineOf(page, A) === 0, "a plain click made a line for A");
    const s = await saved(page);
    must(!s || !(A in s), "a plain click saved an entry for A");
  });

  await step(12, async () => {
    W = await placeNote(page, "wide", "note wide");
    const home = (await measure(page, W)).gap;
    must(home > 240, `home gap of wide is ${f1(home)}, the fixture is wrong`);
    await drag(page, W, 600, 0, 6, false);
    const m = await measure(page, W);
    must(m.gap <= home + 1, `gap ${f1(m.gap)} after the drag, home gap ${f1(home)}`);
  });

  await step(13, async () => {
    const before = (await measure(page, B)).note.left;
    await page.locator(noteSel(B) + " .rev-note-move").focus();
    for (let i = 0; i < 3; i++) await page.keyboard.press("ArrowRight");
    await wait(page, 200);
    const m = await measure(page, B);
    const moved = m.note.left - before;
    // Three 16 px nudges move 48 px, unless the drag limit stops the post-it first (then it sits at the limit).
    must(moved > 1 && (Math.abs(moved - 48) <= 2 || (moved < 48 && m.gap >= 238 && m.gap <= 241)),
      `three arrows moved ${f1(moved)} px, gap ${f1(m.gap)}`);
    await page.keyboard.press("Home"); await wait(page, 200);
    must(await lineOf(page, B) === 0, "line B is still there after Home");
  });

  await step(14, async () => {
    await drag(page, B, 100, 100, 4, false);
    must(await lineOf(page, B) === 1, "no line for B after moving it");
    await page.click(ACT("toggle")); await wait(page, 300);
    const hidden = await page.evaluate(() => {
      const s = document.querySelector("#rev-layer svg.rev-leaders");
      if (!s) return "no svg";
      if (getComputedStyle(s).display === "none") return "";
      const shown = [...s.querySelectorAll("line")].filter((l) => { const b = l.getBoundingClientRect(); return b.width > 0 || b.height > 0; });
      return shown.length ? shown.length + " lines still drawn" : "";
    });
    await page.click(ACT("toggle")); await wait(page, 300);
    must(hidden === "", "mode off leaves lines: " + hidden);
  });

  await step(15, async () => {
    if (await page.locator(noteSel(B) + '[data-state="open"]').count() === 0) {
      await page.locator(`#rev-layer button.rev-pin[data-rev-pin="${B}"]`).click(); await wait(page, 300);
    }
    await page.locator(noteSel(B) + " .rev-note-btn", { hasText: /^Hide$/ }).first().click(); await wait(page, 300);
    must(await lineOf(page, B) === 0, "line B is still there after Hide");
  });

  await step(16, async () => {
    must(page.errors.length === 0, "page errors: " + page.errors.join(" | "));
  });
} catch (e) {
  console.log("G2 POSTIT ERROR - " + (e && e.message || e));
  results.push(false);
} finally {
  if (browser) await browser.close().catch(() => {});
  cleanup();
}
const ok = results.length === 16 && results.every(Boolean);
console.log(ok ? "G2 POSTIT PASS" : "G2 POSTIT FAIL");
process.exit(ok ? 0 : 1);
