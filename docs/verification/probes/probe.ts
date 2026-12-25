// Discovery probe: logs every tool_call, blocks commands containing BLOCKME, tries a confirm dialog.
import fs from "node:fs";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
export default function (pi: ExtensionAPI) {
  const logFile = process.env.PROBE_LOG;
  if (!logFile) throw new Error("PROBE_LOG is not set");
  const log = (o: unknown) => fs.appendFileSync(logFile, JSON.stringify(o) + "\n");
  pi.on("tool_call", async (event: any, ctx: any) => {
    const text = JSON.stringify(event.input);
    log({
      ev: "tool_call",
      tool: event.toolName,
      id: event.toolCallId,
      parent: event.parentToolCallId ?? null,
      mode: ctx.mode,
      hasUI: ctx.hasUI,
      input: text.slice(0, 200),
    });
    if (text.includes("CONFIRMME")) {
      let answer: unknown = "no-ui-call-made";
      try {
        answer = await ctx.ui.confirm("probe", "allow?");
      } catch (e) {
        answer = "threw: " + String(e);
      }
      log({ ev: "confirm-result", answer });
      if (!answer) return { block: true, reason: "denied by probe (no confirmation)" };
    }
    if (text.includes("BLOCKME")) return { block: true, reason: "blocked by probe" };
  });
  pi.on("tool_result", async (event: any) => {
    log({
      ev: "tool_result",
      tool: event.toolName,
      id: event.toolCallId,
      isError: event.isError,
      out: JSON.stringify(event.content).slice(0, 160),
    });
  });
}
