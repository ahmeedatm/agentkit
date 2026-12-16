import type { Etat, Mesure, Tache } from '../types'

export type Usage = {
  input_tokens?: number
  output_tokens?: number
  cache_read_input_tokens?: number
  cache_creation_input_tokens?: number
}

export type Evenement =
  | { type: 'tour'; estDebut: boolean }
  | { type: 'creer'; id: string; sujet: string }
  | { type: 'modifier'; id: string; statut?: string; sujet?: string; bloque?: unknown }
  | { type: 'usage'; tache: string | null; usage: Usage }

const ZERO: Mesure = { ms: 0, neufs: 0, relus: 0 }

export const vide = (session: string): Etat => ({
  session,
  taches: [],
  active: null,
  hors: ZERO,
  dernier: 0,
  estEnTour: false,
})

export const plus = (a: Mesure, b: Mesure): Mesure => ({
  ms: a.ms + b.ms,
  neufs: a.neufs + b.neufs,
  relus: a.relus + b.relus,
})

const ajouter = (etat: Etat, id: string | null, m: Mesure): Etat =>
  id !== null && etat.taches.some(t => t.id === id)
    ? { ...etat, taches: etat.taches.map(t => (t.id === id ? { ...t, mesure: plus(t.mesure, m) } : t)) }
    : { ...etat, hors: plus(etat.hors, m) }

/** Le temps écoulé depuis le dernier événement va à la tâche active, seulement pendant un tour. */
export const avancer = (etat: Etat, t: number): Etat => {
  const ms = etat.estEnTour && etat.dernier > 0 ? Math.max(0, t - etat.dernier) : 0

  return { ...(ms > 0 ? ajouter(etat, etat.active, { ...ZERO, ms }) : etat), dernier: Math.max(t, etat.dernier) }
}

const modifier = (etat: Etat, e: Extract<Evenement, { type: 'modifier' }>): Etat => {
  const cible = etat.taches.find(t => t.id === e.id)

  if (cible === undefined) {
    return etat
  }

  const reste = etat.taches.filter(t => t.id !== e.id)
  const autre = [...reste].reverse().find(t => t.statut === 'in_progress')?.id ?? null
  const suivante = etat.active === e.id ? autre : etat.active

  if (e.statut === 'deleted') {
    return { ...etat, taches: reste, active: suivante, hors: plus(etat.hors, cible.mesure) }
  }

  const neuve: Tache = {
    ...cible,
    sujet: e.sujet ?? cible.sujet,
    statut: (e.statut as Tache['statut'] | undefined) ?? cible.statut,
    estBloquee: e.bloque === undefined ? cible.estBloquee : Boolean(e.bloque),
  }

  return {
    ...etat,
    taches: etat.taches.map(t => (t.id === e.id ? neuve : t)),
    active: e.statut === 'in_progress' ? e.id : e.statut === undefined ? etat.active : suivante,
  }
}

export const appliquer = (avant: Etat, e: Evenement, t: number): Etat => {
  const etat = avancer(avant, t)

  switch (e.type) {
    case 'tour':
      return { ...etat, estEnTour: e.estDebut }
    case 'creer':
      return etat.taches.some(x => x.id === e.id)
        ? etat
        : {
            ...etat,
            taches: [
              ...etat.taches,
              { id: e.id, sujet: e.sujet, statut: 'pending', estBloquee: false, mesure: ZERO },
            ],
          }
    case 'modifier':
      return modifier(etat, e)
    case 'usage':
      return ajouter(etat, e.tache, mesurer(e.usage))
  }
}

export const mesurer = (u: Usage): Mesure => ({
  ms: 0,
  neufs: (u.input_tokens ?? 0) + (u.cache_creation_input_tokens ?? 0) + (u.output_tokens ?? 0),
  relus: u.cache_read_input_tokens ?? 0,
})

// --- Reprise : refaire le compte à partir des transcripts ---

type Ligne = {
  type?: string
  subtype?: string
  timestamp?: string
  isSidechain?: boolean
  toolUseResult?: unknown
  message?: {
    id?: string
    stop_reason?: string | null
    usage?: Usage
    content?: string | { type?: string; text?: string; id?: string; tool_use_id?: string; name?: string; input?: Record<string, unknown> }[]
  }
}

const lire = (ligne: string): Ligne | null => {
  try {
    return JSON.parse(ligne) as Ligne
  } catch {
    return null
  }
}

const utile = (l: string): boolean =>
  l.includes('"type":"assistant"') || l.includes('"type":"user"') || l.includes('"turn_duration"')

