/**
 * `/diff [base]`: show the current change in the session, without sending it to the model.
 * Secret files are named, never shown. See docs/diff.md.
 */
import { homedir } from "node:os";
import type { ExtensionAPI, Theme } from "@earendil-works/pi-coding-agent";
import { Text } from "@earendil-works/pi-tui";
import { collectDiff, type Diff } from "../review/diff.ts";

const ENTRY = "diff-view";
const FOLDED_LINES = 40;

function color(line: string, theme: Theme): string {
  if (line.startsWith("diff --git")) return theme.fg("accent", line);
  if (line.startsWith("+") && !line.startsWith("+++")) return theme.fg("toolDiffAdded", line);
  if (line.startsWith("-") && !line.startsWith("---")) return theme.fg("toolDiffRemoved", line);
  return theme.fg("toolDiffContext", line);
}

function notes(diff: Diff): string[] {
  return [
    diff.skipped.length ? `Secret files changed, not shown: ${diff.skipped.join(", ")}` : "",
    diff.truncated ? "The change is too large: it is cut." : "",
  ].filter(Boolean);
}

export default function diffView(pi: ExtensionAPI) {
  // An entry is shown in the session and is never part of what the model reads.
  pi.registerEntryRenderer<Diff>(ENTRY, (entry, { expanded }, theme) => {
    if (!entry.data) return undefined;
    const lines = entry.data.text.replace(/\n$/, "").split("\n");
    const shown = expanded ? lines : lines.slice(0, FOLDED_LINES);
    const more = lines.length - shown.length;
    const text = [
      ...shown.map((line) => color(line, theme)),
      ...(more ? [theme.fg("dim", `... ${more} more lines (expand to see them)`)] : []),
      ...notes(entry.data).map((note) => theme.fg("warning", note)),
    ];
    return new Text(text.join("\n"), 1, 0);
  });

  pi.registerCommand("diff", {
    description: "Show the current change: /diff [base branch]",
    handler: async (args, ctx) => {
      const tell = (text: string, level: "warning" | "error") =>
        ctx.mode === "print" ? console.error(text) : ctx.ui.notify(text, level);
      try {
        const diff = await collectDiff(ctx.cwd, args.trim() || undefined, homedir());
        if (!diff.text && !diff.skipped.length) return tell("diff: no change", "warning");
        pi.appendEntry(ENTRY, diff);
        if (ctx.mode === "print") console.log([diff.text, ...notes(diff)].join("\n"));
      } catch (error) {
        tell(`diff: ${error instanceof Error ? error.message : error}`, "error");
      }
    },
  });
}
