// Pont OpenCode (v1 et v2) vers agentkit-hook-bridge (hooks agentkit, atm, qa).
// Déployé par l'installeur agentkit dans ~/.config/opencode/plugins/agentkit-bridge.js.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

const BRIDGE_BIN = process.env.AGENTKIT_HOOK_BRIDGE || process.env.ASIF_HOOK_BRIDGE || join(homedir(), ".local", "share", "agentkit", "bin", "agentkit-hook-bridge");
const MANIFEST = process.env.AGENTKIT_OPENCODE_HOOKS_MANIFEST || process.env.ASIF_OPENCODE_HOOKS_MANIFEST || join(homedir(), ".config", "opencode", "agentkit-hooks-manifest.json");

function callBridge(event, payload, timeoutMs = 15000) {
  if (!existsSync(BRIDGE_BIN) || !existsSync(MANIFEST)) return null;
  try {
    const res = spawnSync(
      BRIDGE_BIN,
      ["--from", "opencode", "--event", event, "--manifest", MANIFEST],
      {
        input: JSON.stringify(payload),
        encoding: "utf8",
        timeout: timeoutMs,
      },
    );
    if (res.status !== 0 || !res.stdout || !res.stdout.trim()) return null;
    return JSON.parse(res.stdout.trim());
  } catch {
    return null;
  }
}

function extractPromptText(parts) {
  if (!Array.isArray(parts)) return "";
  return parts
    .filter((p) => p && (p.type === "text" || typeof p.text === "string"))
    .map((p) => p.text || "")
    .join("\n")
    .trim();
}

export const AgentkitBridgePlugin = async (ctx) => {
  const cwd = ctx?.directory || process.cwd();
  const sessionContext = new Map();
  const pendingPromptContext = new Map();

  return {
    "chat.message": async (input, output) => {
      const sid = input?.sessionID || "default";
      const prompt = extractPromptText(output?.parts);
      if (!prompt) return;
      const res = callBridge("UserPromptSubmit", { sessionID: sid, cwd, prompt });
      if (res?.additionalContext) {
        pendingPromptContext.set(sid, res.additionalContext);
      }
    },

    "experimental.chat.system.transform": async (input, output) => {
      const sid = input?.sessionID || "default";
      if (!sessionContext.has(sid)) {
        const res = callBridge("SessionStart", { sessionID: sid, cwd });
        sessionContext.set(sid, res?.additionalContext || "");
      }
      const baseCtx = sessionContext.get(sid);
      if (baseCtx && Array.isArray(output?.system)) {
        output.system.push(baseCtx);
      }
      const promptCtx = pendingPromptContext.get(sid);
      if (promptCtx && Array.isArray(output?.system)) {
        pendingPromptContext.delete(sid);
        output.system.push(promptCtx);
      }
    },

    "tool.execute.before": async (input, output) => {
      const res = callBridge("PreToolUse", {
        sessionID: input?.sessionID || "default",
        cwd,
        tool: input?.tool || "",
        args: output?.args || {},
      }, 75000);
      if (res && (res.decision === "deny" || res.decision === "ask")) {
        throw new Error(res.reason || "Action bloquée par un garde agentkit.");
      }
    },

    "tool.execute.after": async (input, output) => {
      const res = callBridge("PostToolUse", {
        sessionID: input?.sessionID || "default",
        cwd,
        tool: input?.tool || "",
        args: input?.args || {},
        response: typeof output?.output === "string" ? output.output.slice(0, 1000) : "",
      });
      if (res?.additionalContext && typeof output?.output === "string") {
        output.output = `${output.output}\n\n${res.additionalContext}`;
      }
    },
  };
};

export default AgentkitBridgePlugin;
