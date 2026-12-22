// node --test: a plugin style is found under Claude's `plugin:style` name.
import assert from 'node:assert/strict'
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { test } from 'node:test'

const { default: outputStyles, loadPluginStyles, styleForName } = await import('../extensions/output-styles.ts')

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'output-styles-'))
const dir = path.join(root, 'output-styles')
fs.mkdirSync(dir)
fs.writeFileSync(path.join(dir, 'plain.md'), '---\nname: plain\n---\nplugin body\n')
const pluginStyles = loadPluginStyles([{ name: 'kit', dirs: [dir] }])
const userStyle = { name: 'plain', description: '', body: 'user body', keepCodingInstructions: true, forceForPlugin: false }

test('the qualified name reaches the plugin style, even next to a user style of the same name', () => {
  assert.equal(styleForName([...pluginStyles, userStyle], 'kit:plain')?.body, 'plugin body')
  assert.equal(styleForName([...pluginStyles, userStyle], 'plain')?.body, 'user body')
})

test('the bare name still reaches a plugin style when no other style has it', () => {
  assert.equal(styleForName(pluginStyles, 'plain')?.body, 'plugin body')
})

test('an unknown plugin or style gives no style', () => {
  assert.equal(styleForName(pluginStyles, 'other:plain'), undefined)
  assert.equal(styleForName(pluginStyles, 'lain'), undefined)
})

test('a name typed by hand matches in any case, qualified or bare', () => {
  const styles = [...pluginStyles, userStyle]
  assert.equal(styleForName(styles, 'KIT:Plain')?.name, 'kit:plain')
  assert.equal(styleForName(pluginStyles, 'PLAIN')?.name, 'kit:plain')
  assert.equal(styleForName(styles, 'Plain')?.name, 'plain')
})

test('a configured style that cannot be found is said out loud', async () => {
  const config = fs.mkdtempSync(path.join(os.tmpdir(), 'output-styles-config-'))
  const previous = process.env.CLAUDE_CONFIG_DIR
  process.env.CLAUDE_CONFIG_DIR = config
  try {
    const start = async (outputStyle) => {
      fs.writeFileSync(path.join(config, 'settings.json'), JSON.stringify({ outputStyle }))
      const handlers = {}
      outputStyles({ on: (name, handler) => { handlers[name] = handler }, registerCommand: () => {} })
      const said = []
      await handlers.session_start({}, { cwd: config, hasUI: false, isProjectTrusted: () => false, ui: { notify: (text, level) => said.push([level, text]) } })
      return said
    }
    const missing = await start('kit:gone')
    assert.equal(missing.length, 1)
    assert.equal(missing[0][0], 'warning')
    assert.match(missing[0][1], /kit:gone/)
    assert.deepEqual(await start('default'), [])
    assert.deepEqual(await start(undefined), [])
  } finally {
    if (previous === undefined) delete process.env.CLAUDE_CONFIG_DIR
    else process.env.CLAUDE_CONFIG_DIR = previous
  }
})
