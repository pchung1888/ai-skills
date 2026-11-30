// Owner click checks for the 13 revision-mode issues, driven in headless Chromium.
// Usage: node owner-clicks.mjs [--issue N] [--task ID]
// Prints one line per issue: "ISSUE N PASS" or "ISSUE N FAIL - why". Exit 0 only when every selected issue passed.
// Playwright comes from NODE_PATH (default: the global npm node_modules folder).
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { evalDir, fixtures, launch, newPage, urlOf, workDir, cleanup, skillsDir, idsIn } from "./lib/harness.mjs";

if (!process.env.NODE_PATH) process.env.NODE_PATH = (process.execPath.replace(/[\\/][^\\/]+$/, "") + (process.platform === "win32" ? "/node_modules" : "/../lib/node_modules"));
const args = process.argv.slice(2);
const opt = (n) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : undefined; };
const only = opt("--issue") ? Number(opt("--issue")) : null;
const taskId = opt("--task") || "owner-clicks";
const repoRoot = path.resolve(evalDir, "../../../../../..");
const proofDir = path.join(repoRoot, "docs/revision-mode/fix-0513/autopilot/proof", taskId);
fs.mkdirSync(proofDir, { recursive: true });

const ACT = (a) => `#rev-toolbar [data-rev-act="${a}"]`;
const NOTE = "#rev-layer .rev-note";
const PIN = "#rev-layer button.rev-pin";
const wait = (page, ms) => page.waitForTimeout(ms);
class Wrong extends Error {}
const must = (cond, why) => { if (!cond) throw new Wrong(why); };

let shotN = 0;
async function shot(page, issue, step) {
  shotN += 1;
  await page.screenshot({ path: path.join(proofDir, `issue${issue}-${String(shotN).padStart(2, "0")}-${step}.png`) });
}

// Builds a working page from the made-up fixture. doneIds: ids to embed as done+hidden pins.
function build(name, doneIds) {
  const out = path.join(workDir(), name + ".html");
  const r = spawnSync("python", [path.join(skillsDir, "personal-md-to-html/revision/revision.py"), "inject", path.join(fixtures, "owner-page.html"), "--out", out], { encoding: "utf8", timeout: 60000 });
  if (r.status !== 0) throw new Error("inject failed: " + (r.stderr || r.stdout));
  if (doneIds && doneIds.length) {
    let html = fs.readFileSync(out, "utf8");
    const now = "2026-01-01T00:00:00.000Z";
    const doc = (/data-rev-doc="([^"]+)"/.exec(html) || [])[1] || "owner-page";
    const items = doneIds.map((id, i) => ({
      id: "urn:rev:pin-" + (i + 1), type: "Annotation", motivation: "editing", created: now, modified: now,
      body: { type: "TextualBody", format: "text/plain", purpose: "editing", value: "Done comment " + (i + 1) },
      target: { source: "urn:rev:" + doc, selector: [
        { type: "CssSelector", value: '[data-rev-id="' + id + '"]' },
        { type: "TextQuoteSelector", exact: "paragraph", prefix: "", suffix: "" }] },
      "rev:kind": "p", "rev:section": id.replace(/-p-\d+$/, ""), "rev:intent": "edit", "rev:state": "hidden", "rev:status": "done", "rev:keep": false,
    }));
    const page = { "@context": "http://www.w3.org/ns/anno.jsonld", type: "AnnotationPage", "rev:doc": doc, items };
    const block = '<script type="application/ld+json" id="rev-annotations">' + JSON.stringify(page).replace(/</g, "\\u003c") + "</script>\n";
    const at = html.lastIndexOf("</body>");
    html = html.slice(0, at) + block + html.slice(at);
    fs.writeFileSync(out, html);
  }
  return out;
}
const paraIds = () => idsIn(fs.readFileSync(build("ids"), "utf8")).filter((i) => /-p-\d+$/.test(i));
const DONE_IDS = () => ["alpha-p-1", "alpha-p-2", "alpha-p-3"];

async function openPage(browser, file) {
  const page = await newPage(browser);
  page.setDefaultTimeout(5000);
  await page.goto(urlOf(file));
  await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 });
  return page;
}
// Revision mode is on by default on an injected page; click the toggle only when the tools are hidden.
async function modeOn(page) {
  const on = await page.evaluate(() => document.querySelector('#rev-toolbar [data-rev-act="hideall"]').offsetWidth > 0);
  if (!on) { await page.click(ACT("toggle")); await wait(page, 200); }
}
async function placeNote(page, id, text) {
  const loc = page.locator(`[data-rev-id="${id}"]`).first();
  await loc.scrollIntoViewIfNeeded();
  const b = await loc.boundingBox();
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2, { button: "right" });
  await wait(page, 300);
  await page.locator(NOTE + " textarea").first().fill(text);
}
const clickNoteBtn = (page, label) => page.locator(NOTE + " .rev-note-btn", { hasText: new RegExp("^" + label + "$") }).first().click();
const count = (page, sel) => page.locator(sel).count();

