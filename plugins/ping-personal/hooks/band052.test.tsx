import { test, expect, mock } from 'claude-code/testing'
import { parseRun, runView, choiceLabel, choiceArgs, awayText, LIVE_MS } from './hud-run'
import { ACTIONS } from './hud-actions'
import { parseBox } from './hud-data'

// 0.52 band: Branch row, Run row with needs-you buttons, Status and Explain panes, Keep warm, no HTSW row.
const NOW = Date.parse('2026-11-28T15:00:00Z')
const ago = (min: number) => new Date(NOW - min * 60000).toISOString()
const props = { hasSurvey: false, isWorking: false, maxRows: 12, bodyColumns: 140, scroll: { offset: 0, bodyRows: 12 }, view: {} }
const STATE = (x: object = {}) => JSON.stringify({ stages: [{ name: 's1-plan', status: 'done' }, { name: 's2-build', status: 'done' }, { name: 's3-build', status: 'running' },
  { name: 's4-verify', status: 'pending' }, { name: 's5-final', status: 'pending' }], closed: null, lastTickAt: ago(3), paused: { until: null }, needsOwner: null, ...x })
const INPUTS = JSON.stringify({ goal: 'invoice fixes' })
const NEEDS = { say: 'The mail cap is reached. Raise it or skip that task?', choices: [{ verb: 'raise-cap', args: ['mail', '10'] }, { verb: 'skip-task', args: ['T4'] }] }

test('parseRun: live only while not closed and the last tick is under an hour old', () => {
  const r = parseRun('docs/inv/autopilot', STATE(), INPUTS, NOW)!
  expect(r).toMatchObject({ dir: 'docs/inv/autopilot', goal: 'invoice fixes', done: 2, total: 5, state: 'running' })
  expect(parseRun('d', STATE({ closed: { at: ago(1), reason: 'done' } }), INPUTS, NOW)).toBeNull()
  expect(parseRun('d', STATE({ lastTickAt: ago(61) }), INPUTS, NOW)).toBeNull()
  expect(parseRun('d', STATE({ lastTickAt: undefined }), INPUTS, NOW)).toBeNull() // no heartbeat yet: not shown
  expect(parseRun('d', '{ not json', INPUTS, NOW)).toBeNull()
  expect(LIVE_MS).toBe(3600000)
  expect(parseRun('d', STATE({ paused: { until: ago(-30) } }), INPUTS, NOW)!.state).toBe('paused')
  expect(parseRun('d', STATE({ stages: [{ name: 'a', status: 'pending' }] }), '{}', NOW)!.goal).toBe('big run')
})

test('runView: one plain sentence with no stage codes; needs-you text when the run waits on the owner', () => {
  const r = parseRun('docs/inv/autopilot', STATE(), INPUTS, NOW)!
  expect(runView(r, NOW)).toEqual({ text: 'Big run invoice fixes: step 3 of 5 running, checked 3m ago.' })
  expect(runView(r, NOW).text).not.toMatch(/s3-build|s\d-/)
  const n = parseRun('docs/inv/autopilot', STATE({ needsOwner: NEEDS }), INPUTS, NOW)!
  expect(runView(n, NOW)).toEqual({ text: NEEDS.say, needs: true, choices: true })
  expect(runView(r, NOW, 'While you were away (2h00): 1 step finished.').away).toBe('While you were away (2h00): 1 step finished.')
})

test('choice labels come from the fixed verb list; unsafe or unknown choices give no command', () => {
  expect(choiceLabel({ verb: 'raise-cap', args: ['mail', '10'] })).toBe('Raise the mail cap to 10')
  expect(choiceLabel({ verb: 'skip-task', args: ['T4'] })).toBe('Skip that task')
  expect(choiceLabel({ verb: 'keep-going', args: [] })).toBe('Keep the run going')
  expect(choiceLabel({ verb: 'stop-run', args: [] })).toBe('Stop the run')
  expect(choiceLabel({ verb: 'rm-rf', args: [] })).toBeUndefined()
  expect(choiceArgs('docs/inv/autopilot', { verb: 'raise-cap', args: ['mail', '10'] })).toBe('answer docs/inv/autopilot raise-cap mail 10')
  expect(choiceArgs('docs/inv/autopilot', { verb: 'skip-task', args: ['T4;calc'] })).toBeUndefined()
  expect(choiceArgs('docs/inv/autopilot', { verb: 'raise-cap', args: ['mail'] })).toBeUndefined() // wrong argument count
  expect(choiceArgs('docs/x y/autopilot', { verb: 'stop-run', args: [] })).toBeUndefined()
  expect(choiceArgs('docs/inv/autopilot', { verb: 'nuke', args: [] })).toBeUndefined()
})

