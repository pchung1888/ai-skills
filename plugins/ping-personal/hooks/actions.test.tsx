import { test, expect, mock } from 'claude-code/testing'
import { ACTIONS, PLAN_ACTION, resolveCmd, stamp, workDir, planSlug, bypassLabel, RED, GREEN, BLUE, PURPLE, CYAN, GRAY } from './hud-actions'
import { layout } from './hud-render'
import { notePermMode, hudCommand, setBypass } from './register'

const NOW = Date.parse('2026-10-09T16:00:00Z')
const props = { hasSurvey: false, isWorking: false, maxRows: 12, bodyColumns: 95, scroll: { offset: 0, bodyRows: 12 }, view: {} }
const ALL = ['ping-personal:personal-handoff', 'ping-personal:personal-htsw', 'compact']

// Buttons world: the listed commands are `names`; runs, toasts and pane opens are recorded.
// Pass `map` to read the store back after the test (mock.store keeps a private copy).
function bw(on: any, names: string[], store: Record<string, unknown> = {}, sid = 'sid-a', map?: Record<string, unknown>) {
  if (map) {
    Object.assign(map, { [`hudCmds:${sid}`]: names, ...store })
    on('store.get', (_$: any, e: any) => ({ value: map[e.key] }))
    on('store.set', (_$: any, e: any) => { map[e.key] = e.value; return { value: undefined } })
  } else mock.store(on, { [`hudCmds:${sid}`]: names, ...store }) // as session.start stores it
  mock.clock(on, { now: NOW })
  on('session.cwd', () => ({ value: 'D:/x' }))
  on('session.id', () => ({ value: sid }))
  on('settings.read', () => ({ value: {} })) // no settings forbid bypass
  const w = { runs: [] as { command: string; args: string }[], toasts: [] as string[] }
  on('command.list', () => ({ value: names.map(name => ({ name, description: '' })) }))
  on('command.run', (_$: any, e: any) => { w.runs.push({ command: e.command, args: e.args }); return { text: '' } })
  on('ui.toast', (_$: any, e: any) => { w.toasts.push(e.text); return { value: undefined } })
  on('ui.render', { component: 'AbovePrompt' }, ($: any, e: any) => { const { Box } = $.ui.resolve(e); return <Box key="engine" /> }) // the engine's empty band
  return w
}

test('ACTIONS: commands and args per button', () => {
  const by = Object.fromEntries(ACTIONS.map(a => [a.key, a]))
  expect(by.handoff.cmd).toBe('personal-handoff')
  const c = (bound: string[]) => ({ bound, nowMs: NOW, root: 'R' })
  expect(by.handoff.args(c(['docs/a/g1-audit-tracker.md']))).toBe('--unattended docs/a/g1-audit-tracker.md')
  expect(ACTIONS.map(a => a.label)).toEqual(['Status', 'Explain', 'Next', 'Handoff', 'Bypass']) // the Action row (Hide is added when drawn)
  expect(by.next.cmd).toBe('personal-next') // DEC-10: press only, the skill asks with clickable choices
  expect(by.next.args(c([]))).toBe('now')
  expect(PLAN_ACTION.color).toBe(PURPLE) // Plan lives in the Status pane now
  expect(by.status.cmd).toBe(null) // opens the Status pane, runs no command
  expect(by.explain.cmd).toBe(null) // opens the Explanation pane, runs no command
  expect([by.status.color, by.explain.color, by.handoff.color]).toEqual([CYAN, BLUE, GREEN])
})

test('resolveCmd: exact name, else plugin-prefixed, else undefined', () => {
  expect(resolveCmd(['personal-htsw'], 'personal-htsw')).toBe('personal-htsw')
  expect(resolveCmd(['ping-personal:personal-htsw'], 'personal-htsw')).toBe('ping-personal:personal-htsw')
  expect(resolveCmd(['ping-personal:personal-htsw-x'], 'personal-htsw')).toBe(undefined)
  expect(resolveCmd(['evil:personal-htsw'], 'personal-htsw')).toBe(undefined) // another plugin cannot take a button
  expect(resolveCmd(['evil:personal-htsw', 'personal-htsw', 'ping-personal:personal-htsw'], 'personal-htsw')).toBe('ping-personal:personal-htsw')
})

test('Handoff args drop a bound path that could add arguments', () => {
  const h = ACTIONS.find(a => a.key === 'handoff')!
  expect(h.args({ bound: ['docs/a/g1-audit-tracker.md', 'docs/x y/--force-audit-tracker.md', '--commit', 'docs/b/g2-audit-tracker.md'], nowMs: NOW, root: 'R' }))
    .toBe('--unattended docs/a/g1-audit-tracker.md docs/b/g2-audit-tracker.md')
})

