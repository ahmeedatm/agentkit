// Banc d'essai de review.js : le script tourne avec de faux agent()/pipeline(), aucun appel à Claude.
// Usage : node test_review.mjs [chemin de review.js]
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import assert from 'node:assert/strict'

const chemin = process.argv[2] || new URL('../workflows/review.js', import.meta.url).pathname
const source = readFileSync(chemin, 'utf8').replace(/^export const meta/m, 'const meta')
const corps = new Function('agent', 'workflow', 'phase', 'log', 'args', 'parallel', 'pipeline', `return (async () => {\n${source}\n})()`)

// Appel direct de revue({ cible, contrat, cwd }) : la dernière ligne du script (le mode normal) est remplacée par l'appel voulu.
const corpsRevue = cwd => new Function('agent', 'workflow', 'phase', 'log', 'args', 'parallel', 'pipeline',
  `return (async () => {\n${source.replace(/^return await revue\(.*$/m, `return await revue({ cible: 'diff', cwd: ${JSON.stringify(cwd)} })`)}\n})()`)

const pipeline = async (items, ...etapes) => Promise.all(items.map(async (it, i) => {
  let r = it
  for (const [k, e] of etapes.entries()) r = k === 0 ? await e(it, it, i) : await e(r, it, i)
  return r
}))
const parallel = thunks => Promise.all(thunks.map(t => t()))

async function lancer(args, { passeur = { statut: 'indisponible' } } = {}) {
  const appels = { agents: [], passeurs: [], tout: [], logs: [] }
  const agent = async (prompt, opts = {}) => {
    appels.tout.push({ label: opts.label, phase: opts.phase, agentType: opts.agentType, model: opts.model, effort: opts.effort, prompt })
    if (opts.label && opts.label.startsWith('deleguer:')) { assert.equal(opts.agentType, (args && args.agentePasseur) || 'agentkit:sf-relay'); appels.passeurs.push({ prompt, opts }); if (passeur instanceof Error) throw passeur; return passeur }
    appels.agents.push({ ...opts, prompt })
    if (opts.agentType) return { findings: [] }
    return { refute: false, raison: '' }
  }
  const resultat = await corps(agent, null, () => {}, m => appels.logs.push(m), args, parallel, pipeline)
  return { appels, resultat }
}

const GRAVE = { fichier: 'x.py', ligne: 3, gravite: 'haute', probleme: 'p', scenario: 's' }

