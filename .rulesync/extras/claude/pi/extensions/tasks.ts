/**
 * Task list: same tools (TaskCreate, TaskUpdate, TaskList, TaskGet) and same files as the native list that the
 * agentkit hooks and the IDE panel read: <config>/tasks/<list>/<id>.json, list = the session id.
 * Nothing to translate on the hook side: require-tasks, task-reminder and stop-tasks work as they are.
 */
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import type { ExtensionAPI, ExtensionContext, Theme } from '@earendil-works/pi-coding-agent'
import { Text, type TUI, truncateToWidth } from '@earendil-works/pi-tui'
import { Type } from 'typebox'
import { claudeConfigDir } from './internal/config-dir.ts'
import { stringEnum } from './internal/string-enum.ts'

export interface Task {
  id: string
  subject: string
  description: string
  activeForm?: string
  status: 'pending' | 'in_progress' | 'completed'
  owner?: string
  blocks: string[]
  blockedBy: string[]
  metadata?: Record<string, unknown>
}

const MAX_LINES = 10

export function taskDir(session: string, env: NodeJS.ProcessEnv = process.env): string {
  const list = env.CLAUDE_CODE_TASK_LIST_ID?.trim() || session
  return path.join(claudeConfigDir(os.homedir()), 'tasks', list.replace(/[^A-Za-z0-9_-]/g, '-'))
}

export function readTasks(dir: string): Task[] {
  let names: string[]
  try {
    names = fs.readdirSync(dir)
  } catch {
    return []
  }
  const tasks: Task[] = []
  for (const name of names) {
    if (!/^\d+\.json$/.test(name)) continue
    try {
      const t = JSON.parse(fs.readFileSync(path.join(dir, name), 'utf-8')) as Task
      tasks.push({ ...t, id: name.slice(0, -5), blocks: t.blocks ?? [], blockedBy: t.blockedBy ?? [] })
    } catch {
      // file being written or damaged: ignored
    }
  }
  return tasks.sort((a, b) => Number(a.id) - Number(b.id))
}

function save(dir: string, t: Task): void {
  fs.mkdirSync(dir, { recursive: true })
  const target = path.join(dir, `${t.id}.json`)
  const tmp = `${target}.${process.pid}.tmp`
  fs.writeFileSync(tmp, JSON.stringify(t, null, 2))
  fs.renameSync(tmp, target)
}

/** Takes the file name if it is free: two sessions on the same list never get the same id. */
function reserve(file: string): boolean {
  try {
    fs.closeSync(fs.openSync(file, 'wx'))
    return true
  } catch (e) {
    if ((e as NodeJS.ErrnoException).code === 'EEXIST') return false
    throw e
  }
}

/** `last`: highest id already given, so that the id of a deleted task is never reused. */
export function createTask(dir: string, fields: Pick<Task, 'subject' | 'description'> & Partial<Task>, last = 0): Task {
  fs.mkdirSync(dir, { recursive: true })
  let id = Math.max(last, ...readTasks(dir).map((t) => Number(t.id))) + 1
  while (!reserve(path.join(dir, `${id}.json`))) id++
  const { subject, description, activeForm, metadata } = fields
  const t: Task = { id: String(id), subject, description, ...(activeForm ? { activeForm } : {}), status: 'pending', blocks: [], blockedBy: [], ...(metadata ? { metadata } : {}) }
  save(dir, t)
  return t
}

export interface Change {
  taskId: string
  status?: Task['status'] | 'deleted'
  subject?: string
  description?: string
  activeForm?: string
  owner?: string
  metadata?: Record<string, unknown>
  addBlocks?: string[]
  addBlockedBy?: string[]
}

const union = (a: string[], b: string[] = []): string[] => [...new Set([...a, ...b])]