const checks = {
  async 1(b) {
    const page = await openPage(b, build("i1", DONE_IDS()));
    await modeOn(page);
    await shot(page, 1, "loaded");
    await page.click(ACT("hideall")); await wait(page, 400);
    await shot(page, 1, "show-all");
    const shown = await count(page, NOTE);
    must(shown === 3, `show all with 3 done pins opens ${shown} notes, expected 3 (green pins do not toggle)`);
    await page.click(ACT("hideall")); await wait(page, 400);
    await shot(page, 1, "hide-all");
    const left = await count(page, NOTE);
    must(left === 0, `hide all leaves ${left} notes, expected 0`);
  },
  async 2(b) {
    const page = await openPage(b, build("i2", DONE_IDS()));
    await modeOn(page);
    await page.locator(PIN + "[data-done]").first().click(); await wait(page, 400);
    await shot(page, 2, "clicked-done-pin");
    must(await count(page, NOTE + '[data-state="open"]') === 1, "clicking a green done pin does not open its note");
    const before = await count(page, PIN);
    await clickNoteBtn(page, "Delete"); await wait(page, 200);
    await clickNoteBtn(page, "Yes"); await wait(page, 400);
    await shot(page, 2, "deleted");
    const after = await count(page, PIN);
    must(after === before - 1, `delete from the note leaves ${after} pins, expected ${before - 1}`);
  },
  async 3(b) {
    const ids = paraIds();
    const page = await openPage(b, build("i3"));
    await modeOn(page);
    await placeNote(page, "alpha-p-2", "first");
    await clickNoteBtn(page, "Save"); await wait(page, 400);
    const first = (await page.locator(PIN).first().innerText()).trim();
    await shot(page, 3, "first-saved");
    await placeNote(page, "alpha-p-1", "second");
    await clickNoteBtn(page, "Save"); await wait(page, 400);
    await shot(page, 3, "second-saved");
    const nums = await page.locator(PIN).evaluateAll((els) => els.map((e) => ({ t: e.getAttribute("data-rev-target"), n: e.innerText.trim() })));
    const old = nums.find((x) => x.t === "alpha-p-2"), neu = nums.find((x) => x.t === "alpha-p-1");
    must(old && neu, "pins are missing after adding a second pin");
    must(old.n === first, `adding a pin renumbered the first pin from ${first} to ${old.n}`);
    must(Number(neu.n) === Number(first) + 1, `the new pin reads ${neu.n}, expected ${Number(first) + 1}`);
    void ids;
  },
  async 4(b) {
    const file = build("i4", DONE_IDS());
    const page = await openPage(b, file);
    await modeOn(page);
    await placeNote(page, "beta-p-1", "my new note");
    await clickNoteBtn(page, "Save"); await wait(page, 600);
    await shot(page, 4, "saved");
    const vis = await page.locator(NOTE).first().evaluate((n) => { const r = n.getBoundingClientRect(); return { op: getComputedStyle(n).opacity, ok: r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth }; }).catch(() => null);
    must(vis && vis.op === "1" && vis.ok, "the new note vanishes or leaves the screen after Save");
    await page.click(ACT("hideall")); await wait(page, 400);
    const hid = await count(page, NOTE);
    must(hid === 0, `hide all leaves ${hid} notes after Save, expected 0`);
    await page.click(ACT("hideall")); await wait(page, 400);
    await shot(page, 4, "show-all");
    const shown = await count(page, NOTE);
    must(shown === 4, `show all after Save opens ${shown} notes, expected 4 (new note plus 3 done)`);
    await page.reload(); await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 }); await wait(page, 500);
    await shot(page, 4, "reloaded");
    const pin = page.locator(PIN + '[data-rev-target="beta-p-1"]');
    must(await pin.count() === 1, "the saved pin is gone after a reload");
    await pin.first().click(); await wait(page, 400);
    must(await count(page, NOTE) >= 1, "clicking the saved pin after a reload opens no note");
  },
  async 5(b) {
    const page = await openPage(b, build("i5", DONE_IDS()));
    await modeOn(page);
    await page.click(ACT("list")); await wait(page, 400);
    await shot(page, 5, "list");
    const row = page.locator("#rev-panel .rev-row").first();
    const before = (await row.locator(".rev-row-text").innerText()).trim();
    await row.locator(".rev-row-acts button", { hasText: /^Edit$/ }).click(); await wait(page, 500);
    await shot(page, 5, "edit-clicked");
    must(await count(page, NOTE + " textarea") === 1, "list Edit on a done pin opens no note to edit");
    const focused = await page.evaluate(() => document.activeElement && document.activeElement.tagName === "TEXTAREA");
    must(focused, "list Edit does not put the cursor in the note");
    await page.locator(NOTE + " textarea").fill(before + " changed");
    await clickNoteBtn(page, "Save"); await wait(page, 500);
    await shot(page, 5, "saved");
    const after = (await page.locator("#rev-panel .rev-row .rev-row-text").first().innerText()).trim();
    must(after !== before, "the list row text did not change after Edit and Save");
  },
};
// ---- issues 6-10. Selector contract for the new UI (decided in STATUS.md, S2-3):
//   .rev-note-grip (corner grip), a "Bigger note" note button, input[type=color] inside the note and inside a list row,
//   input.rev-note-title in the note, data-rev-color on the pin badge, the note and the list row, #rev-legend with 4 entries.
const hueOf = (rgb) => {
  const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)/.exec(rgb || ""); if (!m) return -1;
  const [r, g, b] = [m[1], m[2], m[3]].map((x) => Number(x) / 255);
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn; if (d === 0) return -1;
  const h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return Math.round(((h * 60) + 360) % 360);
};
const noteWidth = (page) => page.locator(NOTE).first().evaluate((n) => n.getBoundingClientRect().width);
const savedNote = async (page, id, text) => { await placeNote(page, id, text); await clickNoteBtn(page, "Save"); await wait(page, 500); };
const pinNums = (page) => page.locator(PIN).evaluateAll((els) => els.map((e) => ({ t: e.getAttribute("data-rev-target"), n: e.innerText.trim() })));
const reload = async (page) => { await page.reload(); await page.waitForSelector("html[data-rev-mounted]", { state: "attached", timeout: 8000 }); await wait(page, 500); };

// Page with pins of chosen status. specs: [{ id, status, missing }]; a missing target is not in the page.
function buildSpecs(name, specs) {
  const out = build(name);
  let html = fs.readFileSync(out, "utf8");
  const now = "2026-01-01T00:00:00.000Z";
  const doc = (/data-rev-doc="([^"]+)"/.exec(html) || [])[1] || "owner-page";
  const items = specs.map((s, i) => ({
    id: "urn:rev:pin-" + (i + 1), type: "Annotation", motivation: "editing", created: now, modified: now,
    body: { type: "TextualBody", format: "text/plain", purpose: "editing", value: "Status comment " + (i + 1) },
    target: { source: "urn:rev:" + doc, selector: [
      { type: "CssSelector", value: '[data-rev-id="' + (s.missing ? "gone-p-9" : s.id) + '"]' },
      { type: "TextQuoteSelector", exact: "paragraph", prefix: "", suffix: "" }] },
    "rev:kind": "p", "rev:section": "alpha", "rev:intent": "edit", "rev:state": "hidden", "rev:status": s.status, "rev:keep": false, ...(s.color ? { "rev:color": s.color } : {}),
  }));
  const block = '<script type="application/ld+json" id="rev-annotations">' + JSON.stringify({ "@context": "http://www.w3.org/ns/anno.jsonld", type: "AnnotationPage", "rev:doc": doc, items }).replace(/</g, "\\u003c") + "</script>\n";
  const at = html.lastIndexOf("</body>");
  fs.writeFileSync(out, html.slice(0, at) + block + html.slice(at));
  return out;
}

checks[6] = async (b) => {
  const page = await openPage(b, build("i6"));
  await modeOn(page);
  await savedNote(page, "alpha-p-1", "resize me");
  await shot(page, 6, "saved");
  must(await count(page, NOTE + " .rev-note-grip") === 1, "the note has no corner grip element, so the folded corner cannot be dragged");
  const w0 = await noteWidth(page);
  must(Math.abs(w0 - 264) <= 2, `a note is ${Math.round(w0)} px wide, expected 264`);
  const gb = await page.locator(NOTE + " .rev-note-grip").boundingBox();
  await page.mouse.move(gb.x + gb.width / 2, gb.y + gb.height / 2);
  await page.mouse.down(); await page.mouse.move(gb.x + gb.width / 2 + 120, gb.y + gb.height / 2, { steps: 6 }); await page.mouse.up(); await wait(page, 300);
  await shot(page, 6, "dragged-120");
  const w1 = await noteWidth(page);
  must(w1 - w0 >= 100, `dragging the corner right by 120 px grew the note by ${Math.round(w1 - w0)} px, expected at least 100`);
  const gb2 = await page.locator(NOTE + " .rev-note-grip").boundingBox();
  await page.mouse.move(gb2.x + gb2.width / 2, gb2.y + gb2.height / 2);
  await page.mouse.down(); await page.mouse.move(gb2.x + gb2.width / 2 + 600, gb2.y + gb2.height / 2, { steps: 8 }); await page.mouse.up(); await wait(page, 300);
  await shot(page, 6, "dragged-far");
  const w2 = await noteWidth(page);
  must(w2 <= 560.5 && w2 >= 559, `a long drag makes the note ${Math.round(w2)} px wide, expected the 560 px limit`);
  await clickNoteBtn(page, "Edit"); await wait(page, 300);
  await clickNoteBtn(page, "Bigger note"); await wait(page, 300);
  const w3 = await noteWidth(page);
  must(Math.abs(w3 - 528) <= 2, `Bigger note gives ${Math.round(w3)} px, expected 528 (or 264 when already bigger)`);
  await clickNoteBtn(page, "Bigger note"); await wait(page, 300);
  const w4 = await noteWidth(page);
  must(Math.abs(w4 - 264) <= 2, `Bigger note a second time gives ${Math.round(w4)} px, expected 264`);
  await shot(page, 6, "bigger-toggled");
};

