// `orca plugin check` renders the panel once per scenario; the worker reads the state folder below.
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { defineCheck } from 'orca/testing'

const folder = mkdtempSync(join(tmpdir(), 'agentkit-tasks-check-'))
mkdirSync(join(folder, 'agentkit', 'tasks'), { recursive: true })
process.env.XDG_STATE_HOME = folder
const tasks = [
  { id: '1', subject: '1. Read the code', status: 'completed' },
  { id: '2', subject: '2. Write the worker', status: 'in_progress' },
  { id: '3', subject: '2.1 Test log reading', status: 'pending' },
  { id: '4', subject: '2.2 Wire up the panel', status: 'pending', blocked: 'waiting for the decision on placement' },
  { id: '5', subject: '3. Ship', status: 'pending' }
]
writeFileSync(join(folder, 'agentkit', 'tasks', 'ses_demo.json'), JSON.stringify({ v: 1, calls: 5, updated: Date.now() / 1000, tasks }))

const context = { workspaceId: 'ws-1', branch: 'main', displayName: 'demo', terminals: [] }

export default defineCheck({
  withoutAgent: { results: { 'workspace.readContext': context, 'agents.list': { agents: [] } } },
  withLog: {
    results: {
      'workspace.readContext': context,
      'agents.list': { agents: [{ terminalId: 't1', title: null, agent: 'opencode', state: 'working', stateStartedAt: Date.now(), sessionId: 'ses_demo' }] }
    }
  }
})
