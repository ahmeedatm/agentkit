/**
 * Claude Code style status line for Pi.
 *
 * Replaces Pi's built-in header/footer with the same one-line status line as
 * the usual one:
 *   ⬡ Model │ context ████░░░ 12k 45% │ 5h ██░░ 30% 2h15m │ 7d ... │ $0.42 $1.20/h │ +12 −3
 *
 * Rate limits are fetched from Anthropic's OAuth usage endpoint with the
 * credential Pi stores in ~/.pi/agent/auth.json.
 */

import { readFile } from "node:fs/promises";
import { homedir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { truncateToWidth } from "@earendil-works/pi-tui";

// Same ANSI palette as the Claude Code statusline script.
const RESET = "\x1b[0m";
const FG_BLUE = "\x1b[34m";
const FG_GREEN = "\x1b[32m";
const FG_YELLOW = "\x1b[33m";
const FG_RED = "\x1b[31m";
const FG_MAGENTA = "\x1b[35m";
const FG_GRAY = "\x1b[90m";

const WEEK_SECONDS = 7 * 24 * 3600;
const MIN_BURN_RATE_MS = 5 * 60 * 1000;
const USAGE_REFRESH_MS = 60_000;
const AGENT_DIR = process.env.PI_CODING_AGENT_DIR || join(homedir(), ".pi", "agent");
const AUTH_PATH = join(AGENT_DIR, "auth.json");

interface RateWindow {
	used: number;
	resetsAt: number;
}

interface UsageLimits {
	fiveHour: RateWindow | null;
	sevenDay: RateWindow | null;
	fetchedAt: number;
}

let usageLimits: UsageLimits | null = null;
let usageFetchInFlight: Promise<void> | undefined;
let activeContext: ExtensionContext | undefined;

function colorForPercentage(pct: number): string {
	if (pct < 50) return FG_GREEN;
	if (pct < 80) return FG_YELLOW;
	return FG_RED;
}

function formatTimeRemaining(resetAtUnix: number, now = Math.floor(Date.now() / 1000)): string {
	const diff = resetAtUnix - now;
	if (diff <= 0) return "now";
	const days = Math.floor(diff / 86400);
	const hours = Math.floor(diff / 3600);
	const minutes = Math.floor((diff % 3600) / 60);
	if (days > 0) return `${days}d${(hours % 24).toString().padStart(2, "0")}h`;
	if (hours > 0) return `${hours}h${minutes.toString().padStart(2, "0")}m`;
	return `${minutes}m`;
}

function buildBar(percentage: number, width = 8): string {
	const filled = Math.max(0, Math.min(width, Math.round((percentage / 100) * width)));
	const empty = width - filled;
	const color = colorForPercentage(percentage);
	return `${color}${"█".repeat(filled)}${FG_GRAY}${"░".repeat(empty)}${RESET}`;
}

function sep(color = FG_GRAY): string {
	return `${color} │ ${RESET}`;
}

function formatUsd(usd: number): string {
	if (usd < 10) return `$${usd.toFixed(2)}`;
	if (usd < 100) return `$${usd.toFixed(1)}`;
	return `$${Math.round(usd)}`;
}

function weeklyPacingDelta(usedPct: number, resetsAt: number, now: number): number {
	const remaining = Math.min(Math.max(resetsAt - now, 0), WEEK_SECONDS);
	const elapsedPct = ((WEEK_SECONDS - remaining) / WEEK_SECONDS) * 100;
	return Math.round(usedPct - elapsedPct);
}

function formatPacing(delta: number): string {
	if (delta > 0) return `${delta > 5 ? FG_RED : FG_YELLOW}▲${delta}%${RESET}`;
	return `${FG_GREEN}▼${-delta}%${RESET}`;
}

/** The full name of a model, without its maker nor its provider: "Claude Haiku 5.5" -> "Haiku 5.5". */
export function formatModelLabel(raw: string): string {
	// "Anthropic: Claude Haiku 4.5" (OpenRouter), "GLM 5.3 Flash (Venice)"
	const name = raw.replace(/^[^:/]+:\s+/, "").replace(/\s+\(Venice\)$/, "").replace(/^Claude\s+/i, "")
		// The date stamp of a DeepSeek release, which the router leaves out too.
		.replace(/^(DeepSeek .+?) \d{4}$/, "$1")
		// "moonshotai/Kimi-K3": an id without a space keeps no provider.
		.replace(/^[^\s/]+\/(?=\S+$)/, "");
	if (/\s/.test(name) || name !== name.toLowerCase()) return name;
	// Only an id is known: "claude-opus-5-6" -> "Opus 5.6"
	return name
		.replace(/^claude-/, "")
		.replace(/(?<=-[a-z]*\d)-(?=\d(?![\da-z]))/g, ".")
		.replace(/-/g, " ")
		.replace(/\b(?:gpt|glm)\b/g, (word) => word.toUpperCase())
		.replace(/\b[a-z]/g, (letter) => letter.toUpperCase());
}

/** The model that answered last: its name when `nameOf` knows it, else its id. */
export function lastRoutedModel(
	branch: readonly { type: string; message?: Record<string, unknown> }[],
	nameOf?: (provider: string, id: string) => string | undefined,
): string | undefined {
	for (let i = branch.length - 1; i >= 0; i--) {
		const entry = branch[i];
		if (entry.type !== "message" || !entry.message) continue;
		const msg = entry.message;
		if (msg.role !== "assistant") continue;
		if (msg.stopReason === "error" || msg.stopReason === "aborted") continue;
		if (msg.api === "pi-virtual") continue;
		if (typeof msg.model === "string" && msg.model.length > 0) {
			return (typeof msg.provider === "string" ? nameOf?.(msg.provider, msg.model) : undefined) ?? msg.model;
		}
	}
	return undefined;
}

export function modelDisplay(
	model: { id: string; name?: string; api?: string } | undefined,
	routeStatus?: string,
	lastPhysicalModel?: string,
): string {
	if (!model) return "no model";
	const base = formatModelLabel(model.name || model.id);
	if (model.api !== "pi-virtual") return base;
	const target = routeStatus?.trim() || (lastPhysicalModel ? formatModelLabel(lastPhysicalModel) : undefined);
	return target && target !== base ? `${base} | ${target}` : base;
}

function modelShortName(ctx: ExtensionContext, routeStatus?: string): string {
	const lastPhysical =
		ctx.model?.api === "pi-virtual" && !routeStatus?.trim()
			? lastRoutedModel(
					ctx.sessionManager.getBranch() as readonly { type: string; message?: Record<string, unknown> }[],
					(provider, id) => ctx.modelRegistry.find(provider, id)?.name,
				)
			: undefined;
	return modelDisplay(ctx.model, routeStatus, lastPhysical);
}

async function readAnthropicOAuthToken(): Promise<string | undefined> {
	try {
		const parsed = JSON.parse(await readFile(AUTH_PATH, "utf-8")) as Record<string, unknown>;
		const cred = parsed.anthropic as Record<string, unknown> | undefined;
		if (cred?.type === "oauth" && typeof cred.access === "string" && cred.access.length > 0) {
			return cred.access;
		}
	} catch {
		// Missing/invalid auth file: no usage limits.
	}
	return undefined;
}

function parseRateWindow(value: unknown): RateWindow | null {
	if (!value || typeof value !== "object") return null;
	const record = value as Record<string, unknown>;
	const used =
		typeof record.utilization_precise === "number"
			? record.utilization_precise
			: typeof record.utilization === "number"
				? record.utilization
				: null;
	const resetsRaw = record.resets_at;
	let resetsAt: number | null = null;
	if (typeof resetsRaw === "string") {
		const ms = Date.parse(resetsRaw);
		if (Number.isFinite(ms)) resetsAt = Math.floor(ms / 1000);
	} else if (typeof resetsRaw === "number" && Number.isFinite(resetsRaw)) {
		resetsAt = resetsRaw > 1e12 ? Math.floor(resetsRaw / 1000) : Math.floor(resetsRaw);
	}
	if (used === null || resetsAt === null) return null;
	return { used, resetsAt };
}

async function refreshUsageLimits(): Promise<void> {
	if (usageFetchInFlight) return usageFetchInFlight;
	usageFetchInFlight = (async () => {
		try {
			const token = await readAnthropicOAuthToken();
			if (!token) return;
			const response = await fetch("https://api.anthropic.com/api/oauth/usage", {
				headers: {
					Authorization: `Bearer ${token}`,
					"anthropic-beta": "oauth-2025-04-20",
					"Content-Type": "application/json",
				},
				signal: AbortSignal.timeout(15_000),
			});
			if (!response.ok) return;
			const data = (await response.json()) as Record<string, unknown>;
			usageLimits = {
				fiveHour: parseRateWindow(data.five_hour),
				sevenDay: parseRateWindow(data.seven_day),
				fetchedAt: Date.now(),
			};
		} catch {
			// Keep last known limits and fail silently, like the Claude script.
		} finally {
			usageFetchInFlight = undefined;
		}
	})();
	return usageFetchInFlight;
}

function countPatchLines(patch: string): { added: number; removed: number } {
	let added = 0;
	let removed = 0;
	for (const line of patch.split("\n")) {
		if (line.startsWith("+++") || line.startsWith("---")) continue;
		if (line.startsWith("+")) added++;
		else if (line.startsWith("-")) removed++;
	}
	return { added, removed };
}

function countTextLines(text: string): number {
	if (!text) return 0;
	const lines = text.endsWith("\n") ? text.slice(0, -1).split("\n") : text.split("\n");
	return lines.length;
}

export default function (pi: ExtensionAPI) {
	let activeTui: { requestRender(): void } | undefined;
	let refreshTimer: ReturnType<typeof setInterval> | undefined;
	let linesAdded = 0;
	let linesRemoved = 0;
	const pendingWriteLines = new Map<string, number>();

	const requestRender = () => activeTui?.requestRender();

	const refreshUsage = (force = false) => {
		// The Claude usage endpoint only applies to the Anthropic provider.
		if (activeContext?.model?.provider !== "anthropic") return;
		if (!force && usageLimits && Date.now() - usageLimits.fetchedAt < USAGE_REFRESH_MS) return;
		void refreshUsageLimits().then(requestRender);
	};

	const updateLinesFromToolEnd = (toolName: string, toolCallId: string, result: unknown, isError: boolean) => {
		if (isError || !result || typeof result !== "object") return;
		const details = (result as { details?: unknown }).details;
		if (toolName === "edit" && details && typeof details === "object") {
			const patch = (details as { patch?: unknown }).patch;
			if (typeof patch === "string") {
				const counts = countPatchLines(patch);
				linesAdded += counts.added;
				linesRemoved += counts.removed;
			}
		} else if (toolName === "write") {
			linesAdded += pendingWriteLines.get(toolCallId) ?? 0;
		}
		pendingWriteLines.delete(toolCallId);
	};

	const seedLinesFromSession = (ctx: ExtensionContext) => {
		pendingWriteLines.clear();
		linesAdded = 0;
		linesRemoved = 0;
		const writeArgs = new Map<string, number>();
		for (const entry of ctx.sessionManager.getEntries()) {
			if (entry.type !== "message") continue;
			const message = entry.message;
			if (message.role === "assistant") {
				for (const block of message.content) {
					if (block && typeof block === "object" && block.type === "toolCall" && block.name === "write") {
						const content = (block.arguments as { content?: unknown } | undefined)?.content;
						if (typeof content === "string") writeArgs.set(block.id, countTextLines(content));
					}
				}
			} else if (message.role === "toolResult" && !message.isError) {
				if (message.toolName === "edit") {
					const patch = (message.details as { patch?: unknown } | undefined)?.patch;
					if (typeof patch === "string") {
						const counts = countPatchLines(patch);
						linesAdded += counts.added;
						linesRemoved += counts.removed;
					}
				} else if (message.toolName === "write") {
					linesAdded += writeArgs.get(message.toolCallId) ?? 0;
				}
			}
		}
	};

	pi.on("session_start", (_event, ctx) => {
		activeContext = ctx;
		// Remove Pi's startup/header information and replace the footer with the
		// Claude Code status line only.
		ctx.ui.setHeader(() => ({
			render: () => [],
			invalidate() {},
		}));

		ctx.ui.setWorkingVisible(true);

		seedLinesFromSession(ctx);
		refreshUsage(true);

		ctx.ui.setFooter((tui, _theme, footerData) => {
			activeTui = tui;
			let cachedEntryCount = -1;
			let cachedLeafId: string | null = null;
			let cachedSessionId = "";
			let cachedCost = 0;

			const getCost = () => {
				const sessionManager = ctx.sessionManager;
				const entries = sessionManager.getEntries();
				const entryCount = entries.length;
				const leafId = sessionManager.getLeafId();
				const sessionId = sessionManager.getSessionId();
				if (entryCount === cachedEntryCount && leafId === cachedLeafId && sessionId === cachedSessionId) {
					return cachedCost;
				}
				let cost = 0;
				for (const entry of entries) {
					if (entry.type === "usage") {
						cost += entry.usage.cost.total;
					} else if (entry.type === "message") {
						if (entry.message.role === "assistant") {
							cost += entry.message.usage.cost.total;
						} else if (entry.message.role === "toolResult" && entry.message.usage) {
							cost += entry.message.usage.cost.total;
						}
					} else if ((entry.type === "branch_summary" || entry.type === "compaction") && entry.usage) {
						cost += entry.usage.cost.total;
					}
				}
				cachedEntryCount = entryCount;
				cachedLeafId = leafId;
				cachedSessionId = sessionId;
				cachedCost = cost;
				return cost;
			};

			const getDurationMs = () => {
				const header = ctx.sessionManager.getHeader();
				const start = header?.timestamp ? Date.parse(header.timestamp) : NaN;
				if (Number.isFinite(start)) return Math.max(0, Date.now() - start);
				const entries = ctx.sessionManager.getEntries();
				const first = entries[0]?.timestamp ? Date.parse(entries[0].timestamp) : NaN;
				if (Number.isFinite(first)) return Math.max(0, Date.now() - first);
				return 0;
			};

			const buildStatusline = (width: number): string => {
				const parts: string[] = [];
				const now = Math.floor(Date.now() / 1000);

				// Model
				const routeStatus = footerData.getExtensionStatuses().get("model-route");
				parts.push(`${FG_BLUE}⬡ ${modelShortName(ctx, routeStatus)}${RESET}`);

				// Context window
				const usage = ctx.getContextUsage();
				if (usage && usage.percent !== null) {
					const usedPct = Math.round(usage.percent);
					const bar = buildBar(usedPct);
					const color = colorForPercentage(usedPct);
					const usedTokens = usage.tokens ?? Math.round((usedPct / 100) * usage.contextWindow);
					const tokenLabel = usedTokens >= 1000 ? `${Math.round(usedTokens / 1000)}k` : `${Math.round(usedTokens)}`;
					parts.push(`${FG_GRAY}context ${bar} ${color}${tokenLabel}${RESET}`);
				}

				// Rate limits (Claude plan only; other providers have no Claude usage endpoint)
				const limits = ctx.model?.provider === "anthropic" ? usageLimits : null;
				if (limits) {
					if (limits.fiveHour) {
						const pct = Math.round(limits.fiveHour.used);
						const timeLeft = formatTimeRemaining(limits.fiveHour.resetsAt, now);
						const color = colorForPercentage(pct);
						const bar = buildBar(pct, 6);
						parts.push(`${FG_GRAY}5h ${bar} ${color}${pct}%${RESET}${FG_GRAY} ${timeLeft}${RESET}`);
					}
					if (limits.sevenDay) {
						const pct = Math.round(limits.sevenDay.used);
						const timeLeft = formatTimeRemaining(limits.sevenDay.resetsAt, now);
						const color = colorForPercentage(pct);
						const bar = buildBar(pct, 6);
						const pacing = formatPacing(weeklyPacingDelta(pct, limits.sevenDay.resetsAt, now));
						parts.push(`${FG_GRAY}7d ${bar} ${color}${pct}%${RESET}${FG_GRAY} ${timeLeft}${RESET} ${pacing}`);
					}
				}

				// Session cost and burn rate
				const cost = getCost();
				const durationMs = getDurationMs();
				if (cost > 0 || durationMs > 0) {
					let costPart = `${FG_MAGENTA}${formatUsd(cost)}${RESET}`;
					if (durationMs >= MIN_BURN_RATE_MS) {
						const perHour = cost / (durationMs / 3_600_000);
						costPart += `${FG_GRAY} ${formatUsd(perHour)}/h${RESET}`;
					}
					parts.push(costPart);
				}

				// Lines changed
				if (linesAdded > 0 || linesRemoved > 0) {
					parts.push(`${FG_GREEN}+${linesAdded}${RESET} ${FG_RED}−${linesRemoved}${RESET}`);
				}

				return truncateToWidth(parts.join(sep()), Math.max(1, width), "");
			};

			const interval = setInterval(() => {
				refreshUsage();
				requestRender();
			}, 30_000);
			refreshTimer = interval;

			return {
				dispose() {
					clearInterval(interval);
					if (refreshTimer === interval) refreshTimer = undefined;
					if (activeTui === tui) activeTui = undefined;
				},
				invalidate() {},
				render(width: number): string[] {
					const plan = footerData.getExtensionStatuses().get("plan-mode");
					return plan ? [buildStatusline(width), truncateToWidth(`${plan} (shift+tab)`, width)] : [buildStatusline(width)];
				},
			};
		});
	});

	pi.on("session_shutdown", () => {
		if (refreshTimer) {
			clearInterval(refreshTimer);
			refreshTimer = undefined;
		}
		activeTui = undefined;
		activeContext = undefined;
	});

	pi.on("agent_settled", () => {
		refreshUsage();
		requestRender();
	});

	pi.on("model_select", (event, ctx) => {
		activeContext = ctx;
		if (event.model.provider !== "anthropic") {
			usageLimits = null;
		} else {
			refreshUsage(true);
		}
		requestRender();
	});

	pi.on("tool_call", (event) => {
		if (event.toolName === "write" && event.input && typeof event.input === "object") {
			const content = (event.input as { content?: unknown }).content;
			if (typeof content === "string") pendingWriteLines.set(event.toolCallId, countTextLines(content));
		}
	});

	pi.on("tool_execution_end", (event) => {
		updateLinesFromToolEnd(event.toolName, event.toolCallId, event.result, event.isError);
		requestRender();
	});

	pi.on("message_end", () => {
		requestRender();
	});

	pi.on("after_provider_response", (_event, ctx) => {
		activeContext = ctx;
		if (ctx.model?.provider === "anthropic") refreshUsage();
		requestRender();
	});
}
