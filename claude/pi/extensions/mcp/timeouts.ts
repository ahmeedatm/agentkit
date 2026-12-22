/** Timeouts and types kept from pi-code, without its MCP client: here pi connects the servers itself. */
import { parseNumericEnv } from '../internal/values.ts'
import type { ServerConfig } from './config.ts'

export const MAX_TIMER_MS = 2_147_483_647
const STDIO_MS = 1_800_000
const REMOTE_MS = 300_000

export interface OAuthServerConfig {
  clientId?: string
  callbackPort?: number
  scopes?: string
  authServerMetadataUrl?: string
}

export interface SessionDirs {
  projectDir: string
  sessionId?: string
}

/** OAuth callback port requested by MCP_OAUTH_CALLBACK_PORT, or undefined. */
export function envCallbackPort(env: NodeJS.ProcessEnv = process.env): number | undefined {
  const port = Number(env.MCP_OAUTH_CALLBACK_PORT?.trim() || Number.NaN)
  return Number.isInteger(port) && port > 0 ? port : undefined
}

/** Single timeout of a call (pi restarts it on each progress): tolerated inactivity, capped by MCP_TOOL_TIMEOUT. */
export function callBudgetMs(config: ServerConfig): number {
  const declared = typeof config.timeout === 'number' && config.timeout >= 1000 ? config.timeout : 0
  const idle = Math.max('url' in config ? REMOTE_MS : STDIO_MS, declared)
  const wall = parseNumericEnv(process.env.MCP_TOOL_TIMEOUT ?? '')
  return Math.min(wall !== undefined && wall > 0 ? Math.min(wall, idle) : idle, MAX_TIMER_MS)
}
