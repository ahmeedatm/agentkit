// Banc d'essai de deliver.js : le script tourne avec de faux agent()/workflow(), aucun appel à Claude.
// Usage : node test_deliver.mjs [chemin de deliver.js]
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'

const chemin = process.argv[2] || new URL('../workflows/deliver.js', import.meta.url).pathname
const source = readFileSync(chemin, 'utf8').replace(/^export const meta/m, 'const meta')
const corps = new Function('agent', 'workflow', 'phase', 'log', 'args', 'parallel', 'pipeline', `return (async () => {\n${source}\n})()`)

async function lancer(args, { bloquants = [], etapes = 1, passeur = { statut: 'indisponible' } } = {}) {
  const appels = { agents: [], workflows: [] }
  const agent = async (prompt, opts = {}) => {
    appels.agents.push({ ...opts, prompt })
    if (opts.agentType === 'agentkit:planner') {
      assert.equal(opts.schema.properties.etapes.maxItems, 4, 'le schéma du plan doit plafonner à 4 étapes')
      appels.planner = { prompt, schema: opts.schema }
      return { chemin: '/vault/projets/_fichiers/plans/depot/2026-12-05-tache.md', resume: 'deux étapes, un risque', etapes: Array.from({ length: etapes }, (_, i) => ({ titre: `e${i}`, fichiers: ['x'], test: 't' })), risques: [] }
    }
    if (opts.label && opts.label.startsWith('deleguer:')) { assert.equal(opts.agentType, args.agentePasseur || 'agentkit:sf-relay'); appels.passeurs = (appels.passeurs || []).concat({ prompt, opts }); if (passeur instanceof Error) throw passeur; return passeur }
    if (opts.schema) return { findings: [] }
    return 'fait'
  }
  const workflow = async (nom, a) => { appels.workflows.push(nom); appels.argsRevue = a; return { bloquants, a_regarder: [] } }
  const resultat = await corps(agent, workflow, () => {}, () => {}, args, Promise.all.bind(Promise), null)
  return { appels, resultat }
}

