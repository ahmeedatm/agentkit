import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Mesure } from '../types'
import { appliquer, compter, depuisAppel, duree, plus, ranger, rejouer, vide } from './compteur'

const PANNEAU = 'taches'
const TITRE = 'Tâches'
const MORCEAU = 4 * 1024 * 1024

const etat = atom({ plugin: 'agentkit', key: 'etat' } as const, vide(''), { shape: 'etat-1' })
const heure = atom({ plugin: 'agentkit', key: 'heure' } as const, 0)

const chiffres = (m: Mesure): string =>
  `${duree(m.ms)} · ${compter(m.neufs)} tokens · ${compter(m.relus)} relus`

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    if (!e.isInteractive) {
      return next(e)
    }

    await $.command.register({ name: 'taches', description: 'Affiche la liste de tâches, avec le temps et les tokens' })

    const lire = async (chemin: string): Promise<string> => {
      const { size } = await $.fs.stat(chemin)
      let texte = ''

      for (let debut = 0; debut < size; debut += MORCEAU) {
        texte += await $.fs.read(chemin, { offset: debut, length: MORCEAU })
      }

      return texte
    }

    const session = await $.session.id()

    // Session reprise, ou mod chargé en route : le compte est refait depuis les transcripts.
    if ((await read($, etat)).session !== session) {
      const { transcriptPath } = await $.session.info()
      const principal = transcriptPath === '' ? '' : await lire(transcriptPath).catch(() => '')
      const dossier = `${transcriptPath.replace(/\.jsonl$/, '')}/subagents`
      const fichiers = principal === '' ? [] : await $.fs.list(dossier).catch(() => [])
      const agents: string[] = []

      for (const f of fichiers) {
        if (f.kind === 'file' && f.name.endsWith('.jsonl')) {
          agents.push(await lire(`${dossier}/${f.name}`).catch(() => ''))
        }
      }

      const repris = rejouer(session, principal, agents)
      await update($, etat, () => repris)
    }

    $.clock.every(1000, async () => {
      if ((await read($, etat)).estEnTour) {
        const t = await $.clock.now()
        await update($, heure, () => t)
      }
    })
    void $.ui.open({ id: PANNEAU, title: TITRE, columns: 52, backgroundColor: 'transparent' })

    return next(e)
  })

  on('command.run', { command: 'taches' }, async $ => {
    await $.ui.open({ id: PANNEAU, title: TITRE, columns: 52, backgroundColor: 'transparent' })

    return { text: 'Panneau des tâches ouvert.' }
  })

  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) {
      const t = await $.clock.now()
      await update($, etat, x => appliquer(x, { type: 'tour', estDebut: true }, t))
    }

    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) {
      const t = await $.clock.now()
      await update($, etat, x => appliquer(x, { type: 'tour', estDebut: false }, t))
    }

    return next(e)
  })

  // La requête est comptée sur la tâche active à son départ, sous-agents compris.
  on('turn.step', async function* ($, e, next) {
    const tache = (await read($, etat)).active
    const reponse = yield* next(e)
    const usage = reponse.usage

    if (usage !== null) {
      const t = await $.clock.now()
      await update($, etat, x => appliquer(x, { type: 'usage', tache, usage }, t))
    }

    return reponse
  })

  on('tool.call', { tool: ['TaskCreate', 'TaskUpdate'] }, async ($, e, next) => {
    const fait = await next(e)

    if (fait.deny === undefined && fait.isError !== true) {
      const evenement = depuisAppel(e.tool, { ...e }, fait.result)

      if (evenement !== null) {
        const t = await $.clock.now()
        await update($, etat, x => appliquer(x, evenement, t))
      }
    }

    return fait
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Pane', requestId: PANNEAU }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const brut = await read($, etat)
    const t = await read($, heure)
    const x = brut.estEnTour && t > brut.dernier ? appliquer(brut, { type: 'tour', estDebut: true }, t) : brut
    const rangs = ranger(x.taches)
    const total = rangs.filter(r => r.niveau === 0).reduce((m, r) => plus(m, r.total), x.hors)
    const faites = x.taches.filter(tache => tache.statut === 'completed').length
    // 2 lignes par tâche ; en-tête, hors tâche, total et « plus haut » en prennent 6.
    const place = Math.max(1, Math.floor((e.props.scroll.bodyRows - 6) / 2))
    const caches = Math.max(0, rangs.length - place)

    return (
      <Box flexDirection="column">
        <Text bold>
          {faites}/{x.taches.length} terminées
        </Text>
        {rangs.length === 0 && <Text dimColor>Aucune tâche pour l’instant.</Text>}
        {caches > 0 && <Text dimColor>↑ {caches} plus haut</Text>}
        {rangs.slice(caches).map(({ tache, niveau, total: m }) => {
          const estActive = tache.id === x.active
          const estFaite = tache.statut === 'completed'
          const signe = tache.estBloquee && !estFaite ? '!' : estFaite ? '✓' : estActive ? '▶' : '○'
          const couleur = tache.estBloquee && !estFaite ? 'warning' : estFaite ? 'success' : estActive ? 'claude' : 'inactive'

          return (
            <Box flexDirection="column" paddingLeft={niveau * 2}>
              <Text wrap="truncate-end" bold={estActive} dimColor={estFaite}>
                <Text color={couleur}>{signe}</Text> {tache.sujet}
              </Text>
              <Text wrap="truncate-end" dimColor>
                {'  '}
                {m.ms + m.neufs + m.relus > 0 ? chiffres(m) : estFaite ? 'non mesurée (jamais passée en cours)' : 'à faire'}
              </Text>
            </Box>
          )
        })}
        <Text wrap="truncate-end" dimColor>
          Hors tâche : {chiffres(x.hors)}
        </Text>
        <Text wrap="truncate-end" bold>
          Total : {chiffres(total)}
        </Text>
      </Box>
    )
  })
}
