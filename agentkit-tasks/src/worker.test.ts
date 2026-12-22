// Runs activate(orca) on a fake host, with a real state folder in a temporary directory.
import { mkdirSync, mkdtempSync, readFileSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { assert, mockHost, mountWorker, test } from 'orca/testing'
import * as main from './worker'

function state(): string {
  const folder = mkdtempSync(join(tmpdir(), 'agentkit-tasks-'))
  process.env.XDG_STATE_HOME = folder
  mkdirSync(join(folder, 'agentkit', 'tasks'), { recursive: true })
  return join(folder, 'agentkit')
}

function journal(root: string, session: string, tasks: unknown[], date = Date.now()): void {
  const path = join(root, 'tasks', `${session}.json`)
  writeFileSync(path, JSON.stringify({ v: 1, calls: 1, updated: date / 1000, tasks }))
  utimesSync(path, date / 1000, date / 1000)
}

const t = (id: string, subject: string, status = 'pending', blocked?: string) => ({ id, subject, status, ...(blocked ? { blocked } : {}) })

function host(agents: unknown[]) {
  return mockHost({
    results: { 'workspace.readContext': { workspaceId: 'ws-1', branch: 'main', displayName: 'ws', terminals: [] }, 'agents.list': { agents } }
  })
}

test('shows the log of the workspace session, ordered by number, with the block and the k/N', async () => {
  const root = state()
  journal(root, 'ses_a', [t('1', '3. Ship'), t('2', '2.1 Test', 'in_progress'), t('3', '2. Code', 'completed'), t('4', '1. Read', 'completed', ''), t('5', '2.2 Proofread', 'pending', 'waiting for CI')])
  // A more recent log, but from a session that is not in this workspace: never shown.
  journal(root, 'session_elsewhere', [t('1', 'Other')], Date.now() + 60_000)
  const worker = await mountWorker(main, { host: host([{ terminalId: 'x', title: null, agent: 'opencode', state: 'working', stateStartedAt: 1, sessionId: 'ses_a' }]) })
  const l = await worker.request('tasks.list')
  assert.equal(l.choice, 'session')
  assert.equal(l.agent, 'opencode')
  assert.equal(l.workspaceId, 'ws-1')
  assert.deepEqual(l.tasks.map((x) => [x.subject, x.depth]), [['1. Read', 0], ['2. Code', 0], ['2.1 Test', 1], ['2.2 Proofread', 1], ['3. Ship', 0]])
  assert.equal(l.tasks.find((x) => x.id === '5')?.blocked, 'waiting for CI')
  assert.equal(l.tasks.find((x) => x.id === '4')?.blocked, undefined)
  assert.equal(l.finished, 2)
  await worker.deactivate()
})

test('several sessions in the workspace: the most recently modified log', async () => {
  const root = state()
  journal(root, 'ses_old', [t('1', 'old_file')], Date.now() - 600_000)
  journal(root, 'ses_fresh', [t('1', 'fresh')], Date.now() - 1000)
  const agents = ['ses_old', 'ses_fresh'].map((sessionId) => ({ terminalId: sessionId, title: null, agent: 'opencode', state: 'done', stateStartedAt: 1, sessionId }))
  const worker = await mountWorker(main, { host: host(agents) })
  assert.equal((await worker.request('tasks.list')).tasks[0]?.subject, 'fresh')
  await worker.deactivate()
})

test('without a log for the workspace sessions, the list is empty and does not take another workspace’s', async () => {
  const root = state()
  journal(root, 'session_elsewhere', [t('1', 'Other')])
  const withoutSession = host([{ terminalId: 'x', title: null, agent: 'grok', state: 'working', stateStartedAt: 1, sessionId: null }])
  const worker = await mountWorker(main, { host: withoutSession })
  const l = await worker.request('tasks.list')
  assert.equal(l.choice, 'none_found')
  assert.deepEqual(l.tasks, [])
  await worker.deactivate()
})

test('an unreadable log gives an empty list, not an error', async () => {
  const root = state()
  writeFileSync(join(root, 'tasks', 'ses_a.json'), '{not json')
  const worker = await mountWorker(main, { host: host([{ terminalId: 'x', title: null, agent: 'opencode', state: 'done', stateStartedAt: 1, sessionId: 'ses_a' }]) })
  assert.equal((await worker.request('tasks.list')).choice, 'none_found')
  await worker.deactivate()
})

test('at startup, writes the heartbeat file the agent’s built-in panel reads', async () => {
  const root = state()
  const before = Date.now()
  const worker = await mountWorker(main, { host: host([]) })
  const heartbeat = JSON.parse(readFileSync(join(root, 'agentkit-tasks-active'), 'utf8'))
  assert.equal(heartbeat.pid, process.pid)
  assert.ok(heartbeat.ts >= before)
  await worker.deactivate()
})

test('a finished tool call pushes the list to the panels, only once if nothing changed', async () => {
  const root = state()
  journal(root, 'ses_a', [t('1', '1. Read', 'in_progress')])
  const worker = await mountWorker(main, { host: host([{ terminalId: 'x', title: null, agent: 'opencode', state: 'working', stateStartedAt: 1, sessionId: 'ses_a' }]), hooks: ['agent.tool.after'] })
  const event = { agent: 'opencode', workspaceId: 'ws-1', tool: 'todo_write', input: {} }
  await worker.hooks.fire('agent.tool.after', event)
  await worker.hooks.fire('agent.tool.after', event)
  journal(root, 'ses_a', [t('1', '1. Read', 'completed')])
  await worker.hooks.fire('agent.tool.after', event)
  const posts = worker.posts.filter((p) => p.event === 'tasks.changed')
  assert.equal(posts.length, 2)
  assert.equal((posts[1]?.payload as { finished: number }).finished, 1)
  await worker.deactivate()
})
