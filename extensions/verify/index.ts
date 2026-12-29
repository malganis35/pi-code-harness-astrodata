/**
 * Check the Python the agent writes: ruff, mypy and pytest before the run ends, sending failures
 * back a limited number of times. See docs/verify.md.
 *
 * The end checks run project code (conftest, tests): only in trusted projects.
 */
import { existsSync, readFileSync } from "node:fs";
import { isAbsolute, join, relative, resolve } from "node:path";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { currentMode, MARKER } from "../teach/index.ts";
import { type Exec, runChecks } from "./checks.ts";

/** How many times failures go back to the agent for one request of the user. */
export const MAX_ROUNDS = 3;

const CHECK_TIMEOUT = 600_000;

const enabled = (ctx: ExtensionContext) => process.env.PI_VERIFY !== "0" && ctx.isProjectTrusted();

/** A file that still holds a part the user has to write. */
const awaitsUser = (file: string) =>
  existsSync(file) && readFileSync(file, "utf8").includes(MARKER);

export default function verify(pi: ExtensionAPI) {
  let dirty = false;
  const edited = new Set<string>();
  let rounds = 0;

  const execIn =
    (ctx: ExtensionContext): Exec =>
    (command, args) =>
      pi.exec(command, args, { cwd: ctx.cwd, signal: ctx.signal, timeout: CHECK_TIMEOUT });

  pi.on("before_agent_start", async () => {
    rounds = 0;
  });

  pi.on("tool_result", async (event, ctx) => {
    if (event.isError || (event.toolName !== "edit" && event.toolName !== "write")) return;
    const { path } = event.input as { path?: unknown };
    if (typeof path !== "string" || !/\.pyi?$/.test(path) || !enabled(ctx)) return;

    const file = resolve(ctx.cwd, path);
    const inside = relative(ctx.cwd, file);
    if (!inside.startsWith("..") && !isAbsolute(inside)) {
      dirty = true;
      edited.add(file);
    }
  });

  pi.on("agent_before_settle", async (event, ctx) => {
    if (!dirty || event.outcome !== "completed" || !enabled(ctx)) return;
    if (!existsSync(join(ctx.cwd, "pyproject.toml"))) return;

    // In learn mode, failing checks would push the agent to write the user's part.
    if (currentMode(ctx) === "learn" && [...edited].some(awaitsUser)) {
      ctx.ui.notify(`verify: waiting while a ${MARKER} is left to write`, "info");
      return;
    }

    const { failures, missing } = await runChecks(execIn(ctx));
    if (missing.length) {
      ctx.ui.notify(`verify: not run, not in this project: ${missing.join(", ")}`, "warning");
    }
    if (!failures.length) {
      dirty = false;
      edited.clear();
      return;
    }
    const message = (content: string) => ({
      entries: [
        ...event.entries,
        { type: "custom_message" as const, customType: "verify", content, display: true },
      ],
    });
    if (rounds >= MAX_ROUNDS) {
      dirty = false;
      ctx.ui.notify(`verify: checks still failing after ${MAX_ROUNDS} attempts`, "error");
      return message(
        `verify: checks still failing after ${MAX_ROUNDS} attempts, stopping here.\n\n${failures.join("\n\n")}`,
      );
    }
    rounds++;
    const ask = `verify: checks failed (attempt ${rounds} of ${MAX_ROUNDS}). Fix the causes; do not weaken or delete tests or checks.`;
    return { ...message(`${ask}\n\n${failures.join("\n\n")}`), continue: true };
  });
}
