// G4 kit check: drops pages onto revision/revision-kit.html in headless Chromium and checks what comes out.
// Usage: node g4-kit.mjs [--proof <dir>]
// Prints "G4 KIT STEP <n> <name> PASS|FAIL - <what was seen>" per step, then "G4 KIT PASS" or "G4 KIT FAIL" (exit 1).
// Prints "G4 KIT SKIPPED" (exit 2) when Playwright is missing. SKIPPED is never PASS.
// Playwright comes from NODE_PATH (default: the global npm node_modules folder).
// Each "empty folder" is a new temp folder with exactly one file; all of them are removed in finally.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { evalDir, fixtures, launch, loadPlaywright, newPage, urlOf, skillsDir } from "./lib/harness.mjs";

if (!process.env.NODE_PATH) process.env.NODE_PATH = (process.execPath.replace(/[\\/][^\\/]+$/, "") + (process.platform === "win32" ? "/node_modules" : "/../lib/node_modules"));
const args = process.argv.slice(2);
const repoRoot = path.resolve(evalDir, "../../../../../..");
const proofDir = args.indexOf("--proof") >= 0
  ? path.resolve(args[args.indexOf("--proof") + 1])
  : path.join(repoRoot, "docs/revision-mode-0516/autopilot/proof/g4-kit");

try { loadPlaywright(); } catch (e) {
  console.log("G4 KIT SKIPPED - " + String(e.message).split("\n")[0]);
  process.exit(2);
}

const revisionDir = path.join(skillsDir, "personal-md-to-html/revision");
const revisionPy = path.join(revisionDir, "revision.py");
const kitFile = path.join(revisionDir, "revision-kit.html");
const plainFile = path.join(fixtures, "kit-plain.html");
const hostileFile = path.join(fixtures, "kit-hostile.html");

const ACT = (a) => `#rev-toolbar [data-rev-act="${a}"]`;
const NOTE = "#rev-layer .rev-note";
const PIN = "#rev-layer button.rev-pin";
const DROP_SEL = ".kit-drop, .kit-card, [data-kit-drop]";
const wait = (page, ms) => page.waitForTimeout(ms);
class Wrong extends Error {}
const must = (cond, why) => { if (!cond) throw new Wrong(why); };

const folders = [];
const work = fs.mkdtempSync(path.join(os.tmpdir(), "rev-g4kit-"));
folders.push(work);
const f = (n) => path.join(work, n);
// A new folder holding exactly one file, returns the file path.
function aloneIn(name, content) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rev-g4kit-one-"));
  folders.push(dir);
  const p = path.join(dir, name);
  if (typeof content === "string" && fs.existsSync(content)) fs.copyFileSync(content, p);
  else fs.writeFileSync(p, content);
  return p;
}
const py = (...a) => {
  const r = spawnSync("python", [revisionPy, ...a], { encoding: "utf8", timeout: 60000 });
  const lines = ((r.stdout || "") + (r.stderr || "")).split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  return { status: r.status, last: lines[lines.length - 1] || "", all: lines.join(" | ") };
};

