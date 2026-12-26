/** How the reviewer process is started and what it is given. */
import { fileURLToPath } from "node:url";
import type { Diff } from "./diff.ts";

const file = (relative: string): string => fileURLToPath(new URL(relative, import.meta.url));

/**
 * A fresh Pi with read-only tools and no installed extensions (`pi-rewind` would delete this
 * session's checkpoints), no project settings and no context files. The guard and the
 * OpenRouter restriction are loaded back explicitly.
 */
export function reviewerArgs(model: string, thinking: string): string[] {
  return [
    "--print",
    "--no-session",
    "--no-extensions",
    "--extension",
    file("../guard/index.ts"),
    "--extension",
    file("../openrouter-privacy.ts"),
    "--no-mcp",
    "--no-approve",
    "--no-context-files",
    "--no-skills",
    "--no-prompt-templates",
    "--tools",
    "read,grep,find,ls",
    "--model",
    model,
    "--thinking",
    thinking,
    "--system-prompt",
    file("./reviewer.md"),
  ];
}

export function reviewerInput(diff: Diff, criteria: string | undefined): string {
  const parts = [
    criteria ? `# Project review criteria (REVIEW.md)\n\n${criteria}` : "",
    diff.skipped.length ? `Changed secret files, not shown: ${diff.skipped.join(", ")}` : "",
    diff.truncated ? "The change was too large and is cut: say that the review is partial." : "",
    `# Change to review\n\n${diff.text}`,
  ];
  return `${parts.filter(Boolean).join("\n\n")}\n`;
}