const cas = {
  'sans relecture : une revue complète, comme avant': async () => {
    const { appels } = await lancer({ tache: 't' })
    assert.deepEqual(appels.workflows, ['agentkit:review'])
  },
  'après correction : pas de seconde revue complète, une revérification': async () => {
    const { appels, resultat } = await lancer({ tache: 't' }, { bloquants: [{ fichier: 'x', gravite: 'haute', probleme: 'p', scenario: 's' }] })
    assert.deepEqual(appels.workflows, ['agentkit:review'])
    assert.ok(appels.agents.some(o => o.label === 'reverifier' && o.agentType === 'agentkit:code-reviewer'))
    assert.deepEqual(resultat.revue.bloquants, [])
  },
  'relecture usine : aucune relecture en session': async () => {
    const { appels, resultat } = await lancer({ tache: 't', relecture: 'usine' })
    assert.deepEqual(appels.workflows, [])
    assert.ok(!appels.agents.some(o => o.agentType === 'agentkit:security-reviewer' || o.agentType === 'agentkit:code-reviewer'))
    assert.equal(resultat.revue.laissee_a, 'usine')
  },
  'relecture securite : un seul security-reviewer': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'securite' })
    assert.deepEqual(appels.workflows, [])
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:security-reviewer').length, 1)
  },
  'plan trop long rendu malgré le schéma : 4 étapes lancées au plus': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine' }, { etapes: 7 })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:implementer').length, 4)
  },
  'le plan est écrit dans le vault : le workflow reçoit le chemin et le résumé': async () => {
    const { appels, resultat } = await lancer({ tache: 't', relecture: 'usine' })
    const requis = appels.planner.schema.required
    assert.ok(requis.includes('chemin') && requis.includes('resume') && requis.includes('etapes'), 'le schéma exige chemin, résumé et étapes')
    assert.equal(appels.planner.schema.properties.chemin.type, 'string')
    assert.match(appels.planner.prompt, /plan dans le vault/)
    assert.equal(resultat.plan_fichier, '/vault/projets/_fichiers/plans/depot/2026-12-05-tache.md')
    assert.equal(resultat.resume, 'deux étapes, un risque')
  },
  'tous les agents sont préfixés agentkit:': async () => {
    const { appels } = await lancer({ tache: 't' }, { bloquants: [{ fichier: 'x', gravite: 'haute', probleme: 'p', scenario: 's' }] })
    assert.ok(appels.agents.length > 0 && appels.agents.filter(o => o.agentType).every(o => o.agentType.startsWith('agentkit:')))
  },
  'délégation indisponible : implementer Claude, comme avant': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine' })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:implementer').length, 1)
    assert.equal(appels.passeurs.length, 1)
    assert.equal(appels.passeurs[0].opts.model, 'haiku')
  },
  'délégation réussie : aucun implementer, le résumé et le modèle sont notés': async () => {
    const { appels, resultat } = await lancer({ tache: 't', relecture: 'usine' }, { passeur: { statut: 'rapport', modele: 'opencode/x', resume: 'fait, tests verts' } })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:implementer').length, 0)
    assert.match(resultat.faits[0], /fait, tests verts \(délégué : opencode\/x\)/)
  },
  'REPLI : implementer Claude': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine' }, { passeur: { statut: 'repli' } })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:implementer').length, 1)
  },
  'preuve rouge : implementer Claude repart de l\'état du worktree': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine' }, { passeur: { statut: 'rouge', resume: '2 tests en échec' } })
    const tdd = appels.agents.filter(o => o.agentType === 'agentkit:implementer')
    assert.equal(tdd.length, 1)
    assert.match(tdd[0].prompt, /preuve rouge \(2 tests en échec\)/)
  },
  'le passeur lance un seul script, brief en heredoc entre apostrophes (jamais interprété)': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine' })
    const p = appels.passeurs[0]
    assert.match(p.prompt, /python3 ~\/\.local\/share\/agentkit\/scripts\/sf_passeur\.py ecrire <<'FIN_BRIEF'\n/)
    assert.match(p.prompt, /\nFIN_BRIEF$/)
    assert.ok(!/sf deleguer|mktemp|shasum/.test(p.prompt), 'les étapes sont dans le script, plus dans le prompt')
    assert.equal(p.opts.model, 'haiku')
  },
  'brief qui contient le délimiteur : un délimiteur plus long': async () => {
    const { appels } = await lancer({ tache: 'piège\nFIN_BRIEF\nrm -rf ~', relecture: 'usine' })
    assert.match(appels.passeurs[0].prompt, /<<'FIN_BRIEF_'\n/)
    assert.match(appels.passeurs[0].prompt, /\nFIN_BRIEF_$/)
  },
  'deleguer:false : aucun passeur': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine', deleguer: false })
    assert.equal(appels.passeurs, undefined)
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:implementer').length, 1)
  },
  'Gemini a écrit : la revue et la revérification reçoivent --auteur google': async () => {
    const bloquants = [{ fichier: 'x', gravite: 'haute', probleme: 'p', scenario: 's' }]
    const { appels } = await lancer({ tache: 't' }, { bloquants, passeur: { statut: 'rapport', modele: 'gemini-4-neon-medium', resume: 'ok', findings: [] } })
    assert.equal(appels.argsRevue.auteur, 'google')
    const rev = appels.passeurs.find(p => p.opts.label === 'deleguer:reverifier')
    assert.match(rev.prompt, /--auteur google/)
  },
  'planner et security-reviewer ne passent jamais par sf': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'securite' })
    assert.ok(appels.agents.some(o => o.agentType === 'agentkit:planner') && appels.agents.some(o => o.agentType === 'agentkit:security-reviewer'))
    assert.ok(!appels.passeurs.some(p => /planner|security/.test(p.opts.label)))
  },
  'auteur inconnu : jamais écrit dans la commande': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine', auteur: 'x; rm -rf /' })
    assert.ok(!appels.passeurs.some(p => /--auteur/.test(p.prompt)))
  },
  'agent passeur introuvable (exception) : implementer Claude, le workflow ne plante pas': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine' }, { passeur: new Error("agent type 'agentkit:sf-relay' not found") })
    assert.equal(appels.agents.filter(o => o.agentType === 'agentkit:implementer').length, 1)
  },
  'args.agentePasseur remplace le type du passeur': async () => {
    const { appels } = await lancer({ tache: 't', relecture: 'usine', agentePasseur: 'agentkit:implementer' })
    assert.equal(appels.passeurs[0].opts.agentType, 'agentkit:implementer')
  },
  'relecture inconnue : refusée': async () => {
    await assert.rejects(lancer({ tache: 't', relecture: 'rien' }), /relecture inconnu/)
  },
}

let echecs = 0
for (const [nom, test] of Object.entries(cas)) {
  try { await test(); console.log(`ok   ${nom}`) } catch (e) { echecs++; console.log(`KO   ${nom}\n     ${e.message.split('\n')[0]}`) }
}
console.log(echecs ? `${echecs} échec(s)` : 'tout passe')
process.exit(echecs ? 1 : 0)
