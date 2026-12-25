// node --test: task list, tool titles, model tiers. pi's packages are resolved by the launcher.
import assert from 'node:assert/strict'
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { test } from 'node:test'

const { changeTask, createTask, taskDir, panelLines, readTasks } = await import('../extensions/tasks.ts')
const { cut, diffLines, headerDetail, title, default: toolDisplay } = await import('../extensions/tool-display.ts')
const { agentModel, trackSession } = await import('../extensions/internal/tiers.ts')
const { agentInvocationArgs } = await import('../extensions/subagent/child.ts')
const { resolveModelOverride } = await import('../extensions/internal/model-lookup.ts')
const { claudeToolName } = await import('../extensions/internal/claude-tool-names.ts')
const { toInternal } = await import('../extensions/subagent/params.ts')

const { visibleWidth } = await import('@earendil-works/pi-tui')

const tmpDir = () => fs.mkdtempSync(path.join(os.tmpdir(), 'tasks-'))
const theme = { fg: (_c, t) => t, bold: (t) => t, strikethrough: (t) => t }

test('the list lives where the hooks read it', () => {
  process.env.CLAUDE_CONFIG_DIR = '/c'
  assert.equal(taskDir('a.b/c', {}), '/c/tasks/a-b-c')
  assert.equal(taskDir('x', { CLAUDE_CODE_TASK_LIST_ID: 'shared' }), '/c/tasks/shared')
})

test('create, block, unblock, delete', () => {
  const d = tmpDir()
  createTask(d, { subject: 'one', description: '' })
  createTask(d, { subject: 'two', description: '' })
  changeTask(d, { taskId: '1', metadata: { blocked: '2FA' }, addBlocks: ['2'] })
  assert.equal(readTasks(d)[0].metadata.blocked, '2FA')
  assert.deepEqual(readTasks(d)[1].blockedBy, ['1'])
  changeTask(d, { taskId: '1', metadata: { blocked: null } })
  assert.deepEqual(readTasks(d)[0].metadata, {})
  changeTask(d, { taskId: '2', status: 'deleted' })
  assert.equal(readTasks(d).length, 1)
  assert.equal(createTask(d, { subject: 'three', description: '' }, 2).id, '3', 'a deleted id is not reused')
  assert.equal(changeTask(d, { taskId: '9', status: 'completed' }), undefined)
})

test('a forged id in the file does not escape the folder', () => {
  const d = tmpDir()
  fs.writeFileSync(path.join(d, '1.json'), JSON.stringify({ id: '../../x', subject: 's', status: 'pending' }))
  assert.equal(readTasks(d)[0].id, '1')
  assert.equal(changeTask(d, { taskId: '../../x', status: 'completed' }), undefined)
})

test('panel: completed tasks make room, empty when all are done', () => {
  const t = (id, status) => ({ id: String(id), subject: `t${id}`, status, blocks: [], blockedBy: [] })
  const list = [...Array(9)].map((_, i) => t(i + 1, 'completed')).concat(t(10, 'in_progress'), t(11, 'pending'), t(12, 'pending'))
  const lines = panelLines(list, theme)
  assert.equal(lines.length, 12)
  assert.ok(lines.includes('◼ t10') && lines.includes('◻ t12') && !lines.includes('✔ t1'))
  assert.deepEqual(panelLines([t(1, 'completed')], theme), [])
})

test('titles and previews', () => {
  assert.deepEqual(title('read', { path: '/p/src/a.ts' }, '/p'), ['Read', 'src/a.ts'])
  assert.deepEqual(title('Agent', { subagent_type: 'agentkit:debugger', description: 'x' }, '/p'), ['agentkit:debugger', 'x'])
  assert.equal(title('mcp__plugin_a__go', { u: 1 }, '/p')[0], 'plugin_a - go (MCP)')
  assert.deepEqual(cut('1\n2\n3\n4\n5', false), { lines: ['1', '2', '3'], rest: 2 })
  assert.equal(diffLines('-1 a\n+1 b\n+2 c', theme).summary, 'Added 2 lines, removed 1 line')
})

