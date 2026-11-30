import { test, expect } from 'claude-code/testing'
import { layout, rowText, cell, dur, burnSvg, type RenderOpts } from './hud-render'

const B = String.fromCharCode(92) // backslash, kept out of string literals
const NOW = Date.parse('2026-10-08T12:00:00Z')
const min = (m: number) => new Date(NOW + m * 60000).toISOString()
// used% at minute (300 - resetMin) of the window; pace = used / elapsed.
function state(used: number, resetMin: number, ctxPct = 18) {
  return {
    model: 'Opus 5.5', ctxPct, ctxTok: 50000, ctxDeltaTok: 12000, ctxSpark: [5, 10, 18], samples: [], turnActive: false, lastRefreshMs: NOW,
    usage: { rateLimits: [{ kind: 'five_hour', percentUsed: used, resetsAt: min(resetMin) }, { kind: 'seven_day', percentUsed: 1, resetsAt: min(9600) }] },
  }
}
// ascii glyphs keep the expected strings readable; rows() drops the 1-char left edge.
const o = (x: Partial<RenderOpts> = {}): RenderOpts => ({ surface: 'terminal', bodyColumns: 140, glyphs: 'ascii', nowMs: NOW, cwd: ['D:', 'work', 'demo-repo'].join(B), ...x })
const rows = (s: any, x?: Partial<RenderOpts>) => layout(s, o(x))!.map(r => rowText(r).slice(1))

test('cell is a right-aligned 4-char percent', () => {
  expect(cell(5)).toBe('  5%')
  expect(cell(100)).toBe('100%')
  expect(cell(undefined)).toBe('  --')
  expect(dur(44)).toBe('44m')
  expect(dur(72)).toBe('1h12')
  expect(dur(9600, 'reset')).toBe('6d16h')
})

test('OK wide and narrow rows match the presentation mockups', () => {
  const s = state(5, 72) // 5% at minute 228: 100% in ~72h, far past reset
  const w = rows(s)
  expect(w).toHaveLength(3) // 0.52: no Now row; the Run row shows only while a big run is live
  expect(w[0]).toBe('Model    Opus 5.5  | ctx  18% +12k  | 5h   5% reset 1h12  | 7d   1% reset 6d16h')
  expect(w[1]).toBe('Branch   -  cache  --')
  expect(w[2]).toBe("Forecast  OK  5h won't run out: at this pace 100% in 72h12, after the reset in 1h12") // 5h quota only
  expect(w[2]).not.toContain('18%')
  const n = rows(s, { bodyColumns: 90 })
  expect(n[0]).toBe('Model    Opus 5.5  | ctx  18% +12k  | 5h   5% reset 1h12  | 7d   1% reset 6d16h')
  expect(n[2]).toBe("Forecast  OK  5h won't run out: at this pace 100% in 72h12, after the reset in 1h12")
  expect(n[2]).not.toContain('18%')
  for (const surface of ['terminal', 'desktop']) for (const bodyColumns of [140, 86]) expect(rows(s, { surface, bodyColumns })[0].endsWith(' reset 6d16h')).toBe(true) // 7d reset fits
  for (const r of [...w, ...n]) expect(r.slice(0, 9)).toMatch(/^(Model|Branch|Forecast) *$/)
})

test('RUNS OUT and TIGHT sentences name the actionable minutes', () => {
  const r = rows(state(80, 72))[2] // pace 80/228 per min -> 100% in ~57m
  expect(r).toBe('Forecast  RUNS OUT  5h will run out: at this pace 100% in 57m, 15m BEFORE the reset in 1h12 -- wrap up or pause')
  const t = rows(state(70, 72))[2] // pace 70/228 -> 100% in ~98m, 26m to spare
  expect(t).toContain(' TIGHT  5h is close: at this pace 100% in 1h38, only 26m after the reset in 1h12 -- slow down')
  expect(t).not.toContain('ctx')
  // Narrow drops the advice after ' -- '.
  expect(rows(state(80, 72), { bodyColumns: 86 })[2]).toBe('Forecast  RUNS OUT  5h will run out: at this pace 100% in 57m, 15m BEFORE the reset in 1h12')
  expect(rows(state(1, 72))[2].endsWith(' LEARNING  5h under 2% used -- no pace yet')).toBe(true)
  expect(rows(state(1, 72), { bodyColumns: 86 })[2].endsWith(' LEARNING  5h under 2% used')).toBe(true)
  const runs = layout(state(80, 72), o())![2].spans.find(x => x.t === ' RUNS OUT ')!
  expect(runs).toMatchObject({ tone: 'bad', b: true, inv: true, keep: true })
  const ok = layout(state(5, 72), o())![2].spans.find(x => x.t === ' OK ')!
  expect(ok).toMatchObject({ tone: 'ok', inv: false }) // OK is a plain green word, not a badge (decision 29)
})

