// The panel <-> worker contract, declared once: src/panel.tsx, src/worker.ts and src/journal.ts read it.
export {}

export type Status = 'pending' | 'in_progress' | 'completed' | 'cancelled'

export interface Task {
  id: string
  /** The subject as the agent wrote it, number included ("2.1 Test"). */
  subject: string
  status: Status
  /** Blocking reason; absent if the task is not blocked. */
  blocked?: string
  /** 0 for "2.", 1 for "2.1", etc.; 0 without a number. */
  depth: number
}

export interface TaskView {
  /** The displayed workspace; null if none has focus. */
  workspaceId: string | null
  /** The agent whose log is shown ("opencode", "grok"…), null without a log. */
  agent: string | null
  /** Session whose log is shown; null without a log. */
  session: string | null
  /** "session": log of a session of the displayed workspace; "none_found": none of its sessions has a log. */
  choice: 'session' | 'none_found'
  /** Last write of the log, ms; null without a log. */
  updated: number | null
  tasks: Task[]
  /** Finished tasks (completed): the k of "k/N". */
  finished: number
}

declare module 'orca' {
  interface PluginRequests {
    /** The task list of the agent in the displayed workspace (or in `workspaceId`). */
    'tasks.list': { input: { workspaceId?: string } | undefined; output: TaskView }
  }
  interface PluginPanelEvents {
    /** Posted to every open panel when the list changes. */
    'tasks.changed': TaskView
  }
}
