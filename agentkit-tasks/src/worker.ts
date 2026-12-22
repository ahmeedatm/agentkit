// The worker: reads the task log of the displayed workspace's session and pushes it to the panels.
// It never picks a log at random: without a known session in the displayed workspace, the list is empty.
import type { OrcaWorkerApi } from 'orca/worker'

import { writeHeartbeat, mostRecent } from './journal'
import type { TaskView } from './protocol'

const REFRESH_MS = 3000
const HEARTBEAT_MS = 60_000

let ticker: ReturnType<typeof setInterval> | undefined

export default function activate(orca: OrcaWorkerApi): void {
  let lastKey = ''
  let heartbeatAt = 0

  const heartbeat = (): void => {
    const t = Date.now()
    if (t - heartbeatAt < HEARTBEAT_MS) return
    try {
      writeHeartbeat(t)
      heartbeatAt = t
    } catch (e) {
      orca.log(`heartbeat not written: ${String(e)}`)
    }
  }

  async function read(workspaceId?: string): Promise<TaskView> {
    let ws: string | null = workspaceId ?? null
    if (!ws) {
      const ctx = await orca.host.call('workspace.readContext')
      ws = ctx?.workspaceId ?? null
    }
    const { agents } = await orca.host.call('agents.list', workspaceId ? { workspaceId } : undefined)
    const withSession = agents.filter((a) => typeof a.sessionId === 'string' && a.sessionId !== '')
    const chosen = mostRecent(withSession.map((a) => a.sessionId as string))
    if (!chosen) {
      return { workspaceId: ws, agent: null, session: null, choice: 'none_found', updated: null, tasks: [], finished: 0 }
    }
    const agent = withSession.find((a) => a.sessionId === chosen.session)?.agent ?? null
    const { tasks, modified } = chosen.journal
    return {
      workspaceId: ws,
      agent,
      session: chosen.session,
      choice: 'session',
      updated: modified,
      tasks,
      finished: tasks.filter((t) => t.status === 'completed').length
    }
  }

  async function refresh(): Promise<void> {
    try {
      heartbeat()
      const list = await read()
      const key = JSON.stringify(list)
      if (key !== lastKey) {
        lastKey = key
        orca.panels.post('tasks.changed', list)
      }
    } catch (e) {
      orca.log(`refresh: ${String(e)}`)
    }
  }

  orca.panels.handle('tasks.list', async (entry) => {
    heartbeat()
    return read(entry?.workspaceId)
  })

  // On top of the timer: an agent that just finished a tool call may have changed the list.
  orca.hooks.on('agent.tool.after', () => {
    void refresh()
  })

  heartbeat()
  ticker = setInterval(() => void refresh(), REFRESH_MS)
  // A test failing before deactivate must not keep Node alive; Orca keeps the worker through its channel.
  ticker.unref()
}

export function deactivate(): void {
  clearInterval(ticker)
  ticker = undefined
}
