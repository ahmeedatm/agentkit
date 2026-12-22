/**
 * How a child agent is configured before it is spawned: its system prompt, its own
 * memory store, the tools it resolves to, its CLI arguments and its hook environment.
 *
 * Separate from the runner so the shape of a child can be asserted without spawning
 * one, and from the extension body so the factory keeps only schema and dispatch.
 */

import * as os from 'node:os'

import type { AgentRunRequest } from '../internal/agent-run.ts'
import { expandSkillToolNames } from '../internal/claude-tool-names.ts'
import { sliceBytes } from '../internal/output-guard.ts'
import { pluginSkills } from '../skills.ts'
import { agentModel } from '../internal/tiers.ts'
import { type AgentConfig, expandMcpToolPatterns, withPreloadedSkills } from './agents.ts'
/** The system prompt for Claude's experimental `type: "agent"` hooks: the subagent
 * inspects with read-only tools and returns the same JSON decision a command hook's
 * stdout carries. A hook-supplied `systemPrompt` is appended after it. */
export const AGENT_HOOK_SYSTEM = [
  'You are a Claude Code agent hook verifying whether an action should proceed.',
  'Use the Read, Grep, and Glob tools to inspect files as needed before deciding.',
  'When done, respond with ONLY a JSON object and nothing else:',
  '{"hookSpecificOutput":{"permissionDecision":"allow"|"deny"|"ask","permissionDecisionReason":"<short reason>"}}',
  'Use "allow" to let the action proceed, "deny" to block it, "ask" to require the user to confirm.',
].join('\n')

/** The agent a context: fork skill runs as when it names none: full toolset, no
 * extra system prompt (the child keeps pi's default), the skill content as the
 * task. */
export function forkAgent(request: Pick<AgentRunRequest, 'model' | 'systemPrompt'>): AgentConfig {
  return {
    name: 'fork',
    description: 'forked skill run',
    systemPrompt: request.systemPrompt ?? '',
    ...(request.model ? { model: request.model } : {}),
    source: 'builtin',
    filePath: '',
  }
}

/** A throwaway agent config for one agent-hook run: read-only inspection tools, the
 * hook's model (a fast default when unset), and the decision-returning system prompt. */
export function buildHookAgent(request: Pick<AgentRunRequest, 'model' | 'systemPrompt'>): AgentConfig {
  return {
    name: 'agent-hook',
    description: 'Verifies a hook condition using read-only inspection tools.',
    tools: ['read', 'grep', 'find'],
    model: request.model,
    systemPrompt: request.systemPrompt ? `${AGENT_HOOK_SYSTEM}\n\n${request.systemPrompt}` : AGENT_HOOK_SYSTEM,
    source: 'builtin',
    filePath: '',
  }
}

/** The child's --append-system-prompt body: the skills-preloaded prompt plus the
 * agent memory section, without a stray separator when either part is empty. */
export function childPromptBody(agent: AgentConfig, skillRoots: string[]): string {
  // A plugin agent is named `<plugin>:<agent>`; its bare skill names prefer that plugin.
  const ownPlugin = agent.source === 'plugin' ? agent.name.slice(0, agent.name.indexOf(':')) : undefined
  return withPreloadedSkills(agent.systemPrompt, agent.skills, skillRoots, agent.skills?.length ? pluginSkills(os.homedir()) : [], ownPlugin)
}

/** The parent's MCP tool aliases, published by the mcp extension on the shared bus;
 * the module-level seam matches setMcpToolCaller's. Children read the same MCP config
 * files, so the parent's roster is the translation table for server-level patterns. */
let knownMcpAliases: ReadonlyArray<{ pi: string; claude: string }> = []

export function setKnownMcpAliases(aliases: ReadonlyArray<{ pi: string; claude: string }>): void {
  knownMcpAliases = aliases
}

/** pi's built-in ToolName union (core/tools/index.d.ts; the package's export map
 * does not expose allToolNames, so this mirrors it) plus the tools pi-code's own
 * extensions register in a child. Claude's capitalized spellings fold onto these. */
const CHILD_TOOL_NAMES = new Set(['read', 'bash', 'edit', 'write', 'grep', 'find', 'ls', 'web_fetch', 'web_search', 'list_mcp_resources', 'read_mcp_resource', 'AskUserQuestion', 'slash_command', 'Skill', 'ExitPlanMode'].map((n) => n.toLowerCase()))

/** Claude: when no entry in a `tools` list resolves to a tool, the subagent fails
 * to launch with an error naming the entries, instead of running tool-less. */
