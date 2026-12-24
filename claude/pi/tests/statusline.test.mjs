import assert from 'node:assert/strict'
import { test } from 'node:test'

const { formatModelLabel, lastRoutedModel, modelDisplay } = await import('../extensions/statusline.ts')

test('physical models render directly without route suffix', () => {
  assert.equal(modelDisplay({ id: 'claude-opus-5-6', name: 'Claude Opus 5.6', api: 'anthropic-messages' }, 'Jev', 'grok-4.7'), 'Opus 5.6')
  assert.equal(modelDisplay(undefined), 'no model')
})

test('virtual models show live model-route status first, then last physical response', () => {
  const virtual = { id: 'mux', name: 'Mux', api: 'pi-virtual' }
  assert.equal(modelDisplay(virtual, 'plan · Opus 5.6', 'grok-4.7'), 'Mux | plan · Opus 5.6')
  assert.equal(modelDisplay(virtual, undefined, 'google/gemini-4-neon'), 'Mux | Gemini 4 Neon')
  assert.equal(modelDisplay(virtual, undefined, 'claude-haiku-5-5'), 'Mux | Haiku 5.5')
  assert.equal(modelDisplay(virtual, undefined, undefined), 'Mux')
})

test('lastRoutedModel skips errored, aborted and virtual responses', () => {
  const branch = [
    { type: 'message', message: { role: 'assistant', model: 'claude-opus-5-6', api: 'anthropic-messages', stopReason: 'stop' } },
    { type: 'message', message: { role: 'assistant', model: 'grok-4.7', api: 'openai-responses', stopReason: 'error' } },
    { type: 'message', message: { role: 'assistant', model: 'mux', api: 'pi-virtual', stopReason: 'stop' } },
  ]
  assert.equal(lastRoutedModel(branch), 'claude-opus-5-6')
  const known = [{ type: 'message', message: { ...branch[0].message, provider: 'anthropic' } }]
  assert.equal(lastRoutedModel(known, (provider, id) => `${provider} ${id}`), 'anthropic claude-opus-5-6')
  assert.equal(lastRoutedModel(known, () => undefined), 'claude-opus-5-6')
  assert.equal(formatModelLabel('Anthropic: Claude Sonnet 5.6'), 'Sonnet 5.6')
  assert.equal(formatModelLabel('Claude Haiku 5.5'), 'Haiku 5.5')
  assert.equal(formatModelLabel('Claude Opus 5.6 (Fast)'), 'Opus 5.6 (Fast)')
  assert.equal(formatModelLabel('DeepSeek V4.1 Flash 1214'), 'DeepSeek V4.1 Flash')
  assert.equal(formatModelLabel('claude-haiku-4-5-20251001'), 'Haiku 4.5 20251001')
  assert.equal(formatModelLabel('moonshotai/Kimi-K3'), 'Kimi-K3')
  assert.equal(formatModelLabel('GPT-6.3 Astra'), 'GPT-6.3 Astra')
  assert.equal(formatModelLabel('GLM 5.3 Flash Uncensored (Venice)'), 'GLM 5.3 Flash Uncensored')
})
