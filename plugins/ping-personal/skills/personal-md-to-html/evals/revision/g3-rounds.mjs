// G3 rounds browser check: three rounds of pin, save, extract, rebuild, with history, archive and newer-round banner.
// Usage: node g3-rounds.mjs [--proof <dir>]
// Prints "G3 ROUNDS STEP <n> <name> PASS|FAIL - <what was seen>" per step, then "G3 ROUNDS PASS" or "G3 ROUNDS FAIL" (exit 1).
// Prints "G3 ROUNDS NOT-RUN" (exit 2) when Playwright is missing. NOT-RUN is never PASS.
// One temp folder, removed in finally. Headless Chromium only. Playwright comes from NODE_PATH.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { evalDir, fixtures, launch, newPage, urlOf, skillsDir } from "./lib/harness.mjs";

if (!process.env.NODE_PATH) process.env.NODE_PATH = (process.execPath.replace(/[\\/][^\\/]+$/, "") + (process.platform === "win32" ? "/node_modules" : "/../lib/node_modules"));
const args = process.argv.slice(2);
const repoRoot = path.resolve(evalDir, "../../../../../..");
const proofDir = args.indexOf("--proof") >= 0 ? path.resolve(args[args.indexOf("--proof") + 1])
  : path.join(repoRoot, "docs/revision-mode-0516/autopilot/proof/g3-rounds");

const ACT = (a) => `#rev-toolbar [data-rev-act="${a}"]`;
const NOTE = "#rev-layer .rev-note";
const PIN = "#rev-layer button.rev-pin";
const revisionPy = path.join(skillsDir, "personal-md-to-html/revision/revision.py");
const wait = (page, ms) => page.waitForTimeout(ms);
class Wrong extends Error {}
const must = (cond, why) => { if (!cond) throw new Wrong(why); };

const work = fs.mkdtempSync(path.join(os.tmpdir(), "rev-g3rounds-"));
const f = (n) => path.join(work, n);
const py = (...a) => {
  const r = spawnSync("python", [revisionPy, ...a], { encoding: "utf8", timeout: 60000 });
  const lines = ((r.stdout || "") + (r.stderr || "")).split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  return { status: r.status, last: lines[lines.length - 1] || "", all: lines.join(" | ") };
};

async function openIn(ctx, file) {
  const page = await ctx.newPage();
  page.setDefaultTimeout(5000);
  await page.goto(urlOf(file));
  await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 });
  const on = await page.evaluate(() => document.querySelector('#rev-toolbar [data-rev-act="hideall"]').offsetWidth > 0);
  if (!on) { await page.click(ACT("toggle")); await wait(page, 200); }
  return page;
}
async function placeNote(page, id, text) {
  const loc = page.locator(`[data-rev-id="${id}"]`).first();
  await loc.scrollIntoViewIfNeeded();
  const b = await loc.boundingBox();
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2, { button: "right" });
  await wait(page, 300);
  await page.locator(NOTE + " textarea").first().fill(text);
  await page.locator(NOTE + " .rev-note-btn", { hasText: /^Save$/ }).first().click();
  await wait(page, 400);
}
async function savePage(page, file) {
  const dl = page.waitForEvent("download", { timeout: 8000 });
  await page.click(ACT("save"));
  const d = await dl;
  await d.saveAs(file);
  return d.suggestedFilename();
}
const annotationBlock = (file) => {
  const m = fs.readFileSync(file, "utf8").match(/<script[^>]*id="rev-annotations"[^>]*>([\s\S]*?)<\/script>/);
  return m ? JSON.parse(m[1]) : null;
};
const panelText = (page) => page.evaluate(() => (document.querySelector("#rev-panel") || {}).innerText || "");
const setVerdicts = (rows, by) => rows.forEach((row) => { const v = by[row.target]; if (v) { row.verdict = v[0]; row.reason = v[1]; } });

let shotN = 0;
fs.mkdirSync(proofDir, { recursive: true });
const shot = (page, name) => page.screenshot({ path: path.join(proofDir, `step${String(++shotN).padStart(2, "0")}-${name}.png`) });
const state = {};
let browser, ctx;