test('awayText: after 30+ min since the last prompt, how many steps finished meanwhile', () => {
  expect(awayText(NOW - 125 * 60000, NOW, 1, 3)).toBe('While you were away (2h05): 2 steps finished.')
  expect(awayText(NOW - 45 * 60000, NOW, 2, 3)).toBe('While you were away (45m): 1 step finished.')
  expect(awayText(NOW - 45 * 60000, NOW, 2, 2)).toBe('While you were away (45m): no step finished.')
  expect(awayText(NOW - 29 * 60000, NOW, 1, 3)).toBeUndefined()
  expect(awayText(undefined, NOW, 1, 3)).toBeUndefined()
})

test('parseBox: memory used/total and commit %, C and D free GB and the drop since the session started', () => {
  const out = ['67000000 25000000 62', 'C: 3328599654', 'D: 11166914969', 'E: 999', ''].join(String.fromCharCode(13, 10))
  expect(parseBox(out, { 'C:': 4.5 })).toEqual({ mem: '40/64G', memPct: 62, disks: [{ name: 'C:', freeGB: 3.1, dropGB: 1.4 }, { name: 'D:', freeGB: 10.4 }] })
  expect(parseBox('', undefined)).toEqual({})
})

// Band world: store map readable after the test, listed commands, prompt box and recorded side calls.
function band(on: any, store: Record<string, unknown>, files: Record<string, string> = {}, names = ['ping-personal:personal-big-project', 'ping-personal:personal-next', 'ping-personal:personal-handoff', 'html-plan:html-plan']) {
  const map: Record<string, unknown> = { 'hudCmds:sid-a': names, ...store }
  on('store.get', (_$: any, e: any) => ({ value: map[e.key] }))
  on('store.set', (_$: any, e: any) => { map[e.key] = e.value; return { value: undefined } })
  on('store.keys', () => ({ value: Object.keys(map) }))
  on('store.delete', (_$: any, e: any) => { delete map[e.key]; return { value: undefined } })
  mock.clock(on, { now: NOW })
  on('session.id', () => ({ value: 'sid-a' }))
  on('session.cwd', () => ({ value: 'D:\\x' }))
  on('settings.read', () => ({ value: {} }))
  on('command.list', () => ({ value: names.map(name => ({ name, description: '' })) }))
  const w = { map, fills: [] as string[], draft: '', opened: [] as string[], toasts: [] as string[], runs: [] as any[] }
  const np = (p: string) => p.replace(/\\/g, '/')
  const kids = (p: string) => [...new Set(Object.keys(files).filter(k => k.startsWith(p + '/')).map(k => k.slice(p.length + 1).split('/')[0]))]
  on('fs.exists', (_$: any, e: any) => ({ value: np(e.path) in files || kids(np(e.path)).length > 0 }))
  on('fs.read', (_$: any, e: any) => { if (!(np(e.path) in files)) throw new Error('ENOENT'); return { value: files[np(e.path)] } })
  on('fs.list', (_$: any, e: any) => ({ value: kids(np(e.path)).map(n => ({ name: n, kind: `${np(e.path)}/${n}` in files ? 'file' : 'dir', size: 1, mtimeMs: 0 })) }))
  on('process.run', () => ({ value: { exitCode: 1, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('prompt.read', () => ({ value: { text: w.draft, cursor: 0 } }) as any)
  on('prompt.fill', (_$: any, e: any) => { w.fills.push(e.text); return { isFilled: true } as any })
  on('ui.open', (_$: any, e: any) => { w.opened.push(e.id); return { value: { isPlaced: true } } })
  on('ui.toast', (_$: any, e: any) => { w.toasts.push(e.text); return { value: undefined } })
  on('command.run', (_$: any, e: any) => { w.runs.push(e); return { text: '' } })
  on('ui.render', { component: 'AbovePrompt' }, ($: any, e: any) => { const { Box } = $.ui.resolve(e); return <Box key="engine" /> })
  return w
}
const RUN = (x: object = {}) => ({ ...parseRun('docs/inv/autopilot', STATE(x), INPUTS, NOW)! })
const text = (el: any): string => JSON.stringify(el ?? null)

test('Action row: Status, Explain, Next, Handoff, Bypass, Hide on both surfaces; no HTSW row, no Goals, Agents or Plan buttons', async ($, on) => {
  band(on, {})
  expect(ACTIONS.map(a => a.label)).toEqual(['Status', 'Explain', 'Next', 'Handoff', 'Bypass'])
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'ping-personal', surface, component: 'AbovePrompt', props })
    const row = text(await ui.find({ key: 'buttons' }))
    const order = ['btnstatus', 'btnexplain', 'btnnext', 'btnhandoff', 'btnbypass', 'hide'].map(k => row.indexOf(`"${k}"`))
    expect(order.every((x, i) => x > 0 && (i === 0 || x > order[i - 1]))).toBe(true)
    for (const k of ['htsw', 'btngoals', 'btnagents', 'btnplan', 'btnsimple', 'btnpane']) expect(await ui.find({ key: k })).toBeUndefined()
    await ui.unmount()
  }
})

test('Run row: a live run shows its sentence on both surfaces; no run, no row', async ($, on) => {
  const w = band(on, { 'hudRun:sid-a': RUN() })
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'ping-personal', surface, component: 'AbovePrompt', props })
    expect(text(await ui.find({ key: 'run' }))).toContain('Big run invoice fixes: step 3 of 5 running, checked 3m ago.')
    await ui.unmount()
  }
  delete w.map['hudRun:sid-a']
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'AbovePrompt', props })
  expect(await ui.find({ key: 'run' })).toBeUndefined()
  await ui.unmount()
})

