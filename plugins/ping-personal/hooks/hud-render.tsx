// ping-hud render: state -> rows of styled spans (pure), then spans -> Box/Text tree.
import { chip as chipOf, type Tone, type Chip } from './hud-rules'
import { type HudState, type Status, type Step } from './hud-data'

// Every non-ASCII glyph lives here as an escape, each with an ASCII twin.
export const GLYPHS = {
  ascii: { bar: '#', empty: '.', div: '|', edge: '|' },
  unicode: { bar: '\u2588', empty: '\u2591', div: '\u2502', edge: '\u258c' },
}
export type GlyphSet = keyof typeof GLYPHS
// mini = the Hide state: one row, `ping-hud [ Show ]`, drawn by register.tsx.
export type Mode = 'on' | 'compact' | 'off' | 'mini'

// keep = never truncated; anything else may be cut with an ellipsis at the edge.
// k = stable key suffix (bars); svg = the desktop Svg is drawn right after this span.
export type Hue = Tone | 'calm' | 'blue' | 'time'
export type Span = { t: string; tone?: Hue; b?: boolean; d?: boolean; inv?: boolean; keep?: boolean; k?: string; svg?: boolean }
// after = a slot key: register.tsx draws that element at the end of the row (the Keep warm button).
export type Row = { key: string; spans: Span[]; svg?: string; after?: string }
// The live big run's Run row (built by hud-run.ts): one plain sentence; needs = it waits on the owner (choices = buttons row).
export type RunView = { text: string; needs?: boolean; choices?: boolean; away?: string }
export type RenderOpts = {
  surface: string; bodyColumns?: number; maxRows?: number; mode?: Mode; glyphs?: GlyphSet
  statusLinePresent?: boolean; nowMs: number; cwd?: string
  status?: Status; step?: Step; run?: RunView
  buttons?: boolean // add the Action row (drawn by register.tsx)
}
// Cache lifetime after the last model step (1 h here; usage overage drops it to 5 min, which the band cannot see).
export const CACHE_TTL_MIN = 60
// Keep warm shows at this many minutes left, and only when a rebuild would re-read this much context.
export const WARM_MIN = 10, WARM_CTX_TOK = 100000
// When rows are short, keep them in this order (the band draws the kept ones in display order).
const KEEP_ORDER = ['mini', 'run', 'choices', 'buttons', 'forecast', 'model', 'cwd']

const WIDE = 120

// Right-aligned 4-char percent cell: '  5%', '100%', '  --' when unknown.
export function cell(pct?: number): string {
  return pct === undefined || !isFinite(pct) ? '  --' : `${Math.round(pct)}%`.padStart(4)
}

// Minutes -> '44m', '1h12' (clock style) or '1h12m' / '6d16h' (reset style).
export function dur(min: number, style: 'clock' | 'reset' = 'clock'): string {
  const m = Math.max(0, Math.round(min))
  if (m < 60) return `${m}m`
  if (style === 'reset' && m >= 1440) return `${Math.floor(m / 1440)}d${Math.floor((m % 1440) / 60)}h`
  const h = Math.floor(m / 60), mm = String(m % 60).padStart(2, '0')
  return style === 'reset' ? `${h}h${mm}m` : `${h}h${mm}`
}

function label(t: string): Span { return { t: t.padEnd(8) + ' ', d: true, keep: true } }

// Terminal number colors (ccstatusline style): green < 50, yellow 50-79, red >= 80.
function pctTone(pct?: number): Hue | undefined { return pct === undefined || !isFinite(pct) ? undefined : pct >= 80 ? 'bad' : pct >= 50 ? 'warn' : 'ok' }

// Calm palette (decision 29): bars blue-gray < 60, amber 60-79, red >= 80.
export function level(pct: number): Hue { return pct >= 80 ? 'bad' : pct >= 60 ? 'warn' : 'calm' }

