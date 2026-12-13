#!/usr/bin/env bun

interface ContextWindow {
  total_input_tokens: number;
  total_output_tokens: number;
  context_window_size: number;
  current_usage: {
    input_tokens: number;
    output_tokens: number;
    cache_creation_input_tokens: number;
    cache_read_input_tokens: number;
  } | null;
  used_percentage: number | null;
  remaining_percentage: number | null;
}

interface RateLimit {
  used_percentage: number;
  resets_at: number;
}

interface StatusLineInput {
  session_id: string;
  session_name?: string;
  transcript_path: string;
  cwd: string;
  model: {
    id: string;
    display_name: string;
  };
  workspace: {
    current_dir: string;
    project_dir: string;
    added_dirs: string[];
    git_worktree?: string;
  };
  version: string;
  output_style: {
    name: string;
  };
  context_window: ContextWindow;
  rate_limits?: {
    five_hour?: RateLimit;
    seven_day?: RateLimit;
  };
  vim?: {
    mode: "INSERT" | "NORMAL";
  };
  agent?: {
    name: string;
    type?: string;
  };
  worktree?: {
    name: string;
    path: string;
    branch?: string;
    original_cwd: string;
    original_branch?: string;
  };
}

// ANSI color codes
const RESET = "\x1b[0m";
const BOLD = "\x1b[1m";
const DIM = "\x1b[2m";

// Foreground colors
const FG_WHITE = "\x1b[97m";
const FG_CYAN = "\x1b[36m";
const FG_GREEN = "\x1b[32m";
const FG_YELLOW = "\x1b[33m";
const FG_RED = "\x1b[31m";
const FG_BLUE = "\x1b[34m";
const FG_MAGENTA = "\x1b[35m";
const FG_GRAY = "\x1b[90m";

// Background colors (subtle)
const BG_DARK = "\x1b[48;5;235m";

function colorForPercentage(pct: number, inverse = false): string {
  if (inverse) {
    // For "used" percentage: green=low, yellow=mid, red=high
    if (pct < 50) return FG_GREEN;
    if (pct < 80) return FG_YELLOW;
    return FG_RED;
  } else {
    // For "remaining" percentage: green=high, yellow=mid, red=low
    if (pct > 50) return FG_GREEN;
    if (pct > 20) return FG_YELLOW;
    return FG_RED;
  }
}

function formatTimeRemaining(resetAtUnix: number): string {
  const now = Math.floor(Date.now() / 1000);
  const diff = resetAtUnix - now;

  if (diff <= 0) return "maintenant";

  const hours = Math.floor(diff / 3600);
  const minutes = Math.floor((diff % 3600) / 60);

  if (hours > 0) {
    return `${hours}h${minutes.toString().padStart(2, "0")}m`;
  }
  return `${minutes}m`;
}

function buildBar(percentage: number, width = 8): string {
  const filled = Math.round((percentage / 100) * width);
  const empty = width - filled;
  const color = colorForPercentage(percentage, true);
  return `${color}${"█".repeat(filled)}${FG_GRAY}${"░".repeat(empty)}${RESET}`;
}

function sep(color = FG_GRAY): string {
  return `${color} │ ${RESET}`;
}

async function main(): Promise<void> {
  const chunks: Buffer[] = [];
  for await (const chunk of process.stdin) {
    chunks.push(chunk as Buffer);
  }
  const raw = Buffer.concat(chunks).toString("utf-8").trim();

  if (!raw) {
    process.stdout.write("");
    return;
  }

  let input: StatusLineInput;
  try {
    input = JSON.parse(raw) as StatusLineInput;
  } catch {
    process.stdout.write("");
    return;
  }

  const parts: string[] = [];

  // ── MODEL ────────────────────────────────────────────────────────
  const modelShort = input.model.display_name
    .replace("Claude ", "")
    .replace(" Sonnet", " Son.")
    .replace(" Haiku", " Hai.")
    .replace(" Opus", " Opus");

  parts.push(`${FG_BLUE}⬡ ${modelShort}${RESET}`);

  // ── CONTEXT WINDOW ───────────────────────────────────────────────
  const ctx = input.context_window;
  if (ctx.used_percentage !== null && ctx.used_percentage !== undefined) {
    const usedPct = Math.round(ctx.used_percentage);
    const bar = buildBar(usedPct);
    const color = colorForPercentage(usedPct, true);
    const usedTokens = Math.round((usedPct / 100) * ctx.context_window_size);
    const tokenLabel = usedTokens >= 1000 ? `${Math.round(usedTokens / 1000)}k` : `${usedTokens}`;
    parts.push(
      `${FG_GRAY}context ${bar} ${color}${tokenLabel}${RESET}`
    );
  }

  // ── RATE LIMITS ──────────────────────────────────────────────────
  const limits = input.rate_limits;
  if (limits) {
    const limitParts: string[] = [];

    if (limits.five_hour) {
      const pct = Math.round(limits.five_hour.used_percentage);
      const timeLeft = formatTimeRemaining(limits.five_hour.resets_at);
      const color = colorForPercentage(pct, true);
      const bar = buildBar(pct, 6);
      limitParts.push(
        `${FG_GRAY}5h ${bar} ${color}${pct}%${RESET}${FG_GRAY} ${timeLeft}${RESET}`
      );
    }

    if (limitParts.length > 0) {
      parts.push(...limitParts);
    }
  }

  // ── VIM MODE ─────────────────────────────────────────────────────
  if (input.vim) {
    const vimColor = input.vim.mode === "INSERT" ? FG_GREEN : FG_YELLOW;
    parts.push(`${vimColor}${BOLD}${input.vim.mode}${RESET}`);
  }

  // ── AGENT ────────────────────────────────────────────────────────
  if (input.agent) {
    parts.push(`${FG_CYAN}⚙ ${input.agent.name}${RESET}`);
  }

  const line = parts.join(sep());
  process.stdout.write(line);
}

main().catch(() => {
  process.stdout.write("");
});