test('needs-you buttons: plain labels; a click fills the answer command in the prompt box, never over a draft', async ($, on) => {
  const w = band(on, { 'hudRun:sid-a': RUN({ needsOwner: NEEDS }) })
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'ping-personal', surface, component: 'AbovePrompt', props })
    expect(text(await ui.find({ key: 'run' }))).toContain('Needs you: The mail cap is reached.')
    const row = text(await ui.find({ key: 'choices' }))
    expect(row).toContain('Raise the mail cap to 10')
    expect(row).toContain('Skip that task')
    expect(row).not.toContain('T4')
    await ui.unmount()
  }
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'desktop', component: 'AbovePrompt', props })
  await ui.press({ key: 'choice0' })
  expect(w.fills).toEqual(['/ping-personal:personal-big-project answer docs/inv/autopilot raise-cap mail 10'])
  w.draft = 'half-typed steer'
  await ui.press({ key: 'choice1' })
  expect(w.fills).toHaveLength(1)
  expect(w.toasts.some(t => t.includes('draft'))).toBe(true)
  await ui.unmount()
})

test('session.start finds the live run under docs/*/autopilot and in worktrees; a closed run is skipped', async ($, on) => {
  const w = band(on, {}, {
    'D:/x/docs/old/autopilot/run-state.json': STATE({ closed: { at: ago(5), reason: 'done' } }),
    'D:/x/docs/old/autopilot/inputs.json': INPUTS,
    'D:/x/docs/older/autopilot/run-state.json': STATE({ lastTickAt: ago(20) }), // live too, but its tick is older: the newest wins
    'D:/x/docs/older/autopilot/inputs.json': INPUTS,
    'D:/x/.claude/worktrees/wt1/docs/inv/autopilot/run-state.json': STATE(),
    'D:/x/.claude/worktrees/wt1/docs/inv/autopilot/inputs.json': INPUTS,
  })
  on('session.start', () => ({ cwd: 'D:/x' }) as any)
  await $.session.start({ cwd: 'D:/x' } as any)
  expect((w.map['hudRun:sid-a'] as any)?.dir).toBe('.claude/worktrees/wt1/docs/inv/autopilot')
})

