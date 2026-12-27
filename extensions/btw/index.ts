/**
 * `/btw <question>`: a side question to the current model. It reads the conversation, has no
 * tools, and neither the question nor the answer enters the conversation. See docs/btw.md.
 */
import {
  convertToLlm,
  type ExtensionAPI,
  getMarkdownTheme,
  serializeConversation,
} from "@earendil-works/pi-coding-agent";
import { Container, Markdown, Text } from "@earendil-works/pi-tui";

const ENTRY = "btw";
/** The end of a long conversation is what a side question is usually about. */
const MAX_CONTEXT = 100_000;
const SYSTEM = `You answer a side question about an ongoing coding session. You have no tools and
change nothing. Answer briefly from the conversation and your knowledge, and say when you do not
know.`;

type Aside = { question: string; answer: string };

export default function btw(pi: ExtensionAPI) {
  pi.registerEntryRenderer<Aside>(ENTRY, (entry, _options, theme) => {
    if (!entry.data) return undefined;
    const box = new Container();
    box.addChild(new Text(theme.fg("accent", `btw: ${entry.data.question}`), 1, 0));
    box.addChild(new Markdown(entry.data.answer, 1, 0, getMarkdownTheme()));
    return box;
  });

  pi.registerCommand("btw", {
    description: "Ask a side question that stays out of the conversation: /btw <question>",
    handler: async (args, ctx) => {
      const tell = (text: string, level: "warning" | "error") =>
        ctx.mode === "print" ? console.error(text) : ctx.ui.notify(text, level);
      const question = args.trim();
      if (!question) return tell("Usage: /btw <question>", "warning");
      if (!ctx.model) return tell("btw: no model selected", "error");
      const { messages } = ctx.sessionManager.buildSessionProjection();
      const past = serializeConversation(convertToLlm(messages)).slice(-MAX_CONTEXT);
      const text = `<conversation>\n${past}\n</conversation>\n\nSide question: ${question}`;
      try {
        ctx.ui.setStatus("btw", "btw...");
        const reply = await ctx.modelRegistry.complete(ctx.model, {
          systemPrompt: SYSTEM,
          messages: [{ role: "user", content: [{ type: "text", text }], timestamp: Date.now() }],
        });
        if (reply.stopReason === "error" || reply.stopReason === "aborted") {
          return tell(`btw: ${reply.errorMessage ?? reply.stopReason}`, "error");
        }
        const answer = reply.content.flatMap((c) => (c.type === "text" ? [c.text] : [])).join("\n");
        pi.appendEntry(ENTRY, { question, answer });
        if (ctx.mode === "print") console.log(answer);
      } catch (error) {
        tell(`btw: ${error instanceof Error ? error.message : error}`, "error");
      } finally {
        ctx.ui.setStatus("btw", undefined);
      }
    },
  });
}
