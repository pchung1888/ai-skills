// Round trip loop: add post-its, save, extract, rebuild with statuses, report, reload, then clean up done pins.
// Usage: node roundtrip-loop.mjs [--task ID]
// Prints "ROUNDTRIP STEP <n> <name> PASS|FAIL" per step and last "ROUNDTRIP LOOP PASS" or "ROUNDTRIP LOOP FAIL".
// Each run copies the fixture into a fresh temp folder and deletes it at the end. Headless Chromium only.
// Playwright comes from NODE_PATH (default: the global npm node_modules folder).
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { evalDir, fixtures, launch, newPage, urlOf, skillsDir } from "./lib/harness.mjs";

if (!process.env.NODE_PATH) process.env.NODE_PATH = (process.execPath.replace(/[\\/][^\\/]+$/, "") + (process.platform === "win32" ? "/node_modules" : "/../lib/node_modules"));
const args = process.argv.slice(2);
const taskId = args.indexOf("--task") >= 0 ? args[args.indexOf("--task") + 1] : "H3";
const repoRoot = path.resolve(evalDir, "../../../../../..");
const proofDir = path.join(repoRoot, "docs/revision-mode/fix-0513/autopilot/proof", taskId);
fs.mkdirSync(proofDir, { recursive: true });

const ACT = (a) => `#rev-toolbar [data-rev-act="${a}"]`;
const NOTE = "#rev-layer .rev-note";
const PIN = "#rev-layer button.rev-pin";
const revisionPy = path.join(skillsDir, "personal-md-to-html/revision/revision.py");
const wait = (page, ms) => page.waitForTimeout(ms);
class Wrong extends Error {}
const must = (cond, why) => { if (!cond) throw new Wrong(why); };

const work = fs.mkdtempSync(path.join(os.tmpdir(), "rev-roundtrip-"));
const f = (n) => path.join(work, n);
const py = (...a) => {
  const r = spawnSync("python", [revisionPy, ...a], { encoding: "utf8", timeout: 60000 });
  const lines = ((r.stdout || "") + (r.stderr || "")).split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  return { status: r.status, last: lines[lines.length - 1] || "", all: lines.join(" | ") };
};