// [filled|empty] bar: filled cells colored, empty cells dim; id keys the two cell spans.
type G = (typeof GLYPHS)[GlyphSet]
function bar(id: string, pct: number | undefined, cells: number, g: G, tone: Hue): Span[] {
  const n = pct === undefined || !isFinite(pct) ? 0 : Math.max(0, Math.min(cells, Math.round((pct / 100) * cells)))
  const dim = tone === 'dim' || tone === 'default'
  return [{ t: '[', d: true, keep: true }, { t: g.bar.repeat(n), k: `${id}fill`, tone: dim ? undefined : tone, d: dim, keep: true },
    { t: g.empty.repeat(cells - n), k: `${id}empty`, d: true, keep: true }, { t: ']', d: true, keep: true }]
}

function rate(s: HudState | undefined, kind: string) {
  return s?.usage.rateLimits.find(r => r.kind === kind)
}

// Desktop-only burn timeline (320x18). x=0 is now; S minutes span the width, capped at the 5h window.
// Solid = used %, dashed ghost = path to 100%, tick = reset; RUNS OUT colors the ghost-to-tick gap.
const TONE_CSS: Record<string, string> = { ok: 'green', warn: 'orange', bad: 'red' }
export function burnSvg({ usedPct, t100Min, resetMin, tone }: { usedPct: number; t100Min?: number; resetMin?: number; tone: Tone }): string {
  const W = 320, r1 = (n: number) => Math.round(n * 10) / 10
  const reset = Math.max(0, resetMin ?? 0), t100 = t100Min !== undefined && isFinite(t100Min) ? t100Min : undefined
  const S = Math.max(1, Math.min(300, Math.max(reset, t100 ?? 0) * 1.1))
  const x = (m: number) => r1(Math.min(W, (W * m) / S))
  const solid = r1((W * Math.min(100, Math.max(0, usedPct))) / 100)
  const parts = [
    `<rect x="0" y="6" width="${W}" height="6" rx="3" fill="currentColor" opacity=".15"/>`,
    `<rect x="0" y="6" width="${solid}" height="6" rx="3" fill="currentColor" opacity=".8"/>`,
  ]
  if (t100 !== undefined) {
    const end = x(t100)
    if (end > solid) parts.push(`<rect x="${solid}" y="6" width="${r1(end - solid)}" height="6" fill="none" stroke="currentColor" stroke-dasharray="3 3" opacity=".6"/>`)
    if ((W * t100) / S > W) parts.push(`<path d="M314,4 L320,9 L314,14" fill="none" stroke="currentColor"/>`)
    if (resetMin !== undefined && t100 < reset && TONE_CSS[tone])
      parts.push(`<rect data-gap="${tone}" x="${end}" y="6" width="${r1(x(reset) - end)}" height="6" fill="${TONE_CSS[tone]}"/>`)
  }
  if (resetMin !== undefined) parts.push(`<line x1="${x(reset)}" y1="1" x2="${x(reset)}" y2="17" stroke="currentColor" stroke-width="2"/>`)
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="18" viewBox="0 0 ${W} 18">${parts.join('')}</svg>`
}

// One plain sentence per verdict (decision 28); narrow keeps only the part before ' -- '.
export function forecastSpan(c: Chip, wide: boolean): Span {
  const t100 = c.t100Min, reset = c.resetMin
  const known = t100 !== undefined && reset !== undefined
  const pace = known ? `at this pace 100% in ${dur(t100!)}` : ''
  let t = '5h 100% in --', tone: Hue | undefined, b: boolean | undefined
  if (c.word === 'RUNS OUT' && known) { t = `5h will run out: ${pace}, ${dur(reset! - t100!)} BEFORE the reset in ${dur(reset!)} -- wrap up or pause`; tone = 'bad'; b = true }
  else if (c.word === 'TIGHT' && known) { t = `5h is close: ${pace}, only ${dur(t100! - reset!)} after the reset in ${dur(reset!)} -- slow down`; tone = 'warn' }
  else if (c.word === 'OK' && known) t = `5h won't run out: ${pace}, after the reset in ${dur(reset!)}`
  else if (c.word === 'LEARNING') t = '5h under 2% used -- no pace yet'
  return { t: ` ${wide ? t : t.split(' -- ')[0]}`, tone, b, keep: true }
}