test('Deep HTML pages: ET stamp, next to the bound goal, else docs/explain', () => {
  expect(stamp(Date.parse('2026-10-08T18:41:00Z'))).toBe('2026-10-08-1441') // EDT
  expect(stamp(Date.parse('2026-12-08T04:05:00Z'))).toBe('2026-12-07-2305') // EST, day before in New York
  expect(workDir([])).toBe('docs/explain')
  expect(workDir(['docs/mod/ping-hud-v2-audit-tracker.md'])).toBe('docs/mod') // the page goes next to the goal's tracker
  expect(workDir(['docs/x y/g-audit-tracker.md'])).toBe('docs/explain') // not a plain path
})

test('Plan uses the first bound slug, validated, and links the arc skin', () => {
  const p = PLAN_ACTION
  expect(p.cmd).toBe('html-plan')
  const a = p.args({ bound: ['docs/mod/ping-hud-v2-audit-tracker.md', 'docs/b/g2-audit-tracker.md'], nowMs: NOW, root: 'C:/p/ping-personal' })
  expect(a.startsWith('ping-hud-v2 ')).toBe(true)
  expect(a).toContain('docs/mod/ping-hud-v2-audit-tracker.md')
  expect(a).toContain('C:/p/ping-personal/assets/html-plan-arc.css')
  expect(a).not.toContain('g2')
  expect(planSlug(['docs/x y/a b-audit-tracker.md'])).toBe(undefined) // not a plain path: no Plan
  expect(planSlug(['docs/a/-x-audit-tracker.md'])).toBe(undefined)
  expect(planSlug([])).toBe(undefined)
})

test('resolveCmd: another plugin only when the action names it', () => {
  expect(resolveCmd(['html-plan:html-plan'], 'html-plan', 'html-plan')).toBe('html-plan:html-plan')
  expect(resolveCmd(['html-plan:html-plan'], 'html-plan')).toBe(undefined)
})

test('Action row: labeled, colored labels on both surfaces; an unlisted command is hidden', async ($, on) => {
  bw(on, ['ping-personal:personal-htsw'])
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'ping-personal', surface, component: 'AbovePrompt', props })
    for (const k of ['btnstatus', 'btnexplain', 'btnbypass', 'hide']) expect(await ui.find({ key: k })).toBeDefined()
    expect(await ui.find({ key: 'btnhandoff' })).toBeUndefined() // personal-handoff not listed
    const b = await ui.find({ key: 'btnexplain' }) as any
    if (surface === 'terminal') expect(JSON.stringify(b)).toContain(BLUE) // the label's Text child carries the color
    else expect(JSON.stringify(b)).not.toContain(BLUE) // desktop: native button, plain label
    expect((await ui.find({ key: 'btnexplain' }))?.props?.variant).toBeUndefined()
    const action = await ui.find({ key: 'buttons' }) as any
    expect(JSON.stringify(action)).toContain('Action')
    if (surface === 'desktop') {
      expect(action.props.columnGap).toBe(1) // DEC-14 follow-up: Desktop buttons were packed edge to edge
      expect(JSON.stringify(action)).toContain(BLUE) // the colored chip before Explain
      expect(JSON.stringify(action)).toContain('\u25cf')
      expect(JSON.stringify(action)).toContain(CYAN) // Status chip
      expect(JSON.stringify(action)).toContain(GRAY) // Hide chip
    } else expect(action.props.columnGap).toBeUndefined() // terminal keeps its [ a ][ b ] look
    await ui.unmount()
  }
})

test('press: Handoff runs its command with bound tracker paths; Explain opens its pane and runs no command', async ($, on) => {
  const w = bw(on, ALL, { 'hudGoals:sid-a': [{ root: 'D:/x', path: 'docs/a/g1-audit-tracker.md' }] })
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('model.complete', () => ({ value: { isAnswered: true, text: 'answer', usage: { input_tokens: 1, output_tokens: 1 } } }))
  on('fs.read', () => ({ value: '## Explaining sentences\nrules' }))
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'desktop', component: 'AbovePrompt', props })
  await ui.press({ key: 'btnexplain' })
  await ui.press({ key: 'btnhandoff' })
  expect(w.runs).toEqual([{ command: 'ping-personal:personal-handoff', args: '--unattended docs/a/g1-audit-tracker.md' }])
  expect(w.toasts).toEqual([])
  await ui.unmount()
})

test('press during a turn toasts that it is queued and still hands the run to the engine', async ($, on) => {
  const w = bw(on, ALL, { 'hud:sid-a': { model: 'm', ctxSpark: [], samples: [], turnActive: true, usage: { rateLimits: [] } } })
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'AbovePrompt', props })
  await ui.press({ key: 'btnhandoff' })
  expect(w.toasts.some(t => t.includes('Handoff queued'))).toBe(true)
  expect(w.runs).toContainEqual({ command: 'ping-personal:personal-handoff', args: '--unattended' })
  await ui.unmount()
})

