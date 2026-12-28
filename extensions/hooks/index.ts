/**
 * Run the user's commands on agent events, as set in `harness.json`. See docs/hooks.md.
 *
 * Hooks are not judged by `guard`: a hook runs only once the user has seen and accepted it.
 * Only the hooks of the user's own file run; those of a project file are not run.
 */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join, resolve } from "node:path";
import {
  type ExtensionAPI,
  type ExtensionContext,
  getAgentDir,
} from "@earendil-works/pi-coding-agent";
import { parseRules } from "../guard/config.ts";
import { pathMatches } from "../guard/permissions.ts";
import { shown } from "../guard/rules.ts";
import { tail } from "../verify/checks.ts";
import type { Hook, HookEvent } from "./schema.ts";

/** How many times failures go back to the agent for one request of the user. */
export const MAX_ROUNDS = 3;

const disabled = () => process.env.PI_HOOKS === "0";
const userFile = () => join(getAgentDir(), "harness.json");
const acceptedFile = () => join(getAgentDir(), "harness-hooks.json");
const fingerprint = (hook: Hook) =>
  JSON.stringify([hook.event, hook.match ?? null, hook.command, hook.timeout]);
const label = (hook: Hook) =>
  `${hook.event}${hook.match ? ` (${hook.match})` : ""}: ${JSON.stringify(hook.command)}`;

/** The hooks of a file that can be read. A broken file has none: the guard says why. */
function hooksIn(file: string, source: "user" | "project"): Hook[] {
  if (!existsSync(file)) return [];
  try {
    return parseRules(readFileSync(file, "utf8"), source, file).hooks ?? [];
  } catch {
    return [];
  }
}

function accepted(): string[] {
  try {
    const data: unknown = JSON.parse(readFileSync(acceptedFile(), "utf8"));
    return Array.isArray(data) ? data.filter((item) => typeof item === "string") : [];
  } catch {
    return [];
  }
}

