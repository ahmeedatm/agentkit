import type { State, Measurement, Task } from '../types'

export type Usage = {
  input_tokens?: number
  output_tokens?: number
  cache_read_input_tokens?: number
  cache_creation_input_tokens?: number
}

export type Event =
  | { type: 'turn'; isStart: boolean }
  | { type: 'create'; id: string; subject: string }
  | { type: 'update'; id: string; status?: string; subject?: string; blocked?: unknown }
  | { type: 'usage'; task: string | null; usage: Usage }

const ZERO: Measurement = { ms: 0, fresh: 0, reread: 0 }

export const empty = (session: string): State => ({
  session,
  tasks: [],
  active: null,
  outside: ZERO,
  lastAt: 0,
  isInTurn: false,
})

export const sum = (a: Measurement, b: Measurement): Measurement => ({
  ms: a.ms + b.ms,
  fresh: a.fresh + b.fresh,
  reread: a.reread + b.reread,
})

const addTo = (state: State, id: string | null, m: Measurement): State =>
  id !== null && state.tasks.some(t => t.id === id)
    ? { ...state, tasks: state.tasks.map(t => (t.id === id ? { ...t, measurement: sum(t.measurement, m) } : t)) }
    : { ...state, outside: sum(state.outside, m) }

/** The time elapsed since the last event goes to the active task, only during a turn. */
export const advance = (state: State, t: number): State => {
  const ms = state.isInTurn && state.lastAt > 0 ? Math.max(0, t - state.lastAt) : 0

  return { ...(ms > 0 ? addTo(state, state.active, { ...ZERO, ms }) : state), lastAt: Math.max(t, state.lastAt) }
}

const applyUpdate = (state: State, e: Extract<Event, { type: 'update' }>): State => {
  const target = state.tasks.find(t => t.id === e.id)

  if (target === undefined) {
    return state
  }

  const remainder = state.tasks.filter(t => t.id !== e.id)
  const other = [...remainder].reverse().find(t => t.status === 'in_progress')?.id ?? null
  const following = state.active === e.id ? other : state.active

  if (e.status === 'deleted') {
    return { ...state, tasks: remainder, active: following, outside: sum(state.outside, target.measurement) }
  }

  const is_fresh: Task = {
    ...target,
    subject: e.subject ?? target.subject,
    status: (e.status as Task['status'] | undefined) ?? target.status,
    isBlocked: e.blocked === undefined ? target.isBlocked : Boolean(e.blocked),
  }

  return {
    ...state,
    tasks: state.tasks.map(t => (t.id === e.id ? is_fresh : t)),
    active: e.status === 'in_progress' ? e.id : e.status === undefined ? state.active : following,
  }
}

export const apply_event = (before: State, e: Event, t: number): State => {
  const state = advance(before, t)

  switch (e.type) {
    case 'turn':
      return { ...state, isInTurn: e.isStart }
    case 'create':
      return state.tasks.some(x => x.id === e.id)
        ? state
        : {
            ...state,
            tasks: [
              ...state.tasks,
              { id: e.id, subject: e.subject, status: 'pending', isBlocked: false, measurement: ZERO },
            ],
          }
    case 'update':
      return applyUpdate(state, e)
    case 'usage':
      return addTo(state, e.task, measure(e.usage))
  }
}

export const measure = (u: Usage): Measurement => ({
  ms: 0,
  fresh: (u.input_tokens ?? 0) + (u.cache_creation_input_tokens ?? 0) + (u.output_tokens ?? 0),
  reread: u.cache_read_input_tokens ?? 0,
})

// --- Resume: redo the count from the transcripts ---

type TranscriptRow = {
  type?: string
  subtype?: string
  timestamp?: string
  isSidechain?: boolean
  toolUseResult?: unknown
  message?: {
    id?: string
    stop_reason?: string | null
    usage?: Usage
    content?: string | { type?: string; text?: string; id?: string; tool_use_id?: string; name?: string; input?: Record<string, unknown> }[]
  }
}

const read = (line: string): TranscriptRow | null => {
  try {
    return JSON.parse(line) as TranscriptRow
  } catch {
    return null
  }
}

const isRelevant = (l: string): boolean =>
  l.includes('"type":"assistant"') || l.includes('"type":"user"') || l.includes('"turn_duration"')