/** Applies the change; undefined if the task does not exist. A metadata key set to null is removed. */
export function changeTask(dir: string, c: Change): Task | undefined {
  const tasks = readTasks(dir)
  const t = tasks.find((x) => x.id === c.taskId)
  if (!t) return undefined
  if (c.status === 'deleted') {
    fs.unlinkSync(path.join(dir, `${t.id}.json`))
    return t
  }
  for (const key of ['subject', 'description', 'activeForm', 'owner'] as const) if (c[key] !== undefined) t[key] = c[key]
  if (c.status) t.status = c.status
  if (c.metadata) t.metadata = Object.fromEntries(Object.entries({ ...t.metadata, ...c.metadata }).filter(([, v]) => v !== null))
  t.blocks = union(t.blocks, c.addBlocks)
  t.blockedBy = union(t.blockedBy, c.addBlockedBy)
  save(dir, t)
  // link in both directions
  for (const other of tasks) {
    if (c.addBlocks?.includes(other.id)) save(dir, { ...other, blockedBy: union(other.blockedBy, [t.id]) })
    if (c.addBlockedBy?.includes(other.id)) save(dir, { ...other, blocks: union(other.blocks, [t.id]) })
  }
  return t
}

/** Panel lines: open tasks are kept first, the oldest completed ones make room. */
export function panelLines(tasks: Task[], theme: Pick<Theme, 'fg' | 'bold' | 'strikethrough'>, max = MAX_LINES): string[] {
  if (tasks.length === 0 || tasks.every((t) => t.status === 'completed')) return []
  const count = (s: Task['status']) => tasks.filter((t) => t.status === s).length
  const toDrop = Math.max(0, tasks.length - max)
  const dropped = tasks.filter((t) => t.status === 'completed').slice(0, toDrop)
  const shownTasks = tasks.filter((t) => !dropped.includes(t)).slice(0, max)
  const lines = [theme.fg('muted', `${tasks.length} task${tasks.length > 1 ? 's' : ''} (${count('completed')} completed, ${count('in_progress')} in progress, ${count('pending')} pending)`)]
  for (const t of shownTasks) {
    if (t.status === 'completed') lines.push(`${theme.fg('success', '✔')} ${theme.fg('dim', theme.strikethrough(t.subject))}`)
    else if (t.status === 'in_progress') lines.push(`${theme.fg('accent', '◼')} ${theme.bold(t.subject)}`)
    else {
      const open = t.blockedBy.filter((id) => tasks.some((x) => x.id === id && x.status !== 'completed'))
      lines.push(`◻ ${t.subject}${open.length ? theme.fg('dim', ` › blocked by ${open.map((id) => `#${id}`).join(', ')}`) : ''}`)
    }
  }
  const hidden = tasks.length - shownTasks.length
  if (hidden > 0) lines.push(theme.fg('dim', `… +${hidden}`))
  return lines
}

const textResult = (t: string) => ({ content: [{ type: 'text' as const, text: t }], details: undefined })
const summary = (t: Task) => `#${t.id} [${t.status}] ${t.subject}${t.blockedBy.length ? ` [blocked by ${t.blockedBy.map((i) => `#${i}`).join(', ')}]` : ''}`