checks[7] = async (b) => {
  const page = await openPage(b, build("i7"));
  await modeOn(page);
  await placeNote(page, "alpha-p-1", "paint me");
  const SW7 = NOTE + ' button.rev-swatch[data-rev-swatch="pink"]';
  must(await count(page, NOTE + ' input[type="color"]') === 0 && await count(page, SW7) === 1, "the note has no pink swatch button to paint a pin");
  await page.locator(SW7).click();
  await clickNoteBtn(page, "Save"); await wait(page, 500);
  await shot(page, 7, "painted");
  const badge = () => page.locator(PIN + '[data-rev-target="alpha-p-1"]').first().evaluate((e) => ({ c: e.getAttribute("data-rev-color"), bg: getComputedStyle(e).backgroundColor }));
  let bd = await badge();
  must(bd.c === "pink", `the pin badge has data-rev-color ${bd.c} (${bd.bg}), expected pink`);
  must(await page.locator(NOTE).first().getAttribute("data-rev-color") === "pink", "the note does not show the painted color");
  await page.click(ACT("list")); await wait(page, 400);
  must(await page.locator("#rev-panel .rev-row").first().getAttribute("data-rev-color") === "pink", "the list row does not show the painted color");
  await reload(page);
  await shot(page, 7, "reloaded");
  bd = await badge();
  must(bd.c === "pink", `after a reload the pin color is ${bd.c}, expected pink`);
  // default color per status, from a page with one pin of each status
  const p2 = await openPage(b, buildSpecs("i7s", [{ id: "alpha-p-1", status: "new" }, { id: "alpha-p-2", status: "done" }, { id: "alpha-p-3", status: "your-call" }, { id: "alpha-p-4", status: "new", missing: true }]));
  await modeOn(p2);
  await shot(p2, 7, "statuses");
  const hues = await p2.locator(PIN).evaluateAll((els) => els.map((e) => getComputedStyle(e).backgroundColor));
  // the 4th pin's target is missing: it keeps its stored status color (Open yellow); there is no Target gone status
  const want = [["Open yellow", 40, 65], ["Fixed green", 90, 160], ["Your call orange", 15, 39], ["Missing-target Open yellow", 40, 65]];
  for (let i = 0; i < 4; i++) {
    const h = hueOf(hues[i]);
    must(hues[i] && h >= want[i][1] && h <= want[i][2], `${want[i][0]} pin badge is ${hues[i]} (hue ${h}), expected hue ${want[i][1]}-${want[i][2]}`);
  }
  must(await count(p2, "#rev-legend") === 1, "no legend lists the three statuses");
  const legend = (await p2.locator("#rev-legend").innerText()).toLowerCase();
  for (const w of ["open", "fixed", "your call"]) must(legend.includes(w), `the legend lacks the status ${w}`);
  must(!legend.includes("target gone"), "the legend still lists Target gone (the owner removed it)");
};

checks[8] = async (b) => {
  const page = await openPage(b, build("i8"));
  await modeOn(page);
  await placeNote(page, "alpha-p-1", "body text here");
  must(await count(page, NOTE + " input.rev-note-title") === 1, "the note has no title field");
  await page.locator(NOTE + " input.rev-note-title").fill("Zebra heading");
  await clickNoteBtn(page, "Save"); await wait(page, 500);
  await shot(page, 8, "saved");
  await page.click(ACT("list")); await wait(page, 400);
  const rowText = () => page.locator("#rev-panel .rev-row").first().innerText();
  must((await rowText()).includes("Zebra heading"), "the list row does not show the title");
  const search = page.locator('#rev-panel input[type="search"], #rev-panel input[type="text"]').first();
  await search.fill("zebra"); await wait(page, 300);
  await shot(page, 8, "searched");
  must(await count(page, "#rev-panel .rev-row") === 1, "list search for part of the title drops the row");
  await search.fill("qqqq"); await wait(page, 300);
  must(await count(page, "#rev-panel .rev-row") === 0, "list search for unrelated text still shows the row");
  await reload(page);
  await page.click(ACT("list")).catch(() => {}); await wait(page, 400);
  await shot(page, 8, "reloaded");
  must((await page.locator("#rev-panel").innerText()).includes("Zebra heading"), "the title is gone after a reload");
};

checks[9] = async (b) => {
  const page = await openPage(b, build("i9"));
  await modeOn(page);
  await savedNote(page, "alpha-p-2", "first");
  await savedNote(page, "alpha-p-1", "second");
  let nums = await pinNums(page);
  const n1 = nums.find((x) => x.t === "alpha-p-2"), n2 = nums.find((x) => x.t === "alpha-p-1");
  must(n1 && n2 && n1.n === "1" && n2.n === "2", `pins read ${n1 && n1.n} and ${n2 && n2.n}, expected 1 and 2 by creation order`);
  await page.locator(PIN + '[data-rev-target="alpha-p-2"]').first().click(); await wait(page, 400);
  await clickNoteBtn(page, "Delete"); await wait(page, 200); await clickNoteBtn(page, "Yes"); await wait(page, 400);
  nums = await pinNums(page);
  must((nums.find((x) => x.t === "alpha-p-1") || {}).n === "2", "deleting the first pin renumbered the second pin");
  await savedNote(page, "alpha-p-3", "third");
  nums = await pinNums(page);
  const n3 = nums.find((x) => x.t === "alpha-p-3");
  must(n3 && n3.n === "3", `a new pin after a delete reads ${n3 && n3.n}, expected 3 (a number is never reused)`);
  await shot(page, 9, "after-delete-add");
  await reload(page);
  await shot(page, 9, "reloaded");
  const after = await pinNums(page);
  must(JSON.stringify(after.map((x) => x.n).sort()) === JSON.stringify(["2", "3"]), `after a reload the numbers read ${after.map((x) => x.n).join(",")}, expected 2,3`);
};

