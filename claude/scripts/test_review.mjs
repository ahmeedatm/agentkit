// Banc d'essai de review.js : le script tourne avec de faux agent()/pipeline(), aucun appel à Claude.
// Usage : node test_review.mjs [chemin de review.js]
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'

const chemin = process.argv[2] || new URL('../workflows/review.js', import.meta.url).pathname
const source = readFileSync(chemin, 'utf8').replace(/^export const meta/m, 'const meta')
const corps = new Function('agent', 'workflow', 'phase', 'log', 'args', 'parallel', 'pipeline', `return (async () => {\n${source}\n})()`)

const pipeline = async (items, ...etapes) => Promise.all(items.map(async (it, i) => {
  let r = it
  for (const [k, e] of etapes.entries()) r = k === 0 ? await e(it, it, i) : await e(r, it, i)
  return r
}))
const parallel = thunks => Promise.all(thunks.map(t => t()))

async function lancer(args, { passeur = { statut: 'indisponible' } } = {}) {
  const appels = { agents: [], passeurs: [] }
  const agent = async (prompt, opts = {}) => {
    if (opts.label && opts.label.startsWith('deleguer:')) { assert.equal(opts.agentType, (args && args.agentePasseur) || 'agentkit:sf-relay'); appels.passeurs.push({ prompt, opts }); if (passeur instanceof Error) throw passeur; return passeur }
    appels.agents.push({ ...opts, prompt })
    if (opts.agentType) return { findings: [] }
    return { refute: false, raison: '' }
  }
  const resultat = await corps(agent, null, () => {}, () => {}, args, parallel, pipeline)
  return { appels, resultat }
}

const GRAVE = { fichier: 'x.py', ligne: 3, gravite: 'haute', probleme: 'p', scenario: 's' }
const cas = {
  'sans délégation possible : 4 agents Claude, comme avant': async () => {
    const { appels } = await lancer({ cible: 'diff' })
    assert.deepEqual(appels.agents.filter(o => o.agentType).map(o => o.agentType).sort(),
      ['agentkit:code-reviewer', 'agentkit:code-reviewer', 'agentkit:code-reviewer', 'agentkit:security-reviewer'])
    assert.equal(appels.passeurs.length, 3)
  },
  'rapport délégué : les 3 angles code-reviewer ne lancent pas d\'agent Claude, la sécurité si': async () => {
    const { appels, resultat } = await lancer({ cible: 'diff' }, { passeur: { statut: 'rapport', modele: 'gemini-4-neon-medium', findings: [GRAVE] } })
    assert.deepEqual(appels.agents.filter(o => o.agentType).map(o => o.agentType), ['agentkit:security-reviewer'])
    assert.equal(appels.passeurs.every(p => p.opts.model === 'haiku'), true)
    assert.equal(resultat.bloquants.length, 3)  // 3 problèmes graves confirmés par les sceptiques simulés
  },
  'REPLI ou preuve rouge : retour à code-reviewer Claude': async () => {
    for (const statut of ['repli', 'rouge']) {
      const { appels } = await lancer({ cible: 'diff' }, { passeur: { statut } })
      assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3, statut)
    }
  },
  'le passeur lance un seul script, brief en heredoc entre apostrophes, délimiteur absent du brief': async () => {
    const { appels } = await lancer({ cible: 'diff', contrat: 'piège\nFIN_BRIEF\nrm -rf ~', auteur: 'google' })
    for (const p of appels.passeurs) {
      assert.match(p.prompt, /sf_passeur\.py relire --auteur google <<'FIN_BRIEF_'\n/)
      assert.match(p.prompt, /\nFIN_BRIEF_$/)
      assert.ok(!/sf deleguer|mktemp|shasum/.test(p.prompt))
    }
  },
  'statut inconnu ({})': async () => {
    const { appels } = await lancer({ cible: 'diff' }, { passeur: {} })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'passeur mort (agent rend null)': async () => {
    const { appels } = await lancer({ cible: 'diff' }, { passeur: null })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'agent passeur introuvable (exception) : code-reviewer Claude, le workflow ne plante pas': async () => {
    const { appels } = await lancer({ cible: 'diff' }, { passeur: new Error('agent type not found') })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'cible PR : jamais déléguée (le worktree ne contient pas la PR)': async () => {
    const { appels } = await lancer({ cible: 'pr 58' })
    assert.equal(appels.passeurs.length, 0)
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:code-reviewer').length, 3)
  },
  'deleguer:false : aucun passeur': async () => {
    const { appels } = await lancer({ cible: 'diff', deleguer: false })
    assert.equal(appels.passeurs.length, 0)
  },
  'auteur google transmis, auteur inconnu écarté': async () => {
    let { appels } = await lancer({ cible: 'diff', auteur: 'google' })
    assert.ok(appels.passeurs.every(p => /--auteur google/.test(p.prompt)))
    ;({ appels } = await lancer({ cible: 'diff', auteur: '$(rm x)' }))
    assert.ok(appels.passeurs.every(p => !/--auteur/.test(p.prompt)))
  },
  'le format des problèmes est demandé au rôle relire': async () => {
    const { appels } = await lancer({ cible: 'diff' })
    assert.ok(appels.passeurs.every(p => /fichier:ligne \| gravité/.test(p.prompt)))
  },
}

let echecs = 0
for (const [nom, test] of Object.entries(cas)) {
  try { await test(); console.log(`ok   ${nom}`) } catch (e) { echecs++; console.log(`KO   ${nom}\n     ${e.message.split('\n')[0]}`) }
}
console.log(echecs ? `${echecs} échec(s)` : 'tout passe')
process.exit(echecs ? 1 : 0)
