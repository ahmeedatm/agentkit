// The panel: the task list of the displayed workspace's agent, as the worker reads it from the log.
import {
  atom,
  Badge,
  Box,
  Callout,
  EmptyState,
  Heading,
  on,
  plugin,
  read,
  RelativeTime,
  Row,
  set,
  Stack,
  Text,
  type PanelContext
} from 'orca'

import type { TaskView, Status, Task } from './protocol'

/** What the worker reported last; null until it has answered. */
const view = atom<TaskView | null>(null)
const failure = atom<string | null>(null)

const STATES: Record<Status, { label: string; tone: 'neutral' | 'accent' | 'success' }> = {
  pending: { label: 'to do', tone: 'neutral' },
  in_progress: { label: 'in progress', tone: 'accent' },
  completed: { label: 'done', tone: 'success' },
  cancelled: { label: 'cancelled', tone: 'neutral' }
}

async function load(): Promise<void> {
  try {
    set(view, await plugin.request('tasks.list'))
    set(failure, null)
  } catch (e) {
    set(failure, e instanceof Error ? e.message : String(e))
  }
}

export function setup(ctx: PanelContext): void {
  ctx.subscriptions.push(plugin.on('tasks.changed', (l) => set(view, l)))
  // Another workspace displayed: the worker rereads without waiting for its timer.
  ctx.subscriptions.push(on('workspace.changed', () => void load()))
  void load()
}

function TaskRow({ task }: { task: Task }) {
  const state = STATES[task.status]
  const is_blocked = task.blocked !== undefined && task.status !== 'completed' && task.status !== 'cancelled'
  const line = (
    <Row justify="between" align="center" gap="sm">
      <Text
        weight={task.status === 'in_progress' ? 'semibold' : 'regular'}
        muted={task.status === 'completed' || task.status === 'cancelled'}
      >
        {task.subject}
      </Text>
      <Badge tone={is_blocked ? 'warning' : state.tone}>{is_blocked ? 'blocked' : state.label}</Badge>
    </Row>
  )
  return (
    <Box paddingX={task.depth > 0 ? 'md' : 'none'}>
      {is_blocked ? (
        <Callout tone="warning" icon="warning" title={`Blocked: ${task.blocked}`}>
          {line}
        </Callout>
      ) : (
        line
      )}
    </Box>
  )
}

export default function Panel() {
  const l = read(view)
  const error = read(failure)
  if (error !== null && l === null) {
    return <EmptyState title="Unreadable list" description={error} icon="error" />
  }
  if (l === null) {
    return <Text muted>Reading the log…</Text>
  }
  if (l.choice === 'none_found' || l.tasks.length === 0) {
    return (
      <EmptyState
        title="No tasks"
        description={
          l.choice === 'none_found'
            ? "No session in this workspace has a task log."
            : "The agent has not created a task yet."
        }
        icon="check"
      />
    )
  }
  return (
    <Stack gap="sm">
      <Row justify="between" align="center">
        <Heading level={2}>Tasks</Heading>
        <Badge tone={l.finished === l.tasks.length ? 'success' : 'accent'}>{`${l.finished}/${l.tasks.length}`}</Badge>
      </Row>
      <Row gap="xs" align="center">
        {l.agent !== null && <Text muted size="xs">{l.agent}</Text>}
        {l.updated !== null && (
          <Text muted size="xs">
            · updated <RelativeTime at={l.updated} />
          </Text>
        )}
      </Row>
      {l.tasks.map((t) => (
        <TaskRow task={t} />
      ))}
    </Stack>
  )
}