export default function hooks(pi: ExtensionAPI) {
  // Read when the session starts: a later change waits for the next one.
  let all: Hook[] = [];
  let active: Hook[] = [];
  let unseen = false;
  let projectCount = 0;
  const changed = new Set<string>();
  let rounds = 0;
  /** Whether the user lets the end hooks run, asked once per session. */
  let endHooks: boolean | undefined;

  const of = (event: HookEvent) => (disabled() ? [] : active.filter((h) => h.event === event));
  const matching = (hook: Hook, file: string, cwd: string) =>
    !hook.match || pathMatches(hook.match, file, { cwd, home: homedir() });

  /** Undefined when the hook succeeds, else what to tell. */
  async function run(hook: Hook, ctx: ExtensionContext, file = ""): Promise<string | undefined> {
    const [program = "", ...args] = hook.command.map((word) => (word === "{file}" ? file : word));
    const result = await pi.exec(program, args, {
      cwd: ctx.cwd,
      signal: ctx.signal,
      timeout: hook.timeout * 1000,
    });
    if (result.code === 0 && !result.killed) return undefined;
    const how = result.killed ? `did not finish in ${hook.timeout} s` : `exit ${result.code}`;
    return `hook ${label(hook)} failed (${how})\n${tail(`${result.stdout}\n${result.stderr}`)}`;
  }

  async function startHooks(list: Hook[], ctx: ExtensionContext) {
    if (!ctx.isProjectTrusted()) return;
    for (const hook of list) {
      const failure = await run(hook, ctx);
      if (failure) ctx.ui.notify(failure, "warning");
    }
  }

  pi.on("session_start", async (_event, ctx) => {
    all = hooksIn(userFile(), "user");
    const seen = accepted();
    active = all.filter((hook) => seen.includes(fingerprint(hook)));
    unseen = active.length < all.length;
    endHooks = undefined;
    changed.clear();
    const project = join(ctx.cwd, ".pi", "harness.json");
    projectCount = ctx.isProjectTrusted() ? hooksIn(project, "project").length : 0;
    if (disabled()) return;
    if (projectCount) {
      ctx.ui.notify(`hooks: ${projectCount} project hook(s) not run: not supported yet`, "warning");
    }
    await startHooks(of("session_start"), ctx);
  });

  // Not asked at `session_start`: in RPC mode Pi reads no answer until that event is over.
  pi.on("before_agent_start", async (_event, ctx) => {
    rounds = 0;
    if (disabled() || !unseen || !ctx.hasUI) return;
    unseen = false;
    const fresh = all.filter((hook) => !active.includes(hook));
    const detail = shown(fresh.map(label).join("\n"));
    const title = "Run these new hooks? They are not checked by the guard.";
    if (!(await ctx.ui.confirm(title, detail))) return;
    active = [...all];
    writeFileSync(acceptedFile(), `${JSON.stringify(active.map(fingerprint), null, 2)}\n`);
    await startHooks(
      fresh.filter((h) => h.event === "session_start"),
      ctx,
    );
  });

  pi.on("tool_result", async (event, ctx) => {
    if (event.isError || (event.toolName !== "edit" && event.toolName !== "write")) return;
    const { path } = event.input as { path?: unknown };
    if (typeof path !== "string" || !ctx.isProjectTrusted()) return;
    const file = resolve(ctx.cwd, path.replace(/^@/, ""));
    changed.add(file);
    const failures: string[] = [];
    for (const hook of of("after_edit").filter((h) => matching(h, file, ctx.cwd))) {
      const failure = await run(hook, ctx, file);
      if (failure) failures.push(failure);
    }
    if (!failures.length) return;
    const text = failures.join("\n\n");
    return { content: [...event.content, { type: "text" as const, text }] };
  });

  pi.on("agent_before_settle", async (event, ctx) => {
    if (event.outcome !== "completed" || !ctx.isProjectTrusted()) return;
    const due = of("before_settle").filter((hook) =>
      [...changed].some((file) => matching(hook, file, ctx.cwd)),
    );
    if (!due.length) return;
    if (endHooks === undefined) {
      // They run the project's code, which the agent may just have written.
      if (!ctx.hasUI) {
        ctx.ui.notify("hooks: before_settle not run, it needs your agreement", "warning");
        return;
      }
      endHooks = await ctx.ui.confirm(
        "Run the before_settle hooks this session? They run this project's code.",
        shown(due.map(label).join("\n")),
      );
    }
    if (!endHooks) return;

    const failures: string[] = [];
    for (const hook of due) {
      const failure = await run(hook, ctx);
      if (failure) failures.push(failure);
    }
    if (!failures.length) {
      changed.clear();
      return;
    }
    const message = (content: string) => ({
      entries: [
        ...event.entries,
        { type: "custom_message" as const, customType: "hooks", content, display: true },
      ],
    });
    if (rounds >= MAX_ROUNDS) {
      changed.clear();
      const stop = `hooks: still failing after ${MAX_ROUNDS} attempts, stopping here.`;
      return message(`${stop}\n\n${failures.join("\n\n")}`);
    }
    rounds++;
    const ask = `hooks: failed (attempt ${rounds} of ${MAX_ROUNDS}). Fix the causes; do not weaken or delete checks.`;
    return { ...message(`${ask}\n\n${failures.join("\n\n")}`), continue: true };
  });

  const attention = async (ctx: ExtensionContext) => {
    // A notification that fails is not worth a message.
    for (const hook of of("needs_attention")) await run(hook, ctx).catch(() => undefined);
  };
  pi.on("ui_prompt_start", async (_event, ctx) => attention(ctx));
  pi.on("agent_settled", async (event, ctx) => {
    if (!event.aborted) await attention(ctx);
  });

  pi.registerCommand("hooks", {
    description: "Show your hooks and whether they run",
    handler: async (_args, ctx) => {
      const lines = [
        `file: ${userFile()}`,
        ...all.map((h) => `${active.includes(h) ? "on " : "off"}  ${label(h)}`),
        ...(all.length ? [] : ["no hook"]),
        ...(projectCount ? [`${projectCount} project hook(s), not run: not supported yet`] : []),
        ...(disabled() ? ["all hooks are disabled: PI_HOOKS=0"] : []),
      ];
      ctx.ui.notify(lines.join("\n"), "info");
    },
  });
}