test('past resetsAt shows 5h as   0%, never RUNS OUT', () => {
  const r = rows(state(99, -1))
  expect(r[0]).toContain('  | 5h   0%')
  expect(r[2]).toContain(' LEARNING ')
})

test('row budget, compact, off and statusLine', () => {
  const s = state(5, 72)
  const keys = (x: Partial<RenderOpts>) => layout(s, o(x))!.map(r => r.key)
  // 0.52 keep order when rows are short: Run, choices, Action, Forecast, Model, Branch.
  expect(keys({ maxRows: 3 })).toEqual(['model', 'cwd', 'forecast'])
  expect(keys({ maxRows: 2 })).toEqual(['model', 'forecast'])
  expect(keys({ maxRows: 1 })).toEqual(['forecast'])
  expect(keys({ maxRows: undefined })).toHaveLength(3)
  expect(keys({ mode: 'compact' })).toEqual(['forecast'])
  expect(keys({ statusLinePresent: true })).toEqual(['model', 'forecast'])
  expect(keys({ statusLinePresent: true, surface: 'desktop' })).toHaveLength(3)
  const live = { run: { text: 'Big run: step 2 of 5 running, checked 3m ago.' } }
  expect(keys({ ...live, maxRows: 2 })).toEqual(['run', 'forecast'])
  expect(keys({ ...live, buttons: true, maxRows: 3 })).toEqual(['run', 'forecast', 'buttons'])
  expect(keys({ ...live, buttons: true })).toEqual(['model', 'cwd', 'run', 'forecast', 'buttons'])
  expect(layout(s, o({ mode: 'off' }))).toBeNull()
  expect(keys({ mode: 'mini' })).toEqual(['mini']) // Hide state: one row, whatever the width or row budget
})

test('unprotected spans may truncate; chip, 5h and forecast never do', () => {
  const f = layout(state(80, 72), o())!
  expect(f[0].spans.find(x => x.t.includes('5h'))!.keep).toBe(true)
  expect(f[2].spans.slice(0, 3).every(x => x.keep)).toBe(true)
})

test('glyphs: unicode edge by default, ascii on request; desktop spaces its cells', () => {
  expect(layout(state(80, 72), o({ glyphs: undefined }))![0].spans[0].t).toBe('\u258c')
  expect(layout(state(80, 72), o())![0].spans[0].t).toBe('|')
  expect(rows(state(5, 72), { surface: 'desktop' })[0]).toContain('  ctx  18% +12k  5h') // desktop: spaces, no dividers
})

test('calm palette: edge, labels, model, branch and bar levels', () => {
  const st = { branch: 'topic/mod', defaultBranch: 'main' }
  const r = layout(state(5, 72, 65), o({ status: st }))!
  for (const row of r) expect(row.spans[0]).toEqual({ t: ' ', keep: true }) // OK: blank edge, same width
  expect(r[0].spans[1]).toMatchObject({ t: 'Model    ', d: true })
  expect(r[0].spans[2]).toEqual({ t: 'Opus 5.5', b: true, keep: true })
  expect(r[0].spans.some(x => x.k)).toBe(false) // Model row has no bars
  expect(layout(state(5, 72, 65), o({ surface: 'desktop' }))![0].spans.find(x => x.t === '  65%')!.tone).toBe('warn')
  expect(r[1].spans.find(x => x.t === 'topic/mod')!.tone).toBeUndefined()
  expect(r[1].spans.find(x => x.t === ' from ')).toMatchObject({ d: true })
  expect(layout(state(5, 72, 85), o({ surface: 'desktop' }))![0].spans.find(x => x.t === '  85%')!.tone).toBe('bad')
  expect(layout(state(80, 72), o())![0].spans[0]).toMatchObject({ t: '|', tone: 'bad' })
  expect(layout(undefined, o())![0].spans[0]).toEqual({ t: ' ', keep: true })
})