// A page that records every request except data: and blob: URLs.
async function openPlain(browser, file, wantMount) {
  const page = await newPage(browser);
  page.setDefaultTimeout(5000);
  page.requests = [];
  page.on("request", (r) => { if (!/^(data|blob):/.test(r.url())) page.requests.push(r.url()); });
  await page.goto(urlOf(file));
  if (wantMount) await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 });
  return page;
}
async function openMounted(browser, file) {
  const page = await openPlain(browser, file, true);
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

// Fires dragover then drop with one File on the drop card (or on body when onBody is true).
function dropFile(page, name, bytes, onBody) {
  return page.evaluate(({ name, bytes, onBody, sel }) => {
    const dt = new DataTransfer();
    dt.items.add(new File([new Uint8Array(bytes)], name));
    const target = onBody ? document.body : (document.querySelector(sel) || document.body);
    for (const type of ["dragover", "drop"]) {
      target.dispatchEvent(new DragEvent(type, { dataTransfer: dt, bubbles: true, cancelable: true }));
    }
  }, { name, bytes: [...bytes], onBody: !!onBody, sel: DROP_SEL });
}
// Drops a file and returns the download saved at savePath.
async function dropAndSave(page, name, bytes, savePath, onBody) {
  const before = page.url();
  const dl = page.waitForEvent("download", { timeout: 8000 });
  await dropFile(page, name, bytes, onBody);
  const d = await dl;
  await d.saveAs(savePath);
  must(page.url() === before, "the kit URL changed to " + page.url());
  return d.suggestedFilename();
}
const statusText = (page) => page.evaluate(() => (document.querySelector('[role="status"]') || {}).textContent || "");

// Reads facts about a page text with DOMParser on a scratch page, so nothing mounts.
const FACTS = (t) => {
  const d = new DOMParser().parseFromString(t, "text/html");
  const blocks = (k) => [...d.querySelectorAll(`[data-rev="${k}"]`)].map((e) => e.textContent.trim());
  const h = d.documentElement;
  const first = d.head.firstElementChild;
  const refs = [];
  for (const e of d.querySelectorAll("[src],[href],[srcset],[style]")) {
    for (const a of ["src", "href", "srcset"]) if (e.hasAttribute(a)) refs.push(a + "=" + e.getAttribute(a));
    for (const m of (e.getAttribute("style") || "").matchAll(/url\(([^)]*)\)/g)) refs.push("css=" + m[1]);
  }
  for (const s of d.querySelectorAll("style:not([data-rev])")) {
    for (const m of s.textContent.matchAll(/url\(([^)]*)\)|@import\s+([^;]+)/g)) refs.push("css=" + (m[1] || m[2]));
  }
  return {
    ids: [...d.querySelectorAll("[data-rev-id]")].map((e) => [e.tagName, e.getAttribute("data-rev-id")]),
    css: blocks("css"), snap: blocks("snap"), js: blocks("js"),
    doc: h.getAttribute("data-rev-doc"), def: h.getAttribute("data-rev-default"), source: h.getAttribute("data-rev-source"),
    kit: h.hasAttribute("data-rev-kit"),
    firstHead: first ? first.tagName + ":" + (first.getAttribute("charset") || "") : "",
    paras: [...d.querySelectorAll("p")].map((p) => p.textContent),
    refs: refs.sort(),
  };
};
const facts = (scratch, file) => scratch.evaluate(`(${FACTS.toString()})(${JSON.stringify(fs.readFileSync(file, "utf8"))})`);

const state = {};
let browser, kit, scratch;