export function unresolvedToolsError(agent: AgentConfig): string | undefined {
  if (!agent.tools || agent.tools.length === 0) return undefined
  const fold = (name: string): string => name.toLowerCase().replaceAll('-', '_')
  const known = new Set(knownMcpAliases.map((alias) => fold(alias.pi)))
  const resolves = expandMcpToolPatterns(agent.tools, knownMcpAliases).some((entry) => CHILD_TOOL_NAMES.has(fold(entry)) || known.has(fold(entry)))
  if (resolves) return undefined
  return `Agent "${agent.name}" would launch with zero tools: no entry in [${agent.tools.join(', ')}] resolves to a tool.`
}

/** CLI args shared by foreground and background children, from the agent's config. */
export function agentInvocationArgs(agent: AgentConfig, aliasModel?: string): string[] {
  const args: string[] = ['--mode', 'json', '-p', '--no-session']
  // A concrete model wins; otherwise a Claude tier alias resolved against the models
  // this user can actually run; then CLAUDE_CODE_SUBAGENT_MODEL, per Claude's model
  // order (invocation model, frontmatter model, this variable, the session model).
  // pi reads a thinking level from the model pattern's :suffix when a model is
  // pinned, and from --thinking otherwise.
  // Claude exempts the two built-ins from the environment variable: "Setting
  // CLAUDE_CODE_SUBAGENT_MODEL by itself doesn't change the model the built-in Explore and
  // Plan subagents run on." A model they name themselves, or one the invocation names,
  // still applies.
  const exemptFromEnvModel = agent.source === 'builtin' && (agent.name === 'Explore' || agent.name === 'Plan')
  const model = agentModel(agent.model ?? agent.modelAlias ?? aliasModel ?? (exemptFromEnvModel ? undefined : process.env.CLAUDE_CODE_SUBAGENT_MODEL))
  if (model) args.push('--model', agent.effort && !/:(off|minimal|low|medium|high|xhigh|max)$/.test(model) ? `${model}:${agent.effort}` : model)
  else if (agent.effort) args.push('--thinking', agent.effort)
  // Claude's mcp__<server> / mcp__* patterns expand against the parent's MCP roster;
  // without this a server-level deny removed nothing (fail open) and a server-level
  // grant granted nothing.
  if (agent.tools && agent.tools.length > 0) args.push('--tools', expandMcpToolPatterns(expandSkillToolNames(agent.tools), knownMcpAliases).join(','))
  if (agent.disallowedTools && agent.disallowedTools.length > 0) args.push('--exclude-tools', expandMcpToolPatterns(expandSkillToolNames(agent.disallowedTools), knownMcpAliases).join(','))
  // Claude: "Explore and Plan are the only subagents that omit CLAUDE.md" (and no
  // field or setting changes which agents skip them), to keep research fast.
  if (agent.source === 'builtin' && (agent.name === 'Explore' || agent.name === 'Plan')) args.push('--no-context-files')
  return args
}

/** Claude's agent-frontmatter hooks ride to the child as env; the child's hooks
 * extension merges them for the run only (they die with the process, matching
 * "only while that subagent is running"). Stop converts to SubagentStop, the
 * event the child fires when it completes, as Claude documents. */
export function agentHooksEnv(agent: AgentConfig, agentId: string): Record<string, string> {
  if (!agent.hooks) return {}
  const hooks: Record<string, unknown> = { ...agent.hooks }
  const stop = hooks.Stop
  delete hooks.Stop
  if (Array.isArray(stop)) hooks.SubagentStop = [...(Array.isArray(hooks.SubagentStop) ? (hooks.SubagentStop as unknown[]) : []), ...stop]
  return { PI_CODE_AGENT_HOOKS: JSON.stringify({ agent: agent.name, id: agentId, hooks }) }
}

/** This string becomes the whole of one argv element to the spawned child
 * (run.ts, `spawn(..., { shell: false })`). Linux's MAX_ARG_STRLEN, a per-argument
 * limit distinct from the much larger total ARG_MAX, is 128KiB; confirmed on a real
 * Linux host that a single argv string over it fails execve with E2BIG. Neither the
 * model's task text nor a SubagentStart hook's additionalContext is capped
 * upstream, so this is where the assembled string caps itself. The budget leaves
 * headroom under the hard limit for the "Task: " prefix, the notice below, and
 * platforms whose limit differs from Linux's. */
const TASK_ARGV_MAX_BYTES = 96 * 1024

/** The task argument with any SubagentStart hook context ahead of it, per Claude:
 * "added to the subagent's context at the start of its conversation, before its
 * first prompt". Capped as one combined string, since either the context or the
 * task alone can already be oversized. */
export function taskWithStartContext(task: string, contexts: string[]): string {
  const context = contexts.filter(Boolean).join('\n')
  const assembled = context ? `${context}\n\nTask: ${task}` : `Task: ${task}`
  if (Buffer.byteLength(assembled, 'utf-8') <= TASK_ARGV_MAX_BYTES) return assembled
  const kept = sliceBytes(assembled, TASK_ARGV_MAX_BYTES)
  return `${kept}\n\n[truncated: too long for the child process to receive]`
}
