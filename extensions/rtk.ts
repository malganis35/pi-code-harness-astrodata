/**
 * Opt-in: rewrite bash commands through RTK (https://github.com/rtk-ai/rtk) to shorten their
 * output. On only when the bootstrap wrote the `rtk-rewrite` marker in the agent folder.
 *
 * Listed last in package.json, so the guard and the hooks judge the command the model asked
 * for, not the rewritten one. `RTK_DISABLED=1` switches it off for one run. Any failure leaves
 * the command as written.
 */
import { existsSync } from "node:fs";
import { join } from "node:path";
import { type ExtensionAPI, getAgentDir } from "@earendil-works/pi-coding-agent";

export const MARKER = "rtk-rewrite";

export default function (pi: ExtensionAPI) {
  if (!existsSync(join(getAgentDir(), MARKER))) return;
  pi.on("tool_call", async (event, ctx) => {
    if (event.toolName !== "bash" || process.env.RTK_DISABLED === "1") return;
    const input = event.input as { command?: unknown };
    const command = input.command;
    if (typeof command !== "string" || !command.trim() || command.startsWith("rtk ")) return;
    try {
      const result = await pi.exec("rtk", ["rewrite", command], {
        timeout: 2000,
        signal: ctx.signal,
      });
      // `rtk rewrite` exits 0 or 3 with a rewrite, 1 when it has none.
      const rewritten = result.stdout.trim();
      if (!result.killed && (result.code === 0 || result.code === 3) && rewritten) {
        input.command = rewritten;
      }
    } catch {
      // rtk is missing or failed: run the command as written.
    }
  });
}
