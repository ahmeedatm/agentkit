// node --test: hooks the user turns off for pi only.
import assert from 'node:assert/strict'
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { test } from 'node:test'

const { readSkippedHooks, withoutSkippedHooks } = await import('../extensions/hooks/config.ts')

const folder = (content) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skip-hooks-'))
  if (content !== undefined) fs.writeFileSync(path.join(dir, 'pi.json'), content)
  return { AGENTKIT_CONFIG: dir }
}
const commands = (config) => Object.values(config).flat().flatMap((matcher) => matcher.hooks.map((hook) => hook.command))

test('the named hooks go, the others stay', () => {
  const kept = ['python3 "/p/hooks/guard-delete.py"', 'python3 "/p/hooks/jev" router', 'python3 "/p/hooks/my-stop-tasks.py"']
  const config = {
    PreToolUse: [{ matcher: '*', hooks: [{ command: 'python3 "/p/hooks/require-tasks.py"' }, { command: kept[0] }] }, { matcher: 'Bash', hooks: [{ command: 'python3 "/p/hooks/jev" branch' }] }],
    UserPromptSubmit: [{ hooks: [{ command: kept[1] }] }],
    Stop: [{ hooks: [{ command: 'python3', args: ['/p/hooks/stop-tasks.py'] }, { command: kept[2] }] }],
  }
  assert.deepEqual(commands(withoutSkippedHooks(config, ['require-tasks.py', 'jev branch', 'stop-tasks.py'])), kept)
})

test('a hook without a command (http) survives', () => {
  const config = { Stop: [{ hooks: [{ type: 'http', url: 'http://localhost/stop-tasks.py' }] }, {}] }
  assert.equal(withoutSkippedHooks(config, ['stop-tasks.py']).Stop[0].hooks.length, 1)
})

test('a missing, broken or odd file skips nothing', () => {
  assert.deepEqual(readSkippedHooks('/none', folder()), [])
  assert.deepEqual(readSkippedHooks('/none', folder('{broken')), [])
  assert.deepEqual(readSkippedHooks('/none', folder('{"skipHooks": "all"}')), [])
  assert.deepEqual(readSkippedHooks('/none', folder('{"skipHooks": ["a.py", 3, " "]}')), ['a.py'])
})
