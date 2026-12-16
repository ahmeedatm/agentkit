import { expect, test } from 'claude-code/testing'

import { appliquer, compter, duree, ranger, rejouer, titre, vide } from './compteur'

const usage = { input_tokens: 10, output_tokens: 20, cache_read_input_tokens: 1000, cache_creation_input_tokens: 70 }
const creer = (id: string, sujet: string) => ({ type: 'creer', id, sujet }) as const
const statut = (id: string, s: string) => ({ type: 'modifier', id, statut: s }) as const

test('le temps va à la tâche active, pas à l’attente entre deux tours', () => {
  let x = appliquer(vide('s'), { type: 'tour', estDebut: true }, 1000)
  x = appliquer(x, creer('1', 'a'), 2000)
  x = appliquer(x, statut('1', 'in_progress'), 3000)
  x = appliquer(x, { type: 'tour', estDebut: false }, 8000)
  x = appliquer(x, { type: 'tour', estDebut: true }, 100_000)
  x = appliquer(x, statut('1', 'completed'), 101_000)
  expect(x.taches[0]?.mesure.ms).toBe(6000)
  expect(x.hors.ms).toBe(2000)
  expect(x.active).toBe(null)
})

test('les tokens vont à la tâche donnée, sinon hors tâche ; une tâche supprimée rend les siens', () => {
  let x = appliquer(vide('s'), creer('1', 'a'), 1)
  x = appliquer(x, { type: 'usage', tache: '1', usage }, 2)
  x = appliquer(x, { type: 'usage', tache: null, usage }, 3)
  expect(x.taches[0]?.mesure.neufs).toBe(100)
  expect(x.hors.relus).toBe(1000)
  x = appliquer(x, statut('1', 'deleted'), 4)
  expect(x.taches.length).toBe(0)
  expect(x.hors.neufs).toBe(200)
})

test('les sous-étapes se rangent sous leur parent, qui additionne', () => {
  let x = vide('s')
  for (const [id, s] of [['1', '1. Lire'], ['2', '2. Coder'], ['3', '3. Livrer'], ['4', '2.1 Tester']] as const) {
    x = appliquer(x, creer(id, s), 1)
  }
  x = appliquer(x, { type: 'usage', tache: '4', usage }, 2)
  const r = ranger(x.taches)
  expect(r.map(y => `${y.niveau}${y.tache.id}`).join(' ')).toBe('01 02 14 03')
  expect(r[1]?.total.neufs).toBe(100)
})

test('la reprise compte une réponse une seule fois, sous-agents compris', () => {
  const l = (o: object) => JSON.stringify(o)
  const t = (s: number) => new Date(s * 1000).toISOString()
  const reponse = (id: string, s: number, content: object[]) =>
    l({ type: 'assistant', timestamp: t(s), message: { id, usage, content } })
  const retour = (id: string, s: number, toolUseResult: object) =>
    l({ type: 'user', timestamp: t(s), toolUseResult, message: { content: [{ type: 'tool_result', tool_use_id: id }] } })
  const principal = [
    l({ type: 'user', timestamp: t(1), message: { content: 'go' } }),
    reponse('m1', 2, [{ type: 'text', text: 'x' }]),
    reponse('m1', 2, [{ type: 'tool_use', id: 'u1', name: 'TaskCreate', input: { subject: 'a' } }]),
    retour('u1', 3, { task: { id: '1', subject: 'a' } }),
    reponse('m2', 4, [{ type: 'tool_use', id: 'u2', name: 'TaskUpdate', input: { taskId: '1', status: 'in_progress' } }]),
    retour('u2', 5, { success: true }),
    reponse('m3', 9, [{ type: 'text', text: 'fini' }]),
    l({ type: 'system', subtype: 'turn_duration', timestamp: t(10) }),
  ].join('\n')
  const x = rejouer('s', principal, [reponse('a1', 7, [])])
  expect(x.taches[0]?.mesure.neufs).toBe(200)
  expect(x.taches[0]?.mesure.ms).toBe(5000)
  expect(x.hors.neufs).toBe(200)
})

