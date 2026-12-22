// Mounts the panel on a fake worker: what it draws for a log, a block, a workspace without tasks.
import { assert, mockHost, mount, test } from 'orca/testing'
import * as panel from './panel'
import type { TaskView } from './protocol'

const taskView = (tasks: TaskView['tasks'], finished: number): TaskView => ({
  workspaceId: 'ws', agent: 'opencode', session: 'ses_a', choice: 'session', updated: Date.now(), tasks, finished
})

test('shows k/N, the sub-steps and the blocked task highlighted', async () => {
  const l = taskView([
    { id: '1', subject: '1. Read', status: 'completed', depth: 0 },
    { id: '2', subject: '2. Code', status: 'in_progress', depth: 0 },
    { id: '3', subject: '2.1 Test', status: 'pending', depth: 1, blocked: 'waiting for CI' }
  ], 1)
  const view = await mount(panel, { host: mockHost({ requests: { 'tasks.list': () => l } }) })
  assert.ok(view.find({ text: '1/3' }))
  assert.ok(view.find({ text: '2.1 Test' }))
  assert.ok(view.find({ text: 'blocked' }))
  assert.ok(view.summary().includes('Callout warning "Blocked: waiting for CI"'))
  assert.deepEqual(view.errors, [])
  // The worker pushes a change: the counter follows.
  await view.post('tasks.changed', taskView(l.tasks.map((x) => ({ ...x, status: 'completed' as const, blocked: undefined })), 3))
  assert.ok(view.find({ text: '3/3' }))
  await view.unmount()
})

test('without a log, says why instead of staying blank', async () => {
  const empty: TaskView = { workspaceId: null, agent: null, session: null, choice: 'none_found', updated: null, tasks: [], finished: 0 }
  const view = await mount(panel, { host: mockHost({ requests: { 'tasks.list': () => empty } }) })
  assert.ok(view.summary().includes('EmptyState "No tasks"'))
  assert.deepEqual(view.errors, [])
  await view.unmount()
})
