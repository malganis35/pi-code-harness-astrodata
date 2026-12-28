/**
 * Every OpenRouter request says whether providers may keep and train on what is sent. The
 * harness default is "deny"; "allow" is opted into in models.json (owner decision, 2026-12-28).
 * Nothing is sent when Pi rejects models.json: it then ignores the whole file, a "deny" with it.
 *
 * The OpenRouter provider is wrapped at session start, which covers both wire protocols,
 * compaction and summaries (`before_provider_request` does not see those, and cannot block).
 * See docs/openrouter-privacy.md.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

type Routing = Record<string, unknown>;
type Model = { provider: string; compat?: unknown };

const WRAPPED = Symbol.for("pi-code-harness.openrouter-privacy");
const BLOCKED =
  "OpenRouter request blocked: Pi rejected models.json (see its warning), so your choice is " +
  "unknown. Fix the file; providers.openrouter.compat.openRouterRouting.data_collection must " +
  "be allow or deny.";

/** Add routing preferences to a request payload: models.json, then what the request has. */
export function withRouting(payload: unknown, configured: object | undefined): object {
  const body = payload as { provider?: Routing };
  const provider = { ...configured, ...body.provider };
  return Object.keys(provider).length ? { ...body, provider } : body;
}

/**
 * Whether Pi lost the OpenRouter settings of models.json. `getError()` also reports other
 * providers and availability refreshes, which leave them in place.
 */
export function configRejected(error: string | undefined): boolean {
  return /(^|\n)(Failed to (load|parse) models\.json|Invalid models\.json schema|Provider "openrouter":)/.test(
    error ?? "",
  );
}

export function routingOf(model: { compat?: unknown } | undefined): Routing | undefined {
  return (model?.compat as { openRouterRouting?: Routing } | undefined)?.openRouterRouting;
}

/** The payload to send, or a thrown error when the choice cannot be applied. */
export function guardPayload(
  payload: unknown,
  configured: Routing | undefined,
  error: string | undefined,
): object {
  if (configRejected(error)) throw new Error(BLOCKED);
  const body = withRouting(payload, { data_collection: "deny", ...configured }) as {
    provider: Routing;
  };
  const value = body.provider.data_collection;
  if (value !== "allow" && value !== "deny") {
    throw new Error("OpenRouter request blocked: data_collection must be allow or deny.");
  }
  return body;
}

/** The text of `/privacy`. */
export function status(models: Model[], error: string | undefined): string {
  const values = models.map((model) => routingOf(model)?.data_collection);
  const allowed = values.filter((value) => value === "allow").length;
  let mode = "DENY";
  if (configRejected(error)) mode = "BLOCKED (Pi rejected models.json, nothing is sent)";
  else if (allowed && allowed === values.length) mode = "ALLOW";
  else if (allowed) mode = `DENY, except ${allowed} model(s) set to ALLOW`;
  const source = values.some((value) => value !== undefined) ? "models.json" : "harness default";
  return [
    `OpenRouter data collection: ${mode}`,
    `Source: ${source}`,
    "Covers chat requests made through Pi. Not images, classifiers, or extensions that call",
    "OpenRouter themselves. It restricts which providers OpenRouter uses; it does not prove",
    "what they keep. Your OpenRouter account settings apply as well.",
  ].join("\n");
}

export default function openrouterPrivacy(pi: ExtensionAPI) {
  pi.on("session_start", (_event, ctx) => {
    // Kept as an object: `ctx` goes stale when the session is replaced, the registry does not.
    const registry = ctx.modelRegistry;
    const inner = registry.getProvider("openrouter");
    if (!inner || WRAPPED in inner) return;
    const guard = <T extends object | undefined>(model: Model, options: T) => {
      const own = (options as { onPayload?: (p: unknown, m: unknown) => unknown } | undefined)
        ?.onPayload;
      return {
        ...options,
        onPayload: async (payload: unknown, requestModel: unknown) =>
          guardPayload(
            (await own?.(payload, requestModel)) ?? payload,
            routingOf(model),
            registry.getError(),
          ),
      };
    };
    pi.registerProvider({
      ...inner,
      [WRAPPED]: true,
      stream: (model, context, options) =>
        inner.stream(model, context, guard(model, options) as typeof options),
      streamSimple: (model, context, options) =>
        inner.streamSimple(model, context, guard(model, options) as typeof options),
    } as typeof inner);
  });

  pi.registerCommand("privacy", {
    description: "Show what OpenRouter may do with the requests sent to it",
    handler: async (_args, ctx) => {
      const models = ctx.modelRegistry.getAll().filter((model) => model.provider === "openrouter");
      const text = status(models, ctx.modelRegistry.getError());
      // `pi -p` shows no notification: use the console.
      if (ctx.mode === "print") console.log(text);
      else ctx.ui.notify(text, "info");
    },
  });
}
