/**
 * Confirm or block risky tool calls. An accident filter, not a sandbox: see docs/guard.md.
 *
 * Runs on `tool_call`, which also sees tools called from Codemode and MCP tools. If this
 * handler throws, Pi does not run the tool.
 */
import { homedir } from "node:os";
import { fileURLToPath } from "node:url";
import {
  type ExtensionAPI,
  type ExtensionContext,
  getAgentDir,
} from "@earendil-works/pi-coding-agent";
import { broad, loadRules, pending, type Rules, ruleFiles } from "./config.ts";
import { judge } from "./permissions.ts";
import { shown } from "./rules.ts";

const ADVICE = "Do not try another way to do the same thing: tell the user and wait.";

export default function guard(pi: ExtensionAPI) {
  // Read once, when Pi loads the extension: nothing the agent runs can change it.
  const harnessDir =
    process.env.PI_HARNESS_DEV === "1"
      ? undefined
      : fileURLToPath(new URL("../..", import.meta.url));
  // The rules are read when the session starts: a later change waits for the next one.
  let rules: Rules | undefined;
  let waiting: string[] = [];
  /** What is left to show the user, until the first request. */
  let unseen: ReturnType<typeof pending> | undefined;
  const where = (ctx: ExtensionContext) => ({
    agentDir: getAgentDir(),
    cwd: ctx.cwd,
    // The reviewer runs without project trust: its parent says when to read the project file.
    trusted: ctx.isProjectTrusted() || process.env.PI_HARNESS_PROJECT_RULES === "1",
  });
  const load = (ctx: ExtensionContext) => {
    unseen = pending(loadRules(where(ctx)), getAgentDir());
    rules = unseen.waiting;
    waiting = unseen.allow;
    return rules;
  };

  pi.on("session_start", async (_event, ctx) => {
    for (const error of load(ctx).errors) {
      ctx.ui.notify(`guard: every call that may change something is blocked. ${error}`, "error");
    }
  });

  // Not asked at `session_start`: in RPC mode Pi reads no answer until that event is over.
  pi.on("before_agent_start", async (_event, ctx) => {
    // Without an interface nothing is accepted and nothing is recorded.
    const state = unseen;
    if (!state || !ctx.hasUI) return;
    unseen = undefined;
    let accept = true;
    if (state.allow.length) {
      const wide = broad(loadRules(where(ctx))).map((w) => `Wide: ${w.rule} ${w.why}`);
      const detail = shown([...state.allow, ...wide].join("\n"));
      accept = await ctx.ui.confirm("Apply these new allow rules?", detail);
    }
    if (state.removed.length) {
      ctx.ui.notify(`guard: rules removed since last time: ${state.removed.join(", ")}`, "warning");
    }
    rules = state.settle(accept);
    waiting = accept ? [] : state.allow;
  });

  pi.registerCommand("permissions", {
    description: "Show the permission rules and the file each comes from",
    handler: async (_args, ctx) => {
      const set = rules ?? load(ctx);
      const files = ruleFiles(where(ctx));
      const lines = [
        `user: ${files.user}`,
        `project: ${files.project}${where(ctx).trusted ? "" : " (folder not trusted: not read)"}`,
        "",
        ...set.rules.map((r) => `${r.list.padEnd(5)} ${r.text}  (${r.source})`),
        ...(set.rules.length ? [] : ["no rule: only the built-in checks apply"]),
        ...waiting.map((text) => `not applied, you did not accept it: allow ${text}`),
        ...set.ignored.map((text) => `ignored, a project cannot allow: ${text}`),
        ...broad(set).map((w) => `wide: allow ${w.rule} ${w.why}`),
        ...set.errors.map((error) => `error: ${error}`),
      ];
      ctx.ui.notify(lines.join("\n"), set.errors.length ? "error" : "info");
    },
  });

  pi.on("tool_call", async (event, ctx) => {
    const input = event.input as Record<string, unknown>;
    const annotations = event.toolName.startsWith("mcp__")
      ? pi.getAllTools().find((tool) => tool.name === event.toolName)?.annotations
      : undefined;
    rules ??= load(ctx);
    const context = {
      cwd: ctx.cwd,
      home: homedir(),
      agentDir: getAgentDir(),
      harnessDir,
      annotations,
    };
    const { action, reason } = judge(event.toolName, input, context, rules);
    if (action === "allow") return undefined;
    if (action === "confirm" && ctx.hasUI) {
      const whole = String(input.command ?? JSON.stringify(input));
      const detail = shown(whole);
      const cut = detail === whole ? "" : " (too long to show in full)";
      if (await ctx.ui.confirm(`Allow? ${reason}${cut}`, detail)) return undefined;
      return { block: true, reason: `guard: refused by the user (${reason}). ${ADVICE}` };
    }
    const why = action === "confirm" ? "needs a confirmation and there is no interface" : "blocked";
    return { block: true, reason: `guard: ${why} (${reason}). ${ADVICE}` };
  });
}