test('long tool headers are cut, ctrl+o shows everything', () => {
  const cmd = 'x'.repeat(60)
  assert.equal(headerDetail('bash', cmd, false), `${'x'.repeat(49)}…`)
  assert.equal(headerDetail('bash', 'x'.repeat(50), false), 'x'.repeat(50))
  assert.equal(headerDetail('bash', 'ls\npwd', false), 'ls…')
  assert.equal(headerDetail('monitor', `${cmd}\npwd`, false), `${'x'.repeat(49)}…`)
  const file = `${'d/'.repeat(40)}tool-display.ts`
  for (const tool of ['read', 'write', 'edit', 'ls']) assert.equal(headerDetail(tool, file, false), `…${file.slice(-49)}`)
  for (const tool of ['grep', 'Agent', 'web_fetch', 'mcp__a__b']) assert.equal(headerDetail(tool, cmd, false), `${'x'.repeat(49)}…`)
  assert.equal(headerDetail('bash', 'a\nb\nc', true), 'a\nb\nc')
  assert.equal(title('bash', { command: 'a\nb\nc' }, '/p')[1], 'a\nb\nc')
  for (const command of ['ls\n', '  ls  ', '\n ls']) assert.equal(title('bash', { command }, '/p')[1], command)
  assert.equal(headerDetail('bash', 'ls\n', false), 'ls…')
  assert.equal(headerDetail('bash', '  ls  ', false), '  ls  ')
  assert.equal(title('web_search', { query: cmd }, '/p')[1], `"${cmd}"`)
  assert.equal(title('mcp__a__b', { u: 'y'.repeat(200) }, '/p')[1], `u: "${'y'.repeat(200)}"`)
})

test('collapsed previews take one row each, errors and expanded results wrap', () => {
  let resolve
  toolDisplay({ registerToolRenderer: (r) => (resolve = r), registerMarkdownTransformer: () => {} })
  const renderer = resolve('bash', () => undefined)
  const result = { content: [{ type: 'text', text: 'z'.repeat(100) }] }
  const rows = (expanded, isError) =>
    renderer.renderResult(result, { expanded, isPartial: false }, theme, { args: {}, isError, keyText: () => 'ctrl+o' }).render(40)
  assert.equal(rows(false, false).length, 1)
  assert.match(rows(false, false)[0], /…/)
  assert.ok(rows(true, false).length > 1)
  assert.ok(rows(false, true).length > 1)
  const two = { content: [{ type: 'text', text: `${'z'.repeat(100)}\n${'w'.repeat(100)}` }] }
  for (const width of [1, 4, 5, 8, 12, 14, 40]) {
    const narrow = renderer.renderResult(two, { expanded: false, isPartial: false }, theme, { args: {}, isError: false, keyText: () => 'ctrl+o' }).render(width)
    assert.equal(narrow.length, 2)
    for (const row of narrow) assert.ok(visibleWidth(row) <= width, `${width}: ${row}`)
  }
})

test("an agent never leaves the session's provider", () => {
  const available = [{ id: 'claude-sonnet-4-5', provider: 'anthropic' }, { id: 'claude-sonnet-5-6', provider: 'anthropic' }, { id: 'anthropic/claude-sonnet-5.6', provider: 'openrouter' }, { id: 'grok-4.5', provider: 'xai' }]
  trackSession({ id: 'grok-4.7', provider: 'xai' }, available)
  const requests = [undefined, 'inherit', 'haiku', 'sonnet', 'opus', 'claude-sonnet-4-5', 'anthropic/claude-sonnet-5-6', 'openrouter/anthropic/claude-sonnet-5.6', 'unknown']
  for (const d of requests) assert.match(agentModel(d), /^xai\//, String(d))
  assert.equal(agentModel('grok-4.5:low'), 'xai/grok-4.5:low')
  assert.equal(agentModel('haiku'), 'xai/grok-4.7:low')
  trackSession({ id: 'deepseek-x', provider: 'venice' }, available) // model change in the middle of a session
  assert.equal(agentModel('sonnet'), 'venice/deepseek-x')
  trackSession({ id: 'claude-opus-5-6', provider: 'anthropic' }, available)
  assert.equal(agentModel('sonnet'), 'anthropic/claude-sonnet-5-6')
  assert.equal(agentModel('claude-sonnet-4-5'), 'anthropic/claude-sonnet-4-5')
  assert.equal(agentInvocationArgs({ name: 'a', model: 'claude-sonnet-4-5' }).join(' ').includes('anthropic/claude-sonnet-4-5'), true)
  trackSession({ id: 'grok-4.7', provider: 'xai' }, available)
  assert.equal(agentInvocationArgs({ name: 'a', model: 'claude-sonnet-4-5' }).join(' ').includes('claude'), false)
  const ctx = { model: { id: 'grok-4.7', provider: 'xai' }, modelRegistry: { getAvailable: () => available } }
  assert.equal(resolveModelOverride(ctx, 'sonnet').provider, 'xai', 'hook prompt')
})

test('names and schema seen by the hooks', () => {
  assert.equal(claudeToolName('bash'), 'Bash')
  for (const n of ['TaskCreate', 'TaskUpdate', 'Agent', 'Skill', 'AskUserQuestion', 'ExitPlanMode']) assert.equal(claudeToolName(n), n)
  assert.deepEqual(toInternal({ subagent_type: 'a', prompt: 'p', description: 'd', model: 'haiku', run_in_background: true }), { agent: 'a', task: 'p', background: true })
})
