/**
 * MCP servers of the plugins and of the existing configuration, handed to pi's MCP client (pi 0.99 and later).
 * An enterprise policy (managed-mcp.json, allow/deny lists) that pi cannot enforce stops the servers from being taken over; those of pi's own mcp.json are not affected.
 */
import * as fs from 'node:fs'
import * as os from 'node:os'
import type { ExtensionAPI, ExtensionContext } from '@earendil-works/pi-coding-agent'
import { cliSettings } from '../internal/cli-settings.ts'
import { MCP_TOOLS_CHANNEL } from '../internal/mcp-alias.ts'
import { installedPlugins } from '../internal/plugins.ts'
import { isProjectApproved, isProjectApprovedSilently } from '../internal/project-approval.ts'
import { claudeSettingsChain } from '../internal/settings-chain.ts'
import { errorMessage } from '../internal/values.ts'
import { claudeProjectConfigPaths, claudeUserConfigPaths, disabledServerNames, loadConfigFrom, loadPluginServers, loadUserScope, type ServerConfig } from './config.ts'
import { nativeMode, nativeToolAliases, piMcpRunning, toNativeServer } from './native.ts'
import { loadManagedMcpServers, mcpAllowDeny, projectServerPolicy, splitByPolicy } from './policy.ts'

export default function mcpExtension(pi: ExtensionAPI) {
  const registered = new Set<string>()

  const register = (servers: Record<string, ServerConfig>, ctx: ExtensionContext): void => {
    const session = { projectDir: ctx.cwd, sessionId: ctx.sessionManager.getSessionId() }
    for (const [name, config] of Object.entries(servers)) {
      let translated: ReturnType<typeof toNativeServer>
      try {
        if (config.pluginDataDir) fs.mkdirSync(config.pluginDataDir, { recursive: true })
        translated = toNativeServer(name, config, session)
      } catch (e) {
        ctx.ui.notify(`Malformed MCP server ${name}: ${errorMessage(e)}`, 'warning')
        continue
      }
      if (!('native' in translated)) {
        ctx.ui.notify(`MCP server ${name} not taken over in pi: ${translated.reason}`, 'warning')
        continue
      }
      if (registered.has(translated.native.name)) continue
      try {
        pi.registerMcpServer(translated.native.name, translated.native.config)
        registered.add(translated.native.name)
      } catch (e) {
        ctx.ui.notify(`MCP server ${name}: ${errorMessage(e)}`, 'warning')
      }
    }
  }

  pi.on('session_start', async (_event, ctx) => {
    if (!piMcpRunning(pi.getCommands())) return // --no-mcp
    const home = os.homedir()
    const policy = mcpAllowDeny(claudeSettingsChain(ctx.cwd, home, isProjectApprovedSilently(ctx)))
    if (!nativeMode(pi, loadManagedMcpServers(), policy)) {
      ctx.ui.notify('MCP servers not taken over: a server policy is set and pi cannot enforce it. Those of its own mcp.json stay connected.', 'warning')
      return
    }
    const disabled = disabledServerNames(home, ctx.cwd)
    const enabled = (s: Record<string, ServerConfig>) => Object.fromEntries(Object.entries(s).filter(([name]) => !disabled.has(name)))
    const userServers = enabled({ ...loadPluginServers(installedPlugins(home), ctx.cwd), ...loadUserScope(home, ctx.cwd, claudeUserConfigPaths(home)) })

    // Servers provided by the repository: only once the project is approved; they then override those of the same name.
    const projectServers = cliSettings().sources.has('project') ? enabled(loadConfigFrom(claudeProjectConfigPaths(ctx.cwd))) : {}
    if (Object.keys(projectServers).length > 0 && (await isProjectApproved(ctx))) {
      const { consented, gated } = splitByPolicy(projectServers, projectServerPolicy(ctx.cwd, home, true))
      Object.assign(userServers, consented, gated)
    }
    register(userServers, ctx)
  })

  pi.on('session_shutdown', () => {
    for (const name of registered) {
      try {
        pi.unregisterMcpServer(name)
      } catch {
        // the session is closing: nothing to remove
      }
    }
    registered.clear()
  })

  // MCP tools arrive after session_start: the name table is republished on every turn (hook matchers).
  pi.on('turn_start', () => pi.events.emit(MCP_TOOLS_CHANNEL, nativeToolAliases(pi.getAllTools(), registered)))
}