export const rejouer = (session: string, principal: string, agents: readonly string[]): Etat => {
  let etat = vide(session)
  const usages = new Map<string, { tache: string | null; usage: Usage }>()
  const appels = new Map<string, { nom: string; entree: Record<string, unknown> }>()
  const frise: { t: number; active: string | null }[] = []

  for (const brut of principal.split('\n')) {
    const l = utile(brut) ? lire(brut) : null
    const t = Date.parse(l?.timestamp ?? '')

    if (l === null || Number.isNaN(t) || l.isSidechain === true) {
      continue
    }

    const contenu = l.message?.content
    const blocs = Array.isArray(contenu) ? contenu : []

    if (l.type === 'system') {
      etat = appliquer(etat, { type: 'tour', estDebut: false }, t)
      continue
    }

    if (l.type === 'assistant') {
      etat = avancer(etat, t)
      const id = l.message?.id

      if (id !== undefined && l.message?.usage !== undefined) {
        usages.set(id, { tache: usages.get(id)?.tache ?? etat.active, usage: l.message.usage })
      }

      for (const b of blocs) {
        if (b.type === 'tool_use' && b.id !== undefined && (b.name === 'TaskCreate' || b.name === 'TaskUpdate')) {
          appels.set(b.id, { nom: b.name, entree: b.input ?? {} })
        }
      }

      continue
    }

    const resultat = blocs.find(b => b.type === 'tool_result')

    if (resultat === undefined) {
      const texte = typeof contenu === 'string' ? contenu : (blocs[0]?.text ?? '')
      etat = appliquer(etat, { type: 'tour', estDebut: !texte.startsWith('[Request interrupted') }, t)
      continue
    }

    const appel = appels.get(resultat.tool_use_id ?? '')
    const e = appel === undefined ? null : depuisAppel(appel.nom, appel.entree, l.toolUseResult)
    etat = e === null ? avancer(etat, t) : appliquer(etat, e, t)
    frise.push({ t, active: etat.active })
  }

  for (const u of usages.values()) {
    etat = ajouter(etat, u.tache, mesurer(u.usage))
  }

  for (const texte of agents) {
    const vus = new Map<string, { t: number; usage: Usage }>()

    for (const brut of texte.split('\n')) {
      const l = brut.includes('"type":"assistant"') ? lire(brut) : null
      const id = l?.message?.id

      if (id !== undefined && l?.message?.usage !== undefined) {
        vus.set(id, { t: vus.get(id)?.t ?? Date.parse(l.timestamp ?? ''), usage: l.message.usage })
      }
    }

    for (const { t, usage } of vus.values()) {
      const tache = [...frise].reverse().find(f => f.t <= t)?.active ?? null
      etat = ajouter(etat, tache, mesurer(usage))
    }
  }

  return { ...etat, estEnTour: false }
}

/** L'événement que vaut un appel réussi de TaskCreate ou TaskUpdate, ou null. */
export const depuisAppel = (nom: string, entree: Record<string, unknown>, resultat: unknown): Evenement | null => {
  const r = (typeof resultat === 'object' && resultat !== null ? resultat : {}) as {
    task?: { id?: string; subject?: string }
    success?: boolean
  }

  if (nom === 'TaskCreate') {
    return r.task?.id === undefined
      ? null
      : { type: 'creer', id: r.task.id, sujet: r.task.subject ?? String(entree.subject ?? '') }
  }

  if (nom !== 'TaskUpdate' || r.success !== true) {
    return null
  }

  const meta = entree.metadata as Record<string, unknown> | undefined

  return {
    type: 'modifier',
    id: String(entree.taskId),
    ...(typeof entree.status === 'string' ? { statut: entree.status } : {}),
    ...(typeof entree.subject === 'string' ? { sujet: entree.subject } : {}),
    ...(meta !== undefined && 'bloque' in meta ? { bloque: meta.bloque } : {}),
  }
}

// --- Affichage ---

const NUMERO = /^(\d+(?:\.\d+)*)[.)]?\s+/

export type Rang = { tache: Tache; niveau: number; total: Mesure }

/** Les tâches en arbre : « 2.1 … » sous la dernière « 2 … » ; un parent additionne ses enfants. */
export const ranger = (taches: readonly Tache[]): Rang[] => {
  const enfants = new Map<string | null, Tache[]>()
  const parNumero = new Map<string, string>()

  for (const t of taches) {
    const n = NUMERO.exec(t.sujet)?.[1]
    const pere = n?.includes('.') === true ? parNumero.get(n.slice(0, n.lastIndexOf('.'))) : undefined
    const cle = pere ?? null
    enfants.set(cle, [...(enfants.get(cle) ?? []), t])

    if (n !== undefined) {
      parNumero.set(n, t.id)
    }
  }

  const visiter = (t: Tache, niveau: number): Rang[] => {
    const sous = (enfants.get(t.id) ?? []).map(x => visiter(x, niveau + 1))
    const total = sous.reduce((m, r) => plus(m, r[0]?.total ?? ZERO), t.mesure)

    return [{ tache: t, niveau, total }, ...sous.flat()]
  }

  return (enfants.get(null) ?? []).flatMap(t => visiter(t, 0))
}

/** Titre affiché : sans le numéro d'étape, que le retrait montre déjà (« 2.1 Tester » → « Tester »). */
export const titre = (sujet: string): string => sujet.replace(/^(?:\d+(?:\.\d+)*[.)]|\d+(?:\.\d+)+)\s+/, '')

/** Secondes gardées sous une heure, pour que la colonne s'additionne à l'œil : « 42 s », « 3 min 12 », « 1 h 04 ». */
export const duree = (ms: number): string => {
  const s = Math.round(ms / 1000)
  const min = Math.floor(s / 60)

  if (s < 60) {
    return `${s} s`
  }

  const [grand, unite, petit] = min < 60 ? [min, 'min', s % 60] : [Math.floor(min / 60), 'h', min % 60]

  return `${grand} ${unite} ${String(petit).padStart(2, '0')}`
}

export const compter = (n: number): string => {
  if (n < 1000) {
    return String(n)
  }

  const [v, u] = n < 999_500 ? [n / 1000, 'k'] : [n / 1_000_000, 'M']

  return `${v < 10 ? v.toFixed(1).replace('.', ',') : Math.round(v)}${u}`
}
