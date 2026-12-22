import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Measurement } from '../types'
import { apply_event, formatCount, fromCall, formatDuration, sum, arrange, replay, title, empty } from './counter'

const PANEL = 'tasks'
const TITLE = 'Tasks'
const CHUNK = 4 * 1024 * 1024

const state = atom({ plugin: 'agentkit', key: 'state' } as const, empty(''), { shape: 'state-1' })
const now = atom({ plugin: 'agentkit', key: 'now' } as const, 0)

// "10 min 24" is 9 characters: 10 keeps a space after the title.
const TIME_COLUMN = 10
const TOKENS_COLUMN = 8

// The Orca plugin "agentkit-tasks" writes this heartbeat file (JSON {pid, ts}) at startup and every minute.
const WITNESS_MAX_MS = 10 * 60 * 1000

/** The two right-hand columns, empty until something is measured. */
const columns = (elapsed: string, tokens: string): string => elapsed.padStart(TIME_COLUMN) + tokens.padStart(TOKENS_COLUMN)
const digits = (m: Measurement): string => columns(formatDuration(m.ms), formatCount(m.fresh))
const isEmpty = (m: Measurement): boolean => m.ms + m.fresh + m.reread === 0

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    if (!e.isInteractive) {
      return next(e)
    }

    await $.command.register({ name: 'task-panel', description: 'Show the task list, with time and tokens' })

    const readAll = async (path: string): Promise<string> => {
      const { size } = await $.fs.stat(path)
      let text = ''

      for (let debut = 0; debut < size; debut += CHUNK) {
        text += await $.fs.read(path, { offset: debut, length: CHUNK })
      }

      return text
    }

    // Under Orca, with its task plugin alive (recent heartbeat), Orca's panel shows the list: this one stays closed.
    // At the slightest doubt (variable absent, heartbeat unreadable or old) it opens; /task-panel always opens it.
    const orcaShows = async (): Promise<boolean> => {
      try {
        if (((await $.env.get('ORCA_PANE_KEY')) ?? '') === '') {
          return false
        }

        const base = (await $.env.get('XDG_STATE_HOME')) || `${(await $.env.get('HOME')) ?? ''}/.local/state`
        const ts = Number(JSON.parse(await $.fs.read(`${base}/agentkit/agentkit-tasks-active`, { offset: 0, length: 4096 })).ts)
        const age = (await $.clock.now()) - ts

        return Number.isFinite(ts) && age < WITNESS_MAX_MS && age > -60_000
      } catch {
        return false
      }
    }

    const session = await $.session.id()

    // Resumed session, or mod loaded mid-way: the count is redone from the transcripts.
    if ((await read($, state)).session !== session) {
      const { transcriptPath } = await $.session.info()
      const mainText = transcriptPath === '' ? '' : await readAll(transcriptPath).catch(() => '')
      const folder = `${transcriptPath.replace(/\.jsonl$/, '')}/subagents`
      const files = mainText === '' ? [] : await $.fs.list(folder).catch(() => [])
      const agents: string[] = []

      for (const f of files) {
        if (f.kind === 'file' && f.name.endsWith('.jsonl')) {
          agents.push(await readAll(`${folder}/${f.name}`).catch(() => ''))
        }
      }

      const resumed = replay(session, mainText, agents)
      await update($, state, () => resumed)
    }

    $.clock.every(1000, async () => {
      if ((await read($, state)).isInTurn) {
        const t = await $.clock.now()
        await update($, now, () => t)
      }
    })

    if (!(await orcaShows())) {
      void $.ui.open({ id: PANEL, title: TITLE, columns: 52, backgroundColor: 'transparent' })
    }

    return next(e)
  })

  on('command.run', { command: 'task-panel' }, async $ => {
    await $.ui.open({ id: PANEL, title: TITLE, columns: 52, backgroundColor: 'transparent' })

    return { text: 'Task panel opened.' }
  })

  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) {
      const t = await $.clock.now()
      await update($, state, x => apply_event(x, { type: 'turn', isStart: true }, t))
    }

    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) {
      const t = await $.clock.now()
      await update($, state, x => apply_event(x, { type: 'turn', isStart: false }, t))
    }

    return next(e)
  })

  // The request is counted on the task active when it starts, subagents included.
  on('turn.step', async function* ($, e, next) {
    const task = (await read($, state)).active
    const response = yield* next(e)
    const usage = response.usage

    if (usage !== null) {
      const t = await $.clock.now()
      await update($, state, x => apply_event(x, { type: 'usage', task, usage }, t))
    }

    return response
  })

  on('tool.call', { tool: ['TaskCreate', 'TaskUpdate'] }, async ($, e, next) => {
    const done = await next(e)

    if (done.deny === undefined && done.isError !== true) {
      const event = fromCall(e.tool, { ...e }, done.result)

      if (event !== null) {
        const t = await $.clock.now()
        await update($, state, x => apply_event(x, event, t))
      }
    }

    return done
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Pane', requestId: PANEL }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const raw = await read($, state)
    const t = await read($, now)
    const x = raw.isInTurn && t > raw.lastAt ? apply_event(raw, { type: 'turn', isStart: true }, t) : raw
    const rows = arrange(x.tasks)
    const total = rows.filter(r => r.depth === 0).reduce((m, r) => sum(m, r.total), x.outside)
    const finished = x.tasks.filter(task => task.status === 'completed').length
    // One line per task; header, "more above", footer (4) and wrapped active title (2) take 8.
    const slot = Math.max(1, e.props.scroll.bodyRows - 8)
    const hidden = Math.max(0, rows.length - slot)

    if (rows.length === 0 && isEmpty(total)) {
      return <Text dimColor>No tasks</Text>
    }

    return (
      <Box flexDirection="column">
        <Box>
          <Box flexGrow={1} flexShrink={1}>
            <Text bold wrap="truncate-end">
              {rows.length === 0 ? 'No tasks' : `Tasks ${finished}/${x.tasks.length}`}
            </Text>
          </Box>
          <Box flexShrink={0}>
            <Text dimColor>{columns('time', 'tokens')}</Text>
          </Box>
        </Box>
        {hidden > 0 && <Text dimColor>↑ {hidden} more above</Text>}
        {rows.slice(hidden).map(({ task, depth, total: m }) => {
          const isActive = task.id === x.active
          const isDone = task.status === 'completed'
          const sign = task.isBlocked && !isDone ? '!' : isDone ? '✓' : isActive ? '▶' : '○'
          const color = task.isBlocked && !isDone ? 'warning' : isDone ? 'success' : isActive ? 'claude' : 'inactive'

          return (
            <Box paddingLeft={depth * 2}>
              <Box flexShrink={0} width={2}>
                <Text color={color}>{sign}</Text>
              </Box>
              <Box flexGrow={1} flexShrink={1}>
                <Text wrap={isActive ? 'wrap' : 'truncate-end'} bold={isActive} dimColor={isDone}>
                  {title(task.subject)}
                </Text>
              </Box>
              <Box flexShrink={0}>
                <Text dimColor={!isActive}>{isEmpty(m) ? columns(isDone ? '–' : '', '') : digits(m)}</Text>
              </Box>
            </Box>
          )
        })}
        <Box flexDirection="column" marginTop={1}>
          {rows.length > 0 && !isEmpty(x.outside) && (
            <Box justifyContent="space-between">
              <Text dimColor>Outside tasks</Text>
              <Text dimColor>{digits(x.outside)}</Text>
            </Box>
          )}
          <Box justifyContent="space-between">
            <Text bold>Total</Text>
            <Text bold>{digits(total)}</Text>
          </Box>
          {total.reread > 0 && (
            <Box justifyContent="space-between">
              <Text dimColor>Reread from cache</Text>
              <Text dimColor>{formatCount(total.reread)}</Text>
            </Box>
          )}
        </Box>
      </Box>
    )
  })
}
