import { expect, test } from 'claude-code/testing'

import { apply_event, formatCount, formatDuration, arrange, replay, title, empty } from './counter'

const usage = { input_tokens: 10, output_tokens: 20, cache_read_input_tokens: 1000, cache_creation_input_tokens: 70 }
const create = (id: string, subject: string) => ({ type: 'create', id, subject }) as const
const status = (id: string, s: string) => ({ type: 'update', id, status: s }) as const

test('time goes to the active task, not to the wait between two turns', () => {
  let x = apply_event(empty('s'), { type: 'turn', isStart: true }, 1000)
  x = apply_event(x, create('1', 'a'), 2000)
  x = apply_event(x, status('1', 'in_progress'), 3000)
  x = apply_event(x, { type: 'turn', isStart: false }, 8000)
  x = apply_event(x, { type: 'turn', isStart: true }, 100_000)
  x = apply_event(x, status('1', 'completed'), 101_000)
  expect(x.tasks[0]?.measurement.ms).toBe(6000)
  expect(x.outside.ms).toBe(2000)
  expect(x.active).toBe(null)
})

test('tokens go to the given task, otherwise outside tasks; a deleted task gives its own back', () => {
  let x = apply_event(empty('s'), create('1', 'a'), 1)
  x = apply_event(x, { type: 'usage', task: '1', usage }, 2)
  x = apply_event(x, { type: 'usage', task: null, usage }, 3)
  expect(x.tasks[0]?.measurement.fresh).toBe(100)
  expect(x.outside.reread).toBe(1000)
  x = apply_event(x, status('1', 'deleted'), 4)
  expect(x.tasks.length).toBe(0)
  expect(x.outside.fresh).toBe(200)
})

test('sub-steps sit under their parent, which adds them up', () => {
  let x = empty('s')
  for (const [id, s] of [['1', '1. Read'], ['2', '2. Code'], ['3', '3. Ship'], ['4', '2.1 Test']] as const) {
    x = apply_event(x, create(id, s), 1)
  }
  x = apply_event(x, { type: 'usage', task: '4', usage }, 2)
  const r = arrange(x.tasks)
  expect(r.map(y => `${y.depth}${y.task.id}`).join(' ')).toBe('01 02 14 03')
  expect(r[1]?.total.fresh).toBe(100)
})

test('resume counts a response only once, subagents included', () => {
  const l = (o: object) => JSON.stringify(o)
  const t = (s: number) => new Date(s * 1000).toISOString()
  const response = (id: string, s: number, content: object[]) =>
    l({ type: 'assistant', timestamp: t(s), message: { id, usage, content } })
  const toolReply = (id: string, s: number, toolUseResult: object) =>
    l({ type: 'user', timestamp: t(s), toolUseResult, message: { content: [{ type: 'tool_result', tool_use_id: id }] } })
  const principal = [
    l({ type: 'user', timestamp: t(1), message: { content: 'go' } }),
    response('m1', 2, [{ type: 'text', text: 'x' }]),
    response('m1', 2, [{ type: 'tool_use', id: 'u1', name: 'TaskCreate', input: { subject: 'a' } }]),
    toolReply('u1', 3, { task: { id: '1', subject: 'a' } }),
    response('m2', 4, [{ type: 'tool_use', id: 'u2', name: 'TaskUpdate', input: { taskId: '1', status: 'in_progress' } }]),
    toolReply('u2', 5, { success: true }),
    response('m3', 9, [{ type: 'text', text: 'finished' }]),
    l({ type: 'system', subtype: 'turn_duration', timestamp: t(10) }),
  ].join('\n')
  const x = replay('s', principal, [response('a1', 7, [])])
  expect(x.tasks[0]?.measurement.fresh).toBe(200)
  expect(x.tasks[0]?.measurement.ms).toBe(5000)
  expect(x.outside.fresh).toBe(200)
})

test('durations and numbers read naturally', () => {
  expect(formatDuration(42_000)).toBe('42 s')
  expect(formatDuration(64_000)).toBe('1 min 04')
  expect(formatDuration(192_000)).toBe('3 min 12')
  expect(formatDuration(624_000)).toBe('10 min 24')
  expect(formatDuration(3_840_000)).toBe('1 h 04')
  expect(formatCount(950)).toBe('950')
  expect(formatCount(1234)).toBe('1.2k')
  expect(formatCount(48_000)).toBe('48k')
  expect(formatCount(1_250_000)).toBe('1.3M')
})

test('the title loses its step number, not a number that is part of the text', () => {
  expect(title('2. Code')).toBe('Code')
  expect(title('2.1 Test')).toBe('Test')
  expect(title('3 tests to write')).toBe('3 tests to write')
})

