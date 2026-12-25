/**
 * Displays tool calls and messages as in the usual terminal:
 *   ⏺ Bash(npm test)
 *     ⎿  first 3 lines
 *        … +12 lines (ctrl+o)
 * Long headers and preview lines are cut; ctrl+o shows everything again.
 */
import * as os from 'node:os'
import * as path from 'node:path'
import type { ExtensionAPI, Theme } from '@earendil-works/pi-coding-agent'
import { type Component, Container, truncateToWidth, visibleWidth, wrapTextWithAnsi } from '@earendil-works/pi-tui'
import { claudeToolName } from './internal/claude-tool-names.ts'

type Args = Record<string, unknown>
const PREVIEW = 3
const MAX_DETAIL = 50 // characters between the parentheses, "…" included
const PATH_TOOLS = new Set(['read', 'write', 'edit', 'ls'])
const HIDDEN = new Set(['TaskCreate', 'TaskUpdate', 'TaskList', 'TaskGet']) // the panel already shows them
const KEEP_DEFAULT = new Set(['AskUserQuestion', 'ExitPlanMode'])

const s = (v: unknown): string => (typeof v === 'string' ? v : '')
const plural = (n: number, word: string): string => `${n} ${word}${n > 1 ? 's' : ''}`

export function shortPath(p: string, cwd: string): string {
  const rel = path.relative(cwd, path.resolve(cwd, p))
  if (rel && !rel.startsWith('..')) return rel
  const home = os.homedir()
  return p.startsWith(`${home}/`) ? `~${p.slice(home.length)}` : p
}

/** Displayed name and argument between parentheses. */
export function title(tool: string, a: Args, cwd: string): [string, string] {
  const file = s(a.path) || s(a.file_path)
  switch (tool) {
    case 'bash':
    case 'monitor':
      return [tool === 'bash' ? 'Bash' : 'Monitor', s(a.command)]
    case 'edit':
      return ['Update', shortPath(file, cwd)]
    case 'read':
    case 'write':
      return [tool === 'read' ? 'Read' : 'Write', shortPath(file, cwd)]
    case 'grep':
    case 'find':
      return ['Search', `pattern: "${s(a.pattern)}"${file ? `, path: "${shortPath(file, cwd)}"` : ''}`]
    case 'ls':
      return ['List', shortPath(file || '.', cwd)]
    case 'Skill':
      return ['Skill', s(a.skill)]
    case 'Agent':
      return [s(a.subagent_type) || 'Agent', s(a.description) || s(a.prompt)]
    case 'web_search':
      return ['Web Search', `"${s(a.query)}"`]
    case 'web_fetch':
      return ['Fetch', s(a.url)]
  }
  const mcp = /^mcp__(.+?)__(.+)$/.exec(tool)
  const raw = Object.entries(a).map(([k, v]) => `${k}: ${typeof v === 'string' ? `"${v}"` : JSON.stringify(v)}`).join(', ')
  return [mcp ? `${mcp[1]} - ${mcp[2]} (MCP)` : (claudeToolName(tool) ?? tool), raw]
}

/** Header argument on one short line. A path keeps its end, so the file name stays visible. */
export function headerDetail(tool: string, detail: string, expanded: boolean): string {
  if (expanded) return detail
  const [first = '', ...more] = detail.split('\n')
  const chars = [...first]
  if (!more.length && chars.length <= MAX_DETAIL) return first
  if (PATH_TOOLS.has(tool)) return `…${chars.slice(1 - MAX_DETAIL).join('')}`
  return `${chars.slice(0, MAX_DETAIL - 1).join('')}…`
}

/** Text with a prefix on the first line and a matching indent on the following ones. */
class Indent implements Component {
  private readonly prefix: string
  private readonly lines: string[]
  private readonly top: number
  private readonly oneRow: boolean
  constructor(prefix: string, lines: string[], top = 0, oneRow = false) {
    this.prefix = prefix
    this.lines = lines
    this.top = top
    this.oneRow = oneRow
  }
  render(width: number): string[] {
    const margin = visibleWidth(this.prefix)
    const body = this.oneRow ? this.lines : this.lines.flatMap((l) => wrapTextWithAnsi(l, Math.max(10, width - margin)))
    const rows = body.map((l, i) => (i === 0 ? this.prefix : ' '.repeat(margin)) + l)
    // the prefix is cut too: a very narrow terminal has less room than the indent
    return [...Array(this.top).fill(''), ...(this.oneRow ? rows.map((l) => truncateToWidth(l, width, '…')) : rows)]
  }
  invalidate(): void {}
}

const textOf = (content: unknown): string =>
  (Array.isArray(content) ? content : []).map((c) => (c as { text?: string }).text ?? '').join('\n').replace(/\s+$/, '')

