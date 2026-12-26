/** Which free OpenRouter models can be used now. No Pi dependency, so it is easy to test. */
export const MAX_PROBES = 8;
const PROBE_TIMEOUT_MS = 20_000;

export interface Target {
  baseUrl: string;
  key: string;
  /** `openRouterRouting` of models.json: a test must obey the same privacy choice. */
  routing: object | undefined;
}

export interface Probed {
  id: string;
  /** Why it does not answer; undefined when it does. */
  problem: string | undefined;
}

/** Free models that can call tools and that Pi can select, from `GET /models`. */
export function candidates(listed: unknown, known: (id: string) => boolean, text: string) {
  const data = (listed as { data?: { id: string; supported_parameters?: string[] }[] })?.data;
  return (Array.isArray(data) ? data : [])
    .filter((m) => m.id.endsWith(":free") && m.supported_parameters?.includes("tools"))
    .map((m) => m.id)
    .filter((id) => known(id) && id.toLowerCase().includes(text.toLowerCase()))
    .slice(0, MAX_PROBES);
}

/** One very small request with a tool declared, as Pi would send. */
export async function probe(
  id: string,
  target: Target,
  fetcher: typeof fetch = fetch,
): Promise<string | undefined> {
  try {
    const response = await fetcher(`${target.baseUrl}/chat/completions`, {
      method: "POST",
      headers: { authorization: `Bearer ${target.key}`, "content-type": "application/json" },
      signal: AbortSignal.timeout(PROBE_TIMEOUT_MS),
      body: JSON.stringify({
        model: id,
        messages: [{ role: "user", content: "Say OK" }],
        max_tokens: 16,
        tools: [{ type: "function", function: { name: "noop", parameters: { type: "object" } } }],
        ...(target.routing ? { provider: target.routing } : {}),
      }),
    });
    const body = (await response.json().catch(() => ({}))) as {
      choices?: unknown[];
      error?: { message?: string };
    };
    if (response.ok && body.choices?.length) return undefined;
    if (response.status === 429) return "busy (429)";
    if (/data policy|guardrail/i.test(body.error?.message ?? "")) {
      return "not allowed by your privacy settings";
    }
    return `unavailable (${response.status})`;
  } catch (error) {
    return `no answer (${error instanceof Error ? error.message : error})`;
  }
}

export function probeAll(ids: string[], target: Target, fetcher: typeof fetch = fetch) {
  return Promise.all(
    ids.map(async (id): Promise<Probed> => ({ id, problem: await probe(id, target, fetcher) })),
  );
}