// Two fixed layouts (wide >= 120 cols or unknown, narrow below); rows dropped by mode and maxRows.
export function layout(s: HudState | undefined, o: RenderOpts): Row[] | null {
  if (o.mode === 'off') return null
  if (o.mode === 'mini') return [{ key: 'mini', spans: [] }]
  const wide = o.bodyColumns === undefined || o.bodyColumns >= WIDE
  const g = GLYPHS[o.glyphs || 'unicode']
  const nowMs = o.nowMs
  const c = chipOf({ usage: s?.usage, measured: s?.lastRefreshMs !== undefined, nowMs, turnActive: s?.turnActive, lastRefreshMs: s?.lastRefreshMs, samples: s?.samples })
  const vTone: Hue = c.tone === 'ok' || c.tone === 'warn' || c.tone === 'bad' ? c.tone : 'dim'
  const alert = vTone === 'warn' || vTone === 'bad'
  const sevenR = rate(s, 'seven_day')
  const fivePct = c.usedPct
  const sevenPct = sevenR?.percentUsed
  const sevenResetMin = sevenR?.resetsAt ? (Date.parse(sevenR.resetsAt) - nowMs) / 60000 : undefined
  const ctxPct = s?.ctxPct

  // Terminal draws ' | ' between groups and colors its numbers; Desktop keeps its spaced cells.
  const desk = o.surface === 'desktop', term = !desk
  const gap = (t: string, keep = true): Span => ({ t: term ? `  | ${t}` : `  ${t}`, d: true, keep })
  const num = (t: string, pct?: number, tone?: Hue): Span => ({ t, tone: tone ?? (term ? pctTone(pct) : undefined), keep: true })
  const time = (t: string): Span => ({ t, tone: term ? 'time' : undefined, keep: true })

  // Model row: model name, its thinking level (the effort the last model step ran at), then ctx / 5h / 7d
  // as numbers with their resets -- no bars, so the 7d reset still fits at narrow widths.
  // ctx growth over the last turn sits right after the ctx percent. Desktop numbers use the calm levels.
  const sp = o.step
  const model: Span[] = [label('Model'), { t: s?.model || '--', b: true, keep: true }]
  if (sp?.thinking !== undefined) model.push({ t: ' think ', d: true, keep: true }, { t: String(sp.thinking), keep: true })
  const lvl = (pct?: number): Hue | undefined => pct === undefined || !isFinite(pct) || level(pct) === 'calm' ? undefined : level(pct)
  const pctNum = (pct?: number, tone?: Hue): Span => num(` ${cell(pct)}`, pct, tone ?? (desk ? lvl(pct) : undefined))
  model.push(gap('ctx', false), pctNum(ctxPct))
  if (ctxPct !== undefined && s) model.push({ t: ` ${s.ctxDeltaTok >= 0 ? '+' : '-'}${Math.round(Math.abs(s.ctxDeltaTok) / 1000)}k`, d: true })
  model.push(gap('5h'), pctNum(fivePct, alert ? vTone : undefined))
  if (c.resetMin !== undefined) model.push({ t: ' reset ', d: true, keep: true }, time(dur(c.resetMin)))
  model.push(gap('7d'), pctNum(sevenPct))
  if (sevenResetMin !== undefined) model.push({ t: ' reset ', d: true, keep: true }, time(dur(sevenResetMin, 'reset')))

  // Branch row (key 'cwd'): the full branch (never cut) and the branch it came from, cache hit, the cache
  // clock, then memory and C/D free space (wide only). Labels grey, values white; amber and red only when low.
  const st = o.status
  const cwd: Span[] = [label('Branch'), { t: st?.branch || '-', b: true, keep: true }]
  if (st && st.defaultBranch !== '-' && st.defaultBranch !== st.branch) cwd.push({ t: ' from ', d: true }, { t: st.defaultBranch })
  cwd.push({ t: '  cache', d: true }, { t: cell(sp?.cacheHitPct) }) // 4-char cell: a 3-char box truncates on desktop
  const left = sp?.tMs !== undefined ? CACHE_TTL_MIN - (nowMs - sp.tMs) / 60000 : undefined
  if (left !== undefined) cwd.push(left > 0 ? { t: `  warm ${dur(left)}`, tone: left <= WARM_MIN ? 'warn' : undefined, keep: true } : { t: '  cold', d: true, keep: true })
  if (wide && st?.mem) cwd.push({ t: '  mem ', d: true }, { t: st.mem, tone: st.memPct === undefined ? undefined : st.memPct > 95 ? 'bad' : st.memPct >= 85 ? 'warn' : undefined })
  if (wide) for (const d of st?.disks ?? []) {
    cwd.push({ t: `  ${d.name} ${d.freeGB.toFixed(1)}G`, tone: d.freeGB < 1 ? 'bad' : d.freeGB < 2 || (d.dropGB ?? 0) >= 1 ? 'warn' : undefined })
  }
  const warm = left !== undefined && left > 0 && left <= WARM_MIN && (s?.ctxTok ?? 0) >= WARM_CTX_TOK

  // Run row: only while a big run is live. One plain sentence; a decision waiting on the owner leads in bold amber.
  const run: Span[] | null = o.run ? [label('Run')] : null
  if (o.run && run) {
    if (o.run.away) run.push({ t: `${o.run.away} ` })
    run.push(o.run.needs ? { t: `Needs you: ${o.run.text}`, tone: 'warn', b: true } : { t: o.run.text })
  }

  // Forecast row: chip first, then one plain sentence; narrow drops the advice after ' -- '.
  const fc: Span[] = [label('Forecast')]
  const word = c.word === 'STALE' ? `STALE ${c.ageMin ?? 0}m` : c.word
  // OK is a plain green word; TIGHT / RUNS OUT / STALE are filled badges; neutral words dim.
  fc.push({ t: ` ${word} `, tone: alert || c.tone === 'ok' ? c.tone : undefined, b: c.tone !== 'dim', inv: alert, d: c.tone === 'dim', keep: true, svg: true })
  if (c.ageMin !== undefined && c.word !== 'STALE') fc.push({ t: ` ${c.ageMin}m ago`, d: true, keep: true })
  fc.push(forecastSpan(c, wide)) // Forecast is the 5h quota only; context lives on the Model row

  // Svg time base is the last refresh, so it only changes on turn.complete / session.measure.
  let svg: string | undefined
  if (desk) {
    const base = s?.lastRefreshMs !== undefined ? chipOf({ usage: s.usage, measured: true, nowMs: s.lastRefreshMs, samples: s.samples }) : c
    svg = burnSvg({ usedPct: base.usedPct ?? 0, t100Min: base.t100Min, resetMin: base.resetMin, tone: c.tone })
  }
  // Left edge only when it matters (amber / red); otherwise a blank of the same width.
  const edge = (): Span => alert ? { t: g.edge, tone: vTone, keep: true } : { t: ' ', keep: true }
  for (const r of [model, cwd, fc, ...(run ? [run] : [])]) r.unshift(edge())
  let rows: Row[] = [{ key: 'model', spans: model }, { key: 'cwd', spans: cwd, after: warm ? 'keepwarm' : undefined }]
  if (run) rows.push({ key: 'run', spans: run })
  if (o.run?.needs && o.run.choices) rows.push({ key: 'choices', spans: [] }) // needs-you buttons (register.tsx draws them)
  rows.push({ key: 'forecast', spans: fc, svg })
  if (o.buttons) rows.push({ key: 'buttons', spans: [] }) // Action row (register.tsx draws it)
  if (o.mode === 'compact') rows = rows.filter(r => r.key !== 'model' && r.key !== 'cwd')
  else if (o.surface === 'terminal' && o.statusLinePresent) rows = rows.filter(r => r.key !== 'cwd') // statusLine shows cwd, not model / 5h / 7d bars
  // Short of rows: keep by KEEP_ORDER (Run first, Branch last), then draw the kept rows in display order.
  const max = o.maxRows ?? Infinity
  if (rows.length > max) {
    const kept = new Set([...rows].sort((a, b) => KEEP_ORDER.indexOf(a.key) - KEEP_ORDER.indexOf(b.key)).slice(0, Math.max(0, max)).map(r => r.key))
    rows = rows.filter(r => kept.has(r.key))
  }
  return rows
}