export const replay = (session: string, mainText: string, agents: readonly string[]): State => {
  let state = empty(session)
  const usages = new Map<string, { task: string | null; usage: Usage }>()
  const calls = new Map<string, { name: string; entry: Record<string, unknown> }>()
  const timeline: { t: number; active: string | null }[] = []

  for (const raw of mainText.split('\n')) {
    const l = isRelevant(raw) ? read(raw) : null
    const t = Date.parse(l?.timestamp ?? '')

    if (l === null || Number.isNaN(t) || l.isSidechain === true) {
      continue
    }

    const content = l.message?.content
    const blocks = Array.isArray(content) ? content : []

    if (l.type === 'system') {
      state = apply_event(state, { type: 'turn', isStart: false }, t)
      continue
    }

    if (l.type === 'assistant') {
      state = advance(state, t)
      const id = l.message?.id

      if (id !== undefined && l.message?.usage !== undefined) {
        usages.set(id, { task: usages.get(id)?.task ?? state.active, usage: l.message.usage })
      }

      for (const b of blocks) {
        if (b.type === 'tool_use' && b.id !== undefined && (b.name === 'TaskCreate' || b.name === 'TaskUpdate')) {
          calls.set(b.id, { name: b.name, entry: b.input ?? {} })
        }
      }

      continue
    }

    const result = blocks.find(b => b.type === 'tool_result')

    if (result === undefined) {
      const text = typeof content === 'string' ? content : (blocks[0]?.text ?? '')
      state = apply_event(state, { type: 'turn', isStart: !text.startsWith('[Request interrupted') }, t)
      continue
    }

    const call = calls.get(result.tool_use_id ?? '')
    const e = call === undefined ? null : fromCall(call.name, call.entry, l.toolUseResult)
    state = e === null ? advance(state, t) : apply_event(state, e, t)
    timeline.push({ t, active: state.active })
  }

  for (const u of usages.values()) {
    state = addTo(state, u.task, measure(u.usage))
  }

  for (const text of agents) {
    const seen = new Map<string, { t: number; usage: Usage }>()

    for (const raw of text.split('\n')) {
      const l = raw.includes('"type":"assistant"') ? read(raw) : null
      const id = l?.message?.id

      if (id !== undefined && l?.message?.usage !== undefined) {
        seen.set(id, { t: seen.get(id)?.t ?? Date.parse(l.timestamp ?? ''), usage: l.message.usage })
      }
    }

    for (const { t, usage } of seen.values()) {
      const task = [...timeline].reverse().find(f => f.t <= t)?.active ?? null
      state = addTo(state, task, measure(usage))
    }
  }

  return { ...state, isInTurn: false }
}

/** The event a successful TaskCreate or TaskUpdate call amounts to, or null. */
export const fromCall = (name: string, entry: Record<string, unknown>, result: unknown): Event | null => {
  const r = (typeof result === 'object' && result !== null ? result : {}) as {
    task?: { id?: string; subject?: string }
    success?: boolean
  }

  if (name === 'TaskCreate') {
    return r.task?.id === undefined
      ? null
      : { type: 'create', id: r.task.id, subject: r.task.subject ?? String(entry.subject ?? '') }
  }

  if (name !== 'TaskUpdate' || r.success !== true) {
    return null
  }

  const meta = entry.metadata as Record<string, unknown> | undefined

  return {
    type: 'update',
    id: String(entry.taskId),
    ...(typeof entry.status === 'string' ? { status: entry.status } : {}),
    ...(typeof entry.subject === 'string' ? { subject: entry.subject } : {}),
    ...(meta !== undefined && 'blocked' in meta ? { blocked: meta.blocked } : {}),
  }
}

// --- Display ---

const STEP_NUMBER = /^(\d+(?:\.\d+)*)[.)]?\s+/

export type Rank = { task: Task; depth: number; total: Measurement }

/** The tasks as a tree: "2.1 …" under the last "2 …"; a parent adds up its children. */
export const arrange = (tasks: readonly Task[]): Rank[] => {
  const children = new Map<string | null, Task[]>()
  const byNumber = new Map<string, string>()

  for (const t of tasks) {
    const n = STEP_NUMBER.exec(t.subject)?.[1]
    const parent_task = n?.includes('.') === true ? byNumber.get(n.slice(0, n.lastIndexOf('.'))) : undefined
    const key = parent_task ?? null
    children.set(key, [...(children.get(key) ?? []), t])

    if (n !== undefined) {
      byNumber.set(n, t.id)
    }
  }

  const visit = (t: Task, depth: number): Rank[] => {
    const under = (children.get(t.id) ?? []).map(x => visit(x, depth + 1))
    const total = under.reduce((m, r) => sum(m, r[0]?.total ?? ZERO), t.measurement)

    return [{ task: t, depth, total }, ...under.flat()]
  }

  return (children.get(null) ?? []).flatMap(t => visit(t, 0))
}

/** Displayed title: without the step number, which the indent already shows ("2.1 Test" → "Test"). */
export const title = (subject: string): string => subject.replace(/^(?:\d+(?:\.\d+)*[.)]|\d+(?:\.\d+)+)\s+/, '')

/** Seconds kept under an hour, so the column can be added up by eye: "42 s", "3 min 12", "1 h 04". */
export const formatDuration = (ms: number): string => {
  const s = Math.round(ms / 1000)
  const min = Math.floor(s / 60)

  if (s < 60) {
    return `${s} s`
  }

  const [big, unit, small] = min < 60 ? [min, 'min', s % 60] : [Math.floor(min / 60), 'h', min % 60]

  return `${big} ${unit} ${String(small).padStart(2, '0')}`
}

export const formatCount = (n: number): string => {
  if (n < 1000) {
    return String(n)
  }

  const [v, u] = n < 999_500 ? [n / 1000, 'k'] : [n / 1_000_000, 'M']

  return `${v < 10 ? v.toFixed(1) : Math.round(v)}${u}`
}