test('away summary: back after 2h, the Run row says how many steps finished; the next prompt resets it', async ($, on) => {
  const w = band(on, { 'hudRun:sid-a': RUN(), 'hudRunAt:sid-a': { ms: NOW - 120 * 60000, done: 1 } })
  on('prompt.submit', (_$: any, e: any) => ({ text: e.text }) as any)
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'AbovePrompt', props })
  expect(text(await ui.find({ key: 'run' }))).toContain('While you were away (2h00): 1 step finished.')
  await ui.unmount()
  await $.prompt.submit({ text: 'status?', wait: false } as any)
  expect(w.map['hudRunAt:sid-a']).toEqual({ ms: NOW, done: 2 })
})

test('Status pane: run card with plain step lines, subagents, and Goals and Plan buttons; Explain opens the Explanation pane', async ($, on) => {
  // Opening the pane lists the run folders again, so the run lives in the fake files, not only in the store.
  const w = band(on, { 'hudGoals:sid-a': [{ root: 'D:/x', path: 'docs/a/g1-audit-tracker.md' }] }, { 'D:/x/docs/a/g1-audit-tracker.md': '# g1',
    'D:/x/docs/inv/autopilot/run-state.json': STATE({ needsOwner: NEEDS }), 'D:/x/docs/inv/autopilot/inputs.json': INPUTS })
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'desktop', component: 'AbovePrompt', props })
  await ui.press({ key: 'btnstatus' })
  await ui.press({ key: 'btnexplain' })
  expect(w.opened).toEqual(['hud-status', 'hud-explain'])
  await ui.unmount()
  for (const surface of ['terminal', 'desktop'] as const) {
    const p = await $.ui.mount({ plugin: 'ping-personal', surface, component: 'Pane', requestId: 'hud-status', props: { viewport: { rows: 40, columns: 120 } } as any })
    const all = (await p.findAll({ type: 'Text' })).map((t: any) => String(t.text)).join(' / ')
    expect(all).toContain('Needs you: The mail cap is reached.')
    expect(all).toContain('Step 3 of 5: running')
    expect(all).not.toContain('s3-build')
    expect(all).toContain('no agents started in this session yet')
    for (const k of ['sgoals', 'splan', 'schoice0', 'sclose']) expect(await p.find({ key: k })).toBeDefined()
    await p.unmount()
  }
  const p = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'Pane', requestId: 'hud-status', props: { viewport: { rows: 40, columns: 120 } } as any })
  await p.press({ key: 'sgoals' })
  expect(w.opened).toContain('hud-goals')
  await p.press({ key: 'splan' })
  expect(w.runs[0]?.command).toBe('html-plan:html-plan')
  await p.unmount()
})

test('Keep warm: a button at the end of the Branch row near cache expiry with 100K+ context; it fills a one-line prompt', async ($, on) => {
  const hud = { model: 'Opus', ctxPct: 40, ctxTok: 150000, ctxDeltaTok: 0, ctxSpark: [], samples: [], turnActive: false, usage: { rateLimits: [] } }
  const w = band(on, { 'hud:sid-a': hud, 'hudStep:sid-a': { cacheHitPct: 90, tMs: NOW - 52 * 60000 } })
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ plugin: 'ping-personal', surface, component: 'AbovePrompt', props })
    expect(text(await ui.find({ key: 'cwd' }))).toContain('keepwarm')
    await ui.unmount()
  }
  const ui = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'AbovePrompt', props })
  await ui.press({ key: 'keepwarm' })
  expect(w.fills).toEqual(['Keep-warm ping: reply with the single word ok and do nothing else.'])
  await ui.unmount()
  w.map['hudStep:sid-a'] = { cacheHitPct: 90, tMs: NOW - 20 * 60000 }
  const later = await $.ui.mount({ plugin: 'ping-personal', surface: 'terminal', component: 'AbovePrompt', props })
  expect(await later.find({ key: 'keepwarm' })).toBeUndefined()
  await later.unmount()
})

test('turn.step records when the step ended, for the cache clock', async ($, on) => {
  const w = band(on, {})
  on('turn.step', async function* () { return { answer: '', toolUses: [], usage: { cache_read_input_tokens: 90, input_tokens: 10 } } } as any)
  const it: any = $.turn.step({ model: 'opus', effort: 'high' } as any)
  if (it && typeof it[Symbol.asyncIterator] === 'function') { for await (const _ of it) { /* drain */ } } else await it
  expect(w.map['hudStep:sid-a']).toMatchObject({ thinking: 'high', tMs: NOW, cacheHitPct: 90 })
})
