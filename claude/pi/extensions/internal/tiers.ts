/**
 * Subagent model tiers (haiku = fast, sonnet = medium, opus and fable = strong), always at the session's provider:
 * a "sonnet" agent launched from a Grok session never goes to a separately billed provider.
 * Column `pi-<provider>` of models.json, otherwise the session's model.
 */
import * as fs from 'node:fs'

const TIERS = { haiku: 'fast', sonnet: 'medium', opus: 'strong', fable: 'strong' } as const

interface Model {
  id: string
  name?: string
  provider: string
}

let current: Model | undefined
let available: ReadonlyArray<Model> = []

/** To call at startup, on every model change and before every agent. */
export function trackSession(model: Model | undefined, list: ReadonlyArray<Model> = []): void {
  current = model
  available = list
}

/** The models the session can use without changing provider. */
export const ofProvider = <M>(list: ReadonlyArray<M>, provider: string | undefined): M[] =>
  provider === undefined ? [...list] : list.filter((m) => (m as { provider?: string }).provider === provider)

function column(provider: string): Record<string, string | null> | undefined {
  try {
    const file = new URL('../../../models.json', import.meta.url)
    return JSON.parse(fs.readFileSync(file, 'utf-8')).columns?.[`pi-${provider}`]
  } catch {
    return undefined
  }
}

/**
 * Model actually passed to the subagent, wherever the request comes from (call, front matter, variable, hook, skill):
 * a tier becomes the one of the session's provider; a specific model is kept only if that provider has it;
 * otherwise, the session's model.
 */
export function agentModel(requested?: string): string | undefined {
  if (!current) return requested // unknown session: nothing to compare with
  const { provider } = current
  const session = `${provider}/${current.id}`
  if (!requested || requested === 'inherit') return session
  const [, base, thinking = ''] = /^(.*?)(:(?:off|minimal|low|medium|high|xhigh|max))?$/.exec(requested) as RegExpExecArray
  const own = ofProvider(available, provider)
  const id = base.startsWith(`${provider}/`) ? base.slice(provider.length + 1) : base
  if (id === current.id || own.some((m) => m.id === id)) return `${provider}/${id}${thinking}`
  const alias = (Object.keys(TIERS) as (keyof typeof TIERS)[]).find((a) => base.toLowerCase().includes(a))
  if (!alias) return session
  const wanted = column(provider)?.[TIERS[alias]]
  if (wanted) return wanted
  const latest = provider === 'anthropic' ? own.map((m) => m.id).filter((x) => x.includes(alias)).sort().at(-1) : undefined
  return latest ? `${provider}/${latest}` : session
}
