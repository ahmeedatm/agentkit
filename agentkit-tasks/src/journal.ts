// Reading of agentkit's neutral log: ~/.local/state/agentkit/tasks/<session>.json.
// Format (written by task_log.py): {"v":1,"calls":n,"updated":<seconds>,"tasks":[{"id","subject","status","blocked"?}]}.
import { mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'

import type { Status, Task } from './protocol'

const STATUSES: readonly Status[] = ['pending', 'in_progress', 'completed', 'cancelled']
const MAX_TASKS = 500
const MAX_SUBJECT = 300
const STEP_NUMBER = /^(\d+(?:\.\d+)*)[.)]?\s/

/** agentkit's state folder: the same computation as `native_list.state()` (without its `tasks` subfolder). */
export function stateDir(): string {
  return join(process.env.XDG_STATE_HOME || join(homedir(), '.local', 'state'), 'agentkit')
}

/** The heartbeat file the agent's built-in panel reads to step aside. */
export function markerFile(): string {
  return join(stateDir(), 'agentkit-tasks-active')
}

/** Same sanitizing as `native_list.identifier()`: a session's file name. */
export function identifier(session: string): string {
  return session.replace(/[^A-Za-z0-9._-]/g, '_')
}

export function writeHeartbeat(now: number): void {
  mkdirSync(stateDir(), { recursive: true })
  writeFileSync(markerFile(), JSON.stringify({ pid: process.pid, ts: now }))
}

/** Step number as segments ("2.1" -> [2, 1]), null if the subject has none. */
function stepNumber(subject: string): number[] | null {
  const m = STEP_NUMBER.exec(subject)
  return m ? m[1].split('.').map(Number) : null
}

function compareSteps(a: number[], b: number[]): number {
  for (let i = 0; i < Math.min(a.length, b.length); i += 1) {
    if (a[i] !== b[i]) return a[i] - b[i]
  }
  return a.length - b.length
}

/** The tasks ordered by number ("2." then "2.1"), unnumbered ones after them in log order. */
export function arrange(tasks: Task[]): Task[] {
  const rank = tasks.map((task, i) => ({ task, n: stepNumber(task.subject), i }))
  rank.sort((x, y) => {
    if (x.n && y.n) return compareSteps(x.n, y.n) || x.i - y.i
    if (x.n) return -1
    if (y.n) return 1
    return x.i - y.i
  })
  return rank.map(({ task, n }) => ({ ...task, depth: n ? n.length - 1 : 0 }))
}

export interface Journal {
  tasks: Task[]
  /** Last modification date of the file, ms. */
  modified: number
}

/** A session's log, or null if it is missing or unreadable (never an exception: the panel stays empty). */
export function readLog(session: string): Journal | null {
  const id = identifier(session)
  if (!id) return null
  const path = join(stateDir(), 'tasks', `${id}.json`)
  try {
    const raw: unknown = JSON.parse(readFileSync(path, 'utf8'))
    const list = (raw as { tasks?: unknown } | null)?.tasks
    if (!Array.isArray(list)) return null
    const tasks: Task[] = []
    for (const t of list.slice(0, MAX_TASKS)) {
      if (!t || typeof t !== 'object') continue
      const { id: tid, subject, status, blocked } = t as Record<string, unknown>
      if (typeof subject !== 'string') continue
      tasks.push({
        id: String(tid ?? tasks.length + 1),
        subject: subject.slice(0, MAX_SUBJECT),
        status: STATUSES.includes(status as Status) ? (status as Status) : 'pending',
        ...(typeof blocked === 'string' && blocked.trim() ? { blocked: blocked.trim().slice(0, MAX_SUBJECT) } : {}),
        depth: 0
      })
    }
    return { tasks: arrange(tasks), modified: statSync(path).mtimeMs }
  } catch {
    return null
  }
}

/** Among these sessions, the one whose log was modified last; null if none has a log. */
export function mostRecent(sessions: string[]): { session: string; journal: Journal } | null {
  let best: { session: string; journal: Journal } | null = null
  for (const session of new Set(sessions)) {
    const journal = readLog(session)
    if (journal && (!best || journal.modified > best.journal.modified)) best = { session, journal }
  }
  return best
}

/** Useful for diagnostics: how many logs the folder holds. */
export function countLogs(): number {
  try {
    return readdirSync(join(stateDir(), 'tasks')).filter((f) => f.endsWith('.json')).length
  } catch {
    return 0
  }
}