const steps = [
  ["open", async () => {
    must(fs.existsSync(kitFile), "no kit file at revision/revision-kit.html");
    state.kitA = aloneIn("revision-kit.html", kitFile);
    kit = await openPlain(browser, state.kitA, false);
    kit.__file = state.kitA;
    await wait(kit, 1000);
    must(kit.errors.length === 0, "page errors: " + kit.errors.join(" ; ").slice(0, 160));
    must(kit.requests.length === 1 && kit.requests[0] === urlOf(state.kitA), "requests: " + kit.requests.join(" ").slice(0, 160));
    const r = await kit.evaluate(() => ({
      fn: typeof (window.__rev && window.__rev.stampIds),
      bar: !!document.querySelector("#rev-toolbar"),
      mounted: document.documentElement.hasAttribute("data-rev-mounted"),
    }));
    must(r.fn === "function", "window.__rev.stampIds is " + r.fn);
    must(!r.bar && !r.mounted, "revision mode mounted inside the kit (toolbar " + r.bar + ", mounted " + r.mounted + ")");
  }],
  ["drop", async () => {
    const name = await dropAndSave(kit, "kit-plain.html", fs.readFileSync(plainFile), f("kit-plain.revision.html"));
    must(name === "kit-plain.revision.html", "download named " + name);
    const st = await statusText(kit);
    must(st.includes("kit-plain"), "status text is: " + st.slice(0, 120));
  }],
  ["parity", async () => {
    scratch = await newPage(browser);
    const r = py("inject", plainFile, "--out", f("py.html"), "--compact"); // the kit writes the packed runtime
    must(r.status === 0, "inject said: " + r.all.slice(0, 160));
    const a = await facts(scratch, f("py.html"));
    const b = await facts(scratch, f("kit-plain.revision.html"));
    state.ids = b.ids;
    must(b.ids.length > 0, "kit output has no data-rev-id");
    must(JSON.stringify(a.ids) === JSON.stringify(b.ids), "id lists differ: py " + a.ids.length + " vs kit " + b.ids.length);
    const tc = py("textcheck", plainFile, f("kit-plain.revision.html"));
    must(tc.last === "TEXT SAME", "textcheck said: " + tc.last);
    const again = py("inject", f("kit-plain.revision.html"), "--out", f("again.html"));
    must(/\b0 ids added/.test(again.all), "re-inject said: " + again.all.slice(0, 160));
    must(a.css[0] === b.css[0], "css block text differs from revision.py inject");
    must(a.js[0] === b.js[0], "js block text differs from revision.py inject");
    must(/^kit-plain-[0-9a-f]{8}$/.test(b.doc || ""), "data-rev-doc is " + b.doc);
    must(b.def === "on", "data-rev-default is " + b.def);
    must(b.source === "kit-plain.html", "data-rev-source is " + b.source);
    must(b.css.length === 1 && b.snap.length === 1 && b.js.length === 1, `blocks css ${b.css.length} snap ${b.snap.length} js ${b.js.length}, expected 1 each`);
  }],
  ["one file", async () => {
    state.outB = aloneIn("kit-plain.revision.html", f("kit-plain.revision.html"));
    const pg = await openPlain(browser, state.outB, true);
    pg.__file = state.outB;
    try {
      must(pg.errors.length === 0, "page errors: " + pg.errors.join(" ; ").slice(0, 160));
      must(pg.requests.length === 1 && pg.requests[0] === urlOf(state.outB), "requests: " + pg.requests.join(" ").slice(0, 160));
      const a = await facts(scratch, plainFile);
      const b = await facts(scratch, state.outB);
      must(JSON.stringify(a.refs) === JSON.stringify(b.refs), "file references differ: source " + JSON.stringify(a.refs) + " output " + JSON.stringify(b.refs));
    } finally { await pg.close(); }
  }],
  ["pin and save", async () => {
    const pg = await openMounted(browser, state.outB);
    try {
      const id = await pg.evaluate(() => document.querySelector("p[data-rev-id]").getAttribute("data-rev-id"));
      state.noteText = "Kit pin text";
      await placeNote(pg, id, state.noteText);
      const dl = pg.waitForEvent("download", { timeout: 8000 });
      await pg.click(ACT("save"));
      const d = await dl;
      must(/^kit-plain\.rev-.+\.html$/.test(d.suggestedFilename()), "saved file named " + d.suggestedFilename());
      await d.saveAs(f("saved.html"));
      const r = py("extract", f("saved.html"), "--out", f("pins.json"));
      must(r.status === 0, "extract said: " + r.all.slice(0, 160));
      const rows = JSON.parse(fs.readFileSync(f("pins.json"), "utf8"));
      must(rows.length === 1, `ledger has ${rows.length} rows, expected 1`);
      must(fs.readFileSync(f("saved.html"), "utf8").includes(`data-rev-id="${rows[0].target}"`), "ledger target " + rows[0].target + " is not in the saved file");
    } finally { await pg.close(); }
  }],
  ["reopen", async () => {
    const saved = aloneIn("saved.html", f("saved.html"));
    const pg = await openMounted(browser, saved);
    try {
      const n = await pg.locator(PIN).count();
      must(n === 1, `${n} pins shown, expected 1`);
      await pg.locator(PIN).first().click(); await wait(pg, 400);
      const t = await pg.locator(NOTE).first().innerText();
      const v = await pg.locator(NOTE + " textarea").first().inputValue().catch(() => "");
      must((t + v).includes(state.noteText), "pin text not shown: " + (t + v).slice(0, 80));
      must(pg.requests.length === 1 && pg.requests[0] === urlOf(saved), "requests: " + pg.requests.join(" ").slice(0, 160));
    } finally { await pg.close(); }
  }],
  ["hostile", async () => {
    const pg = await openPlain(browser, state.kitA, false);
    try {
      pg.__file = state.kitA;
      const kitJs = await pg.evaluate(() => document.querySelector('script[data-rev="js"]').textContent.trim());
      await dropAndSave(pg, "kit-hostile.html", fs.readFileSync(hostileFile), f("hostile.revision.html"));
      const w = await pg.evaluate(() => [typeof window.__kitPwned, typeof window.__fakeRev]);
      must(w[0] === "undefined" && w[1] === "undefined", "dropped page code ran in the kit: __kitPwned " + w[0] + ", __fakeRev " + w[1]);
      must(pg.requests.length === 1 && pg.requests[0] === urlOf(state.kitA), "requests: " + pg.requests.join(" ").slice(0, 160));
      const st = await statusText(pg);
      must(/This page loads 1 files? next to it/.test(st), "status text is: " + st.slice(0, 160));
      const b = await facts(scratch, f("hostile.revision.html"));
      must(b.js.length === 1, b.js.length + " js blocks in the output, expected 1");
      must(b.js[0] === kitJs, "the js block is not the kit payload");
      must(b.css.length === 1, b.css.length + " css blocks in the output, expected 1");
      must(!b.kit, "output still has data-rev-kit");
    } finally { await pg.close(); }
    const out = aloneIn("hostile.revision.html", f("hostile.revision.html"));
    const o = await openPlain(browser, out, true);
    await o.close();
  }],
  ["again", async () => {
    const pg = await openPlain(browser, state.kitA, false);
    try {
      await dropAndSave(pg, "kit-plain.revision.html", fs.readFileSync(f("kit-plain.revision.html")), f("again2.html"));
      const b = await facts(scratch, f("again2.html"));
      must(b.css.length === 1 && b.snap.length === 1 && b.js.length === 1, `blocks css ${b.css.length} snap ${b.snap.length} js ${b.js.length}, expected 1 each`);
      must(JSON.stringify(b.ids) === JSON.stringify(state.ids), "id list differs from step 3");
    } finally { await pg.close(); }
  }],
  ["charset", async () => {
    const pg = await openPlain(browser, state.kitA, false);
    try {
      const bytes = Buffer.concat([
        Buffer.from('<!doctype html><html><head><meta charset="windows-1252"><title>t</title></head><body><p>caf', "latin1"),
        Buffer.from([0xe9]),
        Buffer.from(" au lait</p></body></html>", "latin1"),
      ]);
      await dropAndSave(pg, "cp1252.html", bytes, f("cp1252.revision.html"));
      const raw = fs.readFileSync(f("cp1252.revision.html"));
      let text;
      try { text = new TextDecoder("utf-8", { fatal: true }).decode(raw); } catch (e) { throw new Wrong("output bytes are not valid UTF-8"); }
      must(text.includes("caf\u00e9"), "output has no U+00E9 after caf");
      const b = await facts(scratch, f("cp1252.revision.html"));
      must(b.paras.some((p) => p.includes("caf\u00e9")), "paragraph text is " + JSON.stringify(b.paras));
      must(b.firstHead.toLowerCase() === "meta:utf-8", "first node in head is " + b.firstHead);
    } finally { await pg.close(); }
  }],
  ["not html", async () => {
    const pg = await openPlain(browser, state.kitA, false);
    try {
      const before = await statusText(pg);
      let got = false;
      const dl = pg.waitForEvent("download", { timeout: 1500 }).then(() => { got = true; }, () => {});
      const png = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0, 0, 0x0d, 0x49, 0x48, 0x44, 0x52]);
      await dropFile(pg, "a.png", png);
      await dl;
      must(!got, "a download happened for a PNG");
      const st = (await statusText(pg)).trim();
      must(st.length > 0 && st !== before.trim(), "status text did not change to an error: " + JSON.stringify(st.slice(0, 100)));
    } finally { await pg.close(); }
  }],
  ["missed drop", async () => {
    const pg = await openPlain(browser, state.kitA, false);
    try {
      await dropAndSave(pg, "kit-plain.html", fs.readFileSync(plainFile), f("missed.revision.html"), true);
    } finally { await pg.close(); }
  }],
  ["keyboard", async () => {
    const pg = await openPlain(browser, state.kitA, false);
    try {
      let hit = false;
      for (let i = 0; i < 12 && !hit; i++) {
        await pg.keyboard.press("Tab");
        hit = await pg.evaluate(() => {
          const a = document.activeElement;
          return !!a && a.tagName === "BUTTON" && /choose file/i.test(a.textContent);
        });
      }
      must(hit, "Tab never reached a Choose file button");
      const chooser = pg.waitForEvent("filechooser", { timeout: 5000 });
      const dl = pg.waitForEvent("download", { timeout: 8000 });
      await pg.keyboard.press("Enter");
      await (await chooser).setFiles(plainFile);
      const d = await dl;
      await d.saveAs(f("keyboard.revision.html"));
    } finally { await pg.close(); }
  }],
  ["picture", async () => {
    fs.mkdirSync(proofDir, { recursive: true });
    const pg = await openPlain(browser, state.kitA, false);
    try {
      await wait(pg, 300);
      const p = path.join(proofDir, "kit.png");
      await pg.screenshot({ path: p });
      must(fs.existsSync(p) && fs.statSync(p).size > 0, "no screenshot at " + p);
    } finally { await pg.close(); }
  }],
];

let ok = true;
try {
  browser = await launch();
  for (let i = 0; i < steps.length; i++) {
    const [name, fn] = steps[i];
    try {
      await fn();
      console.log(`G4 KIT STEP ${i + 1} ${name} PASS`);
    } catch (e) {
      ok = false;
      const why = e instanceof Wrong ? e.message : "could not finish: " + String(e && e.message || e).split("\n")[0];
      console.log(`G4 KIT STEP ${i + 1} ${name} FAIL - ${why}`);
      break;
    }
  }
} catch (e) {
  ok = false;
  console.log("G4 KIT STEP 0 start FAIL - " + String(e && e.message || e).split("\n")[0]);
} finally {
  if (browser) await browser.close().catch(() => {});
  for (const d of folders) fs.rmSync(d, { recursive: true, force: true });
}
console.log(ok ? "G4 KIT PASS" : "G4 KIT FAIL");
process.exit(ok ? 0 : 1);
