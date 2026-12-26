/** `/review [base]`: a second, read-only Pi reviews the change. See docs/review.md. */
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { collectDiff } from "./diff.ts";
import { reviewerArgs, reviewerInput } from "./reviewer.ts";

const TIMEOUT_MS = 15 * 60 * 1000;

/** Run this same Pi again, with the review on stdin. */
function runReviewer(args: string[], cwd: string, input: string): Promise<string> {
  const script = process.argv[1];
  const [command, commandArgs] =
    script && existsSync(script) ? [process.execPath, [script, ...args]] : ["pi", args];
  return new Promise((resolve, reject) => {
    const child = spawn(command, commandArgs, { cwd, timeout: TIMEOUT_MS });
    let out = "";
    let err = "";
    child.stdout.setEncoding("utf8").on("data", (data: string) => {
      out += data;
    });
    child.stderr.setEncoding("utf8").on("data", (data: string) => {
      err += data;
    });
    child.on("error", reject);
    child.stdin.on("error", () => {}); // the exit code reports the failure
    child.on("close", (code) => {
      if (code === 0 && out.trim()) resolve(out.trim());
      else reject(new Error(err.trim().slice(-600) || `reviewer stopped (code ${code})`));
    });
    child.stdin.end(input);
  });
}

export default function review(pi: ExtensionAPI) {
  pi.registerCommand("review", {
    description: "Review the current change with a second, read-only Pi: /review [base branch]",
    handler: async (args, ctx) => {
      // `pi -p` shows neither notifications nor added messages: use the console.
      const tell = (text: string, level: "warning" | "error") =>
        ctx.mode === "print" ? console.error(text) : ctx.ui.notify(text, level);
      if (!ctx.model) return tell("review: no model selected", "error");
      try {
        const base = args.trim() || undefined;
        const diff = await collectDiff(ctx.cwd, base, homedir());
        if (!diff.text && !diff.skipped.length) {
          return tell("review: no change to review", "warning");
        }
        const criteria = join(ctx.cwd, "REVIEW.md");
        const input = reviewerInput(
          diff,
          existsSync(criteria) ? readFileSync(criteria, "utf8") : undefined,
        );
        ctx.ui.setStatus("review", "reviewing...");
        const model = `${ctx.model.provider}/${ctx.model.id}`;
        const report = await runReviewer(
          reviewerArgs(model, pi.getThinkingLevel()),
          ctx.cwd,
          input,
        );
        // Added to the conversation without starting a turn: nothing gets fixed by itself.
        pi.sendMessage({ customType: "review", content: report, display: true });
        if (ctx.mode === "print") console.log(report);
      } catch (error) {
        tell(`review: ${error instanceof Error ? error.message : error}`, "error");
      } finally {
        ctx.ui.setStatus("review", undefined);
      }
    },
  });
}