checks[10] = async (b) => {
  const page = await openPage(b, build("i10", DONE_IDS()));
  await modeOn(page);
  await page.click(ACT("list")); await wait(page, 400);
  await shot(page, 10, "list");
  const row = (i) => page.locator("#rev-panel .rev-row").nth(i);
  const act = (i, label) => row(i).locator(".rev-row-acts button", { hasText: new RegExp("^" + label + "$") });
  const SWB = "button.rev-swatch[data-rev-swatch]";
  for (const l of ["Show", "Edit", "Delete"]) must(await act(0, l).count() === 1, `the list row has no ${l} button`);
  must(await act(0, "Open").count() === 0, "the list row still has an Open button (the owner replaced it with Show/Hide)");
  must(await act(0, "Keep open").count() === 0, "the list row still has a Keep open button (the owner removed it)");
  must(await row(0).locator('.rev-row-acts input[type="color"]').count() === 0, "the list row still has an input type=color");
  must(await row(0).locator(SWB).count() === 0, "the list row still has swatch buttons (the owner moved color into Edit)");
  await act(0, "Show").click(); await wait(page, 400);
  await shot(page, 10, "opened");
  must(await count(page, NOTE + '[data-state="open"]') === 1, "list Show shows no note");
  must(await act(0, "Hide").count() === 1, "after Show the row has no Hide button");
  await act(0, "Hide").click(); await wait(page, 400);
  must(await count(page, NOTE + '[data-state="open"]') === 0, "list Hide leaves a note open");
  must(await page.locator("#rev-panel button", { hasText: /^Keep open$/ }).count() === 0, "a Keep open button still exists (the owner removed it)");
  await act(0, "Show").click(); await wait(page, 300);
  await act(1, "Show").click(); await wait(page, 400);
  must(await count(page, NOTE + '[data-state="open"]') === 2, "showing a second pin closed the first (notes are independent)");
  const bg0 = await page.locator(PIN).nth(1).evaluate((e) => getComputedStyle(e).backgroundColor);
  const pick = await row(1).getAttribute("data-rev-color") === "green" ? "teal" : "green";
  await act(1, "Edit").click(); await wait(page, 300);
  await page.locator(`${NOTE}[data-state="editing"] ${SWB}[data-rev-swatch="${pick}"]`).click(); await wait(page, 200);
  await page.locator(`${NOTE}[data-state="editing"] .rev-note-btn`, { hasText: /^Save$/ }).click(); await wait(page, 400);
  must(await row(1).getAttribute("data-rev-color") === pick, `after an Edit color pick the row does not show the picked color ${pick}`);
  const bg = await page.locator(PIN).nth(1).evaluate((e) => getComputedStyle(e).backgroundColor);
  must(bg !== bg0, `the pin badge stays ${bg} after the row color pick`);
  const before = await count(page, "#rev-panel .rev-row");
  await act(2, "Delete").click(); await wait(page, 200);
  await page.locator("#rev-panel .rev-row-acts button", { hasText: /^Yes$/ }).first().click(); await wait(page, 400);
  await shot(page, 10, "deleted");
  must(await count(page, "#rev-panel .rev-row") === before - 1, "list Delete then Yes leaves the row in the list");
};

// Issue 11: contrast_check.mjs must find a low-contrast link in a sidebar that is hidden until the page scrolls.
checks[11] = async () => {
  const file = path.join(workDir(), "i11.html");
  let html = fs.readFileSync(path.join(fixtures, "owner-page.html"), "utf8");
  html = html.replace("</style>", "nav.contents a.low{color:#cccccc}\n</style>").replace('<a href="#beta">Beta</a>', '<a class="low" href="#beta">Beta</a>');
  fs.writeFileSync(file, html);
  const r = spawnSync("node", [path.join(skillsDir, "personal-md-to-html/revision/contrast_check.mjs"), file], { encoding: "utf8", timeout: 90000, env: process.env });
  const out = (r.stdout || "") + (r.stderr || "");
  must(/CONTRAST FAIL/.test(out) && /"Beta"/.test(out), "contrast_check.mjs does not report the low-contrast sidebar link that appears only after scroll (it never scrolls the page)");
};

// Issue 12: no page text may sit under the toolbar, mode on or off, with a fixed side menu, and on a narrow screen.
const textOverlaps = (page) => page.evaluate(() => {
  const tb = document.getElementById("rev-toolbar").getBoundingClientRect();
  const hits = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const el = n.parentElement;
    if (!n.textContent.trim() || el.closest("[data-rev-ui], #rev-toolbar, #rev-layer, #rev-panel, script, style")) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none") continue;
    const rg = document.createRange(); rg.selectNodeContents(n);
    for (const r of rg.getClientRects()) {
      if (r.width && r.height && r.left < tb.right && r.right > tb.left && r.top < tb.bottom && r.bottom > tb.top) hits.push(n.textContent.trim().slice(0, 25));
    }
  }
  return hits;
});
checks[12] = async (b) => {
  const plain = build("i12");
  const menu = path.join(workDir(), "i12-menu.html");
  const src = fs.readFileSync(plain, "utf8");
  const end = src.lastIndexOf("</body>");
  fs.writeFileSync(menu, src.slice(0, end) + '<div id="sidemenu" style="position:fixed;left:0;top:410px;width:150px;background:#eee;color:#222">Menu entry one<br>Menu entry two</div>' + src.slice(end));
  const cases = [["plain", plain, 1200], ["fixed menu", menu, 1200], ["narrow", plain, 800]];
  const bad = [];
  for (const [label, file, width] of cases) {
    const page = await openPage(b, file);
    await page.setViewportSize({ width, height: 900 });
    await wait(page, 300);
    for (const modeName of ["on", "off"]) {
      const isOn = await page.evaluate(() => document.querySelector('#rev-toolbar [data-rev-act="hideall"]').offsetWidth > 0);
      if ((modeName === "on") !== isOn) { await page.evaluate(() => document.querySelector('#rev-toolbar [data-rev-act="toggle"]').click()); await wait(page, 300); }
      await shot(page, 12, `${label.replace(" ", "-")}-${modeName}`);
      const hits = [];
      for (const y of [0, 300, 600, 900]) { await page.evaluate((v) => window.scrollTo(0, v), y); await wait(page, 150); hits.push(...(await textOverlaps(page))); }
      if (hits.length) bad.push(`${label}, mode ${modeName}: ${hits.length} text rects under the toolbar (e.g. "${hits[0]}")`);
    }
    await page.context().close();
  }
  must(!bad.length, "page text sits under the left toolbar - " + bad.join("; "));
};

// Issue 13: both SKILL.md Revise mode sections must match decision 8 (the coordinator runs the contrast check).
checks[13] = async () => {
  const problems = [];
  for (const f of ["personal-md-to-html/SKILL.md", "personal-htsw/SKILL.md"]) {
    const txt = fs.readFileSync(path.join(skillsDir, f), "utf8").replace(/\r/g, "");
    const at = txt.indexOf("\n## Revise mode");
    const rest = txt.slice(at + 1);
    const nextAt = rest.indexOf("\n## ", 4);
    const sec = nextAt < 0 ? rest : rest.slice(0, nextAt);
    if (at < 0) { problems.push(f + " has no Revise mode section"); continue; }
    if (/fresh checker agent/i.test(sec)) problems.push(f + " still says fresh checker agent");
    if (/rebuild[^.\n]*embeds? (the )?(status )?pins|v2 embeds every pin again/i.test(sec)) problems.push(f + " still says a rebuild embeds status pins");
    if (!/coordinator[^.\n]*contrast_check\.mjs|contrast_check\.mjs[^.\n]*coordinator/i.test(sec)) problems.push(f + " does not say the coordinator runs contrast_check.mjs");
  }
  must(!problems.length, problems.join("; "));
};