// Mode eval : un faux agent() répond comme eval.py (une ligne JSON dans { sortie }), journalise l'ordre des appels.
const BANC = '/lab dir/review-eval'
const JEU = '/lab dir/review-eval/banc/review/jeu.json'
async function lancerEval(args, { cas = [{ id: 'f1', type: 'fautif' }, { id: 'f2', type: 'fautif' }, { id: 's1', type: 'sain' }], fichierRevue = 'x.py', jette = [], attente = 0, casse = {}, nettoyerDiff = { ok: true }, clore = { ok: true, chat: 'Rappel 1/1', ligne: { bras: 'review-eval', partiel: false } } } = {}) {
  const j = { evts: [], prompts: [], clore: null, juges: [], patchs: [], enCours: 0, max: 0 }
  const id = prompt => /--cas '(\w+)'/.exec(prompt)?.[1] || /--copie '\/tmp\/review-eval-(\w+)'/.exec(prompt)?.[1]
  const rep = o => ({ sortie: JSON.stringify(o) })
  const agent = async (prompt, opts = {}) => {
    j.prompts.push({ prompt, opts })
    const l = opts.label || ''
    if (casse[l] > 0) { casse[l]--; return { sortie: '{"ok": true, "copie": "/tmp/rev' } }
    if (l === 'eval:lister') { j.evts.push('lister'); return rep({ ok: true, depot: 'd', jeu: 'jeu.json', jeu_sha256: 'h', cas, n_fautifs: 2, n_sains: 1 }) }
    if (l.startsWith('eval:preparer:')) {
      const c = id(prompt); j.evts.push('preparer:' + c); j.max = Math.max(j.max, ++j.enCours)
      await new Promise(r => setTimeout(r, attente))
      return rep({ ok: true, copie: `/tmp/review-eval-${c}`, contrat: `contrat ${c}`, type: 'fautif' })
    }
    if (l.startsWith('eval:cas:')) return rep({ ok: true, id: id(prompt), type: 'fautif', fichiers: ['x.py'], diff_fichier: `/tmp/review-eval-DIFFCORR${id(prompt)}.patch` })
    if (l.startsWith('eval:nettoyer:') && l.endsWith(':diff')) { j.patchs.push(l); return rep(nettoyerDiff) }
    if (l.startsWith('eval:nettoyer:')) { j.evts.push('nettoyer:' + id(prompt)); j.enCours--; return rep({ ok: true }) }
    if (l === 'eval:clore') { j.clore = prompt; return rep(clore) }
    if (l.startsWith('deleguer:')) return { statut: 'indisponible' }
    if (l.startsWith('juger:')) { j.juges.push({ prompt, opts }); return { apparies: [0], peut_etre: [], raison: 'même cause' } }
    if (opts.agentType) {
      const c = /review-eval-(\w+)/.exec(prompt)?.[1]
      j.evts.push('relire:' + c)
      if (jette.includes(c)) throw new Error('revue cassée')
      await new Promise(r => setTimeout(r, attente))
      return { findings: [{ ...GRAVE, fichier: fichierRevue }] }
    }
    return { refute: false, raison: '' }
  }
  const resultat = await corps(agent, null, () => {}, () => {}, { mode: 'eval', banc: BANC, jeu: JEU, ...args }, parallel, pipeline)
  return { j, resultat }
}
// Caractérisation du mode normal : l'objet de retour, les appels (label, phase, agentType, model, effort, prompt) et les log,
// figés dans review_caracterisation.json avant le refactor en revue({ cible, contrat, cwd }). Régénérer : CARACTERISER=1 node test_review.mjs
const FIXTURE = new URL('review_caracterisation.json', import.meta.url).pathname
const instantane = async (args, opts) => {
  const { appels, resultat } = await lancer(args, opts)
  return JSON.parse(JSON.stringify({ retour: resultat, appels: [...appels.tout].sort((a, b) => a.label.localeCompare(b.label)), logs: [...appels.logs].sort() }))
}
const CARACTERISATION = {
  'sans délégation': () => instantane({ cible: 'diff' }),
  'rapport délégué': () => instantane({ cible: 'diff' }, { passeur: { statut: 'rapport', modele: 'gemini-4-neon-medium', findings: [GRAVE, { ...GRAVE, gravite: 'basse', ligne: 9 }] } }),
  'cible PR': () => instantane({ cible: 'pr 58' }),
  'contrat': () => instantane({ cible: 'diff', contrat: 'ajouter X sans toucher Y', auteur: 'google' }),
}

