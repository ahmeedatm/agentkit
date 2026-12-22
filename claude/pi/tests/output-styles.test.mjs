// node --test: a plugin style is found under Claude's `plugin:style` name.
import assert from 'node:assert/strict'
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { test } from 'node:test'

const { loadPluginStyles, styleForName } = await import('../extensions/output-styles.ts')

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
