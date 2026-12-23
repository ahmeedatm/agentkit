import assert from 'node:assert/strict'
import { test } from 'node:test'

const { formatModelLabel, lastRoutedModel, modelDisplay } = await import('../extensions/statusline.ts')

test('physical models render directly without route suffix', () => {
  assert.equal(modelDisplay({ id: 'claude-opus-5-6', name: 'Claude Opus 5.6', api: 'anthropic-messages' }, 'Jev', 'grok-4.7'), 'Opus 5.6')
  assert.equal(modelDisplay(undefined), 'no model')
})

test('virtual models show live model-route status first, then last physical response', () => {
  const virtual = { id: 'mux', name: 'Mux', api: 'pi-virtual' }
  assert.equal(modelDisplay(virtual, 'plan · Opus 5.6', 'grok-4.7'), 'Mux → plan · Opus 5.6')
  assert.equal(modelDisplay(virtual, undefined, 'google/gemini-4-neon'), 'Mux → gemini 4 neon')
  assert.equal(modelDisplay(virtual, undefined, 'openrouter/free'), 'Mux → free')
  assert.equal(modelDisplay(virtual, undefined, undefined), 'Mux')
})

test('lastRoutedModel skips errored, aborted and virtual responses', () => {
  const branch = [
    { type: 'message', message: { role: 'assistant', model: 'claude-opus-5-6', api: 'anthropic-messages', stopReason: 'stop' } },
    { type: 'message', message: { role: 'assistant', model: 'grok-4.7', api: 'openai-responses', stopReason: 'error' } },
    { type: 'message', message: { role: 'assistant', model: 'mux', api: 'pi-virtual', stopReason: 'stop' } },
  ]
  assert.equal(lastRoutedModel(branch), 'claude-opus-5-6')
  assert.equal(formatModelLabel('Anthropic: Claude Sonnet 5.6'), 'Son. 5.6')
})