test('the panel shows a task created by a real call', async ($, on) => {
  on('tool.call', { tool: 'TaskCreate' }, () => ({ result: { task: { id: '1', subject: '1. Read the code' } } }))
  on('clock.now', () => ({ value: 1000 }))
  await $.tool.call({ tool: 'TaskCreate', subject: '1. Read the code', description: 'x' })
  const ui = await $.ui.mount({
    plugin: 'agentkit',
    component: 'Pane',
    requestId: 'tasks',
    surface: 'terminal',
    props: { title: 'Tasks', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
  })
  expect((await ui.find({ type: 'Text', text: /Read the code/ }))?.text).toBe('Read the code')
  expect(await ui.find({ type: 'Text', text: /^Tasks 0\/1$/ })).toBeDefined()
  await ui.unmount()
})

test('a duration of 10 min or more stays apart from the title and aligned under "time"', async ($, on) => {
  let t = 1000
  on('clock.now', () => ({ value: t }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('tool.call', { tool: 'TaskCreate' }, () => ({ result: { task: { id: '1', subject: 'Read' } } }))
  on('tool.call', { tool: 'TaskUpdate' }, () => ({ result: { success: true } }))
  await $.tool.call({ tool: 'TaskCreate', subject: 'Read', description: 'x' })
  await $.tool.call({ tool: 'TaskUpdate', taskId: '1', status: 'in_progress' })
  await $.turn.start({ text: 'go', turnId: 't1' })
  t += 624_000
  await $.tool.call({ tool: 'TaskUpdate', taskId: '1', status: 'completed' })
  const ui = await $.ui.mount({
    plugin: 'agentkit',
    component: 'Pane',
    requestId: 'tasks',
    surface: 'terminal',
    props: { title: 'Tasks', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
  })
  expect((await ui.find({ type: 'Text', text: /time/ }))?.text).toBe('      time  tokens')
  expect((await ui.find({ type: 'Text', text: /10 min/ }))?.text).toBe(' 10 min 24       0')
  await ui.unmount()
})

test('with no task and no measurement, the panel fits on one line', async $ => {
  const ui = await $.ui.mount({
    plugin: 'agentkit',
    component: 'Pane',
    requestId: 'tasks',
    surface: 'terminal',
    props: { title: 'Tasks', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
  })
  expect((await ui.find({ type: 'Text', text: /No tasks/ }))?.text).toBe('No tasks')
  expect(await ui.find({ type: 'Text', text: /Total/ })).toBeUndefined()
  await ui.unmount()
})

test('the panel opens without a background, at startup as with /task-panel', async ($, on) => {
  const openings: Array<{ id?: string; backgroundColor?: unknown; columns?: number; title?: string }> = []
  on('command.register', () => ({ value: { command: 'task-panel' } }))
  on('ui.open', (_, e) => {
    openings.push(e)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.id', () => ({ value: 's' }))
  on('session.info', () => ({ value: { transcriptPath: '' } }))
  on('clock.every', () => ({ value: { id: 'c' } }))

  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'task-panel' })

  expect(openings.length).toBe(2)
  for (const o of openings) {
    expect(o.backgroundColor).toBe('transparent')
    expect(o.columns).toBe(52)
    expect(o.title).toBe('Tasks')
  }
})

// Starts a session with these environment variables and this heartbeat file (null: file absent); returns the panel openings.
const NOW = 1_800_000_000_000
const underOrca = { ORCA_PANE_KEY: 'p', XDG_STATE_HOME: '/state' }
const beacon = (ageMs: number) => JSON.stringify({ pid: 1, ts: NOW - ageMs })

const start = (env: Record<string, string>, content: string | null) => async ($: any, on: any) => {
  const openings: string[] = []
  on('env.get', (_: unknown, e: { name: string }) => ({ value: env[e.name] }))
  on('fs.read', (_: unknown, e: { path: string }) => {
    if (content === null || e.path !== '/state/agentkit/agentkit-tasks-active') {
      throw new Error('absent')
    }

    return { value: content }
  })
  on('clock.now', () => ({ value: NOW }))
  on('command.register', () => ({ value: { command: 'task-panel' } }))
  on('ui.open', (_: unknown, e: { id: string }) => {
    openings.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('session.id', () => ({ value: 's' }))
  on('session.info', () => ({ value: { transcriptPath: '' } }))
  on('clock.every', () => ({ value: { id: 'c' } }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  return { openings, command: () => $.command.run({ command: 'task-panel' }) }
}

test('under Orca, with a recent plugin heartbeat, the panel does not open by itself; /task-panel still opens it', async ($, on) => {
  const { openings, command } = await start(underOrca, beacon(60_000))($, on)
  expect(openings).toEqual([])
  await command()
  expect(openings).toEqual(['tasks'])
})

for (const [name, env, content] of [
  ['heartbeat older than 10 min', underOrca, beacon(11 * 60_000)],
  ['heartbeat absent', underOrca, null],
  ['heartbeat unreadable', underOrca, 'not json'],
  ['outside Orca (no ORCA_ variable)', { XDG_STATE_HOME: '/state' }, beacon(60_000)],
] as const) {
  test(`the panel opens by itself: ${name}`, async ($, on) => {
    expect((await start(env, content)($, on)).openings).toEqual(['tasks'])
  })
}
