/**
 * Confirm or block risky tool calls. An accident filter, not a sandbox: see docs/guard.md.
 *
 * Runs on `tool_call`, which also sees tools called from Codemode and MCP tools. If this
 * handler throws, Pi does not run the tool.
 */
import { homedir } from "node:os";
import { fileURLToPath } from "node:url";
import { type ExtensionAPI, getAgentDir } from "@earendil-works/pi-coding-agent";
import { decide, shown } from "./rules.ts";

const ADVICE = "Do not try another way to do the same thing: tell the user and wait.";

export default function guard(pi: ExtensionAPI) {
  // Read once, when Pi loads the extension: nothing the agent runs can change it.
  const harnessDir =
    process.env.PI_HARNESS_DEV === "1"
      ? undefined
      : fileURLToPath(new URL("../..", import.meta.url));
  pi.on("tool_call", async (event, ctx) => {
    const input = event.input as Record<string, unknown>;
    const annotations = event.toolName.startsWith("mcp__")
      ? pi.getAllTools().find((tool) => tool.name === event.toolName)?.annotations
      : undefined;
    const { action, reason } = decide(event.toolName, input, {
      cwd: ctx.cwd,
      home: homedir(),
      agentDir: getAgentDir(),
      harnessDir,
      annotations,
    });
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
