/** Temps actif et tokens : `neufs` = entrée hors cache + écriture cache + sortie ; `relus` = lecture du cache. */
export type Mesure = { ms: number; neufs: number; relus: number }

export type Tache = {
  id: string
  sujet: string
  statut: 'pending' | 'in_progress' | 'completed'
  estBloquee: boolean
  mesure: Mesure
}

export type Etat = {
  session: string
  taches: Tache[]
  /** Dernière tâche passée en cours : elle reçoit le temps et les tokens. */
  active: string | null
  hors: Mesure
  /** Heure du dernier événement compté, en ms. */
  dernier: number
  /** Vrai pendant que Claude travaille ; l'attente de l'utilisateur n'est pas comptée. */
  estEnTour: boolean
}

declare module 'claude-code' {
  interface PluginState {
    'agentkit': { etat: Shaped<Etat>; heure: number }
  }
}
