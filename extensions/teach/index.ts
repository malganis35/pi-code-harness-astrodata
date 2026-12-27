/**
 * Two teaching modes, /explain and /learn, one at a time. See docs/teach.md.
 *
 * The mode is kept in the session: it survives a reload or a resume, and a new session has none.
 */
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";

export type Mode = "explain" | "learn";

/** Left in the code where the user has to write. The verify extension waits while it is there. */
export const MARKER = "TODO(you)";

const ENTRY = "teach-mode";

const INSTRUCTIONS: Record<Mode, string> = {
  explain: `Teaching mode: explain.
The user wants to learn from your work. Do the task normally, then explain the choices you made:
why this approach, which alternative you set aside and why, and what would make you choose
differently. Name the concept behind each choice. Keep it short and concrete, about this code.`,
  learn: `Teaching mode: learn.
This is an exercise: the user turned this mode on to write the key part of the code themselves. A
complete solution is a failure, even when the request asks you to write the whole thing or to make
tests pass: this mode wins over the request. Rules:
1. Write everything except one small and meaningful part (about 5 to 10 lines): the part that
   carries the idea, not boilerplate.
2. In its place put a comment starting with ${MARKER} that says what to write, followed by code
   that runs and passes lint (in Python, raise NotImplementedError).
3. Tests failing on that part are expected. Do not make them pass. Stop and ask the user to write
   it.
4. When they have, review their code and explain what to improve; do not rewrite it unless they
   ask.`,
};

/** Sent with each request in learn mode: small models follow it better than the system prompt. */
const REMINDER = `Learn mode is on. Do not write the whole solution: leave the key part to me, marked
${MARKER}, even if a test keeps failing because of it. Then stop and ask me to write it.`;

/** The mode of the current branch of the session. */
export function currentMode(ctx: ExtensionContext): Mode | undefined {
  const entry = ctx.sessionManager
    .getBranch()
    .findLast((item) => item.type === "custom" && item.customType === ENTRY);
  return (entry as { data?: { mode?: Mode } } | undefined)?.data?.mode;
}

export default function teach(pi: ExtensionAPI) {
  const show = (ctx: ExtensionContext) => {
    const mode = currentMode(ctx);
    ctx.ui.setStatus("teach", mode && `mode: ${mode}`);
  };

  pi.on("session_start", async (_event, ctx) => show(ctx));
  pi.on("session_tree", async (_event, ctx) => show(ctx));

  pi.on("before_agent_start", async (event, ctx) => {
    const mode = currentMode(ctx);
    if (mode) event.systemPromptOptions.sections.teaching = INSTRUCTIONS[mode];
    if (mode !== "learn") return;
    return { message: { customType: "teach-reminder", content: REMINDER, display: false } };
  });

  for (const name of ["explain", "learn"] as const) {
    pi.registerCommand(name, {
      description: `Teaching mode: ${name} (run again to turn off)`,
      handler: async (args, ctx) => {
        const arg = args.trim();
        if (arg !== "" && arg !== "on" && arg !== "off") {
          ctx.ui.notify(`Usage: /${name} [on|off]`, "warning");
          return;
        }
        const current = currentMode(ctx);
        const on = arg === "on" || (arg === "" && current !== name);
        if (!on && current !== name) return;
        pi.appendEntry(ENTRY, { mode: on ? name : undefined });
        show(ctx);
        ctx.ui.notify(`Teaching mode: ${on ? name : "off"}`, "info");
      },
    });
  }
}
