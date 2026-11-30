// G2 reflow check: the leader line keeps joining post-it and pin after layout changes, hide/show, delete and save.
// Usage: node g2-reflow.mjs [--proof <dir>]
// Prints "G2 REFLOW <n> PASS" or "G2 REFLOW <n> FAIL - why" for 4 steps, then "G2 REFLOW PASS" or "G2 REFLOW FAIL" (exit 1).
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { evalDir, fixtures, launch, newPage, urlOf, workDir, cleanup, skillsDir, loadPlaywright } from "./lib/harness.mjs";

if (!process.env.NODE_PATH) process.env.NODE_PATH = (process.execPath.replace(/[\\/][^\\/]+$/, "") + (process.platform === "win32" ? "/node_modules" : "/../lib/node_modules"));
const args = process.argv.slice(2);
const opt = (n) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : undefined; };
const repoRoot = path.resolve(evalDir, "../../../../../..");
const proofDir = opt("--proof") || path.join(repoRoot, "docs/revision-mode-0516/autopilot/proof/g2-reflow");

try { loadPlaywright(); } catch (e) { console.log("G2 REFLOW NOT-RUN"); process.exit(2); }
fs.mkdirSync(proofDir, { recursive: true });

const ACT = (a) => `#rev-toolbar [data-rev-act="${a}"]`;
const NOTE = "#rev-layer .rev-note";
const noteSel = (id) => `${NOTE}[data-rev-note="${id}"]`;
const wait = (page, ms) => page.waitForTimeout(ms);
class Wrong extends Error {}
const must = (cond, why) => { if (!cond) throw new Wrong(why); };
const shot = (page, name) => page.screenshot({ path: path.join(proofDir, name + ".png") });

const measure = (page, id) => page.evaluate((pid) => {
  const pinEl = document.querySelector(`#rev-layer button.rev-pin[data-rev-pin="${pid}"]`);
  const noteEl = document.querySelector(`#rev-layer .rev-note[data-rev-note="${pid}"]`);
  if (!pinEl || !noteEl) return { missing: (pinEl ? "" : "pin ") + (noteEl ? "" : "note") };
  const pr = pinEl.getBoundingClientRect(), n = noteEl.getBoundingClientRect();
  const pin = { x: pr.left + pr.width / 2, y: pr.top + pr.height / 2 };
  const near = (px, py) => ({ x: Math.min(Math.max(px, n.left), n.right), y: Math.min(Math.max(py, n.top), n.bottom) });
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const out = { pin, line: false };
  const ln = document.querySelector(`#rev-layer svg.rev-leaders line[data-rev-leader="${pid}"]`);
  if (ln) {
    const m = ln.getScreenCTM();
    const map = (x, y) => ({ x: m.a * x + m.c * y + m.e, y: m.b * x + m.d * y + m.f });
    out.line = true;
    const p1 = map(ln.x1.baseVal.value, ln.y1.baseVal.value), p2 = map(ln.x2.baseVal.value, ln.y2.baseVal.value);
    out.d1 = dist(p1, pin);
    out.d2 = dist(p2, near(p2.x, p2.y));
  }
  return out;
}, id);
const f1 = (n) => Number(n).toFixed(1);
const lineOk = (m, who) => { must(!m.missing, who + " " + m.missing + " missing"); must(m.line, who + " has no line"); must(m.d1 <= 4 && m.d2 <= 4, `${who} line off: d1=${f1(m.d1)} d2=${f1(m.d2)}`); };
const lineOf = (page, id) => page.locator(`#rev-layer svg.rev-leaders line[data-rev-leader="${id}"]`).count();
const posKey = (page) => page.evaluate(() => "rev-note-pos:" + document.documentElement.getAttribute("data-rev-doc"));

async function drag(page, id, dx, dy) {
  const b = await page.locator(noteSel(id) + " .rev-note-move").boundingBox();
  must(b, "no move grip for " + id);
  const x = b.x + b.width / 2, y = b.y + b.height / 2;
  await page.mouse.move(x, y); await page.mouse.down();
  for (let i = 1; i <= 6; i++) await page.mouse.move(x + dx * i / 6, y + dy * i / 6);
  await page.mouse.up(); await wait(page, 200);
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
  return page.evaluate((d) => {
    const t = document.getElementById(d).getAttribute("data-rev-id");
    return document.querySelector(`#rev-layer button.rev-pin[data-rev-target="${t}"]`).getAttribute("data-rev-pin");
  }, domId);
}
const openNote = async (page, id) => {
  if (await page.locator(noteSel(id) + '[data-state="open"]').count() === 0) {
    await page.locator(`#rev-layer button.rev-pin[data-rev-pin="${id}"]`).click(); await wait(page, 300);
  }
};
const noteBtn = (page, id, re) => page.locator(noteSel(id) + " .rev-note-btn", { hasText: re }).first();