const cas = {
  ...Object.fromEntries(Object.entries(CARACTERISATION).map(([nom, f]) => [`caractérisation du mode normal : ${nom}`, async () => {
    const obtenu = await f()
    if (process.env.CARACTERISER) { const tout = existsSync(FIXTURE) ? JSON.parse(readFileSync(FIXTURE, 'utf8')) : {}; tout[nom] = obtenu; writeFileSync(FIXTURE, JSON.stringify(tout, null, 1) + '\n'); return }
    assert.deepEqual(obtenu, JSON.parse(readFileSync(FIXTURE, 'utf8'))[nom])
  }])),
  'cwd : le passeur lance `cd \'<cwd>\' && script`, apostrophe échappée ; sans cwd, jamais de cd': async () => {
    for (const [cwd, attendu] of [['/tmp/wt', "cd '/tmp/wt' && python3 "], ["/tmp/it's", "cd '/tmp/it'\\''s' && python3 "]]) {
      const prompts = []
      const agent = async (prompt, opts = {}) => { if (opts.label.startsWith('deleguer:')) { prompts.push(prompt); return { statut: 'indisponible' } } return opts.agentType ? { findings: [] } : { refute: false, raison: '' } }
      await corpsRevue(cwd)(agent, null, () => {}, () => {}, {}, parallel, pipeline)
      assert.equal(prompts.length, 3)
      assert.ok(prompts.every(p => p.includes('\n' + attendu)), cwd)
    }
    const { appels } = await lancer({ cible: 'diff' })
    assert.ok(appels.passeurs.every(p => !p.prompt.includes('cd \'')))
  },
  'eval sans banc ni jeu : erreur, aucun appel d\'agent': async () => {
    for (const a of [{ banc: undefined }, { jeu: undefined }, { banc: undefined, jeu: undefined }]) {
      const { j, resultat } = await lancerEval(a)
      assert.equal(resultat.statut, 'erreur'); assert.equal(j.prompts.length, 0)
    }
  },
  'eval : banc ou jeu avec quote, « .. » ou $ rejeté sans aucun appel': async () => {
    for (const a of [{ banc: "/x'; rm -rf ~; '" }, { banc: '/lab/../etc' }, { jeu: "/a/b'.json" }, { jeu: '/a/../b.json' }, { banc: '/a/$(id)' }]) {
      const { j, resultat } = await lancerEval(a)
      assert.equal(resultat.statut, 'erreur', JSON.stringify(a)); assert.equal(j.prompts.length, 0)
    }
  },
  'eval : les commandes de banc sont entre apostrophes et passent par sf-relay en haiku': async () => {
    const { j } = await lancerEval({ oui: true })
    const p = j.prompts.find(x => x.opts.label === 'eval:preparer:f1')
    assert.ok(p.prompt.includes(`python3 '${BANC}/banc/review/eval.py' preparer --jeu '${JEU}' --cas 'f1'`))
    for (const x of j.prompts.filter(x => x.opts.label.startsWith('eval:'))) { assert.equal(x.opts.agentType, 'agentkit:sf-relay'); assert.equal(x.opts.model, 'haiku') }
  },
  'eval : preparer avant la revue, nettoyer après, même si la revue jette ; le cas qui jette est un echec et le run partiel': async () => {
    const { j, resultat } = await lancerEval({ oui: true }, { jette: ['f2'] })
    for (const c of ['f1', 'f2']) {
      const i = k => j.evts.indexOf(k)
      assert.ok(i('preparer:' + c) >= 0 && i('preparer:' + c) < i('relire:' + c) && i('relire:' + c) < i('nettoyer:' + c), c)
    }
    assert.ok(j.evts.includes('nettoyer:s1'))
    assert.deepEqual(resultat.echecs.map(e => e.id), ['f2'])
    assert.equal(resultat.partiel, true)
    assert.match(j.clore, /clore --jeu '[^']+' --partiel /)
    const cas = JSON.parse(/<<'FIN_EVAL'\n([\s\S]*)\nFIN_EVAL$/.exec(j.clore)[1]).cas
    assert.equal(cas.find(c => c.id === 'f2').statut, 'echec'); assert.equal(cas.find(c => c.id === 'f1').statut, 'ok')
    assert.equal(resultat.statut, 'ok'); assert.match(resultat.chat, /^Rappel 1\/1( · |$)/)
  },
  'eval : la revue tourne dans la copie, les relecteurs ne reçoivent ni sha, ni message ou diff du correctif, ni chemin du banc': async () => {
    const { j } = await lancerEval({ oui: true })
    const relecteurs = j.prompts.filter(x => /^(deleguer|verifier|relire):/.test(x.opts.label))
    assert.ok(relecteurs.length > 0)
    for (const x of relecteurs) {
      assert.ok(!/DIFFCORR|sha-du-correctif|banc\/review|lab dir/.test(x.prompt), x.opts.label)
      if (x.opts.label.startsWith('deleguer:')) assert.match(x.prompt, /\ncd '\/tmp\/review-eval-\w+' && python3 /)
    }
    assert.ok(relecteurs.some(x => x.prompt.includes('contrat f1')))
  },
  'eval : juge appelé (sonnet) seulement si un problème vise un fichier du correctif, avec le diff du correctif': async () => {
    let r = await lancerEval({ oui: true }, { fichierRevue: 'autre.py' })
    assert.equal(r.j.juges.length, 0)
    assert.ok(!r.j.clore.includes('"juge"'))
    r = await lancerEval({ oui: true }, { fichierRevue: 'src/x.py' })
    assert.equal(r.j.juges.length, 2)  // f1 et f2 ; pas le sain
    assert.equal(r.j.juges[0].opts.model, 'sonnet')
    // Le juge lit le diff dans le fichier rendu par `cas` ; le fichier est nettoyé ensuite.
    assert.ok(r.j.juges[0].prompt.includes("lis le fichier '/tmp/review-eval-DIFFCORRf"))
    assert.deepEqual(r.j.patchs.sort(), ['eval:nettoyer:f1:diff', 'eval:nettoyer:f2:diff'])
    assert.ok(r.j.clore.includes('"apparies":[0]'))
    // clore ne reçoit que ce qu'il compte : ni texte de problème ni fichier (le passeur retape cette entrée).
    assert.ok(r.j.clore.includes('"problemes":[{"bloquant":true},') && !r.j.clore.includes('"probleme"'))
  },
  // Le moteur de workflow refuse Date.now() / new Date() (ils cassent la reprise) : le mode eval ne doit pas en dépendre.
  'eval : aucun appel à Date (interdit par le moteur de workflow)': async () => {
    const vrai = Date.now
    Date.now = () => { throw new Error('Date.now() interdit dans un workflow') }
    try {
      const { resultat } = await lancerEval({ oui: true })
      assert.equal(resultat.statut, 'ok')
    } finally { Date.now = vrai }
  },
  // Run réel du 2026-12-15 : haiku a mal recopié une longue ligne (JSON tronqué). Seule une lecture pure est relancée.
  'eval : sortie illisible relancée une fois pour lister, jamais pour preparer (copie déjà créée)': async () => {
    const r = await lancerEval({ oui: true }, { casse: { 'eval:lister': 1 } })
    assert.equal(r.resultat.statut, 'ok'); assert.equal(r.j.prompts.filter(x => x.opts.label === 'eval:lister').length, 2)
    const r2 = await lancerEval({ oui: true }, { casse: { 'eval:preparer:s1': 1 } })
    assert.deepEqual(r2.resultat.echecs.map(e => e.id), ['s1'])
    assert.equal(r2.j.prompts.filter(x => x.opts.label === 'eval:preparer:s1').length, 1)
    // La copie a pu être créée avant la recopie ratée : le run le dit (restes, partiel), il ne l'ignore pas.
    assert.equal(r2.resultat.restes.length, 1); assert.match(r2.resultat.restes[0], /s1/)
    assert.equal(r2.resultat.partiel, true)
  },
  'eval : variante transmise à clore si c\'est un mot simple, ignorée sinon': async () => {
    assert.match((await lancerEval({ oui: true, variante: 'grille-gravite' })).j.clore, / --variante grille-gravite <</)
    for (const v of ["x' ; rm", '--partiel', '-x', 'a'.repeat(41)]) assert.ok(!(await lancerEval({ oui: true, variante: v })).j.clore.includes('--variante'), v)
  },
  'eval : nettoyage raté => chemin signalé dans restes et run partiel': async () => {
    const r = await lancerEval({ oui: true }, { nettoyerDiff: { ok: false, raison: 'refusé' } })
    assert.deepEqual(r.resultat.restes.sort(), ['/tmp/review-eval-DIFFCORRf1.patch', '/tmp/review-eval-DIFFCORRf2.patch'])
    assert.equal(r.resultat.partiel, true); assert.match(r.j.clore, / --partiel /)
  },
  'eval : --sf dit qui a relu (repli compté), pilote sans ligne d\'historique': async () => {
    let r = await lancerEval({ oui: true })  // passeur indisponible : tout sur Claude
    assert.match(r.j.clore, / --sf non <</); assert.match(r.resultat.chat, /relecture\(s\) sur Claude faute de sf/)
    assert.ok(!r.j.clore.includes('--sans-historique'))
    r = await lancerEval({ limite: 1 })
    assert.match(r.j.clore, / --partiel --sans-historique /)
  },
  'eval : au plus 4 cas en parallèle (parallelisme plafonné, réglable à la baisse)': async () => {
    const cas = Array.from({ length: 9 }, (_, i) => ({ id: 'f' + i, type: 'fautif' }))
    assert.equal((await lancerEval({ oui: true }, { cas, attente: 5 })).j.max, 4)
    assert.equal((await lancerEval({ oui: true, parallelisme: 50 }, { cas, attente: 5 })).j.max, 4)
    assert.equal((await lancerEval({ oui: true, parallelisme: 2 }, { cas, attente: 5 })).j.max, 2)
  },
  'eval limite:1 : un seul fautif joué, run partiel': async () => {
    const { j, resultat } = await lancerEval({ limite: 1 })
    assert.deepEqual(j.evts.filter(e => e.startsWith('preparer:')), ['preparer:f1'])
    assert.equal(resultat.partiel, true)
    assert.match(j.clore, / --partiel /)
  },
  'eval sans oui : accord-requis sans jouer ; accord inutile sous 0,50 $ estimé': async () => {
    let r = await lancerEval({})
    assert.equal(r.resultat.statut, 'accord-requis'); assert.deepEqual(r.j.evts, ['lister'])
    r = await lancerEval({ cout_pilote: 0.3 })
    assert.equal(r.resultat.statut, 'accord-requis'); assert.equal(r.resultat.estimation_usd, 0.9); assert.deepEqual(r.j.evts, ['lister'])
    r = await lancerEval({ cout_pilote: 0.1 })
    assert.equal(r.resultat.statut, 'ok'); assert.ok(r.j.evts.includes('preparer:f1'))
  },
  'eval : clore refusé ou jeu illisible => statut erreur, nettoyage déjà fait': async () => {
    const r = await lancerEval({ oui: true }, { clore: { ok: false, raison: 'jeu inconnu' } })
    assert.equal(r.resultat.statut, 'erreur'); assert.equal(r.resultat.raison, 'jeu inconnu')
    assert.equal(r.j.evts.filter(e => e.startsWith('nettoyer:')).length, 3)
  },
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