async function openPage(browser, file) {
  const page = await newPage(browser);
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

let shotN = 0;
const shot = (page, name) => page.screenshot({ path: path.join(proofDir, `step${String(++shotN).padStart(2, "0")}-${name}.png`) });
const state = {};
let browser, page, page2;

const steps = [
  ["add post-its", async () => {
    py("inject", path.join(fixtures, "owner-page.html"), "--out", f("v1.html"));
    page = await openPage(browser, f("v1.html"));
    await placeNote(page, "alpha-p-1", "Rewrite the apples line");
    await placeNote(page, "alpha-p-2", "Rewrite the plums line");
    await placeNote(page, "alpha-p-3", "Keep this one open");
    await shot(page, "post-its");
    const n = await page.locator(PIN).count();
    must(n === 3, `${n} pins on the page, expected 3`);
  }],
  ["save the page", async () => {
    const dl = page.waitForEvent("download", { timeout: 8000 });
    await page.click(ACT("save"));
    await (await dl).saveAs(f("v1.saved.html"));
    await shot(page, "saved");
    must(fs.readFileSync(f("v1.saved.html"), "utf8").includes('id="rev-annotations"'), "saved page has no annotations block");
  }],
  ["extract", async () => {
    const r = py("extract", f("v1.saved.html"), "--out", f("pins.json"));
    must(r.status === 0 && r.last === "ANNOTATIONS VALID: 3", "extract said: " + r.all.slice(0, 160));
    state.rows = JSON.parse(fs.readFileSync(f("pins.json"), "utf8"));
    must(state.rows.length === 3, `ledger has ${state.rows.length} rows, expected 3`);
    await shot(page, "extracted");
  }],
  ["rebuild with statuses", async () => {
    const targets = ["alpha-p-1", "alpha-p-2", "alpha-p-3"];
    const verdicts = ["done", "done", "kept"];
    state.rows.forEach((row) => { row.verdict = verdicts[targets.indexOf(row.target)]; row.note = "round trip loop"; });
    fs.writeFileSync(f("pins.json"), JSON.stringify(state.rows));
    const src = fs.readFileSync(path.join(fixtures, "owner-page.html"), "utf8")
      .replace("apples and pears", "apples and figs").replace("plums and cherries", "plums and grapes");
    fs.writeFileSync(f("v2-source.html"), src);
    const r = py("inject", f("v2-source.html"), "--out", f("v2.html"), "--carry-ids-from", f("v1.saved.html"), "--default", "off", "--statuses", f("pins.json"));
    must(r.status === 0 && fs.existsSync(f("v2.html")), "inject with --statuses said: " + r.all.slice(0, 160));
    await shot(page, "rebuilt");
  }],
  ["report", async () => {
    const r = py("report", f("pins.json"), f("v2.html"), "--v1", f("v1.saved.html"));
    must(r.last.startsWith("REVISE REPORT OK"), "report said: " + r.last.slice(0, 160));
    await shot(page, "report");
  }],
  ["reload", async () => {
    await page.close();
    page2 = await openPage(browser, f("v2.html"));
    await shot(page2, "reloaded");
    must(await page2.locator(NOTE).count() === 0, "notes opened on their own after reload");
  }],
  ["done pins show", async () => {
    const n = await page2.locator(PIN + "[data-done]").count();
    await shot(page2, "done-pins");
    must(n === 2, `${n} done pins show, expected 2`);
  }],
  ["open a note", async () => {
    await page2.locator(PIN + "[data-done]").first().click(); await wait(page2, 400);
    await shot(page2, "note-open");
    const n = await page2.locator(NOTE + '[data-state="open"]').count();
    must(n === 1, `${n} notes open, expected 1`);
  }],
  ["delete one by hand", async () => {
    await page2.locator(NOTE + " .rev-note-btn", { hasText: /^Delete$/ }).first().click(); await wait(page2, 200);
    await page2.locator(NOTE + " .rev-note-btn", { hasText: /^Yes$/ }).first().click(); await wait(page2, 400);
    await shot(page2, "deleted-one");
    const n = await page2.locator(PIN + "[data-done]").count();
    must(n === 1, `${n} done pins after the delete, expected 1`);
  }],
  ["delete all completed", async () => {
    await page2.click(ACT("list")); await wait(page2, 400);
    const btn = page2.locator("#rev-panel button, .rev-panel-foot button", { hasText: /^Delete all completed$/ }).first();
    must(await btn.count() === 1, "no Delete all completed button in the pin list");
    await btn.click(); await wait(page2, 200);
    await page2.locator(".rev-panel-foot button", { hasText: /^Delete \d+ completed\? Click again$/ }).first().click(); await wait(page2, 600);
    await shot(page2, "deleted-all");
    const n = await page2.locator(PIN + "[data-done]").count();
    must(n === 0, `${n} done pins remain, expected 0`);
  }],
  ["owner status survives", async () => {
    // The owner sets one pin to Fixed by hand; save, extract and rebuild must keep it.
    const pg = await openPage(browser, f("v1.html"));
    await placeNote(pg, "alpha-p-1", "Owner will fix this");
    await placeNote(pg, "alpha-p-2", "Leave this open");
    await pg.locator(PIN).first().click(); await wait(pg, 400);
    await pg.locator(NOTE + " .rev-status-btn").first().click(); await wait(pg, 200);
    await pg.locator('[role="menuitem"]', { hasText: /^Fixed$/ }).first().click(); await wait(pg, 400);
    const dl = pg.waitForEvent("download", { timeout: 8000 });
    await pg.click(ACT("save"));
    await (await dl).saveAs(f("v3.saved.html"));
    await shot(pg, "owner-fixed");
    const r = py("extract", f("v3.saved.html"), "--out", f("pins3.json"));
    must(r.status === 0 && r.last === "ANNOTATIONS VALID: 2", "extract said: " + r.all.slice(0, 160));
    const rb = py("inject", path.join(fixtures, "owner-page.html"), "--out", f("v3.html"), "--carry-ids-from", f("v3.saved.html"), "--default", "off", "--statuses", f("pins3.json"));
    must(rb.status === 0 && fs.existsSync(f("v3.html")), "rebuild said: " + rb.all.slice(0, 160));
    await pg.close();
    const p3 = await openPage(browser, f("v3.html"));
    await shot(p3, "owner-fixed-reloaded");
    const fixed = await p3.locator(PIN + "[data-done]").count();
    must(fixed === 1, `${fixed} Fixed pins after the round trip, expected 1 (the one the owner set)`);
    await p3.close();
  }],
];

let ok = true;
try {
  browser = await launch();
  for (let i = 0; i < steps.length; i++) {
    const [name, fn] = steps[i];
    try {
      await fn();
      console.log(`ROUNDTRIP STEP ${i + 1} ${name} PASS`);
    } catch (e) {
      ok = false;
      const why = e instanceof Wrong ? e.message : "could not finish: " + String(e && e.message || e).split("\n")[0];
      console.log(`ROUNDTRIP STEP ${i + 1} ${name} FAIL - ${why}`);
      break;
    }
  }
} catch (e) {
  ok = false;
  console.log("ROUNDTRIP STEP 0 start FAIL - " + String(e && e.message || e).split("\n")[0]);
} finally {
  if (browser) await browser.close().catch(() => {});
  fs.rmSync(work, { recursive: true, force: true });
}
console.log(ok ? "ROUNDTRIP LOOP PASS" : "ROUNDTRIP LOOP FAIL");
process.exit(ok ? 0 : 1);
