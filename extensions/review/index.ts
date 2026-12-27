/**
 * A second, read-only Pi reviews the change: asked by you with `/review [base]`, or by the agent
 * with the `review_change` tool. See docs/review.md.
 */
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";
import { collectDiff } from "./diff.ts";
import { reviewerArgs, reviewerInput } from "./reviewer.ts";

const TIMEOUT_MS = 15 * 60 * 1000;
/** Reviews the agent may ask for during one request of the user: each one is a model run. */
export const MAX_AGENT_REVIEWS = 2;

/** Run this same Pi again, with the review on stdin. */
function runReviewer(
  args: string[],
  cwd: string,
  input: string,
  signal: AbortSignal | undefined,
  env: NodeJS.ProcessEnv,
): Promise<string> {
  const script = process.argv[1];
  const [command, commandArgs] =
    script && existsSync(script) ? [process.execPath, [script, ...args]] : ["pi", args];
  return new Promise((resolve, reject) => {
    const child = spawn(command, commandArgs, { cwd, env, signal, timeout: TIMEOUT_MS });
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

/** The report on the current change, or undefined when there is nothing to review. */
async function reviewChange(
  ctx: ExtensionContext,
  thinking: string,
  base: string | undefined,
  signal?: AbortSignal,
): Promise<string | undefined> {
  if (!ctx.model) throw new Error("no model selected");
  const diff = await collectDiff(ctx.cwd, base, homedir());
  if (!diff.text && !diff.skipped.length) return undefined;
  const criteria = join(ctx.cwd, "REVIEW.md");
  const input = reviewerInput(
    diff,
    existsSync(criteria) ? readFileSync(criteria, "utf8") : undefined,
  );
  ctx.ui.setStatus("review", "reviewing...");
  try {
    const model = `${ctx.model.provider}/${ctx.model.id}`;
    // The reviewer's guard reads the project's rules only if this session trusts the folder.
    const env = { ...process.env, PI_HARNESS_PROJECT_RULES: ctx.isProjectTrusted() ? "1" : "0" };
    return await runReviewer(reviewerArgs(model, thinking), ctx.cwd, input, signal, env);
  } finally {
    ctx.ui.setStatus("review", undefined);
  }
}

export default function review(pi: ExtensionAPI) {
  let asked = 0;
  pi.on("before_agent_start", async () => {
    asked = 0;
  });

  pi.registerTool({
    name: "review_change",
    label: "Review change",
    description:
      "A second agent that did not write the code, and can only read, reviews the Git change: uncommitted work, or everything since the branch left `base`. Returns its report.",
    promptSnippet: "Have a second, read-only agent review the Git change",
    promptGuidelines: [
      "Call review_change when the user asks for a review or a second opinion on the change, or once after changing several files, before saying the work is done.",
      "A review_change report is advice from another model: tell the user what it found, and fix only what their request covers.",
    ],
    parameters: Type.Object({
      base: Type.Optional(Type.String({ description: "Base branch, for example main" })),
    }),
    async execute(_id, params, signal, _onUpdate, ctx) {
      const answer = (text: string) => ({
        content: [{ type: "text" as const, text }],
        details: undefined,
      });
      if (asked >= MAX_AGENT_REVIEWS) {
        throw new Error(
          `already reviewed ${MAX_AGENT_REVIEWS} times for this request: report to the user`,
        );
      }
      // Counted before the run, so that parallel calls cannot all pass.
      asked += 1;
      let report: string | undefined;
      try {
        report = await reviewChange(
          ctx,
          pi.getThinkingLevel(),
          params.base?.trim() || undefined,
          signal,
        );
      } catch (error) {
        asked -= 1;
        throw error;
      }
      if (report === undefined) {
        asked -= 1;
        return answer("No change to review.");
      }
      return answer(report);
    },
  });

  pi.registerCommand("review", {
    description: "Review the current change with a second, read-only Pi: /review [base branch]",
    handler: async (args, ctx) => {
      // `pi -p` shows neither notifications nor added messages: use the console.
      const tell = (text: string, level: "warning" | "error") =>
        ctx.mode === "print" ? console.error(text) : ctx.ui.notify(text, level);
      try {
        const report = await reviewChange(ctx, pi.getThinkingLevel(), args.trim() || undefined);
        if (report === undefined) return tell("review: no change to review", "warning");
        // Added to the conversation without starting a turn: nothing gets fixed by itself.
        pi.sendMessage({ customType: "review", content: report, display: true });
        if (ctx.mode === "print") console.log(report);
      } catch (error) {
        tell(`review: ${error instanceof Error ? error.message : error}`, "error");
      }
    },
  });
}
