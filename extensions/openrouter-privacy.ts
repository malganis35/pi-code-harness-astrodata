/**
 * Send the OpenRouter routing preferences of models.json on every request, among them
 * `data_collection: "deny"` when you set it. The harness default is "allow", so that free models
 * can be used (owner decision, 2026-12-26).
 *
 * Pi applies `compat.openRouterRouting` from models.json only to the OpenAI Chat Completions
 * protocol. OpenRouter's Anthropic models use the Messages protocol, where the preference is
 * silently dropped. This extension replaces the stream function for that protocol only, which
 * also covers compaction and summaries (`before_provider_request` does not see those).
 * See docs/openrouter-privacy.md.
 */
import { streamSimple } from "@earendil-works/pi-ai/compat";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

type Routing = Record<string, unknown>;

/** Add routing preferences to a request payload: models.json, then what the request has. */
export function withRouting(payload: unknown, configured: object | undefined): object {
  const body = payload as { provider?: Routing };
  const provider = { ...configured, ...body.provider };
  return Object.keys(provider).length ? { ...body, provider } : body;
}

export default function openrouterPrivacy(pi: ExtensionAPI) {
  pi.registerProvider("openrouter", {
    api: "anthropic-messages",
    streamSimple: (model, context, options) => {
      const routing = (model.compat as { openRouterRouting?: object } | undefined)
        ?.openRouterRouting;
      return streamSimple(model, context, {
        ...options,
        onPayload: async (payload, requestModel) =>
          withRouting((await options?.onPayload?.(payload, requestModel)) ?? payload, routing),
      });
    },
  });
}
