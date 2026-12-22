/** Usual commands that have another name in pi. */
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent'

const EFFORTS = ['off', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'] as const

export default function commandAliasesExtension(pi: ExtensionAPI) {
  if (process.env.PI_CODE_SUBAGENT === '1') return
  pi.registerCommand('clear', {
    description: 'New conversation (like /new)',
    handler: async (_args, ctx) => {
      await ctx.newSession()
    },
  })
  pi.registerCommand('exit', {
    description: 'Quit (like /quit)',
    handler: async (_args, ctx) => ctx.shutdown(),
  })
  pi.registerCommand('effort', {
    description: `Thinking level: ${EFFORTS.join(', ')}`,
    getArgumentCompletions: (prefix) => EFFORTS.filter((e) => e.startsWith(prefix)).map((e) => ({ value: e, label: e })),
    handler: async (args, ctx) => {
      const wanted = args.trim() || (await ctx.ui.select('Thinking level', [...EFFORTS]))
      if (!wanted) return
      const level = EFFORTS.find((e) => e === wanted)
      if (level) pi.setThinkingLevel(level)
      ctx.ui.notify(level ? `Effort: ${pi.getThinkingLevel()}` : `Unknown level: ${wanted}`, level ? 'info' : 'warning')
    },
  })
}