export default function tasksExtension(pi: ExtensionAPI) {
  if (process.env.PI_CODE_SUBAGENT === '1') return // the list belongs to the main session
  let tasks: Task[] = []
  let tui: TUI | undefined
  let visible = true
  const lastIds = new Map<string, number>()
  const dir = (ctx: ExtensionContext) => taskDir(ctx.sessionManager.getSessionId())

  const refresh = (ctx: ExtensionContext): void => {
    tasks = readTasks(dir(ctx))
    tui?.requestRender()
  }

  pi.on('session_start', (_e, ctx) => {
    if (ctx.hasUI) {
      ctx.ui.setWidget(
        'tasks',
        (t, theme) => {
          tui = t
          return { render: (width: number) => (visible ? panelLines(tasks, theme) : []).map((x) => truncateToWidth(` ${x}`, width, '…')), invalidate: () => {} }
        },
        { placement: 'aboveEditor' },
      )
    }
    refresh(ctx)
  })

  // Same key as usual; the installer frees ctrl+t (pi settings).
  pi.registerShortcut('ctrl+t', {
    description: 'Show or hide the task list',
    handler: () => {
      visible = !visible
      tui?.requestRender()
    },
  })

  const renderCallFor = (name: string) => (args: Record<string, unknown>, theme: Theme) =>
    new Text(`${theme.fg('toolTitle', theme.bold(name))} ${theme.fg('dim', [args.taskId ? `#${args.taskId}` : '', args.status, args.subject].filter(Boolean).join(' '))}`, 0, 0)

  pi.registerTool({
    name: 'TaskCreate',
    label: 'TaskCreate',
    description: 'Create a task in the session task list. Only for a large task with an implementation plan: create the whole list before the first change, one task per plan step, imperative subject. No task for a small request. Tasks start as pending.',
    parameters: Type.Object({
      subject: Type.String({ description: 'Brief title, imperative form' }),
      description: Type.String({ description: 'What needs to be done' }),
      activeForm: Type.Optional(Type.String({ description: 'Present continuous form shown while in_progress' })),
      metadata: Type.Optional(Type.Record(Type.String(), Type.Unknown())),
    }),
    executionMode: 'sequential',
    renderCall: renderCallFor('TaskCreate'),
    async execute(_id, p, _s, _u, ctx) {
      const d = dir(ctx)
      const t = createTask(d, p, lastIds.get(d))
      lastIds.set(d, Number(t.id))
      refresh(ctx)
      return textResult(`Task #${t.id} created successfully: ${t.subject}`)
    },
  })

  pi.registerTool({
    name: 'TaskUpdate',
    label: 'TaskUpdate',
    description: 'Update a task: status (pending, in_progress when starting, completed only once verified, deleted to remove), subject, description, metadata (null removes a key), dependencies.',
    parameters: Type.Object({
      taskId: Type.String({ description: 'ID of the task' }),
      status: Type.Optional(stringEnum(['pending', 'in_progress', 'completed', 'deleted'] as const)),
      subject: Type.Optional(Type.String()),
      description: Type.Optional(Type.String()),
      activeForm: Type.Optional(Type.String()),
      owner: Type.Optional(Type.String()),
      metadata: Type.Optional(Type.Record(Type.String(), Type.Unknown())),
      addBlocks: Type.Optional(Type.Array(Type.String())),
      addBlockedBy: Type.Optional(Type.Array(Type.String())),
    }),
    executionMode: 'sequential',
    renderCall: renderCallFor('TaskUpdate'),
    async execute(_id, p, _s, _u, ctx) {
      const t = changeTask(dir(ctx), p)
      if (!t) throw new Error(`Task #${p.taskId} not found`)
      lastIds.set(dir(ctx), Math.max(lastIds.get(dir(ctx)) ?? 0, Number(t.id)))
      refresh(ctx)
      return textResult(p.status === 'deleted' ? `Deleted task #${t.id}` : `Updated task #${t.id} (${t.status})`)
    },
  })

  pi.registerTool({
    name: 'TaskList',
    label: 'TaskList',
    description: 'List all tasks with their status and blockers.',
    parameters: Type.Object({}),
    async execute(_id, _p, _s, _u, ctx) {
      refresh(ctx)
      return textResult(tasks.map(summary).join('\n') || 'No tasks')
    },
  })

  pi.registerTool({
    name: 'TaskGet',
    label: 'TaskGet',
    description: 'Get one task with its full description.',
    parameters: Type.Object({ taskId: Type.String() }),
    async execute(_id, p, _s, _u, ctx) {
      const t = readTasks(dir(ctx)).find((x) => x.id === p.taskId)
      if (!t) throw new Error(`Task #${p.taskId} not found`)
      return textResult(`${summary(t)}\n${t.description}`)
    },
  })
}