test('calm palette: all-healthy has no color but the OK word; RUNS OUT has red edge and filled badge', () => {
  const healthy = layout(state(5, 72, 30), o({ surface: 'desktop', status: { branch: 'topic/mod', defaultBranch: 'main' } }))!
  const toned = healthy.flatMap(r => r.spans).filter(x => x.tone === 'ok' || x.tone === 'warn' || x.tone === 'bad')
  expect(toned).toEqual([expect.objectContaining({ t: ' OK ', tone: 'ok' })])
  expect(toned[0].inv).toBeFalsy()
  const hot = layout(state(80, 72), o())!
  expect(hot[0].spans[0]).toMatchObject({ t: '|', tone: 'bad' })
  expect(hot[2].spans.find(x => x.svg)).toMatchObject({ t: ' RUNS OUT ', tone: 'bad', inv: true })
})

test('terminal numbers: green < 50, yellow 50-79, red >= 80; reset times in the time color; desktop numbers plain', () => {
  const tone = (s: any, t: string, x: Partial<RenderOpts> = {}) => layout(s, o(x))![0].spans.find(sp => sp.t === t)?.tone
  expect(tone(state(5, 72, 30), '  30%')).toBe('ok')
  expect(tone(state(5, 72, 65), '  65%')).toBe('warn')
  expect(tone(state(5, 72, 85), '  85%')).toBe('bad')
  expect(tone(state(5, 72, 30), '   5%')).toBe('ok')
  expect(tone(state(5, 72, 30), '1h12')).toBe('time')
  expect(tone(state(5, 72, 30), '  30%', { surface: 'desktop' })).toBeUndefined()
  expect(tone(state(5, 72, 30), '1h12', { surface: 'desktop' })).toBeUndefined()
})

test('Loading: no state shows ... chip and -- cells', () => {
  const r = rows(undefined)
  expect(r[0]).toContain('  | 5h   --')
  expect(r[2].startsWith('Forecast  ... ')).toBe(true)
})

test('burnSvg: scale, tick, clamp arrow, RUNS OUT gap, size cap', () => {
  const s = burnSvg({ usedPct: 5, t100Min: 100, resetMin: 72, tone: 'ok' })
  // S = min(300, max(72,100) * 1.1) = 110; tick x = 320*72/110 = 209.5
  expect(s).toContain('x1="209.5"')
  expect(s).toContain('width="16"')
  expect(s.length).toBeLessThan(131072)
  const far = burnSvg({ usedPct: 5, t100Min: 4000, resetMin: 72, tone: 'ok' })
  expect(far).toContain('<path') // arrowhead at x=320
  expect(far).toContain('320,9')
  const runs = burnSvg({ usedPct: 80, t100Min: 57, resetMin: 72, tone: 'bad' })
  expect(runs).toContain('data-gap="bad"')
  expect(burnSvg({ usedPct: 5, t100Min: 100, resetMin: 72, tone: 'ok' })).not.toContain('data-gap')
})

test('desktop forecast row carries the Svg; terminal does not', () => {
  const s = state(5, 72)
  expect(layout(s, o({ surface: 'desktop' }))![2].svg).toContain('<svg')
  expect(layout(s, o({ surface: 'desktop', bodyColumns: 86 }))![2].svg).toContain('<svg')
  expect(layout(s, o())![2].svg).toBeUndefined()
})

// 0.52 Branch row: the full branch is never cut; cache clock; memory and C/D free space with D10 levels.
const BOX = { branch: 'claude/personal-0-52-049f0d-a-very-long-topic-branch-name', defaultBranch: 'main', mem: '39/63G', memPct: 62,
  disks: [{ name: 'C:', freeGB: 3.1 }, { name: 'D:', freeGB: 10.4 }] }
test('Branch row: full branch kept, from-branch, cache, clock, memory and disks (wide); narrow keeps branch, cache and clock', () => {
  const step = { cacheHitPct: 92, tMs: NOW - 16 * 60000 }
  const w = layout(state(5, 72), o({ status: BOX, step }))!
  expect(rowText(w[1]).slice(1)).toBe('Branch   claude/personal-0-52-049f0d-a-very-long-topic-branch-name from main  cache 92%  warm 44m  mem 39/63G  C: 3.1G  D: 10.4G')
  expect(w[1].spans.find(x => x.t === BOX.branch)).toMatchObject({ keep: true, b: true })
  const n = layout(state(5, 72), o({ status: BOX, step, bodyColumns: 90 }))!
  expect(rowText(n[1]).slice(1)).toBe('Branch   claude/personal-0-52-049f0d-a-very-long-topic-branch-name from main  cache 92%  warm 44m')
  expect(rowText(layout(state(5, 72), o({ status: BOX, step: { cacheHitPct: 92, tMs: NOW - 61 * 60000 } }))![1])).toContain('  cache 92%  cold')
})