const results = [];
async function step(n, fn) {
  try { await fn(); results.push(true); console.log(`G2 REFLOW ${n} PASS`); }
  catch (e) { results.push(false); console.log(`G2 REFLOW ${n} FAIL - ${e.message}`); }
}

let browser;
try {
  const out = path.join(workDir(), "g2r.html");
  const r = spawnSync("python", [path.join(skillsDir, "personal-md-to-html/revision/revision.py"), "inject", path.join(fixtures, "g2-postit.html"), "--out", out], { encoding: "utf8", timeout: 60000 });
  if (r.status !== 0) throw new Error("inject failed: " + (r.stderr || r.stdout));
  browser = await launch();
  const page = await newPage(browser);
  page.setDefaultTimeout(3000);
  await page.goto(urlOf(out));
  await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 });
  const on = await page.evaluate(() => document.querySelector('#rev-toolbar [data-rev-act="hideall"]').offsetWidth > 0);
  if (!on) { await page.click(ACT("toggle")); await wait(page, 200); }

  const A = await placeNote(page, "near-a", "note a");
  const B = await placeNote(page, "near-b", "note b");
  await drag(page, A, 150, 40);
  await drag(page, B, 150, 80);

  await step(1, async () => {
    lineOk(await measure(page, A), "A before the reflow");
    // Insert a 200 px block above the pinned paragraph, then wait exactly one animation frame.
    await page.evaluate(() => new Promise((res) => {
      const d = document.createElement("div"); d.id = "spacer"; d.style.height = "200px";
      document.getElementById("near-a").before(d);
      requestAnimationFrame(() => res());
    }));
    lineOk(await measure(page, A), "A after the reflow");
    const off = await page.evaluate((id) => { const p = document.querySelector(`#rev-layer button.rev-pin[data-rev-pin="${id}"]`).getBoundingClientRect(), t = document.getElementById("near-a").getBoundingClientRect(); return Math.abs(p.top - t.top); }, A);
    must(off <= 30, `pin A is ${f1(off)} px from its paragraph after one frame`);
    lineOk(await measure(page, B), "B after the reflow");
    await shot(page, "01-reflow");
  });

  await step(2, async () => {
    await openNote(page, A);
    await noteBtn(page, A, /^Hide$/).click(); await wait(page, 300);
    must(await lineOf(page, A) === 0, "line A is still there while hidden");
    await page.locator(`#rev-layer button.rev-pin[data-rev-pin="${A}"]`).click(); await wait(page, 400);
    lineOk(await measure(page, A), "A after show");
  });

  await step(3, async () => {
    await openNote(page, B);
    await noteBtn(page, B, /^Delete$/).click();
    await noteBtn(page, B, /^Yes$/).click(); await wait(page, 700);
    must(await lineOf(page, B) === 0, "line B is still there after delete");
    const s = await page.evaluate((k) => { const v = localStorage.getItem(k); return v ? JSON.parse(v) : {}; }, await posKey(page));
    must(!(B in s), "rev-note-pos still has B: " + JSON.stringify(s));
  });

  await step(4, async () => {
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click(ACT("save"))]);
    const file = path.join(workDir(), "saved.html");
    await dl.saveAs(file);
    const txt = fs.readFileSync(file, "utf8");
    const ann = txt.slice(txt.lastIndexOf("id=\"rev-annotations\""));
    must(!/rev-note-pos/.test(ann), "saved annotations mention rev-note-pos");
    must(!/"dx"\s*:|"dy"\s*:/.test(txt), "saved file holds a dx or dy offset");
  });
} catch (e) {
  console.log("G2 REFLOW ERROR - " + (e && e.message || e));
  results.push(false);
} finally {
  if (browser) await browser.close().catch(() => {});
  cleanup();
}
const ok = results.length === 4 && results.every(Boolean);
console.log(ok ? "G2 REFLOW PASS" : "G2 REFLOW FAIL");
process.exit(ok ? 0 : 1);