// Issue 14: list-header "Delete all completed" removes only Fixed pins, with a two-click arm, one Undo and a lasting delete.
checks[14] = async (b) => {
  const DEL_ALL = (page) => page.locator("#rev-panel button", { hasText: /Delete all completed|Delete \d+ completed/ });
  const rowTexts = (page) => page.locator("#rev-panel .rev-row .rev-row-text").evaluateAll((els) => els.map((e) => e.innerText.trim()));
  // (1) absent with no Fixed pin
  const p0 = await openPage(b, buildSpecs("i14a", [{ id: "alpha-p-1", status: "new" }, { id: "alpha-p-2", status: "your-call" }]));
  await modeOn(p0);
  await p0.click(ACT("list")); await wait(p0, 400);
  await shot(p0, 14, "no-fixed");
  must(await DEL_ALL(p0).count() === 0, "Delete all completed shows when no Fixed pin exists");
  await p0.context().close();
  // page: new, Fixed, Your call, Fixed, missing target (stored new), missing target (stored done = still Fixed)
  const specs = [{ id: "alpha-p-1", status: "new" }, { id: "alpha-p-2", status: "done" }, { id: "alpha-p-3", status: "your-call" },
    { id: "beta-p-1", status: "done" }, { id: "x", status: "new", missing: true }, { id: "y", status: "done", missing: true }];
  const file = buildSpecs("i14b", specs);
  const page = await openPage(b, file);
  await modeOn(page);
  await page.click(ACT("list")); await wait(page, 400);
  await shot(page, 14, "with-fixed");
  must(await DEL_ALL(page).count() === 1, "Delete all completed is absent although a Fixed pin exists");
  const before = await rowTexts(page);
  must(before.length === 6, `the list shows ${before.length} rows, expected 6`);
  const keep = before.filter((t) => !/Status comment [246]/.test(t));
  must(keep.length === 3, "the list rows do not show the pin comments, so the Fixed rows cannot be told apart");
  // (2) arm text and 4 s disarm
  await DEL_ALL(page).click(); await wait(page, 200);
  await shot(page, 14, "armed");
  let label = (await DEL_ALL(page).first().innerText()).trim();
  must(/^Delete 3 completed\? Click again$/.test(label), `the first click makes the button read "${label}", expected "Delete 3 completed? Click again"`);
  await wait(page, 4400);
  label = (await DEL_ALL(page).first().innerText()).trim();
  must(/^Delete all completed$/.test(label), `4 s after the first click the button reads "${label}", expected it to disarm to "Delete all completed"`);
  must(await count(page, "#rev-panel .rev-row") === 6, "the arm click alone removed pins");
  // (3) second click within 4 s
  await DEL_ALL(page).click(); await wait(page, 200);
  await DEL_ALL(page).click(); await wait(page, 600);
  await shot(page, 14, "deleted");
  const after = await rowTexts(page);
  must(after.length === 3, `after Delete all completed the list has ${after.length} rows, expected 3 (only the 3 Fixed pins go)`);
  must(after.join("|") === keep.join("|"), "the wrong pins were removed: Open and Your call pins must stay");
  // (4) one Undo restores all in the old order
  await page.locator("#rev-toast button", { hasText: /^Undo$/ }).click(); await wait(page, 500);
  await shot(page, 14, "undone");
  const undone = await rowTexts(page);
  must(undone.join("|") === before.join("|"), `one Undo gives rows [${undone.join(", ")}], expected the original 6 in the old order`);
  // (5) delete again, reload, stay deleted
  await DEL_ALL(page).click(); await wait(page, 200);
  await DEL_ALL(page).click(); await wait(page, 600);
  await reload(page);
  await page.click(ACT("list")).catch(() => {}); await wait(page, 400);
  await shot(page, 14, "reloaded");
  const gone = await rowTexts(page);
  must(gone.length === 3 && gone.join("|") === keep.join("|"), `after a reload the list has ${gone.length} rows, expected the 3 deleted Fixed pins to stay deleted`);
};