// Plain-text form of a row, used by tests and for width checks.
export function rowText(r: Row): string { return r.spans.map(s => s.t).join('') }

// Theme keys follow the person's theme; calm has no theme key, so it is a muted hex blue-gray.
const COLOR: Record<string, string> = { ok: 'success', warn: 'warning', bad: 'error', calm: '#7f93a8', blue: 'blue', time: 'suggestion' }

// Spans -> Box/Text tree; ui is what $.ui.resolve(e) returned for this surface.
// Where Svg resolves, each span sits in a fixed-width Box (proportional-font safe),
// desktop bars are solid cell Boxes, and the Svg follows the chip.
// slots = elements register.tsx built (it owns the onPress $ calls), by row key: 'buttons' (the Action row), 'mini',
// 'choices' (needs-you buttons), and a row's `after` key (Keep warm), drawn at the end of that row.
export function drawRows(ui: any, rows: Row[], desktop = false, slots: Record<string, any> = {}) {
  const { Box, Text, Svg } = ui
  const text = (r: Row, s: Span, i: number) => (
    <Text key={`${r.key}${s.k ?? i}`} color={s.tone && COLOR[s.tone]} bold={s.b} dimColor={s.d} inverse={s.inv} wrap={s.keep ? undefined : 'truncate-end'}>{s.t}</Text>
  )
  // Desktop bars: one background-colored Box per cell (block glyphs render as a dotted hatch there).
  const cells = (r: Row, s: Span) => {
    const fill = s.k!.endsWith('fill'), bg = fill ? (s.tone && COLOR[s.tone]) || 'white' : 'subtle'
    return <Box key={`${r.key}${s.k}`} flexDirection="row" flexShrink={0}>
      {Array.from(s.t, (_, j) => <Box key={`${s.k}${j}`} width={1} height={1} backgroundColor={bg} />)}
    </Box>
  }
  const span = (r: Row, s: Span, i: number) => desktop && s.k && /(fill|empty)$/.test(s.k) ? cells(r, s) : Svg ? <Box key={`c${r.key}${i}`} width={s.t.length} flexShrink={s.keep ? 0 : 1}>{text(r, s, i)}</Box> : text(r, s, i)
  return (
    <Box key="hud" flexDirection="column">
      {rows.map(r => !r.spans.length ? slots[r.key] ?? null : (
        <Box key={r.key} flexDirection="row">
          {r.spans.flatMap((s, i) => [span(r, s, i),
            Svg && r.svg && s.svg ? <Svg key={`${r.key}svg`} source={r.svg} alt="5h burn timeline: used so far, projected path to 100%, reset tick" width={160} height={9} /> : null])}
          {r.after ? slots[r.after] ?? null : null}
        </Box>
      ))}
    </Box>
  )
}

// 'Oct 8, 2:41 PM ET' in New York time; Intl's narrow no-break space becomes a plain one (ASCII only).
export function etTime(ms: number): string {
  const t = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).format(ms)
  return `${t.replace(/\s/g, ' ')} ET`
}