export function cut(text: string, all: boolean, max = PREVIEW): { lines: string[]; rest: number } {
  const lines = text.replaceAll('\t', '  ').split('\n')
  return all || lines.length <= max + 1 ? { lines, rest: 0 } : { lines: lines.slice(0, max), rest: lines.length - max }
}

export function diffLines(diff: string, theme: Pick<Theme, 'fg'>): { summary: string; lines: string[] } {
  const lines = diff.split('\n')
  const plus = lines.filter((l) => l.startsWith('+')).length
  const minus = lines.filter((l) => l.startsWith('-')).length
  const summary = [plus ? `Added ${plural(plus, 'line')}` : '', minus ? `${plus ? 'removed' : 'Removed'} ${plural(minus, 'line')}` : ''].filter(Boolean).join(', ')
  const tint = (l: string) => (l.startsWith('+') ? theme.fg('toolDiffAdded', l) : l.startsWith('-') ? theme.fg('toolDiffRemoved', l) : theme.fg('toolDiffContext', l))
  return { summary: summary || 'No changes', lines: lines.map(tint) }
}

function body(tool: string, result: { content?: unknown; details?: unknown }, args: Args, all: boolean, theme: Theme): { lines: string[]; rest: number } {
  const text = textOf(result.content)
  const count = text ? text.split('\n').length : 0
  const only = (summary: string) => (all ? cut(text, true) : { lines: [summary], rest: 0 })
  switch (tool) {
    case 'read':
      return only(`Read ${plural(count, 'line')}`)
    case 'write':
      return all ? cut(s(args.content), true) : { lines: [`Wrote ${plural(s(args.content).split('\n').length, 'line')}`, ...cut(s(args.content), false, 8).lines.map((l) => theme.fg('toolOutput', l))], rest: cut(s(args.content), false, 8).rest }
    case 'edit': {
      const diff = s((result.details as { diff?: string } | undefined)?.diff)
      if (!diff) break
      const d = diffLines(diff, theme)
      const shown = cut(d.lines.join('\n'), all, 20)
      return { lines: [d.summary, ...shown.lines], rest: shown.rest }
    }
    case 'grep':
    case 'find':
    case 'ls':
      return only(`Found ${plural(count, 'line')}`)
    case 'Skill':
      return only('Successfully loaded skill')
  }
  return cut(text || '(No output)', all)
}

export default function toolDisplayExtension(pi: ExtensionAPI) {
  pi.registerToolRenderer((tool, next) => {
    if (KEEP_DEFAULT.has(tool)) return next()
    if (HIDDEN.has(tool)) {
      return {
        renderShell: 'self',
        renderCall: () => new Container(),
        // a hook refusal stays visible
        renderResult: (r, _o, theme, ctx) => (ctx.isError ? new Indent('  ⎿  ', [theme.fg('error', textOf(r.content))]) : new Container()),
      }
    }
    const base = next()
    return {
      renderShell: 'self',
      renderCall: (args, theme, ctx) => {
        const [name, full] = title(tool, (args ?? {}) as Args, ctx.cwd)
        const detail = headerDetail(tool, full, ctx.expanded)
        const dot = theme.fg(ctx.isError ? 'error' : ctx.isPartial ? 'dim' : 'success', '⏺')
        return new Indent(`${dot} `, `${theme.bold(name)}${detail ? `(${detail})` : ''}`.split('\n'), 1)
      },
      renderResult: (r, options, theme, ctx) => {
        if (tool === 'Agent' && (options.expanded || options.isPartial) && base?.renderResult) return base.renderResult(r, options, theme, ctx)
        if (options.isPartial && !textOf(r.content)) return new Indent('  ⎿  ', [theme.fg('dim', 'Running…')])
        const { lines, rest } = ctx.isError ? cut(textOf(r.content) || 'Error', options.expanded, 10) : body(tool, r, (ctx.args ?? {}) as Args, options.expanded, theme)
        const color = ctx.isError ? 'error' : 'toolOutput'
        const out = lines.map((l) => (l.includes('\x1b[') ? l : theme.fg(color, l)))
        if (rest > 0) out.push(theme.fg('dim', `… +${plural(rest, 'line')} (${ctx.keyText('app.tools.expand') || 'ctrl+o'} to expand)`))
        return new Indent('  ⎿  ', out, 0, !options.expanded && !ctx.isError)
      },
    }
  })

  // Marks the start of a message. A Markdown block (list, heading, code, table) stays intact.
  pi.registerMarkdownTransformer((md, { messageType }) => {
    const mark = messageType === 'assistant' ? '⏺' : messageType === 'user' ? '❯' : ''
    return mark && /^[\p{L}\p{N}«"'(*`⚠✅❌→]/u.test(md) && !/^(```|\* |\d+[.)] )/.test(md) ? `${mark} ${md}` : md
  })
}