// Issue 15: eight fixed note colors; the whole note follows its pin color; an old free hex maps to the nearest one.
checks[15] = async (b) => {
  const KEYS = ["yellow", "pink", "blue", "green", "orange", "purple", "teal", "gray"];
  const SW = "button.rev-swatch[data-rev-swatch]";
  const rgbOf = (txt) => { const out = []; for (const m of txt.matchAll(/rgba?\(([^)]+)\)|color\(srgb ([^)]+)\)/g)) { const p = (m[1] || m[2]).split(/[ ,/]+/).filter(Boolean).map(Number); out.push(m[2] ? p.slice(0, 3).map((v) => v * 255) : p.slice(0, 3)); } return out; };
  const hueOf = ([r, g, bl]) => { const mx = Math.max(r, g, bl), mn = Math.min(r, g, bl); if (mx === mn) return -1; const d = mx - mn; let h = mx === r ? ((g - bl) / d) % 6 : mx === g ? (bl - r) / d + 2 : (r - g) / d + 4; h *= 60; return h < 0 ? h + 360 : h; };
  const HUE = { yellow: [42, 70], orange: [15, 40], green: [85, 170], pink: [310, 352] };
  const noteOf = (page, n) => page.locator(`${NOTE}[aria-label="Post-it for pin ${n}"]`);
  const look = async (page, n) => { must(await noteOf(page, n).count() === 1, `pin ${n} shows no open note; notes: ` + (await page.locator(NOTE).evaluateAll((els) => els.map((e) => e.getAttribute("aria-label") + "/" + e.getAttribute("data-state")))).join()); return noteOf(page, n).evaluate((e) => ({ key: e.getAttribute("data-rev-color"), bg: getComputedStyle(e).backgroundImage, edge: getComputedStyle(e).borderTopColor, head: getComputedStyle(e.querySelector(".rev-note-head")).color })); };
  const stored = (page) => page.evaluate(() => { for (const k of Object.keys(localStorage)) { try { const s = JSON.parse(localStorage.getItem(k)); if (s && Array.isArray(s.pins)) return s.pins.map((p) => p.color || ""); } catch (e) {} } return null; });
  const openPin = async (page, n) => { await page.locator(PIN).nth(n - 1).click(); await wait(page, 400); };
  const inRange = (key, rgb, what) => { const h = hueOf(rgb), [lo, hi] = HUE[key]; must(h >= lo && h <= hi, `${what} has hue ${Math.round(h)}, expected ${key} (${lo}-${hi})`); };
  // (1) painted and status-default notes follow the pin color in body, header and border
  const specs = [{ id: "alpha-p-1", status: "new", color: "green" }, { id: "alpha-p-2", status: "done" }, { id: "alpha-p-3", status: "new" },
    { id: "beta-p-1", status: "your-call" }, { id: "x", status: "new", missing: true }, { id: "beta-p-2", status: "new", color: "#00aa55" }, { id: "beta-p-3", status: "new", color: "#2255cc" }];
  const file = buildSpecs("i15a", specs);
  const page = await openPage(b, file);
  await modeOn(page);
  const want = { 1: "green", 2: "green", 3: "yellow", 4: "orange" };
  const looks = {};
  for (const n of [1, 2, 3, 4]) {
    await openPin(page, n);
    const l = looks[n] = await look(page, n);
    await shot(page, 15, `note-${n}`);
    must(l.key === want[n], `note ${n} has data-rev-color "${l.key}", expected "${want[n]}"`);
    const bg = rgbOf(l.bg), bot = bg[bg.length - 1];
    inRange(want[n], bot, `note ${n} body`);
    inRange(want[n], rgbOf(l.edge)[0], `note ${n} border`);
  }
  must(looks[1].head !== looks[3].head, "the green note header text color equals the yellow note header, so the header does not follow the pin color");
  must(looks[1].bg !== looks[3].bg && looks[1].edge !== looks[3].edge, "a green-painted note looks like a yellow one in body or border");
  // (2) a missing-target pin keeps its status color (Open = yellow); old hex values map to the nearest palette color
  await page.click(ACT("list")); await wait(page, 400);
  // rows are in page order (missing targets first) and start with "#<stored pin number>", so find each row by that number
  const rowByPin = (n) => page.locator("#rev-panel .rev-row").filter({ hasText: new RegExp("^#" + n + "(?!\d)") });
  const keyOf = (n) => rowByPin(n).first().getAttribute("data-rev-color");
  must(await keyOf(5) === "yellow", `the missing-target Open row (#5) has data-rev-color "${await keyOf(5)}", expected "yellow"`);
  must(await keyOf(6) === "green", `a pin saved with #00aa55 shows "${await keyOf(6)}", expected the nearest palette color green`);
  must(await keyOf(7) === "blue", `a pin saved with #2255cc shows "${await keyOf(7)}", expected the nearest palette color blue`);
  // (3) pin list: no swatches and no color input on a row (color lives in Edit); one painted color dot per row
  must(await count(page, '#rev-panel input[type="color"]') === 0, "the pin list still has an input type=color");
  must(await count(page, "#rev-panel .rev-row " + SW) === 0, "a list row still has swatch buttons (the owner moved color into Edit)");
  const dot = await rowByPin(1).first().locator(".rev-row-dot").evaluate((e) => getComputedStyle(e).backgroundColor).catch(() => "none");
  must(/^rgb/.test(dot) && !/^rgba\(0, 0, 0, 0\)$/.test(dot), `the list row has no painted color dot (got ${dot})`);
  inRange("green", rgbOf(dot)[0], "row #1 color dot");
  await shot(page, 15, "list-dots");
  // (4) note editor: exactly 8 swatches, no color input; the pick survives Save and a reload
  await page.click(ACT("hideall")).catch(() => {}); await wait(page, 300);
  await page.locator(PIN + '[data-rev-target="beta-p-1"]').first().click(); await wait(page, 400);
  await noteOf(page, 4).locator(".rev-note-btn", { hasText: /^Edit$/ }).click(); await wait(page, 300);
  must(await noteOf(page, 4).locator('input[type="color"]').count() === 0, "the note editor still has an input type=color");
  const edKeys = await noteOf(page, 4).locator(SW).evaluateAll((els) => els.map((e) => e.getAttribute("data-rev-swatch")));
  must(edKeys.join() === KEYS.join(), `the note editor offers swatches [${edKeys.join(", ")}], expected [${KEYS.join(", ")}]`);
  const edFills = await noteOf(page, 4).locator(SW).evaluateAll((els) => els.map((e) => getComputedStyle(e).backgroundColor));
  must(edFills.every((c) => !/^rgba\(0, 0, 0, 0\)$|^transparent$/.test(c)) && new Set(edFills).size === 8, `note editor swatches are not painted in 8 colors: [${edFills.join(", ")}]`);
  await noteOf(page, 4).locator(`${SW}[data-rev-swatch="purple"]`).click(); await wait(page, 200);
  await shot(page, 15, "editor-purple");
  await noteOf(page, 4).locator(".rev-note-btn", { hasText: /^Save$/ }).click(); await wait(page, 500);
  must((await stored(page) || [])[3] === "purple", "after Save the pin color is not the key purple");
  await reload(page);
  must((await stored(page) || [])[3] === "purple", "the purple pick is gone after a reload");
  await page.locator(PIN + '[data-rev-target="beta-p-1"]').first().click(); await wait(page, 400);
  must(await noteOf(page, 4).getAttribute("data-rev-color") === "purple", "after a reload the note is not purple");
  await shot(page, 15, "reloaded-purple");
  await page.context().close();
};

