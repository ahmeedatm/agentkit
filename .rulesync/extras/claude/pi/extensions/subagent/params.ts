/**
 * The subagent tool schema and the result types derived from it. Kept apart from the
 * dispatch so the mode runners can name their own parameters without importing the
 * extension entry point back.
 */

import type { AgentToolResult } from '@earendil-works/pi-agent-core'
import { type Static, Type } from 'typebox'

import { stringEnum } from '../internal/string-enum.ts'
import type { SingleResult, SubagentDetails } from './types.ts'

export const TaskItem = Type.Object({
  agent: Type.String({ description: 'Name of the agent to invoke' }),
  task: Type.String({ description: 'Task to delegate to the agent' }),
  cwd: Type.Optional(Type.String({ description: 'Working directory for the agent process' })),
})

export const ChainItem = Type.Object({
  agent: Type.String({ description: 'Name of the agent to invoke' }),
  task: Type.String({ description: 'Task with optional {previous} placeholder for prior output' }),
  cwd: Type.Optional(Type.String({ description: 'Working directory for the agent process' })),
})

const AgentScopeSchema = stringEnum(['user', 'project', 'both'] as const, {
  description: 'Which agent directories to use. Omitted, an approved project resolves to "both" and an unapproved one to "user"; "both" includes project-local agents.',
})

export const SubagentParams = Type.Object({
  agent: Type.Optional(Type.String({ description: 'Name of the agent to invoke (for single mode)' })),
  task: Type.Optional(Type.String({ description: 'Task to delegate (for single mode)' })),
  tasks: Type.Optional(Type.Array(TaskItem, { description: 'Array of {agent, task} for parallel execution' })),
  chain: Type.Optional(Type.Array(ChainItem, { description: 'Array of {agent, task} for sequential execution' })),
  agentScope: Type.Optional(AgentScopeSchema),
  confirmProjectAgents: Type.Optional(Type.Boolean({ description: 'Prompt before running project-local agents. Default: true.', default: true })),
  cwd: Type.Optional(Type.String({ description: 'Working directory for the agent process (single mode)' })),
  background: Type.Optional(Type.Boolean({ description: 'Run the single-mode task in the background: returns a run id immediately and a notification arrives when it completes.' })),
  status: Type.Optional(Type.Boolean({ description: 'Set true (alone, no other params) to list background runs instead of running anything.' })),
  cancel: Type.Optional(Type.String({ description: 'Background run id to cancel (from the id returned when it started, or from status).' })),
  resume: Type.Optional(Type.String({ description: 'Finished background run id to continue with a follow-up task; the child keeps everything it already saw. Pass task with it.' })),
})

/** Schema seen by the model: the one of the Agent tool that rules, skills and hooks name. */
export const AgentParams = Type.Object({
  description: Type.Optional(Type.String({ description: 'Short (3-5 word) description of the task' })),
  subagent_type: Type.Optional(Type.String({ description: 'Exact name of the specialized agent, e.g. "agentkit:debugger"' })),
  prompt: Type.Optional(Type.String({ description: 'The task for the agent, self-contained' })),
  model: Type.Optional(stringEnum(['haiku', 'sonnet', 'opus'] as const, { description: "Tier, resolved at the session's provider: haiku = fast, sonnet = medium, opus = strong" })),
  run_in_background: Type.Optional(Type.Boolean({ description: 'Return a run id at once; a notification arrives on completion' })),
  cwd: Type.Optional(Type.String({ description: 'Working directory for the agent' })),
  status: Type.Optional(Type.Boolean({ description: 'true, alone: list background runs' })),
  cancel: Type.Optional(Type.String({ description: 'Background run id to cancel' })),
  resume: Type.Optional(Type.String({ description: 'Finished background run id to continue, with a new prompt' })),
})

export function toInternal(p: Static<typeof AgentParams>): SubagentParamsStatic {
  const { subagent_type, prompt, run_in_background, description: _d, model: _m, ...rest } = p
  return { ...rest, ...(subagent_type ? { agent: subagent_type } : {}), ...(prompt ? { task: prompt } : {}), ...(run_in_background ? { background: true } : {}) }
}

/**
 * pi only sets a tool result's error flag when execute() throws; a returned isError is
 * ignored (docs/extensions.md, "Signaling errors"). Throwing here would be worse: the
 * agent loop replaces the result with createErrorToolResult(message), discarding the
 * details renderResult needs to show the failed agent's transcript. The failure is
 * carried in the content text instead, which is what reaches the model.
 */
export type ToolResult = AgentToolResult<SubagentDetails>
export type SubagentMode = 'single' | 'parallel' | 'chain'
export type MakeDetails = (mode: SubagentMode) => (results: SingleResult[]) => SubagentDetails
export type SubagentParamsStatic = Static<typeof SubagentParams>
export type ChainStepParam = Static<typeof ChainItem>
export type TaskItemParam = Static<typeof TaskItem>
