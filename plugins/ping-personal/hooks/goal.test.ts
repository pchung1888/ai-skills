import { test, expect } from 'claude-code/testing'
import { parseGoal, activity } from './hud-data'

// Column words copied from docs/mod/ping-hud-audit-tracker.md.
const row = (n: number, title: string, status: string) => `| ${n} | ASK:x | ${title} | ${status} | -- | -- |`
const tracker = (rows: string[]) => [
  '# t', '', '## Phase Status', '', 'Source column legal values:', '',
  '| Phase | Source | Title | Status | Commit | Subagent |', '|---|---|---|---|---|---|', ...rows, '', '## Cost Log',
].join('\n')
const seven = tracker([
  row(0, 'Build-start checks', 'OK Done'), row(1, 'Mod skeleton', 'OK Done'), row(2, 'Pure rule functions (TDD)', 'OK Done'),
  row(3, 'Data layer + snapshot', 'Pending'), row(4, 'Terminal render', 'Pending'), row(5, 'Desktop render', 'Pending'), row(6, 'Now row', 'Pending'),
])

test('7-row table, 3 done -> 3/7, step is first not-done title', () => {
  expect(parseGoal(seven, 'ping-hud')).toEqual({ slug: 'ping-hud', done: 3, total: 7, step: 'Data layer + snapshot', phase: '3', blocked: false })
})

test('0-based, out of order: phase is the first unfinished row own number, BLOCKED kept', () => {
  const t = tracker([row(0, 'A', 'OK Done'), row(1, 'B', 'OK Done'), row(2, 'C', 'BLOCKED Blocked'), row(3, 'D', 'OK Done'), row(4, 'E', 'Pending')])
  expect(parseGoal(t, 'g')).toEqual({ slug: 'g', done: 3, total: 5, step: 'C', phase: '2', blocked: true })
})

test('malformed table -> null, no throw', () => {
  expect(parseGoal('no table here', 's')).toBe(null)
  expect(parseGoal('## Phase Status\n| a | b |\n|---|---|\n| 1 | 2 |', 's')).toBe(null)
  expect(parseGoal(tracker([]), 's')).toBe(null)
})

test('activity: tool name + short arg, workflow agent, idle', () => {
  expect(activity({ tool: 'Bash', command: 'npm test' })).toBe('Running Bash (npm test)')
  expect(activity({ tool: 'Read', file_path: 'D:/a/b/hud-data.ts' })).toBe('Running Read (hud-data.ts)')
  expect(activity(undefined)).toBe('idle')
  expect(activity({ tool: 'Agent', description: 'review', workflow: { runId: 'wf_1', agentIndex: 4 } })).toBe('Workflow agent 4 (review)')
  expect(activity({ tool: 'Bash', command: 'x'.repeat(80) }).length).toBeLessThan(50)
})