// Issue 16: status menu on the note, filter chips in the pin list, Show/Hide toggle, no Keep open, Bigger note and Pin whole block in Edit.
// Selector contract: .rev-status-btn (menu button, aria-haspopup) + [role=menuitem] items, .rev-status-badge (Target gone, read only),
// #rev-panel .rev-chip (text "Label N"), row toggle = .rev-row-acts button "Show"|"Hide", note Hide = .rev-note-btn aria-label "Hide note #N".
checks[16] = async (b) => {
  const STATUS_BTN = NOTE + " .rev-status-btn";
  const MENU_ITEM = '[role="menuitem"]';
  const rows = (page) => page.locator("#rev-panel .rev-row");
  const chip = (page, label) => page.locator("#rev-panel .rev-chip", { hasText: new RegExp("^\\s*" + label + "\\b") });
  const chipCount = async (page, label) => { must(await chip(page, label).count() === 1, `the pin list has no "${label}" filter chip`); const m = /(\d+)\s*$/.exec((await chip(page, label).first().innerText()).trim()); return m ? Number(m[1]) : -1; };
  const specs = [{ id: "alpha-p-1", status: "new" }, { id: "alpha-p-2", status: "done" }, { id: "alpha-p-3", status: "your-call" },
    { id: "x", status: "new", missing: true }, { id: "beta-p-1", status: "" }, { id: "beta-p-2", status: "done" }, { id: "beta-p-3", status: "your-call", missing: true }];
  const page = await openPage(b, buildSpecs("i16", specs));
  await modeOn(page);
  // (1) status menu on the note header
  await page.locator(PIN).first().click(); await wait(page, 400);
  must(await count(page, STATUS_BTN) === 1, "the note header has no status menu button");
  await page.locator(STATUS_BTN).click(); await wait(page, 200);
  await shot(page, 16, "status-menu");
  const items = (await page.locator(MENU_ITEM).allInnerTexts()).map((t) => t.trim());
  must(items.join("|") === "Open|Fixed|Your call", `the status menu offers [${items.join(", ")}], expected [Open, Fixed, Your call]`);
  // (6) Escape closes only the menu
  await page.keyboard.press("Escape"); await wait(page, 200);
  if (await count(page, STATUS_BTN) === 0) { await page.locator(PIN).first().click(); await wait(page, 400); }
  await page.click(ACT("list")); await wait(page, 300);
  must(await page.locator("#rev-panel").isVisible(), "the pin list does not open");
  await page.locator(STATUS_BTN).click(); await wait(page, 200);
  must(await count(page, MENU_ITEM) === 3, "the status menu does not open a second time");
  await page.keyboard.press("Escape"); await wait(page, 300);
  await shot(page, 16, "escape");
  must(await count(page, MENU_ITEM) === 0, "Escape does not close the status menu");
  must(await page.locator("#rev-panel").isVisible(), "Escape with the status menu open also closed the pin list");
  await page.locator(STATUS_BTN).click(); await wait(page, 200);
  await page.locator(MENU_ITEM, { hasText: /^Fixed$/ }).click(); await wait(page, 400);
  await shot(page, 16, "picked-fixed");
  must(await count(page, PIN + "[data-done]") === 3, "picking Fixed does not turn the pin into a Fixed (done) pin");
  must(await page.locator(NOTE).first().getAttribute("data-rev-color") === "green", "picking Fixed does not change the note default color to green");
  await reload(page);
  await shot(page, 16, "reloaded");
  must(await count(page, PIN + "[data-done]") === 3, "the Fixed status picked from the menu is gone after a reload");
  await page.locator(PIN).first().click(); await wait(page, 400);
  // missing target: no Target gone badge; the pin keeps a normal status menu
  await page.locator(PIN + '[data-rev-target="gone-p-9"]').first().click(); await wait(page, 400);
  const goneNote = page.locator(NOTE + '[aria-label="Post-it for pin 4"]');
  must(await page.getByText("Target gone").count() === 0, "the page still shows Target gone (the owner removed it)");
  must(await goneNote.locator(".rev-status-btn").count() === 1, "a pin with a missing target has no status menu");
  await shot(page, 16, "missing-target");
  // (3) the note shows Hide (aria-label "Hide note #N"), never Open
  const note1 = page.locator(NOTE + '[aria-label="Post-it for pin 1"]');
  must(await note1.locator('.rev-note-btn[aria-label="Hide note #1"]', { hasText: /^Hide$/ }).count() === 1, 'the open note has no Hide button with aria-label "Hide note #1"');
  must(await note1.locator(".rev-note-btn", { hasText: /^Open$/ }).count() === 0, "the open note shows an Open button");
  // (2) filter chips, counts, rows only
  await page.click(ACT("hideall")).catch(() => {}); await wait(page, 200);
  await page.click(ACT("list")).catch(() => {}); await wait(page, 400);
  if (!(await page.locator("#rev-panel").isVisible())) { await page.click(ACT("list")); await wait(page, 400); }
  await shot(page, 16, "chips");
  // pin 1 is now Fixed (step 1): Open = x (missing) + beta-p-1 (empty), Fixed = p1,p2,beta-p-2, Your call = p3 + beta-p-3 (missing)
  const want = { All: 7, Open: 2, Fixed: 3, "Your call": 2 };
  for (const k of Object.keys(want)) { const n = await chipCount(page, k); must(n === want[k], `the "${k}" chip counts ${n}, expected ${want[k]}`); }
  must(await chip(page, "Target").count() === 0, "the pin list still has a Target gone chip (the owner removed it)");
  const pinsBefore = await count(page, PIN);
  await chip(page, "Fixed").click(); await wait(page, 300);
  must(await rows(page).count() === 3, `the Fixed chip leaves ${await rows(page).count()} rows, expected 3`);
  must(await count(page, PIN) === pinsBefore, "a filter chip changed the pins on the page");
  const search = page.locator('#rev-panel input[type="search"], #rev-panel input[type="text"]').first();
  await chip(page, "Fixed").click(); await wait(page, 200);
  await search.fill("Status comment 2"); await wait(page, 300);
  must(await rows(page).count() === 1, `chip Fixed AND text "Status comment 2" leaves ${await rows(page).count()} rows, expected 1`);
  await shot(page, 16, "chip-and-text");
  await search.fill(""); await chip(page, "All").click(); await wait(page, 200);
  await chip(page, "Open").click(); await wait(page, 200);
  await reload(page);
  await page.click(ACT("list")).catch(() => {}); await wait(page, 400);
  must(await rows(page).count() === 7, "after a reload the list does not start on All");
  // (3) Show/Hide toggle on the list row
  const tog = (i) => rows(page).nth(i).locator(".rev-row-acts button", { hasText: /^(Show|Hide)$/ });
  must(await tog(0).count() === 1 && (await tog(0).innerText()).trim() === "Show", "a row whose note is hidden has no Show toggle");
  await tog(0).click(); await wait(page, 300);
  must(await count(page, NOTE + '[data-state="open"]') === 1 && (await tog(0).innerText()).trim() === "Hide", "the Show toggle does not open the note and switch its label to Hide");
  await shot(page, 16, "row-toggle");
  // (4) no Keep open; notes are independent; a reload folds all but the ones this tab had open
  must(await page.locator("button", { hasText: /^Keep open$/ }).count() === 0, "a Keep open button exists");
  await tog(1).click(); await wait(page, 300);
  must(await count(page, NOTE + '[data-state="open"]') === 2, "opening a second note closed the first");
  await reload(page);
  await shot(page, 16, "reload-open-list");
  must(await count(page, NOTE + '[data-state="open"]') === 2, "a reload dropped the notes this tab had open");
  await page.click(ACT("hideall")).catch(() => {}); await wait(page, 300);
  const fresh = await openPage(b, buildSpecs("i16b", specs));
  await modeOn(fresh);
  must(await count(fresh, NOTE + '[data-state="open"]') === 0, "a freshly loaded saved page does not start with notes folded");
  // (5) Bigger note and Pin whole block only in Edit
  await fresh.locator(PIN).first().click(); await wait(fresh, 400);
  must(await count(fresh, NOTE + " .rev-note-btn") > 0 && await fresh.locator(NOTE + " .rev-note-btn", { hasText: /^Bigger note$/ }).count() === 0, "Bigger note shows in the read view");
  must(await fresh.locator(NOTE + " .rev-note-btn", { hasText: /^Pin whole section$/ }).count() === 0, "Pin whole section shows in the read view");
  await clickNoteBtn(fresh, "Edit"); await wait(fresh, 300);
  must(await fresh.locator(NOTE + " .rev-note-btn", { hasText: /^Bigger note$/ }).count() === 1, "Bigger note is not in Edit");
  must(await fresh.locator(NOTE + " .rev-note-btn", { hasText: /^Pin whole section$/ }).count() === 1, "Pin whole section is not in Edit");
  await shot(fresh, 16, "edit-view");
  await fresh.context().close();
  await page.context().close();
};

