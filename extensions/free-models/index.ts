/**
 * `/free-models [text]`: test the free OpenRouter models your key may use, offer those that
 * answer, and switch the session to the chosen one. See docs/free-models.md.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { configRejected, routingOf } from "../openrouter-privacy.ts";
import { candidates, probeAll } from "./openrouter.ts";

const DEFAULT_URL = "https://openrouter.ai/api/v1";

export default function freeModels(pi: ExtensionAPI) {
  pi.registerCommand("free-models", {
    description: "Test free OpenRouter models and switch to one that answers: /free-models [text]",
    handler: async (args, ctx) => {
      // `pi -p` shows no notification: use the console.
      const tell = (text: string, level: "info" | "warning" | "error" = "info") =>
        ctx.mode === "print" ? console.log(text) : ctx.ui.notify(text, level);
      try {
        // A probe is a request too: none when the privacy choice is unknown.
        if (configRejected(ctx.modelRegistry.getError())) {
          return tell("free-models: Pi rejected models.json, nothing is sent. Fix it.", "error");
        }
        const key = await ctx.modelRegistry.getApiKeyForProvider("openrouter");
        if (!key) return tell("free-models: no OpenRouter key. Use /login.", "error");
        const find = (id: string) => ctx.modelRegistry.find("openrouter", id);
        const any = ctx.modelRegistry
          .getAll()
          .find((m) => m.provider === "openrouter" && m.api === "openai-completions");
        const baseUrl = any?.baseUrl ?? DEFAULT_URL;

        const response = await fetch(`${baseUrl}/models`, {
          headers: { authorization: `Bearer ${key}` },
          signal: AbortSignal.timeout(20_000),
        });
        if (!response.ok) {
          return tell(`free-models: OpenRouter refused the list (${response.status})`, "error");
        }
        const ids = candidates(await response.json(), (id) => Boolean(find(id)), args.trim());
        if (!ids.length) return tell("free-models: no free model to test", "warning");

        ctx.ui.setStatus("free-models", `testing ${ids.length} models...`);
        const routing = { data_collection: "deny", ...routingOf(any) };
        const results = await probeAll(ids, { baseUrl, key, routing });
        const lines = results.map(
          (r) => `${r.problem ? "no " : "yes"}  ${r.id}  ${r.problem ?? ""}`,
        );
        tell(`Free models tested:\n${lines.join("\n")}`);

        const working = results.filter((r) => !r.problem).map((r) => r.id);
        if (!working.length) return tell("free-models: none answers right now", "warning");
        if (!ctx.hasUI) return;
        const choice = await ctx.ui.select("Use which model?", working);
        const model = choice ? find(choice) : undefined;
        if (model && (await pi.setModel(model))) tell(`Now using openrouter/${model.id}`);
      } catch (error) {
        tell(`free-models: ${error instanceof Error ? error.message : error}`, "error");
      } finally {
        ctx.ui.setStatus("free-models", undefined);
      }
    },
  });
}