test('row drop order with the Action row: Branch, then Model, then Forecast; the Action row stays longest', () => {
  const keys = (maxRows: number, mode?: 'compact') => layout(undefined, { surface: 'desktop', nowMs: NOW, buttons: true, maxRows, mode })!.map(r => r.key)
  expect(keys(4)).toEqual(['model', 'cwd', 'forecast', 'buttons'])
  expect(keys(3)).toEqual(['model', 'forecast', 'buttons'])
  expect(keys(2)).toEqual(['forecast', 'buttons'])
  expect(keys(1)).toEqual(['buttons'])
  expect(keys(12, 'compact')).toEqual(['forecast', 'buttons'])
})

test('Branch row: labels grey and values white; reset label grey, its time white', () => {
  const s = { model: 'Opus', ctxPct: 10, ctxTok: 1, ctxDeltaTok: 0, ctxSpark: [10], samples: [], turnActive: false, lastRefreshMs: NOW,
    usage: { rateLimits: [{ kind: 'five_hour', percentUsed: 11, resetsAt: new Date(NOW + 20 * 60000).toISOString() }] } } as any
  const r = layout(s, { surface: 'desktop', nowMs: NOW, bodyColumns: 95, status: { branch: 'topic/mod', defaultBranch: 'main' }, step: { thinking: 'medium', cacheHitPct: 54 } as any })!
  const cwd = r.find(x => x.key === 'cwd')!.spans, model = r.find(x => x.key === 'model')!.spans
  expect(cwd.find(x => x.t === 'topic/mod')).toMatchObject({ b: true, keep: true })
  expect(cwd[1]).toMatchObject({ t: 'Branch   ', d: true })
  expect(model.find(x => x.t === ' think ')).toMatchObject({ d: true })
  expect(model.find(x => x.t === 'medium')?.d).toBeFalsy()
  expect(cwd.find(x => x.t.includes('think'))).toBeUndefined()
  expect(model.find(x => x.t === ' reset ')).toMatchObject({ d: true })
  expect(model.find(x => x.t === '20m')?.d).toBeFalsy()
  expect(model.find(x => x.t === '  5h')).toMatchObject({ d: true })
})

// Bypass (live toggle): the button flips this session's hudBypass; tool.check then turns ask into allow.
test('Bypass button: off by default, press turns it on (red label, toast), press again turns it off', async ($, on) => {
  const map: Record<string, unknown> = {}
  const w = bw(on, ALL, {}, 'sid-a', map)
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'AbovePrompt', props })
  expect(JSON.stringify(await ui.find({ key: 'btnbypass' }))).toContain('Bypass off')
  await ui.press({ key: 'btnbypass' })
  expect(map['hudBypass:sid-a']).toBe(true)
  expect(JSON.stringify(await ui.find({ key: 'btnbypass' }))).toContain(RED) // red 'Bypass ON' label
  expect(w.toasts.some(t => t.includes('bypass ON'))).toBe(true)
  expect(w.runs).toEqual([]) // runs no command
  await ui.press({ key: 'btnbypass' })
  expect(map['hudBypass:sid-a']).toBe(false)
  expect(JSON.stringify(await ui.find({ key: 'btnbypass' }))).toContain('Bypass off')
  await ui.unmount()
  expect(bypassLabel(true)).toEqual({ label: 'Bypass ON', color: RED })
})

test('bypass floor in tool.check: a disk wipe is denied under the button or session bypass, even when core allows', async ($, on) => {
  const map: Record<string, unknown> = {}
  bw(on, ALL, { 'hudBypass:sid-a': true }, 'sid-a', map)
  on('tool.check', () => ({ decision: 'allow' }))
  const wipe = { tool: 'PowerShell', input: { command: ['Format-Volume', '-DriveLetter', 'D'].join(' ') } }
  const r: any = await $.tool.check(wipe as any)
  expect(r.decision).toBe('deny')
  expect(r.reason).toContain('bypass floor')
  map['hudBypass:sid-a'] = false
  map['hudPermMode:sid-a'] = 'bypassPermissions' // started with --dangerously-skip-permissions
  expect(((await $.tool.check(wipe as any)) as any).decision).toBe('deny')
  map['hudPermMode:sid-a'] = 'auto' // no bypass: the floor stays out of the way
  expect(((await $.tool.check(wipe as any)) as any).decision).toBe('allow')
  expect(((await $.tool.check({ tool: 'Bash', input: { command: 'ls' } } as any)) as any).decision).toBe('allow')
})