// ---------- 0.51.5 owner list (O1-O7) ----------
// Issue 17: no Target gone anywhere; a pin whose target is missing sits in a "Not found on this page" list group.
checks[17] = async (b) => {
  const page = await openPage(b, buildSpecs("i17", [{ id: "alpha-p-1", status: "new" }, { id: "x", status: "done", missing: true }]));
  await modeOn(page);
  await page.click(ACT("list")); await wait(page, 400);
  await shot(page, 17, "list");
  const panel = await page.locator("#rev-panel").innerText();
  must(!/Target gone|Orphaned/i.test(panel), "the pin list still says Target gone or Orphaned");
  must(/Not found on this page/.test(panel), 'a pin with a missing target is not grouped under "Not found on this page"');
};
// Issue 18: Bigger note in Edit keeps the color picked (unsaved) and the typed text.
checks[18] = async (b) => {
  const page = await openPage(b, build("i18"));
  await modeOn(page);
  await placeNote(page, "alpha-p-1", "keep this text");
  await page.locator(NOTE + ' button.rev-swatch[data-rev-swatch="green"]').click(); await wait(page, 200);
  await clickNoteBtn(page, "Bigger note"); await wait(page, 400);
  await shot(page, 18, "bigger");
  const key = await page.locator(NOTE).first().getAttribute("data-rev-color");
  must(key === "green", `after Bigger note the note being edited is "${key}", expected the picked green`);
  must(await page.locator(NOTE + " textarea").first().inputValue() === "keep this text", "Bigger note lost the typed text");
  await clickNoteBtn(page, "Save"); await wait(page, 400);
  must(await page.locator(NOTE).first().getAttribute("data-rev-color") === "green", "after Save the note is not green");
};
// Issue 19: Pin whole section moves the pin onto the enclosing section, and it stays there after a reload.
checks[19] = async (b) => {
  const page = await openPage(b, build("i19"));
  await modeOn(page);
  await placeNote(page, "alpha-p-2", "whole step please");
  await clickNoteBtn(page, "Pin whole section"); await wait(page, 400);
  await shot(page, 19, "widened");
  const tgt = () => page.locator(PIN).first().getAttribute("data-rev-target");
  must(await tgt() === "alpha-sec-1", `Pin whole section points the pin at "${await tgt()}", expected alpha-sec-1`);
  must(await page.evaluate(() => (document.querySelector('[data-rev-id="alpha-sec-1"]') || {}).id) === "alpha", "alpha-sec-1 is not the section#alpha element");
  await clickNoteBtn(page, "Save"); await wait(page, 400);
  await reload(page);
  await page.click(ACT("list")).catch(() => {}); await wait(page, 400);
  must(await tgt() === "alpha-sec-1" && !/Not found on this page/.test(await page.locator("#rev-panel").innerText()), "after a reload the section pin lost its target");
};
// Issue 20: list row layout: bold title, the note text, a "Pinned on:" line, padding.
checks[20] = async (b) => {
  const page = await openPage(b, build("i20"));
  await modeOn(page);
  await placeNote(page, "alpha-p-1", "Fix the wording here");
  await page.locator(NOTE + " input.rev-note-title").fill("Zebra title");
  await clickNoteBtn(page, "Save"); await wait(page, 400);
  await page.click(ACT("list")); await wait(page, 400);
  await shot(page, 20, "row");
  const row = page.locator("#rev-panel .rev-row").first();
  const part = async (cls) => (await row.locator(cls).count()) ? (await row.locator(cls).first().innerText()).trim() : "";
  must(await part(".rev-row-title") === "Zebra title", `the row title reads "${await part(".rev-row-title")}", expected "Zebra title"`);
  must(await part(".rev-row-text") === "Fix the wording here", `the row note text reads "${await part(".rev-row-text")}", expected the note`);
  const where = await part(".rev-row-where");
  must(/^Pinned on: Paragraph\b/.test(where), `the row location line reads "${where}", expected "Pinned on: Paragraph ..."`);
  const st = await row.evaluate((r) => ({ pad: parseFloat(getComputedStyle(r).paddingLeft), fw: parseInt(getComputedStyle(r.querySelector(".rev-row-title") || r).fontWeight, 10) }));
  must(st.pad >= 8, `the row has ${st.pad}px left padding, expected at least 8`);
  must(st.fw >= 600, `the row title weight is ${st.fw}, expected bold (600+)`);
};
// Issue 21: no click-to-pin tool: no toolbar button, and the C key does nothing.
checks[21] = async (b) => {
  const page = await openPage(b, build("i21"));
  await modeOn(page);
  must(await count(page, ACT("click")) === 0, "the toolbar still has the Click to pin button");
  await page.locator("h1").first().click(); await page.keyboard.press("c"); await wait(page, 200);
  must(await page.evaluate(() => document.documentElement.hasAttribute("data-rev-armed")) === false, "the C key still arms click to pin");
};
// Issue 22: the toolbar can be dragged by its grip, keeps its place after a reload, and a double-click puts it back.
checks[22] = async (b) => {
  const page = await openPage(b, build("i22"));
  await modeOn(page);
  const GRIP = "#rev-toolbar .rev-toolbar-grip";
  must(await count(page, GRIP) === 1, "the toolbar has no drag grip");
  const box = () => page.locator("#rev-toolbar").boundingBox();
  const b0 = await box(), g = await page.locator(GRIP).boundingBox();
  await page.mouse.move(g.x + g.width / 2, g.y + g.height / 2); await page.mouse.down();
  await page.mouse.move(g.x + g.width / 2 + 300, g.y + g.height / 2 - 120, { steps: 8 }); await page.mouse.up(); await wait(page, 300);
  const b1 = await box();
  await shot(page, 22, "dragged");
  must(b1.x - b0.x >= 250 && b0.y - b1.y >= 90, `dragging the grip by (+300, -120) moved the toolbar by (${Math.round(b1.x - b0.x)}, ${Math.round(b1.y - b0.y)})`);
  await reload(page);
  const b2 = await box();
  must(Math.abs(b2.x - b1.x) <= 4 && Math.abs(b2.y - b1.y) <= 4, `after a reload the toolbar is at (${Math.round(b2.x)}, ${Math.round(b2.y)}), expected (${Math.round(b1.x)}, ${Math.round(b1.y)})`);
  await page.locator(GRIP).dblclick(); await wait(page, 300);
  const b3 = await box();
  must(Math.abs(b3.x - b0.x) <= 4 && Math.abs(b3.y - b0.y) <= 4, "a double-click on the grip does not put the toolbar back");
};
// Issue 23: Save revisions says where the file went; the message has a close button and stays 10 s.
checks[23] = async (b) => {
  const page = await openPage(b, build("i23"));
  await modeOn(page);
  await savedNote(page, "alpha-p-1", "save me");
  const TOAST = "#rev-toast[data-on]";
  const saveNow = async () => { const dl = page.waitForEvent("download", { timeout: 5000 }).catch(() => null); await page.click(ACT("save")); const d = await dl; await wait(page, 300); return d; };
  const d = await saveNow();
  await shot(page, 23, "saved");
  const msg = (await page.locator("#rev-toast").innerText()).trim();
  const name = d ? d.suggestedFilename() : "";
  must(name && msg.includes(name), `the save message "${msg}" does not name the file "${name}"`);
  must(/download folder/i.test(msg), `the save message "${msg}" does not say it went to the download folder`);
  await wait(page, 6000);
  must(await count(page, TOAST) === 1, "the save message is gone before 10 s");
  must(await count(page, '#rev-toast button[aria-label="Dismiss"]') === 1, 'the save message has no close button (aria-label "Dismiss")');
  await page.locator('#rev-toast button[aria-label="Dismiss"]').click(); await wait(page, 300);
  must(await count(page, TOAST) === 0, "the close button does not remove the save message");
  await saveNow();
  await wait(page, 10500);
  must(await count(page, TOAST) === 0, "the save message is still there after 10 s");
};

const wanted = only ? [only] : Array.from({ length: 23 }, (_, i) => i + 1);
let ok = true;
let browser;
try {
  browser = await launch();
  for (const n of wanted) {
    try {
      if (!checks[n]) throw new Wrong("no such issue");
      await checks[n](browser);
      console.log(`ISSUE ${n} PASS`);
    } catch (e) {
      ok = false;
      const why = e instanceof Wrong ? e.message : "check could not finish: " + String(e && e.message || e).split("\n")[0];
      console.log(`ISSUE ${n} FAIL - ${why}`);
    }
  }
} catch (e) {
  ok = false;
  console.log("FAIL - could not start: " + String(e && e.message || e).split("\n")[0]);
} finally {
  if (browser) await browser.close().catch(() => {});
  cleanup();
}
process.exit(ok ? 0 : 1);
