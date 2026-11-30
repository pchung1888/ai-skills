// ping-hud Run row: a live /personal-big-project run, read from its run-state.json (pure; register.tsx does the $ calls).
import { argSafe } from './hud-actions'
import { dur, type RunView } from './hud-render'

// A run counts as live while it is not closed and its tick wrote lastTickAt under an hour ago.
export const LIVE_MS = 3600000
// After this long with no prompt, the Run row adds a "While you were away" summary until the next prompt.
export const AWAY_MS = 30 * 60000

export type Choice = { verb: string; args: string[] }
export type Run = {
  dir: string; goal: string; done: number; total: number; state: 'running' | 'paused' | 'waiting'; tickMs: number
  stages: { status: string }[]; needs?: { say: string; choices: Choice[] }
}

// The answer verbs run_state.py accepts (VERBS there), each with its argument count and plain label.
const VERBS: Record<string, { n: number; label: (a: string[]) => string }> = {
  'keep-going': { n: 0, label: () => 'Keep the run going' },
  'stop-run': { n: 0, label: () => 'Stop the run' },
  'skip-task': { n: 1, label: () => 'Skip that task' },
  'raise-cap': { n: 2, label: a => `Raise the ${a[0]} cap to ${a[1]}` },
}
const ARG = /^[\w.-]{1,40}$/
// File text drawn on the band: terminal escapes and control characters removed, length capped.
const plain = (t: unknown, n: number) => String(t ?? '').replace(/\x1b(?:\[[0-9;?]*[ -\/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|.)/g, '').replace(/[\x00-\x1f\x7f]/g, '').trim().slice(0, n)

// run-state.json + inputs.json text of one state folder -> the live run, else null (closed, stale, unreadable).
export function parseRun(dir: string, stateText: string, inputsText: string, nowMs: number): Run | null {
  let st: any, inp: any
  try { st = JSON.parse(stateText) } catch { return null }
  try { inp = JSON.parse(inputsText) } catch { inp = {} }
  const tickMs = Date.parse(String(st?.lastTickAt ?? ''))
  if (!st || st.closed || !Array.isArray(st.stages) || !Number.isFinite(tickMs) || nowMs - tickMs > LIVE_MS) return null
  const stages = st.stages.filter((s: any) => s && typeof s.status === 'string').map((s: any) => ({ status: s.status }))
  const until = Date.parse(String(st.paused?.until ?? ''))
  const state = Number.isFinite(until) && until > nowMs ? 'paused' : stages.some((s: any) => s.status === 'running') ? 'running' : 'waiting'
  const n = st.needsOwner
  const needs = n && typeof n.say === 'string' && n.say.trim() && Array.isArray(n.choices)
    ? { say: plain(n.say, 200), choices: n.choices.filter((c: any) => c && typeof c.verb === 'string' && Array.isArray(c.args)).map((c: any) => ({ verb: c.verb, args: c.args.map(String) })) }
    : undefined
  const goal = plain(inp?.goal, 40) || 'big run'
  return { dir, goal, done: stages.filter((s: any) => s.status === 'done').length, total: stages.length, state, tickMs, stages, needs }
}

// The step the run is on: the first stage not done (1-based), or the last one.
function current(r: Run): number { const i = r.stages.findIndex(s => s.status !== 'done'); return i < 0 ? r.total : i + 1 }

// The Run row: one plain sentence, no stage codes; a decision waiting on the owner replaces it.
export function runView(r: Run, nowMs: number, away?: string): RunView {
  const v: RunView = r.needs
    ? { text: r.needs.say, needs: true, choices: r.needs.choices.some(c => choiceArgs(r.dir, c)) }
    : { text: `Big run ${r.goal}: step ${current(r)} of ${r.total} ${r.state}, checked ${dur((nowMs - r.tickMs) / 60000)} ago.` }
  return away ? { ...v, away } : v
}

// One line per stage for the Status pane: 'Step 3 of 5: running'.
export function stageLines(r: Run): string[] { return r.stages.map((s, i) => `Step ${i + 1} of ${r.total}: ${s.status}`) }

export function choiceLabel(c: Choice): string | undefined {
  const v = VERBS[c.verb]
  return v && c.args.length === v.n ? v.label(c.args) : undefined
}

// The answer command's arguments, or undefined when the verb, its argument count or any text is not plain:
// file text never reaches the prompt box unless it passes these patterns.
export function choiceArgs(dir: string, c: Choice): string | undefined {
  const v = VERBS[c.verb]
  if (!v || c.args.length !== v.n || !argSafe(dir) || !c.args.every(a => ARG.test(a))) return undefined
  return ['answer', dir, c.verb, ...c.args].join(' ')
}

// 'While you were away (2h05): 2 steps finished.' after AWAY_MS without a prompt; else undefined.
export function awayText(sinceMs: number | undefined, nowMs: number, doneThen: number, doneNow: number): string | undefined {
  if (sinceMs === undefined || nowMs - sinceMs < AWAY_MS) return undefined
  const k = Math.max(0, doneNow - doneThen)
  return `While you were away (${dur((nowMs - sinceMs) / 60000)}): ${k ? `${k} step${k === 1 ? '' : 's'}` : 'no step'} finished.`
}