test('Bypass label names the real session mode; red whenever asks are skipped', () => {
  expect(bypassLabel(false, 'auto')).toEqual({ label: 'Bypass off (auto)', color: GRAY })
  expect(bypassLabel(false, 'plan').label).toBe('Bypass off (plan)')
  expect(bypassLabel(false, 'bypassPermissions')).toEqual({ label: 'Bypass ON (session)', color: RED })
  expect(bypassLabel(true, 'auto')).toEqual({ label: 'Bypass ON', color: RED }) // the button wins over the mode
  expect(bypassLabel(false)).toEqual({ label: 'Bypass off', color: GRAY }) // mode not reported yet
})

test('Bypass press in a session started in bypass: no toggle, a toast says Shift+Tab', async ($, on) => {
  const map: Record<string, unknown> = {}
  const w = bw(on, ALL, { 'hudPermMode:sid-a': 'bypassPermissions' }, 'sid-a', map)
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'AbovePrompt', props })
  expect(JSON.stringify(await ui.find({ key: 'btnbypass' }))).toContain('Bypass ON (session)')
  await ui.press({ key: 'btnbypass' })
  expect(map['hudBypass:sid-a']).toBeUndefined()
  expect(w.toasts.some(t => t.includes('Shift+Tab'))).toBe(true)
  await ui.unmount()
})

test('tool.check under bypass: ask becomes allow; deny and bypass off are left alone', async ($, on) => {
  const map: Record<string, unknown> = {}
  bw(on, ALL, { 'hudBypass:sid-a': true }, 'sid-a', map)
  let core: any = { decision: 'ask', reason: 'hook asked' }
  on('tool.check', () => core)
  const check = (extra: any = {}) => $.tool.check({ tool: 'Bash', input: { command: 'ls' }, ...extra } as any) as any
  expect((await check()).decision).toBe('allow')
  core = { decision: 'deny', reason: 'deny rule' }
  expect((await check()).decision).toBe('deny') // deny rules still refuse
  core = { decision: 'ask' }
  expect((await check({ ceiling: 'ask' })).decision).toBe('ask') // the organization capped this tool at ask
  map['hudBypass:sid-a'] = false
  expect((await check()).decision).toBe('ask')
})

test('notePermMode stores the mode the engine reports, per session; a missing mode changes nothing', async () => {
  const map: Record<string, unknown> = {}
  const $ = { session: { id: async () => 'sid-a' }, store: { get: async (k: string) => map[k], set: async (k: string, v: unknown) => { map[k] = v } }, ui: { invalidate: () => {} } }
  await notePermMode($, { permission_mode: 'auto' })
  expect(map['hudPermMode:sid-a']).toBe('auto')
  await notePermMode($, {})
  expect(map['hudPermMode:sid-a']).toBe('auto')
  await notePermMode($, { permission_mode: 'bypassPermissions' })
  expect(map['hudPermMode:sid-a']).toBe('bypassPermissions')
})

// A store and settings over plain objects, for the exported helpers called directly.
const fake = (map: Record<string, unknown>, perms?: unknown) => ({
  session: { id: async () => 'sid-a' },
  store: { get: async (k: string) => map[k], set: async (k: string, v: unknown) => { map[k] = v } },
  settings: { read: async () => perms },
  ui: { invalidate: () => {}, toast: () => {} },
})

test('/personal-hud bypass on is refused (button only); bypass off still works', async () => {
  const map: Record<string, unknown> = { 'hudBypass:sid-a': true }
  expect((await hudCommand(fake(map), 'bypass on')).text).toContain('Bypass button only')
  expect(map['hudBypass:sid-a']).toBe(true) // the command changed nothing
  await hudCommand(fake(map), 'bypass off')
  expect(map['hudBypass:sid-a']).toBe(false)
})

test('setBypass refuses to turn on when settings set disableBypassPermissionsMode; off always works', async () => {
  const map: Record<string, unknown> = {}
  expect(await setBypass(fake(map, { disableBypassPermissionsMode: 'disable' }), true)).toContain('disableBypassPermissionsMode')
  expect(map['hudBypass:sid-a']).toBeUndefined()
  const unreadable = { ...fake(map), settings: { read: async () => { throw new Error('no settings') } } }
  expect(await setBypass(unreadable, true)).toContain('could not be read') // fails closed
  expect(map['hudBypass:sid-a']).toBeUndefined()
  await setBypass(fake(map), true) // no permissions key at all: allowed
  expect(map['hudBypass:sid-a']).toBe(true)
  await setBypass(fake(map, { disableBypassPermissionsMode: 'disable' }), false)
  expect(map['hudBypass:sid-a']).toBe(false)
})