const steps = [
  ["round 1 save", async () => {
    py("inject", path.join(fixtures, "roundtrip/v1.html"), "--out", f("guide.html"));
    ctx = (await newPage(browser)).context();
    const page = await openIn(ctx, f("guide.html"));
    await placeNote(page, "intro-h-1", "Shorten this heading");
    await placeNote(page, "intro-p-1", "Say this more plainly");
    await placeNote(page, "steps-p-1", "Drop this step");
    const name = await savePage(page, f("guide.saved.html"));
    await shot(page, "round1");
    must(name.startsWith("guide.rev-"), `save file named ${name}, expected guide.rev-...`);
    const r = py("extract", f("guide.saved.html"), "--out", f("guide.pins.json"));
    must(r.status === 0 && r.last === "ANNOTATIONS VALID: 3", "extract said: " + r.all.slice(0, 160));
    state.rows = JSON.parse(fs.readFileSync(f("guide.pins.json"), "utf8"));
    must(state.rows.length === 3, `${state.rows.length} ledger rows, expected 3`);
  }],
  ["round 2 page keeps its own storage", async () => {
    setVerdicts(state.rows, {
      "intro-h-1": ["done", "heading shortened"],
      "intro-p-1": ["kept", "<b>x</b>"],
      "steps-p-1": ["orphaned", "paragraph removed"],
    });
    fs.writeFileSync(f("guide.pins.json"), JSON.stringify(state.rows));
    let src = fs.readFileSync(path.join(fixtures, "roundtrip/v1.html"), "utf8");
    const edits = JSON.parse(fs.readFileSync(path.join(fixtures, "roundtrip/v2-edits.json"), "utf8")).edits;
    for (const e of edits) src = src.replace(e.find, e.op === "delete" ? "" : e.with);
    fs.writeFileSync(f("edited.html"), src);
    const r = py("inject", f("edited.html"), "--out", f("guide.v2.html"), "--carry-ids-from", f("guide.saved.html"), "--statuses", f("guide.pins.json"), "--default", "off");
    must(r.status === 0 && fs.existsSync(f("guide.v2.html")), "inject said: " + r.all.slice(0, 160));
    state.p2 = await openIn(ctx, f("guide.v2.html"));
    const keys = await state.p2.evaluate(() => Object.keys(localStorage).filter((k) => /^rev:1:[^:]+$/.test(k)));
    must(keys.length === 2 && keys[0] !== keys[1], `${keys.length} page keys in localStorage (${keys.join(", ")}), expected 2 different`);
    const counts = await state.p2.evaluate((ks) => ks.map((k) => { const p = JSON.parse(localStorage.getItem(k)).pins; return Array.isArray(p) ? p.length : Object.keys(p || {}).length; }), keys);
    must(counts.includes(3), `round 1 key holds ${counts.join("/")} pins, expected one key with 3`);
    const n = await state.p2.locator(PIN).count();
    must(n === 3, `round 2 page shows ${n} pins, expected 3`);
  }],
  ["history in the notes", async () => {
    const p = state.p2;
    await p.locator(PIN + "[data-done]").first().click(); await wait(p, 400);
    const t = await p.locator(NOTE + '[data-state="open"]').first().innerText();
    await shot(p, "fixed-note");
    must(/Round 1/.test(t) && /heading shortened/.test(t), "fixed note reads: " + t.replace(/\s+/g, " ").slice(0, 160));
    await p.locator(NOTE + " .rev-note-btn", { hasText: /^Hide$/ }).first().click();
    await wait(p, 200);
    const kept = p.locator(PIN + ":not([data-done])").first();
    await kept.click(); await wait(p, 400);
    const open = p.locator(NOTE + '[data-state="open"]').first();
    const kt = await open.innerText();
    must(kt.includes("<b>x</b>"), "kept note does not show the reason as literal text: " + kt.replace(/\s+/g, " ").slice(0, 160));
    const bs = await open.locator("b").count();
    must(bs === 0, `${bs} b elements inside the kept note, expected 0`);
    await shot(p, "kept-note");
  }],
  ["round strip and chip", async () => {
    const p = state.p2;
    await p.keyboard.press("Escape");
    await p.click(ACT("list")); await wait(p, 400);
    const t = await panelText(p);
    await shot(p, "pin-list");
    must(/Round 2/.test(t) && /1 fixed/i.test(t), "pin list strip reads: " + t.replace(/\s+/g, " ").slice(0, 200));
    const chip = p.locator("#rev-legend .rev-chip", { hasText: /New this round/ });
    must(await chip.count() === 1, "no New this round chip in the pin list");
    const ct = await chip.first().innerText();
    must(/\b0\b/.test(ct), "chip reads " + ct + ", expected count 0");
  }],
  ["new pin counted", async () => {
    const p = state.p2;
    await p.click(ACT("list")); await wait(p, 300);
    await placeNote(p, "steps-p-2", "A new idea for round 2");
    await p.click(ACT("list")); await wait(p, 400);
    const chip = p.locator("#rev-legend .rev-chip", { hasText: /New this round/ }).first();
    const ct = await chip.innerText();
    must(/\b1\b/.test(ct), "chip reads " + ct + ", expected count 1");
    await chip.click(); await wait(p, 300);
    const rows = await p.locator("#rev-panel .rev-panel-row").count();
    must(rows === 1, `${rows} rows after the chip click, expected 1`);
    await p.click(ACT("list")); await wait(p, 200);
    state.nums = await p.locator(PIN).allInnerTexts();
  }],
  ["round 3 archives the accepted pin", async () => {
    const p = state.p2;
    await savePage(p, f("guide.v2.saved.html"));
    const r = py("extract", f("guide.v2.saved.html"), "--out", f("guide.v2.pins.json"));
    must(r.status === 0 && r.last === "ANNOTATIONS VALID: 4", "extract said: " + r.all.slice(0, 160));
    const rows = JSON.parse(fs.readFileSync(f("guide.v2.pins.json"), "utf8"));
    setVerdicts(rows, {
      "intro-h-1": ["done", "accepted by reader"],
      "intro-p-1": ["kept", "unchanged since round 1"],
      "steps-p-1": ["orphaned", "paragraph removed"],
      "steps-p-2": ["kept", "will do next"],
    });
    fs.writeFileSync(f("guide.v2.pins.json"), JSON.stringify(rows));
    const ri = py("inject", f("edited.html"), "--out", f("guide.v3.html"), "--carry-ids-from", f("guide.v2.saved.html"), "--statuses", f("guide.v2.pins.json"), "--default", "off");
    must(ri.status === 0 && fs.existsSync(f("guide.v3.html")), "inject said: " + ri.all.slice(0, 160));
    state.p3 = await openIn(ctx, f("guide.v3.html"));
    const done = await state.p3.locator(PIN + "[data-done]").count();
    must(done === 0, `${done} Fixed badges on the round 3 page, expected 0`);
    await state.p3.click(ACT("list")); await wait(state.p3, 400);
    const t = await panelText(state.p3);
    await shot(state.p3, "round3-list");
    must(/Archived: 1/.test(t), "pin list strip reads: " + t.replace(/\s+/g, " ").slice(0, 200));
    const nums = await state.p3.locator(PIN).allInnerTexts();
    const newest = String(Math.max(...state.nums.map((x) => parseInt(x, 10)).filter((x) => x > 0)));
    must(nums.includes(newest), `pin numbers ${nums.join(",")} lack the new pin number ${newest}`);
    await state.p3.click(ACT("list")); await wait(state.p3, 200);
  }],
  ["old page shows banner", async () => {
    const p = await openIn(ctx, f("guide.v2.html"));
    await wait(p, 300);
    const t = await p.evaluate(() => document.documentElement.innerText);
    await shot(p, "old-page-banner");
    const m = t.match(/newer version[^\n]*/i);
    must(m && /round 3/i.test(m[0]), "no visible banner naming round 3 on the old page");
    await p.close();
  }],
  ["newest page has no banner", async () => {
    const p = await openIn(ctx, f("guide.v3.html"));
    await wait(p, 300);
    const t = await p.evaluate(() => document.documentElement.innerText);
    must(!/newer version/i.test(t), "banner shows on the newest page");
    await p.close();
  }],
  ["round 3 save keeps the archive", async () => {
    await savePage(state.p3, f("guide.v3.saved.html"));
    const block = annotationBlock(f("guide.v3.saved.html"));
    must(block, "saved file has no annotations block");
    const arch = block["rev:archive"];
    must(Array.isArray(arch) && arch.length === 1, `rev:archive holds ${Array.isArray(arch) ? arch.length : "nothing"}, expected 1`);
    const hist = arch[0]["rev:history"];
    must(Array.isArray(hist) && hist.length === 2, `archived pin history has ${Array.isArray(hist) ? hist.length : "no"} entries, expected 2`);
    const html = fs.readFileSync(f("guide.v3.saved.html"), "utf8");
    must(!/<script[^>]*\ssrc=/i.test(html), "saved file has a script src");
    must(!/<link[^>]*href="https?:/i.test(html), "saved file has a link to http");
    must(!/fetch\(\s*["'`]https?:/i.test(html), "saved file fetches an http address");
  }],
];

let ok = true;
try {
  try { browser = await launch(); } catch (e) {
    if (/Playwright not found/.test(String(e && e.message))) { fs.rmSync(work, { recursive: true, force: true }); console.log("G3 ROUNDS NOT-RUN"); process.exit(2); }
    throw e;
  }
  for (let i = 0; i < steps.length; i++) {
    const [name, fn] = steps[i];
    try {
      await fn();
      console.log(`G3 ROUNDS STEP ${i + 1} ${name} PASS`);
    } catch (e) {
      ok = false;
      const why = e instanceof Wrong ? e.message : "could not finish: " + String(e && e.message || e).split("\n")[0];
      console.log(`G3 ROUNDS STEP ${i + 1} ${name} FAIL - ${why}`);
      break;
    }
  }
} catch (e) {
  ok = false;
  console.log("G3 ROUNDS STEP 0 start FAIL - " + String(e && e.message || e).split("\n")[0]);
} finally {
  if (browser) await browser.close().catch(() => {});
  fs.rmSync(work, { recursive: true, force: true });
}
console.log(ok ? "G3 ROUNDS PASS" : "G3 ROUNDS FAIL");
process.exit(ok ? 0 : 1);
