import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Mesure } from '../types'
import { appliquer, compter, depuisAppel, duree, plus, ranger, rejouer, titre, vide } from './compteur'

const PANNEAU = 'taches'
const TITRE = 'Tâches'
const MORCEAU = 4 * 1024 * 1024

const etat = atom({ plugin: 'agentkit', key: 'etat' } as const, vide(''), { shape: 'etat-1' })
const heure = atom({ plugin: 'agentkit', key: 'heure' } as const, 0)

// « 10 min 24 » fait 9 caractères : 10 garde un espace avec le titre.
const COLONNE_TEMPS = 10
const COLONNE_TOKENS = 8

/** Les deux colonnes de droite, vides tant que rien n'est mesuré. */
const colonnes = (temps: string, tokens: string): string => temps.padStart(COLONNE_TEMPS) + tokens.padStart(COLONNE_TOKENS)
const chiffres = (m: Mesure): string => colonnes(duree(m.ms), compter(m.neufs))
const estVide = (m: Mesure): boolean => m.ms + m.neufs + m.relus === 0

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
    // Une ligne par tâche ; en-tête, « plus haut », pied (4) et titre actif replié (2) en prennent 8.
    const place = Math.max(1, e.props.scroll.bodyRows - 8)
    const caches = Math.max(0, rangs.length - place)

    if (rangs.length === 0 && estVide(total)) {
      return <Text dimColor>Aucune tâche</Text>
    }

    return (
      <Box flexDirection="column">
        <Box>
          <Box flexGrow={1} flexShrink={1}>
            <Text bold wrap="truncate-end">
              {rangs.length === 0 ? 'Aucune tâche' : `Tâches ${faites}/${x.taches.length}`}
            </Text>
          </Box>
          <Box flexShrink={0}>
            <Text dimColor>{colonnes('temps', 'tokens')}</Text>
          </Box>
        </Box>
        {caches > 0 && <Text dimColor>↑ {caches} plus haut</Text>}
        {rangs.slice(caches).map(({ tache, niveau, total: m }) => {
          const estActive = tache.id === x.active
          const estFaite = tache.statut === 'completed'
          const signe = tache.estBloquee && !estFaite ? '!' : estFaite ? '✓' : estActive ? '▶' : '○'
          const couleur = tache.estBloquee && !estFaite ? 'warning' : estFaite ? 'success' : estActive ? 'claude' : 'inactive'

          return (
            <Box paddingLeft={niveau * 2}>
              <Box flexShrink={0} width={2}>
                <Text color={couleur}>{signe}</Text>
              </Box>
              <Box flexGrow={1} flexShrink={1}>
                <Text wrap={estActive ? 'wrap' : 'truncate-end'} bold={estActive} dimColor={estFaite}>
                  {titre(tache.sujet)}
                </Text>
              </Box>
              <Box flexShrink={0}>
                <Text dimColor={!estActive}>{estVide(m) ? colonnes(estFaite ? '–' : '', '') : chiffres(m)}</Text>
              </Box>
            </Box>
          )
        })}
        <Box flexDirection="column" marginTop={1}>
          {rangs.length > 0 && !estVide(x.hors) && (
            <Box justifyContent="space-between">
              <Text dimColor>Hors tâche</Text>
              <Text dimColor>{chiffres(x.hors)}</Text>
            </Box>
          )}
          <Box justifyContent="space-between">
            <Text bold>Total</Text>
            <Text bold>{chiffres(total)}</Text>
          </Box>
          {total.relus > 0 && (
            <Box justifyContent="space-between">
              <Text dimColor>Relus du cache</Text>
              <Text dimColor>{compter(total.relus)}</Text>
            </Box>
          )}
        </Box>
      </Box>
    )
  })
}