test('durées et nombres se lisent en français', () => {
  expect(duree(42_000)).toBe('42 s')
  expect(duree(64_000)).toBe('1 min 04')
  expect(duree(192_000)).toBe('3 min 12')
  expect(duree(624_000)).toBe('10 min 24')
  expect(duree(3_840_000)).toBe('1 h 04')
  expect(compter(950)).toBe('950')
  expect(compter(1234)).toBe('1,2k')
  expect(compter(48_000)).toBe('48k')
  expect(compter(1_250_000)).toBe('1,3M')
})

test('le titre perd son numéro d’étape, pas un nombre qui fait partie du texte', () => {
  expect(titre('2. Coder')).toBe('Coder')
  expect(titre('2.1 Tester')).toBe('Tester')
  expect(titre('3 tests à écrire')).toBe('3 tests à écrire')
})

test('le panneau montre une tâche créée par un vrai appel', async ($, on) => {
  on('tool.call', { tool: 'TaskCreate' }, () => ({ result: { task: { id: '1', subject: '1. Lire le code' } } }))
  on('clock.now', () => ({ value: 1000 }))
  await $.tool.call({ tool: 'TaskCreate', subject: '1. Lire le code', description: 'x' })
  const ui = await $.ui.mount({
    plugin: 'agentkit',
    component: 'Pane',
    requestId: 'taches',
    surface: 'terminal',
    props: { title: 'Tâches', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
  })
  expect((await ui.find({ type: 'Text', text: /Lire le code/ }))?.text).toBe('Lire le code')
  expect(await ui.find({ type: 'Text', text: /^Tâches 0\/1$/ })).toBeDefined()
  await ui.unmount()
})

test('une durée de 10 min ou plus reste séparée du titre et alignée sous « temps »', async ($, on) => {
  let t = 1000
  on('clock.now', () => ({ value: t }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('tool.call', { tool: 'TaskCreate' }, () => ({ result: { task: { id: '1', subject: 'Lire' } } }))
  on('tool.call', { tool: 'TaskUpdate' }, () => ({ result: { success: true } }))
  await $.tool.call({ tool: 'TaskCreate', subject: 'Lire', description: 'x' })
  await $.tool.call({ tool: 'TaskUpdate', taskId: '1', status: 'in_progress' })
  await $.turn.start({ text: 'go', turnId: 't1' })
  t += 624_000
  await $.tool.call({ tool: 'TaskUpdate', taskId: '1', status: 'completed' })
  const ui = await $.ui.mount({
    plugin: 'agentkit',
    component: 'Pane',
    requestId: 'taches',
    surface: 'terminal',
    props: { title: 'Tâches', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
  })
  expect((await ui.find({ type: 'Text', text: /temps/ }))?.text).toBe('     temps  tokens')
  expect((await ui.find({ type: 'Text', text: /10 min/ }))?.text).toBe(' 10 min 24       0')
  await ui.unmount()
})

test('sans tâche ni mesure, le panneau tient en une ligne', async $ => {
  const ui = await $.ui.mount({
    plugin: 'agentkit',
    component: 'Pane',
    requestId: 'taches',
    surface: 'terminal',
    props: { title: 'Tâches', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
  })
  expect((await ui.find({ type: 'Text', text: /Aucune/ }))?.text).toBe('Aucune tâche')
  expect(await ui.find({ type: 'Text', text: /Total/ })).toBeUndefined()
  await ui.unmount()
})

test('le panneau s’ouvre sans fond, au démarrage comme par /taches', async ($, on) => {
  const ouvertures: Array<{ id?: string; backgroundColor?: unknown; columns?: number; title?: string }> = []
  on('command.register', () => ({ value: { command: 'taches' } }))
  on('ui.open', (_, e) => {
    ouvertures.push(e)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.id', () => ({ value: 's' }))
  on('session.info', () => ({ value: { transcriptPath: '' } }))
  on('clock.every', () => ({ value: { id: 'c' } }))

  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'taches' })

  expect(ouvertures.length).toBe(2)
  for (const o of ouvertures) {
    expect(o.backgroundColor).toBe('transparent')
    expect(o.columns).toBe(52)
    expect(o.title).toBe('Tâches')
  }
})
