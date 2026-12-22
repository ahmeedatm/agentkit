/** Active time and tokens: `fresh` = uncached input + cache write + output; `reread` = cache read. */
export type Measurement = { ms: number; fresh: number; reread: number }

export type Task = {
  id: string
  subject: string
  status: 'pending' | 'in_progress' | 'completed'
  isBlocked: boolean
  measurement: Measurement
}

export type State = {
  session: string
  tasks: Task[]
  /** Last task set to in progress: it receives the time and the tokens. */
  active: string | null
  outside: Measurement
  /** Time of the last counted event, in ms. */
  lastAt: number
  /** True while Claude is working; waiting for the user is not counted. */
  isInTurn: boolean
}

declare module 'claude-code' {
  interface PluginState {
    'agentkit': { state: Shaped<State>; now: number }
  }
}