test('Branch row colors: clock amber at 10 min left; memory amber 85% red 95%; disk red < 1 GB, amber < 2 GB or after a 1 GB drop', () => {
  const at = (x: Partial<RenderOpts>, t: string) => layout(state(5, 72), o(x))![1].spans.find(s => s.t.includes(t))
  expect(at({ status: BOX, step: { tMs: NOW - 50 * 60000 } }, 'warm')).toMatchObject({ t: '  warm 10m', tone: 'warn' })
  expect(at({ status: BOX, step: { tMs: NOW - 20 * 60000 } }, 'warm')!.tone).toBeUndefined()
  expect(at({ status: { ...BOX, memPct: 86 } }, '39/63G')!.tone).toBe('warn')
  expect(at({ status: { ...BOX, memPct: 96 } }, '39/63G')!.tone).toBe('bad')
  expect(at({ status: BOX }, '39/63G')!.tone).toBeUndefined()
  const disk = (d: any, t: string) => at({ status: { ...BOX, disks: [d] } }, t)!.tone
  expect(disk({ name: 'C:', freeGB: 0.8 }, 'C: 0.8G')).toBe('bad')
  expect(disk({ name: 'C:', freeGB: 1.5 }, 'C: 1.5G')).toBe('warn')
  expect(disk({ name: 'C:', freeGB: 5, dropGB: 1.2 }, 'C: 5.0G')).toBe('warn')
  expect(disk({ name: 'C:', freeGB: 5 }, 'C: 5.0G')).toBeUndefined()
})

test('Keep warm slot: only at 10 min or less of cache left and 100K+ context', () => {
  const big = { ...state(5, 72), ctxTok: 150000 }
  const after = (s: any, ago: number) => layout(s, o({ status: BOX, step: { tMs: NOW - ago * 60000 } }))![1].after
  expect(after(big, 52)).toBe('keepwarm')
  expect(after(big, 30)).toBeUndefined() // 30 min left
  expect(after(big, 61)).toBeUndefined() // already cold: nothing to keep
  expect(after(state(5, 72), 52)).toBeUndefined() // 50K context: a rebuild is cheap
})

test('Run row: one plain sentence while a run is live; a needs-you sentence is bold amber and adds the choices row', () => {
  const r = layout(state(5, 72), o({ run: { text: 'Big run invoice fixes: step 2 of 5 running, checked 3m ago.' } }))!
  expect(r.map(x => x.key)).toEqual(['model', 'cwd', 'run', 'forecast'])
  expect(rowText(r[2]).slice(1)).toBe('Run      Big run invoice fixes: step 2 of 5 running, checked 3m ago.')
  const needs = layout(state(5, 72), o({ run: { text: 'The mail cap is reached. Raise it or skip that task?', needs: true, choices: true } }))!
  expect(needs.map(x => x.key)).toEqual(['model', 'cwd', 'run', 'choices', 'forecast'])
  expect(needs[2].spans.find(x => x.t.startsWith('Needs you:'))).toMatchObject({ t: 'Needs you: The mail cap is reached. Raise it or skip that task?', tone: 'warn', b: true })
  const away = layout(state(5, 72), o({ run: { text: 'Big run x: step 4 of 5 running, checked 1m ago.', away: 'While you were away (2h05): 2 steps finished.' } }))!
  expect(rowText(away[2]).slice(1)).toBe('Run      While you were away (2h05): 2 steps finished. Big run x: step 4 of 5 running, checked 1m ago.')
  expect(rows(state(5, 72)).join('\n')).not.toMatch(/Now|Goal/)
})

test('no codex text anywhere on the band', () => {
  const st = { branch: 'b', defaultBranch: 'main', codex: { fiveH: { pct: 5, resetsAtMs: NOW + 1e6 } } }
  for (const bodyColumns of [140, 86]) expect(rows(state(5, 72), { bodyColumns, status: st }).join('\n')).not.toMatch(/codex/i)
})

test('ctx unmeasured: -- and no growth; Forecast never mentions ctx', () => {
  const s = { ...state(5, 72), ctxPct: undefined, ctxSpark: [] }
  const r = layout(s, o())!
  expect(rowText(r[0])).toContain('  | ctx   --  | 5h')
  expect(rowText(r[2])).not.toContain('ctx')
})
